import json

import pytest

from learning_pipeline.approval import HumanApprovalGate
from learning_pipeline.promote import (
    PromotionError,
    PromotionManager,
)


def test_rollback_preserves_release_evidence(tmp_path):
    manager = PromotionManager(release_dir=tmp_path)

    manager.active_version = 1

    evaluation = {
        "dataset_version": 2,
        "metrics_pass": True,
        "pass_rate": 1.0,
    }

    gate = HumanApprovalGate(
        authorized_reviewers={"policy_owner"}
    )
    request = gate.request_approval(2, evaluation)

    approval = gate.review(
        2,
        "policy_owner",
        "approve",
        "Recovery test approval",
        "RECOVERY-APPROVAL-2",
        request["request_fingerprint"],
    )

    manager.promote(
        2,
        evaluation,
        approval,
        "RECOVERY-PROMOTION-2",
    )
    manager.activate_staged(2, approval)

    manager.rollback(2)

    assert manager.active_version == 1

    evidence_file = tmp_path / "staged_v2.json"
    evidence = json.loads(evidence_file.read_text(encoding="utf-8"))

    assert evidence["status"] == "rolled_back"
    assert evidence["rollback_to"] == 1
    assert evidence["reviewer_id"] == "policy_owner"


def test_repeated_rollback_is_rejected(tmp_path):
    manager = PromotionManager(release_dir=tmp_path)
    manager.active_version = 1

    evaluation = {
        "dataset_version": 2,
        "metrics_pass": True,
        "pass_rate": 1.0,
    }

    gate = HumanApprovalGate(
        authorized_reviewers={"policy_owner"}
    )
    request = gate.request_approval(2, evaluation)

    approval = gate.review(
        2,
        "policy_owner",
        "approve",
        "Approve recovery test",
        "REPEAT-ROLLBACK-APPROVAL",
        request["request_fingerprint"],
    )

    manager.promote(
        2,
        evaluation,
        approval,
        "REPEAT-ROLLBACK-PROMOTION",
    )
    manager.activate_staged(2, approval)
    manager.rollback(2)

    with pytest.raises(PromotionError):
        manager.rollback(2)