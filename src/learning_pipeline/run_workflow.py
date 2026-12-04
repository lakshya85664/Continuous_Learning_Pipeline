import argparse
import json

from learning_pipeline.workflow import LearningWorkflow


def main():
    parser = argparse.ArgumentParser(
        description="Run the human-controlled continuous learning workflow"
    )
    parser.add_argument(
        "--approve",
        action="store_true",
        help="Simulate an authorized policy-owner approval",
    )
    parser.add_argument(
        "--activate",
        action="store_true",
        help="Activate the staged version after approval",
    )

    args = parser.parse_args()

    if args.activate and not args.approve:
        parser.error("--activate requires --approve")

    workflow = LearningWorkflow()
    result = workflow.run(
        approve=args.approve,
        activate=args.activate,
    )

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()