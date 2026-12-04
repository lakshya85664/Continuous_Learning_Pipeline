import json
from datetime import datetime, timezone
from pathlib import Path

from learning_pipeline.approval import HumanApprovalGate
from learning_pipeline.evaluate import OfflineEvaluator
from learning_pipeline.ingest import FeedbackIntake, load_batch
from learning_pipeline.promote import PromotionManager


ROOT = Path(".")
TRACE_DIR = ROOT / "evidence" / "traces"
SNAPSHOT_DIR = ROOT / "evidence" / "snapshots"


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def append_trace(event, details):
    TRACE_DIR.mkdir(parents=True, exist_ok=True)
    record = {
        "event": event,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "details": details,
    }
    with (TRACE_DIR / "continuous_learning.jsonl").open(
        "a", encoding="utf-8"
    ) as file:
        file.write(json.dumps(record) + "\n")


def main():
    batch = load_batch("datasets/incoming/feedback_batch.json")

    intake = FeedbackIntake(
        verified_reviewer_ids={"reviewer_001", "reviewer_002"}
    )
    intake_result = intake.process_batch(batch, version=2)

    save_json(
        SNAPSHOT_DIR / "intake_snapshot.json",
        {
            "batch_id": intake_result["batch_id"],
            "received": intake_result["received"],
            "eligible_count": intake_result["eligible_count"],
            "held_count": intake_result["held_count"],
            "eligible_ids": [
                item["feedback_id"] for item in intake_result["eligible"]
            ],
            "held": intake_result["held"],
        },
    )
    append_trace("feedback_intake_completed", {
        "received": intake_result["received"],
        "eligible": intake_result["eligible_count"],
        "held": intake_result["held_count"],
    })

    dataset_path = Path(intake_result["dataset_path"])
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))

    cases = json.loads(
        Path("evaluations/test_cases.json").read_text(encoding="utf-8")
    )
    evaluator = OfflineEvaluator(minimum_pass_rate=0.80)
    evaluation = evaluator.evaluate(dataset, cases)
    evaluator.save_report(evaluation, "evaluations/evaluation_v2.json")

    save_json(SNAPSHOT_DIR / "evaluation_snapshot.json", evaluation)
    append_trace("offline_evaluation_completed", {
        "dataset_version": 2,
        "pass_rate": evaluation["pass_rate"],
        "metrics_pass": evaluation["metrics_pass"],
    })

    gate = HumanApprovalGate(
        authorized_reviewers={"policy_owner"}
    )
    request = gate.request_approval(2, evaluation)

    append_trace("human_approval_requested", {
        "dataset_version": 2,
        "status": request["status"],
    })

    approval = gate.review(
        dataset_version=2,
        reviewer_id="policy_owner",
        decision="approve",
        reason="Synthetic evidence run: approved after offline evaluation.",
        idempotency_key="EVIDENCE-APPROVAL-V2",
        request_fingerprint=request["request_fingerprint"],
    )

    append_trace("human_approval_recorded", {
        "dataset_version": 2,
        "reviewer_id": approval["reviewer_id"],
        "decision": approval["decision"],
    })

    manager = PromotionManager(
        release_dir="releases/evidence_run"
    )
    staged = manager.promote(
        dataset_version=2,
        evaluation=evaluation,
        approval=approval,
        idempotency_key="EVIDENCE-PROMOTION-V2",
    )

    append_trace("dataset_staged", {
        "dataset_version": 2,
        "status": staged["status"],
    })

    active = manager.activate_staged(2, approval)

    append_trace("dataset_activated", {
        "dataset_version": 2,
        "status": active["status"],
    })

    save_json(SNAPSHOT_DIR / "release_snapshot.json", {
        "dataset_version": 2,
        "approval": approval,
        "staged_release": staged,
        "active_release": active,
        "active_version": manager.active_version,
    })

    summary = {
        "dataset_version": 2,
        "received": intake_result["received"],
        "eligible": intake_result["eligible_count"],
        "held": intake_result["held_count"],
        "evaluation_pass_rate": evaluation["pass_rate"],
        "approval": approval["decision"],
        "promotion": active["status"],
        "active_version": manager.active_version,
    }

    save_json(SNAPSHOT_DIR / "final_summary.json", summary)
    print(json.dumps(summary, indent=2))
    print("\nEvidence generated successfully.")


if __name__ == "__main__":
    main()