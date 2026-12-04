import json
from pathlib import Path

from learning_pipeline.consent import (
    ConsentError,
    validate_training_consent,
)
from learning_pipeline.dataset_version import DatasetVersionManager
from learning_pipeline.identify import ReviewerVerifier


class IntakeError(ValueError):
    pass


class FeedbackIntake:
    REQUIRED_FIELDS = {
        "feedback_id",
        "reviewer_id",
        "case_id",
        "correction",
        "training_consent",
        "reviewer_verified",
        "contains_sensitive_data",
    }

    def __init__(self, verified_reviewer_ids=None):
        self.verifier = ReviewerVerifier(verified_reviewer_ids)
        self.dataset_manager = DatasetVersionManager()

    def process_batch(self, batch: dict, version: int):
        if not isinstance(batch, dict):
            raise IntakeError("Batch must be a dictionary")

        feedback = batch.get("feedback")
        if not isinstance(feedback, list):
            raise IntakeError("Batch feedback must be a list")

        eligible = []
        held = []
        seen_ids = set()

        for item in feedback:
            if not isinstance(item, dict):
                raise IntakeError("Every feedback record must be an object")

            missing = self.REQUIRED_FIELDS - item.keys()
            if missing:
                raise IntakeError(
                    f"Feedback record is missing fields: {sorted(missing)}"
                )

            feedback_id = item["feedback_id"]
            if not isinstance(feedback_id, str) or not feedback_id.strip():
                raise IntakeError("Feedback ID must be a non-empty string")

            if feedback_id in seen_ids:
                raise IntakeError(f"Duplicate feedback ID: {feedback_id}")
            seen_ids.add(feedback_id)

            reason = None

            try:
                consent = validate_training_consent(item)
            except ConsentError as exc:
                consent = False
                reason = str(exc)

            if reason is None and not consent:
                reason = "Training consent was not granted"

            if reason is None and item["reviewer_verified"] is not True:
                reason = "Reviewer verification flag is not valid"

            if reason is None and not self.verifier.is_verified(
                item["reviewer_id"]
            ):
                reason = "Reviewer identity could not be verified"

            if reason is None and item["contains_sensitive_data"] is not False:
                reason = "Sensitive data detected or flag is invalid"

            if reason is None:
                eligible.append({
                    "feedback_id": feedback_id,
                    "case_id": item["case_id"],
                    "correction": item["correction"],
                    "source_batch": batch.get("batch_id", "unknown"),
                })
            else:
                # Do not copy correction text or other unnecessary data
                # into the held-record report.
                held.append({
                    "feedback_id": feedback_id,
                    "reason": reason,
                })

        dataset_path = self.dataset_manager.save_version(
            eligible, version
        )

        return {
            "batch_id": batch.get("batch_id", "unknown"),
            "dataset_version": version,
            "received": len(feedback),
            "eligible_count": len(eligible),
            "held_count": len(held),
            "eligible": eligible,
            "held": held,
            "dataset_path": str(dataset_path),
        }


def load_batch(path):
    input_path = Path(path)

    if not input_path.is_file():
        raise IntakeError(f"Feedback batch not found: {input_path}")

    try:
        with input_path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except json.JSONDecodeError as exc:
        raise IntakeError("Feedback batch contains invalid JSON") from exc