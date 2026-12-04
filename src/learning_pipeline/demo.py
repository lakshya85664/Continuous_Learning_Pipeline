import json

from learning_pipeline.ingest import FeedbackIntake, load_batch


def main():
    batch = load_batch("datasets/incoming/feedback_batch.json")

    pipeline = FeedbackIntake(
        verified_reviewer_ids={"reviewer_001", "reviewer_002"}
    )

    result = pipeline.process_batch(batch, version=1)

    print(json.dumps(result, indent=2))

    print("\nINTAKE SUMMARY")
    print(f"Received: {result['received']}")
    print(f"Eligible: {result['eligible_count']}")
    print(f"Held: {result['held_count']}")
    print(f"Dataset: {result['dataset_path']}")


if __name__ == "__main__":
    main()