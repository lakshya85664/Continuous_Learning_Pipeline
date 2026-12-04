import json
from pathlib import Path


class DatasetVersionError(ValueError):
    pass


class DatasetVersionManager:
    def __init__(self, dataset_root="datasets"):
        self.root = Path(dataset_root)
        self.approved_dir = self.root / "approved"
        self.approved_dir.mkdir(parents=True, exist_ok=True)

    def save_version(self, examples: list, version: int) -> Path:
        if not isinstance(examples, list):
            raise DatasetVersionError("Examples must be a list")

        if type(version) is not int or version < 1:
            raise DatasetVersionError("Version must be a positive integer")

        output_dir = self.approved_dir / f"v{version}"

        if output_dir.exists():
            raise DatasetVersionError(
                f"Dataset version v{version} already exists"
            )

        output_dir.mkdir(parents=True)

        output_file = output_dir / "dataset.json"
        with output_file.open("w", encoding="utf-8") as file:
            json.dump(
                {
                    "version": version,
                    "example_count": len(examples),
                    "examples": examples,
                },
                file,
                indent=2,
            )

        return output_file

    def load_version(self, version: int) -> dict:
        if type(version) is not int or version < 1:
            raise DatasetVersionError("Version must be a positive integer")

        dataset_file = (
            self.approved_dir / f"v{version}" / "dataset.json"
        )

        if not dataset_file.exists():
            raise DatasetVersionError(
                f"Dataset version v{version} does not exist"
            )

        with dataset_file.open("r", encoding="utf-8") as file:
            return json.load(file)