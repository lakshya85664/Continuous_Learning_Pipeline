import json

import pytest

from learning_pipeline.approval import (
    ApprovalError,
    HumanApprovalGate,
)
from learning_pipeline.evaluate import OfflineEvaluator
from learning_pipeline.ingest import FeedbackIntake
from learning_pipeline.promote import (
    PromotionError,
    PromotionManager,
)


def test_complete_learning_pipeline(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    batch = {
        "batch_id": "INTEGRATION-001",
        "feedback": [
            {
                "feedback_id": "FB-101",
                "reviewer_id": "reviewer_001",
                "case_id": "CASE-101",
                "correction": "Require original purchase invoice.",
                "training_consent": True,
                "reviewer_verified": True,
                "contains_sensitive_data": False,
            },
            {
                "feedback_id": "FB-102",
                "reviewer_id": "reviewer_002",
                "case_id": "CASE-102",
                "correction": "Require original purchase invoice.",
                "training_consent": True,
                "reviewer_verified": True,
                "contains_sensitive_data": False,
            },
            {
                "feedback_id": "FB-103",
                "reviewer_id": "reviewer_001",
                "case_id": "CASE-103",
                "correction": "Require original purchase invoice.",
                "training_consent": False,
                "reviewer_verified": True,
                "contains_sensitive_data": False,
            },
        ],
    }

    # 1. Intake and eligibility filtering
    intake = FeedbackIntake(
        verified_reviewer_ids={"reviewer_001", "reviewer_002"}
    )
    intake_result = intake.process_batch(batch, version=1)

    assert intake_result["received"] == 3
    assert intake_result["eligible_count"] == 2
    assert intake_result["held_count"] == 1

    # 2. Verify only eligible examples were saved
    dataset_file = tmp_path / "datasets" / "approved" / "v1" / "dataset.json"
    dataset = json.loads(dataset_file.read_text(encoding="utf-8"))

    assert dataset["example_count"] == 2
    assert [x["feedback_id"] for x in dataset["examples"]] == [
        "FB-101",
        "FB-102",
    ]

    # 3. Offline evaluation
    cases = [
        {
            "case_id": "EVAL-101",
            "expected_correction": "Require original purchase invoice.",
        },
        {
            "case_id": "EVAL-102",
            "expected_correction": "Require original purchase invoice.",
        },
    ]

    evaluator = OfflineEvaluator(minimum_pass_rate=0.80)
    evaluation = evaluator.evaluate(dataset, cases)

    assert evaluation["metrics_pass"] is True
    assert evaluation["pass_rate"] == 1.0

    # 4. Human approval
    gate = HumanApprovalGate(
        authorized_reviewers={"policy_owner"}
    )
    request = gate.request_approval(1, evaluation)

    approval = gate.review(
        dataset_version=1,
        reviewer_id="policy_owner",
        decision="approve",
        reason="Integration test approval",
        idempotency_key="INTEGRATION-APPROVAL-1",
        request_fingerprint=request["request_fingerprint"],
    )

    assert approval["decision"] == "approve"

    # 5. Stage the dataset without activating it
    manager = PromotionManager(
        release_dir=tmp_path / "releases"
    )

    staged = manager.promote(
        dataset_version=1,
        evaluation=evaluation,
        approval=approval,
        idempotency_key="INTEGRATION-PROMOTION-1",
    )

    assert staged["status"] == "staged"
    assert manager.active_version is None

    # 6. Activate only after approval
    active = manager.activate_staged(1, approval)

    assert active["status"] == "active"
    assert manager.active_version == 1

    # 7. Verify recovery
    rolled_back = manager.rollback(1)

    assert rolled_back["status"] == "rolled_back"
    assert manager.active_version is None


def test_approval_fingerprint_mismatch_is_rejected():
    gate = HumanApprovalGate(
        authorized_reviewers={"policy_owner"}
    )

    evaluation = {
        "dataset_version": 1,
        "metrics_pass": True,
    }
    request = gate.request_approval(1, evaluation)

    with pytest.raises(ApprovalError):
        gate.review(
            dataset_version=1,
            reviewer_id="policy_owner",
            decision="approve",
            reason="Testing fingerprint validation",
            idempotency_key="FINGERPRINT-1",
            request_fingerprint="incorrect-fingerprint",
        )


def test_approval_for_another_dataset_cannot_promote():
    gate = HumanApprovalGate(
        authorized_reviewers={"policy_owner"}
    )

    evaluation = {
        "dataset_version": 1,
        "metrics_pass": True,
    }
    request = gate.request_approval(1, evaluation)

    approval = gate.review(
        dataset_version=1,
        reviewer_id="policy_owner",
        decision="approve",
        reason="Approved version one",
        idempotency_key="VERSION-APPROVAL-1",
        request_fingerprint=request["request_fingerprint"],
    )

    manager = PromotionManager()

    with pytest.raises(PromotionError):
        manager.promote(
            dataset_version=2,
            evaluation={
                "dataset_version": 2,
                "metrics_pass": True,
                "pass_rate": 1.0,
            },
            approval=approval,
            idempotency_key="VERSION-PROMOTION-2",
        )