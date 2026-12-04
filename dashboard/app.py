import json
import sys
from pathlib import Path

import streamlit as st

# Resolve project root and register the src directory.
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

# Import project modules only after registering src.
from learning_pipeline.approval import HumanApprovalGate
from learning_pipeline.promote import PromotionManager

st.set_page_config(
    page_title="Claims Continuous Learning",
    page_icon="📘",
    layout="wide",
)

st.title("Claims Continuous Learning Pipeline")
st.caption("Human-controlled feedback learning, evaluation, and promotion")

SNAPSHOTS = ROOT / "evidence" / "snapshots"
DATASETS = ROOT / "datasets" / "approved"
EVALUATIONS = ROOT / "evaluations"
TRACES = ROOT / "evidence" / "traces"
RELEASES = ROOT / "releases"


def load_json(path, default=None):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def load_trace(path):
    if not path.exists():
        return []
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return records


summary = load_json(SNAPSHOTS / "final_summary.json", {})
intake = load_json(SNAPSHOTS / "intake_snapshot.json", {})
evaluation = load_json(EVALUATIONS / "evaluation_v2.json", {})
release_snapshot = load_json(SNAPSHOTS / "release_snapshot.json", {})
trace_records = load_trace(TRACES / "continuous_learning.jsonl")

if "approval_gate" not in st.session_state:
    st.session_state.approval_gate = HumanApprovalGate(
        authorized_reviewers={"policy_owner"}
    )
    st.session_state.approval_request = None
    st.session_state.approval = None
    st.session_state.promotion_manager = PromotionManager(
        release_dir=RELEASES / "dashboard_session"
    )
    # The dashboard simulation starts from version 1 so version 2
    # can be staged, activated, and rolled back during the demo.
    st.session_state.promotion_manager.active_version = 1
    st.session_state.dashboard_events = []

gate = st.session_state.approval_gate
manager = st.session_state.promotion_manager


def add_event(event, details):
    record = {"event": event, "details": details}
    st.session_state.dashboard_events.append(record)


def refresh_data():
    st.rerun()


tab_overview, tab_feedback, tab_dataset, tab_evaluation, tab_approval, tab_release, tab_audit = st.tabs(
    [
        "Overview",
        "Feedback",
        "Datasets",
        "Evaluation",
        "Human Approval",
        "Promotion & Recovery",
        "Audit",
    ]
)

with tab_overview:
    st.subheader("Pipeline overview")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Feedback received", summary.get("received", 0))
    c2.metric("Eligible", summary.get("eligible", 0))
    c3.metric("Held", summary.get("held", 0))
    c4.metric(
        "Evaluation pass rate",
        f"{evaluation.get('pass_rate', 0) * 100:.0f}%",
    )

    st.divider()
    st.write("**Latest evidence run**")
    st.json(summary)

    st.info(
        "This dashboard is an educational prototype. Approval uses a "
        "simulated policy-owner identity. Dashboard actions are held in "
        "session memory and are not production authentication or deployment."
    )

with tab_feedback:
    st.subheader("Feedback intake results")

    if intake:
        st.write(f"**Batch:** {intake.get('batch_id', 'Unknown')}")
        st.write(f"**Received:** {intake.get('received', 0)}")
        st.write(f"**Eligible:** {intake.get('eligible_count', 0)}")
        st.write(f"**Held:** {intake.get('held_count', 0)}")

        st.markdown("**Eligible feedback IDs**")
        st.write(", ".join(intake.get("eligible_ids", [])) or "None")

        st.markdown("**Held feedback and reasons**")
        held = intake.get("held", [])
        if held:
            st.dataframe(held, use_container_width=True)
        else:
            st.success("No feedback records were held.")
    else:
        st.warning("Intake snapshot not found.")

with tab_dataset:
    st.subheader("Versioned datasets")

    versions = sorted(
        [
            int(folder.name[1:])
            for folder in DATASETS.glob("v*")
            if folder.is_dir() and folder.name[1:].isdigit()
        ]
    )

    if versions:
        selected_version = st.selectbox("Select dataset version", versions)
        dataset_path = DATASETS / f"v{selected_version}" / "dataset.json"
        dataset = load_json(dataset_path, {})

        st.metric("Dataset version", selected_version)
        st.metric("Example count", dataset.get("example_count", 0))
        st.dataframe(
            dataset.get("examples", []),
            use_container_width=True,
        )
    else:
        st.warning("No approved dataset versions found.")

with tab_evaluation:
    st.subheader("Offline evaluation")

    if evaluation:
        c1, c2, c3 = st.columns(3)
        c1.metric("Cases", evaluation.get("total_cases", 0))
        c2.metric("Passed", evaluation.get("passed", 0))
        c3.metric("Failed", evaluation.get("failed", 0))

        st.metric(
            "Pass rate",
            f"{evaluation.get('pass_rate', 0) * 100:.1f}%",
        )
        st.write(
            "Required pass rate:",
            f"{evaluation.get('minimum_pass_rate', 0) * 100:.0f}%",
        )

        if evaluation.get("metrics_pass") is True:
            st.success("Offline evaluation passed.")
        else:
            st.error("Offline evaluation failed.")

        st.dataframe(
            evaluation.get("results", []),
            use_container_width=True,
        )
    else:
        st.warning("Evaluation report not found.")

with tab_approval:
    st.subheader("Human approval gate")

    st.write(
        "A passing evaluation is not sufficient for promotion. "
        "An authorized policy owner must review the dataset."
    )

    if st.session_state.approval is None:
        if st.session_state.approval_request is None:
            if st.button("Create approval request"):
                try:
                    st.session_state.approval_request = gate.request_approval(
                        2, evaluation
                    )
                    add_event(
                        "approval_requested",
                        {"dataset_version": 2},
                    )
                    st.success("Approval request created.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
        else:
            st.write("Status: Awaiting human approval")
            reviewer = st.selectbox(
                "Reviewer",
                ["policy_owner", "unauthorized_user"],
            )
            reason = st.text_area(
                "Review reason",
                value="Reviewed offline evaluation and dataset evidence.",
            )
            decision = st.radio(
                "Decision",
                ["approve", "reject"],
                horizontal=True,
            )

            if st.button("Submit human decision"):
                try:
                    result = gate.review(
                        dataset_version=2,
                        reviewer_id=reviewer,
                        decision=decision,
                        reason=reason,
                        idempotency_key="DASHBOARD-APPROVAL-V2",
                        request_fingerprint=(
                            st.session_state.approval_request[
                                "request_fingerprint"
                            ]
                        ),
                    )
                    st.session_state.approval = result
                    add_event("human_decision_recorded", result)
                    st.success(f"Decision recorded: {decision}")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
    else:
        st.success(
            f"Decision: {st.session_state.approval['decision']}"
        )
        st.json(st.session_state.approval)

with tab_release:
    st.subheader("Staged promotion and recovery")

    st.write("Dashboard simulation's initial active version: 1")
    st.write("Current session active version:", manager.active_version)

    approval = st.session_state.approval

    if approval is None or approval.get("decision") != "approve":
        st.warning("Authorized human approval is required before staging.")
    else:
        if 2 not in manager.promotion_records:
            if st.button("Stage dataset version 2"):
                try:
                    record = manager.promote(
                        dataset_version=2,
                        evaluation=evaluation,
                        approval=approval,
                        idempotency_key="DASHBOARD-PROMOTION-V2",
                    )
                    add_event("dataset_staged", record)
                    st.success("Dataset version 2 staged.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

        record = manager.promotion_records.get(2)

        if record:
            st.write("**Release record**")
            st.json(record)

            if record["status"] == "staged":
                if st.button("Activate staged version 2"):
                    try:
                        active = manager.activate_staged(2, approval)
                        add_event("dataset_activated", active)
                        st.success("Dataset version 2 activated in this session.")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

            elif record["status"] == "active":
                if st.button("Rollback to previous version"):
                    try:
                        rolled_back = manager.rollback(2)
                        add_event("dataset_rolled_back", rolled_back)
                        st.success("Rollback completed.")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

            elif record["status"] == "rolled_back":
                st.info("This release has already been rolled back.")

    st.caption(
        "Promotion and rollback actions in this tab are session simulations. "
        "The evidence files from the earlier CLI run remain separate."
    )

with tab_audit:
    st.subheader("Audit evidence")

    st.markdown("**Persistent pipeline trace**")
    if trace_records:
        st.dataframe(trace_records, use_container_width=True)
        trace_text = "\n".join(
            json.dumps(item) for item in trace_records
        )
        st.download_button(
            "Download persistent audit trace",
            data=trace_text,
            file_name="continuous_learning.jsonl",
            mime="application/json",
        )
    else:
        st.info("No persistent trace found.")

    st.markdown("**Current dashboard session events**")
    if st.session_state.dashboard_events:
        st.dataframe(
            st.session_state.dashboard_events,
            use_container_width=True,
        )
    else:
        st.caption("No dashboard actions recorded in this session.")

    if st.button("Refresh dashboard data"):
        refresh_data()