from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json


class ApprovalError(ValueError):
    pass


def utc_now():
    return datetime.now(timezone.utc)


class HumanApprovalGate:
    def __init__(
        self,
        authorized_reviewers=None,
        timeout_seconds=300,
        clock=utc_now,
    ):
        self.authorized_reviewers = set(
            authorized_reviewers or {"policy_owner"}
        )
        self.timeout_seconds = timeout_seconds
        self.clock = clock
        self.pending = {}
        self.decisions = {}
        self.idempotency = {}

    @staticmethod
    def _request_fingerprint(dataset_version, evaluation):
        payload = {
            "dataset_version": dataset_version,
            "evaluation": evaluation,
        }
        serialized = json.dumps(
            payload, sort_keys=True, separators=(",", ":")
        )
        return sha256(serialized.encode("utf-8")).hexdigest()

    def request_approval(self, dataset_version, evaluation):
        if type(dataset_version) is not int or dataset_version < 1:
            raise ApprovalError("A valid dataset version is required")

        if not isinstance(evaluation, dict):
            raise ApprovalError("Evaluation report must be a dictionary")

        if evaluation.get("dataset_version") != dataset_version:
            raise ApprovalError("Evaluation does not match dataset version")

        if evaluation.get("metrics_pass") is not True:
            raise ApprovalError("Evaluation has not passed")

        if dataset_version in self.pending or dataset_version in self.decisions:
            raise ApprovalError("Approval request already exists")

        fingerprint = self._request_fingerprint(
            dataset_version, evaluation
        )

        self.pending[dataset_version] = {
            "created_at": self.clock(),
            "fingerprint": fingerprint,
        }

        return {
            "dataset_version": dataset_version,
            "status": "awaiting_human_approval",
            "request_fingerprint": fingerprint,
        }

    def review(
        self,
        dataset_version,
        reviewer_id,
        decision,
        reason,
        idempotency_key,
        request_fingerprint,
    ):
        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise ApprovalError("Idempotency key is required")

        if reviewer_id not in self.authorized_reviewers:
            raise ApprovalError("Unauthorized reviewer")

        if decision not in {"approve", "reject"}:
            raise ApprovalError("Decision must be approve or reject")

        if not isinstance(reason, str) or not reason.strip():
            raise ApprovalError("A review reason is required")

        if idempotency_key in self.idempotency:
                    previous = self.idempotency[idempotency_key]
                    if previous["dataset_version"] != dataset_version:
                        raise ApprovalError("Idempotency key belongs to another request")
                    if (
                        previous["reviewer_id"] != reviewer_id
                        or previous["decision"] != decision
                        or previous["reason"] != reason.strip()
                    ):
                        raise ApprovalError("Idempotency key reused with different input")
                    return previous

        pending = self.pending.get(dataset_version)
        if pending is None:
            raise ApprovalError("No pending approval request")

        if request_fingerprint != pending["fingerprint"]:
            raise ApprovalError("Approval request fingerprint mismatch")

        if self.clock() >= pending["created_at"] + timedelta(
            seconds=self.timeout_seconds
        ):
            del self.pending[dataset_version]
            raise ApprovalError("Approval request expired")

        if dataset_version in self.decisions:
            raise ApprovalError("Dataset version has already been reviewed")

        result = {
            "dataset_version": dataset_version,
            "reviewer_id": reviewer_id,
            "decision": decision,
            "reason": reason.strip(),
            "authorized": True,
            "request_fingerprint": pending["fingerprint"],
            "reviewed_at": self.clock().isoformat(),
        }

        self.decisions[dataset_version] = result
        self.idempotency[idempotency_key] = result
        del self.pending[dataset_version]

        return result

    def expire_pending(self):
        now = self.clock()
        expired = []

        for version, request in list(self.pending.items()):
            deadline = request["created_at"] + timedelta(
                seconds=self.timeout_seconds
            )
            if now >= deadline:
                expired.append(version)
                del self.pending[version]

        return expired