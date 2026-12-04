class ReviewerVerificationError(ValueError):
    pass


class ReviewerVerifier:
    """
    Deterministic reviewer-verification adapter for assessment tests.
    This is not production authentication.
    """

    def __init__(self, verified_reviewer_ids=None):
        self.verified_reviewer_ids = set(
            verified_reviewer_ids or {"reviewer_001", "reviewer_002"}
        )

    def is_verified(self, reviewer_id: str) -> bool:
        if not isinstance(reviewer_id, str) or not reviewer_id.strip():
            return False

        return reviewer_id in self.verified_reviewer_ids

    def require_verified(self, reviewer_id: str) -> None:
        if not self.is_verified(reviewer_id):
            raise ReviewerVerificationError(
                "Reviewer identity could not be verified"
            )