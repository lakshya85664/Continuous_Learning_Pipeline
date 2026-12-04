class ConsentError(ValueError):
    pass


def validate_training_consent(item: dict) -> bool:
    if not isinstance(item, dict):
        raise ConsentError("Feedback item must be a dictionary")

    if "training_consent" not in item:
        raise ConsentError("Training consent field is missing")

    consent = item["training_consent"]

    if type(consent) is not bool:
        raise ConsentError("Training consent must be a boolean")

    return consent


def require_training_consent(item: dict) -> None:
    if not validate_training_consent(item):
        raise ConsentError("Training consent was not granted")