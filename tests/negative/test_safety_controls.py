import pytest

from learning_pipeline.approval import (
    ApprovalError,
    HumanApprovalGate,
)
from learning_pipeline.dataset_version import DatasetVersionManager
from learning_pipeline.ingest import FeedbackIntake, IntakeError
from learning_pipeline.promote import PromotionError, PromotionManager


def test_duplicate_feedback_ids_rejected():
    batch = {
        "batch_id": "DUPLICATE-BATCH",
        "feedback": [
            {
                "feedback_id": "FB-DUP",
                "reviewer_id": "reviewer_001",
                "case_id": "CASE-1",
                "correction": "Example correction",
                "training_consent": True,
                "reviewer_verified": True,
                "contains_sensitive_data": False,
            },
            {
                "feedback_id": "FB-DUP",
                "reviewer_id": "reviewer_001",
                "case_id": "CASE-2",
                "correction": "Another correction",
                "training_consent": True,
                "reviewer_verified": True,
                "contains_sensitive_data": False,
            },
        ],
    }

    with pytest.raises(IntakeError, match="Duplicate feedback ID"):
        FeedbackIntake().process_batch(batch, version=1)


def test_missing_required_feedback_field_rejected():
    batch = {
        "batch_id": "INVALID-BATCH",
        "feedback": [
            {
                "feedback_id": "FB-1",
                "reviewer_id": "reviewer_001",
            }
        ],
    }

    with pytest.raises(IntakeError, match="missing fields"):
        FeedbackIntake().process_batch(batch, version=1)


def test_dataset_version_cannot_be_overwritten(tmp_path):
    manager = DatasetVersionManager(dataset_root=tmp_path)

    manager.save_version([{"feedback_id": "FB-1"}], 1)

    with pytest.raises(ValueError, match="already exists"):
        manager.save_version([{"feedback_id": "FB-2"}], 1)


def test_rejected_approval_cannot_be_promoted():
    gate = HumanApprovalGate(
        authorized_reviewers={"policy_owner"}
    )
    evaluation = {
        "dataset_version": 1,
        "metrics_pass": True,
        "pass_rate": 1.0,
    }

    request = gate.request_approval(1, evaluation)

    rejection = gate.review(
        1,
        "policy_owner",
        "reject",
        "Insufficient business justification",
        "REJECT-1",
        request["request_fingerprint"],
    )

    manager = PromotionManager()

    with pytest.raises(PromotionError, match="not approval"):
        manager.promote(
            1,
            evaluation,
            rejection,
            "PROMOTION-REJECTED-1",
        )


def test_activation_without_staged_release_rejected():
    manager = PromotionManager()

    with pytest.raises(PromotionError, match="No staged release"):
        manager.activate_staged(
            1,
            {
                "dataset_version": 1,
                "decision": "approve",
                "authorized": True,
            },
        )


def test_rollback_of_nonexistent_release_rejected():
    manager = PromotionManager()

    with pytest.raises(PromotionError, match="No active promotion"):
        manager.rollback(1)