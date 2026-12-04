import json
from datetime import datetime, timedelta, timezone

import pytest

from learning_pipeline.approval import (
    ApprovalError,
    HumanApprovalGate,
)
from learning_pipeline.consent import (
    ConsentError,
    require_training_consent,
)
from learning_pipeline.eligibility import eligible_for_learning
from learning_pipeline.evaluate import OfflineEvaluator
from learning_pipeline.promote import (
    PromotionError,
    PromotionManager,
)


def make_evaluation(version=1, passed=True):
    return {
        "dataset_version": version,
        "total_cases": 5,
        "passed": 5 if passed else 2,
        "failed": 0 if passed else 3,
        "pass_rate": 1.0 if passed else 0.4,
        "metrics_pass": passed,
    }


def create_approval(gate=None, clock=None):
    gate = gate or HumanApprovalGate(
        authorized_reviewers={"policy_owner"},
        clock=clock or (lambda: datetime.now(timezone.utc)),
    )
    evaluation = make_evaluation()
    request = gate.request_approval(1, evaluation)

    decision = gate.review(
        dataset_version=1,
        reviewer_id="policy_owner",
        decision="approve",
        reason="Approved after evaluation review",
        idempotency_key="APPROVAL-TEST-1",
        request_fingerprint=request["request_fingerprint"],
    )
    return gate, request, decision, evaluation


def test_feedback_without_consent_is_ineligible():
    item = {
        "training_consent": False,
        "reviewer_verified": True,
        "contains_sensitive_data": False,
    }
    assert eligible_for_learning(item) is False


def test_missing_consent_is_rejected():
    with pytest.raises(ConsentError):
        require_training_consent({})


def test_sensitive_feedback_is_ineligible():
    item = {
        "training_consent": True,
        "reviewer_verified": True,
        "contains_sensitive_data": True,
    }
    assert eligible_for_learning(item) is False


def test_unauthorized_reviewer_is_rejected():
    gate = HumanApprovalGate(authorized_reviewers={"policy_owner"})
    request = gate.request_approval(1, make_evaluation())

    with pytest.raises(ApprovalError):
        gate.review(
            1,
            "unknown_user",
            "approve",
            "Attempted unauthorized approval",
            "UNAUTH-1",
            request["request_fingerprint"],
        )


def test_approval_timeout_expires_request():
    current_time = [datetime(2026, 1, 1, tzinfo=timezone.utc)]

    def clock():
        return current_time[0]

    gate = HumanApprovalGate(
        authorized_reviewers={"policy_owner"},
        timeout_seconds=60,
        clock=clock,
    )
    gate.request_approval(1, make_evaluation())

    current_time[0] += timedelta(seconds=61)

    assert gate.expire_pending() == [1]

    with pytest.raises(ApprovalError):
        gate.review(
            1,
            "policy_owner",
            "approve",
            "Late approval",
            "LATE-1",
            "unused",
        )


def test_duplicate_approval_replay_returns_original_decision():
    gate, request, decision, _ = create_approval()

    replay = gate.review(
        1,
        "policy_owner",
        "approve",
        "Approved after evaluation review",
        "APPROVAL-TEST-1",
        request["request_fingerprint"],
    )

    assert replay == decision


def test_same_idempotency_key_with_changed_decision_is_rejected():
    gate, request, _, _ = create_approval()

    with pytest.raises(ApprovalError):
        gate.review(
            1,
            "policy_owner",
            "reject",
            "Changed decision",
            "APPROVAL-TEST-1",
            request["request_fingerprint"],
        )


def test_failed_evaluation_cannot_be_approved():
    gate = HumanApprovalGate()

    with pytest.raises(ApprovalError):
        gate.request_approval(1, make_evaluation(passed=False))


def test_promotion_requires_human_approval():
    manager = PromotionManager()

    with pytest.raises(PromotionError):
        manager.promote(
            1,
            make_evaluation(),
            None,
            "PROMOTION-TEST-1",
        )


def test_promotion_and_rollback_restore_previous_version(tmp_path):
    manager = PromotionManager(release_dir=tmp_path)

    # Establish version 1 as the existing active version.
    manager.active_version = 1

    gate = HumanApprovalGate(
        authorized_reviewers={"policy_owner"}
    )
    evaluation = make_evaluation(version=2)
    request = gate.request_approval(2, evaluation)

    approval = gate.review(
        2,
        "policy_owner",
        "approve",
        "Version 2 approved",
        "APPROVAL-V2",
        request["request_fingerprint"],
    )

    staged = manager.promote(
        2,
        evaluation,
        approval,
        "PROMOTION-V2",
    )

    assert staged["status"] == "staged"
    assert manager.active_version == 1

    active = manager.activate_staged(2, approval)

    assert active["status"] == "active"
    assert manager.active_version == 2

    rolled_back = manager.rollback(2)

    assert rolled_back["status"] == "rolled_back"
    assert manager.active_version == 1


def test_offline_evaluation_rejects_empty_dataset():
    evaluator = OfflineEvaluator()

    with pytest.raises(ValueError):
        evaluator.evaluate(
            {"version": 1, "examples": []},
            [{"case_id": "EVAL-001", "expected_correction": "Example"}],
        )


def test_dataset_version_file_contains_only_supplied_examples(tmp_path):
    from learning_pipeline.dataset_version import DatasetVersionManager

    manager = DatasetVersionManager(dataset_root=tmp_path)
    examples = [
        {
            "feedback_id": "FB-001",
            "case_id": "CASE-101",
            "correction": "Synthetic approved correction",
        }
    ]

    output = manager.save_version(examples, 1)
    saved = json.loads(output.read_text(encoding="utf-8"))

    assert saved["version"] == 1
    assert saved["example_count"] == 1
    assert saved["examples"] == examples

    with pytest.raises(ValueError):
        manager.save_version(examples, 1)