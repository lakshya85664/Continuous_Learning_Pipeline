def eligible_for_learning(item: dict) -> bool:
    """
    A feedback item is eligible only when:
    - The reviewer has consented to training use.
    - The reviewer has been verified.
    - The item contains no sensitive data.
    """
    if not isinstance(item, dict):
        return False

    return (
        item.get("training_consent") is True
        and item.get("reviewer_verified") is True
        and item.get("contains_sensitive_data") is False
    )