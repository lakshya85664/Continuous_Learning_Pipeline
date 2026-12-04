import json
from pathlib import Path


class EvaluationError(ValueError):
    pass


class OfflineEvaluator:
    def __init__(self, minimum_pass_rate=0.80):
        if not isinstance(minimum_pass_rate, (int, float)):
            raise EvaluationError("Minimum pass rate must be numeric")

        if not 0 < minimum_pass_rate <= 1:
            raise EvaluationError("Minimum pass rate must be between 0 and 1")

        self.minimum_pass_rate = float(minimum_pass_rate)

    def evaluate(self, dataset: dict, evaluation_cases: list) -> dict:
        if not isinstance(dataset, dict):
            raise EvaluationError("Dataset must be a dictionary")

        examples = dataset.get("examples")
        if not isinstance(examples, list) or not examples:
            raise EvaluationError("Dataset must contain eligible examples")

        if not isinstance(evaluation_cases, list) or not evaluation_cases:
            raise EvaluationError("Evaluation cases must be a non-empty list")

        corrections = {
            item.get("correction", "").strip().lower()
            for item in examples
            if isinstance(item, dict)
        }

        if not corrections or "" in corrections:
            raise EvaluationError("Dataset contains invalid corrections")

        results = []

        for case in evaluation_cases:
            if not isinstance(case, dict):
                raise EvaluationError("Every evaluation case must be an object")

            case_id = case.get("case_id")
            expected = case.get("expected_correction")
            if not isinstance(case_id, str) or not case_id.strip():
                raise EvaluationError("Evaluation case ID is required")

            if not isinstance(expected, str) or not expected.strip():
                raise EvaluationError("Expected correction is required")

            passed = expected.strip().lower() in corrections

            results.append({
                "case_id": case_id,
                "passed": passed,
                "expected_correction": expected,
            })

        total = len(results)
        passed_count = sum(result["passed"] for result in results)
        pass_rate = passed_count / total

        return {
            "dataset_version": dataset.get("version"),
            "total_cases": total,
            "passed": passed_count,
            "failed": total - passed_count,
            "pass_rate": round(pass_rate, 4),
            "minimum_pass_rate": self.minimum_pass_rate,
            "metrics_pass": pass_rate >= self.minimum_pass_rate,
            "results": results,
        }

    @staticmethod
    def save_report(report: dict, output_path="evaluations/evaluation_v1.json"):
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        with path.open("w", encoding="utf-8") as file:
            json.dump(report, file, indent=2)

        return path