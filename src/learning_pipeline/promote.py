import json
from pathlib import Path

from learning_pipeline.approval import ApprovalError


class PromotionError(ValueError):
    pass


class PromotionManager:
    def __init__(self, release_dir="releases"):
        self.release_dir = Path(release_dir)
        self.release_dir.mkdir(parents=True, exist_ok=True)
        self.active_version = None
        self.staged_version = None
        self.promotion_records = {}
        self.idempotency = {}

    def promote(self, dataset_version, evaluation, approval, idempotency_key):
        if type(dataset_version) is not int or dataset_version < 1:
            raise PromotionError("Invalid dataset version")

        if not isinstance(evaluation, dict):
            raise PromotionError("Evaluation report is required")

        if evaluation.get("dataset_version") != dataset_version:
            raise PromotionError("Evaluation version mismatch")

        if evaluation.get("metrics_pass") is not True:
            raise PromotionError("Dataset has not passed offline evaluation")

        if not isinstance(approval, dict) or approval.get("authorized") is not True:
            raise PromotionError("Authorized human approval is required")

        if approval.get("dataset_version") != dataset_version:
            raise PromotionError("Approval belongs to another dataset version")

        if approval.get("decision") != "approve":
            raise PromotionError("Human decision is not approval")

        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise PromotionError("Promotion idempotency key is required")

        if idempotency_key in self.idempotency:
            previous = self.idempotency[idempotency_key]
            if previous["dataset_version"] != dataset_version:
                raise PromotionError("Idempotency key belongs to another version")
            return previous

        if dataset_version in self.promotion_records:
            raise PromotionError("Dataset version has already been promoted")

        record = {
            "dataset_version": dataset_version,
            "evaluation_pass_rate": evaluation["pass_rate"],
            "reviewer_id": approval["reviewer_id"],
            "approval_fingerprint": approval["request_fingerprint"],
            "status": "staged",
            "previous_active_version": self.active_version,
        }

        output = self.release_dir / f"staged_v{dataset_version}.json"
        with output.open("w", encoding="utf-8") as file:
            json.dump(record, file, indent=2)

        self.staged_version = dataset_version
        self.promotion_records[dataset_version] = record
        self.idempotency[idempotency_key] = record

        return record

    def activate_staged(self, dataset_version, approval):
        record = self.promotion_records.get(dataset_version)

        if record is None or record["status"] != "staged":
            raise PromotionError("No staged release is available")

        if not isinstance(approval, dict):
            raise PromotionError("Human approval is required")

        if (
            approval.get("authorized") is not True
            or approval.get("decision") != "approve"
            or approval.get("dataset_version") != dataset_version
            or approval.get("request_fingerprint") != record["approval_fingerprint"]
        ):
            raise PromotionError("Approval does not match staged release")

        self.active_version = dataset_version
        self.staged_version = None
        record["status"] = "active"

        output = self.release_dir / f"staged_v{dataset_version}.json"
        with output.open("w", encoding="utf-8") as file:
            json.dump(record, file, indent=2)

        return record

    def rollback(self, dataset_version):
        record = self.promotion_records.get(dataset_version)

        if record is None or record["status"] != "active":
            raise PromotionError("No active promotion to roll back")

        previous = record["previous_active_version"]
        self.active_version = previous
        record["status"] = "rolled_back"
        record["rollback_to"] = previous

        output = self.release_dir / f"staged_v{dataset_version}.json"
        with output.open("w", encoding="utf-8") as file:
            json.dump(record, file, indent=2)

        return record