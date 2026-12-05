"""Operator recovery, authorized only by independently signed scoped cleanup."""

from base64 import b64decode
from pathlib import Path

from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from sqlalchemy.ext.asyncio import AsyncSession
from workflo_schema.contracts.events import ProducerComponent
from workflo_schema.contracts.m1_recovery import CLEANUP_DOMAIN, SignedAttemptCleanup
from workflo_schema.contracts.outcomes import TrustVerificationStatus
from workflo_schema.m1_files import read_regular

from app.core.crypto import utc_now
from app.db.models import (
    AuditEvent,
    M1AttemptResolution,
    M1Run,
    M1RunnerLease,
    M1RunnerPresence,
    M1WorkerProgress,
)
from app.services.m1_admission import AdmissionRejected, timestamp, unavailable
from app.services.m1_cancellation import lock_attempt
from app.services.m1_trust import M1Trust, hash_bytes


def invalid_cleanup():
    return AdmissionRejected(
        422, "TEARDOWN_NOT_VERIFIED", "Independent cleanup does not authorize recovery."
    )


def observer_key(path: str) -> Ed25519PublicKey:
    if not path or not Path(path).is_absolute():
        raise unavailable()
    try:
        key = load_pem_public_key(read_regular(Path(path), 16384))
        if not isinstance(key, Ed25519PublicKey):
            raise TypeError("not Ed25519")
        return key
    except (OSError, TypeError, ValueError, UnsupportedAlgorithm):
        raise unavailable() from None


async def recover(
    db: AsyncSession,
    run: M1Run,
    proof: SignedAttemptCleanup,
    *,
    trust: M1Trust | None,
    observer_path: str,
    receipt_key_path: str,
    actor_id: str,
    organization_id: str,
) -> dict:
    if trust is None:
        raise unavailable()
    attempt = await lock_attempt(db, run)
    lease = await db.get(M1RunnerLease, attempt.id)
    if lease is None:
        raise AdmissionRejected(
            409, "INVALID_STATE", "No claimed attempt requires recovery."
        )
    control = await db.get(M1AttemptResolution, attempt.id)
    fingerprint = proof.digest()
    if control is not None and control.resolved_at is not None:
        if control.observation_digest != fingerprint:
            raise AdmissionRejected(
                409, "INVALID_STATE", "Recovery has already been recorded."
            )
        await db.commit()
        return {
            "run_id": run.id,
            "attempt_id": attempt.id,
            "state": attempt.state,
            "slot_released": True,
        }
    if (
        control is None
        or control.runner_key_digest is None
        or control.assignment_key_digest is None
    ):
        raise unavailable()  # Older leases lack evidence of the original signing roles.

    registry, assignment_key = trust.load()
    key = observer_key(observer_path)
    key_id = hash_bytes(key.public_bytes_raw())
    presence = await db.get(M1RunnerPresence, (run.project_id, lease.runner_id))
    forbidden = {
        hash_bytes(assignment_key.public_key().public_bytes_raw()),
        control.runner_key_digest,
        control.assignment_key_digest,
    }
    forbidden.update(runner.key_digest for runner in registry.runners.values())
    if presence is None:
        raise unavailable()
    forbidden.add(presence.key_digest)
    if receipt_key_path:
        forbidden.add(hash_bytes(observer_key(receipt_key_path).public_bytes_raw()))
    observation = proof.observation
    teardown = observation.teardown
    if (
        key_id in forbidden
        or key_id != proof.key_id
        or (
            observation.project_id,
            observation.run_id,
            observation.attempt_id,
            observation.sandbox_id,
            observation.runner_id,
            observation.fencing_token,
        )
        != (
            run.project_id,
            run.id,
            attempt.id,
            lease.sandbox_id,
            lease.runner_id,
            lease.fencing_token,
        )
        or teardown.outcome is not TrustVerificationStatus.VERIFIED_CLEAN
        or teardown.verifier.component is not ProducerComponent.HOST_WORKER
        or any(check.detail is not None for check in teardown.checks)
    ):
        raise invalid_cleanup()
    try:
        key.verify(
            b64decode(proof.signature, validate=True),
            CLEANUP_DOMAIN + observation.canonical(),
        )
    except (InvalidSignature, ValueError):
        raise invalid_cleanup() from None

    progress = await db.get(M1WorkerProgress, attempt.id)
    now = utc_now()
    # An active runner may still create resources. Wait for its immutable report
    # or local lease expiry before accepting an observer's cleanup measurement.
    earliest = (
        progress.submitted_at
        if progress and progress.submitted_at
        else lease.expires_at
    )
    if now < earliest or not timestamp(earliest) <= teardown.observed_at <= timestamp(
        now
    ):
        raise invalid_cleanup()
    if (
        control is not None
        and control.cancel_requested_at is not None
        and teardown.observed_at < timestamp(control.cancel_requested_at)
    ):
        raise invalid_cleanup()
    report = progress.completion_json if progress and progress.completion_json else {}
    worker_teardown = report.get("teardown")
    if worker_teardown and (
        teardown.verifier.instance_id == worker_teardown["verifier"]["instance_id"]
        or teardown.observed_at < worker_teardown["observed_at"]
    ):
        raise invalid_cleanup()
    if lease.fencing_token >= 2**31 - 1:
        raise AdmissionRejected(
            409, "INVALID_STATE", "The attempt fence cannot be advanced."
        )
    control.resolved_at = now
    control.observation_digest = fingerprint
    control.observation_json = proof.model_dump(mode="json")
    lease.fencing_token += 1
    lease.expires_at = min(lease.expires_at, now)
    if control.cancel_requested_at is not None:
        attempt.state = "CANCELLED"
    else:
        attempt.state = {
            "reported": "VERIFYING_TEARDOWN",
            "execution_failed": "EXECUTION_FAILED",
        }.get(report.get("status"), "INFRASTRUCTURE_FAILED")
    db.add(
        AuditEvent(
            actor_type="user",
            actor_id=actor_id,
            organization_id=organization_id,
            project_id=run.project_id,
            action="run.slot_recovered",
            resource_type="m1_run",
            resource_id=run.id,
            outcome="success",
        )
    )
    await db.commit()
    return {
        "run_id": run.id,
        "attempt_id": attempt.id,
        "state": attempt.state,
        "slot_released": True,
    }
