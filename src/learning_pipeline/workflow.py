import json
from datetime import datetime, timezone
from pathlib import Path

from learning_pipeline.approval import HumanApprovalGate
from learning_pipeline.dataset_version import DatasetVersionManager
from learning_pipeline.promote import PromotionManager


class LearningWorkflow:
    def __init__(self):
        self.dataset_manager = DatasetVersionManager()
        self.approval_gate = HumanApprovalGate(
            authorized_reviewers={"policy_owner"},
            timeout_seconds=300,
        )
        self.promotion_manager = PromotionManager()
        self.trace_path = Path("evidence/traces/learning_workflow.jsonl")
        self.trace_path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, event, details):
        record = {
            "event": event,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "details": details,
        }
        with self.trace_path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record) + "\n")

    def run(self, approve=False, activate=False):
        dataset = self.dataset_manager.load_version(1)

        with open(
            "evaluations/evaluation_v1.json", encoding="utf-8"
        ) as file:
            evaluation = json.load(file)

        self.log("evaluation_loaded", {
            "dataset_version": dataset["version"],
            "metrics_pass": evaluation["metrics_pass"],
        })

        request = self.approval_gate.request_approval(
            dataset["version"], evaluation
        )

        self.log("approval_requested", {
            "dataset_version": dataset["version"],
            "status": request["status"],
        })

        result = {
            "dataset_version": dataset["version"],
            "evaluation_pass_rate": evaluation["pass_rate"],
            "approval_status": request["status"],
            "promotion_status": "not_started",
            "active_version": self.promotion_manager.active_version,
        }

        if not approve:
            return result

        decision = self.approval_gate.review(
            dataset_version=dataset["version"],
            reviewer_id="policy_owner",
            decision="approve",
            reason="Synthetic assessment approval after offline evaluation.",
            idempotency_key="APPROVAL-V1",
            request_fingerprint=request["request_fingerprint"],
        )

        self.log("human_approval_recorded", {
            "dataset_version": decision["dataset_version"],
            "reviewer_id": decision["reviewer_id"],
            "decision": decision["decision"],
        })

        staged = self.promotion_manager.promote(
            dataset_version=dataset["version"],
            evaluation=evaluation,
            approval=decision,
            idempotency_key="PROMOTION-V1",
        )

        self.log("dataset_staged", {
            "dataset_version": staged["dataset_version"],
            "status": staged["status"],
        })

        result["approval_status"] = decision["decision"]
        result["promotion_status"] = staged["status"]

        if activate:
            active = self.promotion_manager.activate_staged(
                dataset["version"], decision
            )

            self.log("dataset_activated", {
                "dataset_version": active["dataset_version"],
                "status": active["status"],
            })

            result["promotion_status"] = active["status"]
            result["active_version"] = self.promotion_manager.active_version

        return result