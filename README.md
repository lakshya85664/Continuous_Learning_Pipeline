# Claims Continuous Learning Pipeline

## 1. Project Overview

The Claims Continuous Learning Pipeline is an educational implementation of a human-controlled learning workflow for a claims-support assistant.

It demonstrates how reviewer feedback can be collected, filtered, evaluated, and prepared for controlled promotion while maintaining consent, privacy, reviewer authorization, auditability, and recovery safeguards.

The system does not automatically learn from every feedback record. Only eligible examples are admitted into a versioned dataset.

## 2. Core Workflow

1. **Feedback Intake:** Load feedback records from a synthetic JSON batch.
2. **Eligibility Filtering:** Check training consent, reviewer verification, and sensitive-data restrictions.
3. **Dataset Versioning:** Save eligible examples into a new, immutable dataset version.
4. **Offline Evaluation:** Evaluate the candidate dataset against deterministic test fixtures.
5. **Human Approval:** Require an authorized policy owner to approve or reject the candidate.
6. **Staged Promotion:** Stage an approved dataset without immediately activating it.
7. **Activation:** Activate the staged dataset through a separate controlled operation.
8. **Recovery:** Restore the previous active version when rollback is required.
9. **Audit Evidence:** Record workflow events and preserve snapshots and release records.

## 3. Technology Stack

- Python 3.13
- PyYAML
- Pytest
- Streamlit
- JSON-based synthetic datasets
- Python dataclasses and filesystem-based evidence

## 4. Project Structure

```text
Continuous_Learning_Pipeline/
├── dashboard/
│   └── app.py
├── datasets/
│   ├── incoming/
│   │   └── feedback_batch.json
│   └── approved/
│       ├── v1/
│       │   └── dataset.json
│       └── v2/
│           └── dataset.json
├── evaluations/
│   ├── test_cases.json
│   ├── evaluation_v1.json
│   └── evaluation_v2.json
├── evidence/
│   ├── traces/
│   └── snapshots/
├── releases/
│   ├── rollback.json
│   └── evidence_run/
├── schemas/
├── src/
│   └── learning_pipeline/
│       ├── __init__.py
│       ├── approval.py
│       ├── consent.py
│       ├── dataset_version.py
│       ├── demo.py
│       ├── eligibility.py
│       ├── evaluate.py
│       ├── generate_evidence.py
│       ├── identify.py
│       ├── ingest.py
│       ├── promote.py
│       ├── run_evaluation.py
│       ├── run_workflow.py
│       └── workflow.py
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── negative/
│   └── recovery/
├── .gitignore
├── pyproject.toml
├── README.md
└── requirements.txt
```

## 5. Installation

Create and activate a virtual environment:

```cmd
python -m venv .venv
.venv\Scripts\activate
```

Install dependencies:

```cmd
python -m pip install -r requirements.txt
python -m pip install -e .
```

## 6. Running the Project

### Feedback intake demonstration

```cmd
python -m learning_pipeline.demo
```

### Offline evaluation

```cmd
python -m learning_pipeline.run_evaluation
```

### Run workflow without approval

```cmd
python -m learning_pipeline.run_workflow
```

### Simulate human approval and stage the dataset

```cmd
python -m learning_pipeline.run_workflow --approve
```

### Simulate approval, staging, and activation

```cmd
python -m learning_pipeline.run_workflow --approve --activate
```

### Generate persistent evidence

```cmd
python -m learning_pipeline.generate_evidence
```

### Launch Streamlit dashboard

```cmd
streamlit run dashboard\app.py
```

## 7. Safety and Governance Controls

- Training consent is explicitly validated.
- Unverified reviewers cannot contribute eligible feedback.
- Sensitive-data records are excluded from the learning dataset.
- Duplicate feedback IDs are rejected.
- Dataset versions cannot be overwritten.
- Offline evaluation must pass before approval can be requested.
- Only configured reviewers can approve or reject a dataset.
- Approval requests expire when no response is received within the configured timeout.
- Approval decisions use idempotency keys and request fingerprints.
- A rejected or unauthorized approval cannot promote a dataset.
- Staging and activation are separate operations.
- Rollback restores the previous active version.
- Audit traces and release snapshots preserve evidence of workflow actions.

## 8. Test Results

The completed assessment test suite contains:

| Test category | Tests |
|---|---:|
| Unit tests | 12 |
| Integration tests | 3 |
| Negative tests | 6 |
| Recovery tests | 2 |
| **Total** | **23** |

All 23 tests passed during the final recorded test run.

Run the full suite using:

```cmd
python -m pytest -v
```

## 9. Synthetic Demonstration Results

The synthetic feedback batch contains six records.

| Result | Count |
|---|---:|
| Feedback received | 6 |
| Eligible records | 3 |
| Held records | 3 |

The eligible records were saved into versioned datasets.

The offline evaluation used five deterministic evaluation cases and achieved:

- Passed cases: 5
- Failed cases: 0
- Pass rate: 100%
- Required pass rate: 80%

The evidence-generation demonstration successfully recorded human approval and activated dataset version 2.

## 10. Evidence and Snapshots

The project generates:

- `evidence/traces/continuous_learning.jsonl`
- `evidence/traces/learning_workflow.jsonl`
- `evidence/snapshots/intake_snapshot.json`
- `evidence/snapshots/evaluation_snapshot.json`
- `evidence/snapshots/release_snapshot.json`
- `evidence/snapshots/final_summary.json`
- `evaluations/evaluation_v1.json`
- `evaluations/evaluation_v2.json`
- `releases/evidence_run/staged_v2.json`

These files provide evidence of intake, evaluation, approval, promotion, and recovery-related workflow activity.

## 11. Limitations

This project is an educational prototype using synthetic claims feedback and deterministic evaluation fixtures.

It does not train or fine-tune a real machine-learning model. Its offline evaluation checks whether expected corrections are represented in the candidate dataset; it is not a real-world model-quality benchmark.

Reviewer verification uses a configured reviewer-ID allowlist rather than production identity authentication. Approval and promotion state is held in memory in the demonstration components. The dashboard uses simulated session actions and does not connect to a live claims platform.

Production deployment would require persistent storage, authenticated reviewer identities, access controls, encryption, robust dataset lineage, real model evaluation, monitoring, and an independently governed deployment process.

## 12. Reflection

This project helped me understand how continuous learning in an AI system must be controlled rather than treated as an automatic process. Feedback from reviewers can improve an assistant, but not every correction should become training data. Consent, reviewer verification, and sensitive-data checks are important because an incorrect or unauthorized example could introduce privacy risks or reduce system reliability.

I implemented a feedback intake pipeline that separates eligible records from held records and saves accepted examples into versioned datasets. I then added offline evaluation to check whether the candidate dataset meets a minimum pass-rate threshold. An important learning was that passing evaluation does not mean a dataset should immediately become active. Human approval is necessary to provide accountability and prevent an automated process from making uncontrolled changes.

The approval gate includes reviewer authorization, timeout handling, request fingerprints, and idempotency protection. The promotion manager separates staging from activation and supports rollback to a previous version. I also added unit, integration, negative, and recovery tests to verify both successful workflows and failure scenarios.

The Streamlit dashboard makes the workflow easier to inspect, while JSON snapshots and audit traces provide evidence of the actions performed.

Overall, this assessment improved my understanding of human oversight, dataset governance, evaluation, controlled releases, and recovery mechanisms in production-oriented AI systems. It also demonstrated that continuous learning should be measurable, traceable, and subject to human authority.
