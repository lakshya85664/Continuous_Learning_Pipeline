import json

from learning_pipeline.dataset_version import DatasetVersionManager
from learning_pipeline.evaluate import OfflineEvaluator


def main():
    manager = DatasetVersionManager()
    dataset = manager.load_version(1)

    with open("evaluations/test_cases.json", encoding="utf-8") as file:
        cases = json.load(file)

    evaluator = OfflineEvaluator(minimum_pass_rate=0.80)
    report = evaluator.evaluate(dataset, cases)

    output = evaluator.save_report(report)

    print(json.dumps(report, indent=2))
    print(f"\nEvaluation report saved: {output}")


if __name__ == "__main__":
    main()