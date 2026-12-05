"""M1 stop requests; a worker acknowledgement is never cleanup authority."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import utc_now
from app.db.models import (
    AuditEvent,
    M1AttemptResolution,
    M1DispatchIntent,
    M1Run,
    M1RunAttempt,
    M1RunnerLease,
    M1RunnerPresence,
    M1WorkerProgress,
)
from app.services.m1_admission import AdmissionRejected, timestamp


async def lock_attempt(db: AsyncSession, run: M1Run) -> M1RunAttempt:
    """Match runner operations' presence-first lock order, then lock the attempt."""
    runner = await db.scalar(
        select(M1DispatchIntent.runner_id)
        .where(
            M1DispatchIntent.run_id == run.id,
            M1DispatchIntent.project_id == run.project_id,
        )
        .order_by(M1DispatchIntent.created_at.desc())
        .limit(1)
    )
    if runner is not None:
        await db.scalar(
            select(M1RunnerPresence)
            .where(
                M1RunnerPresence.project_id == run.project_id,
                M1RunnerPresence.runner_id == runner,
            )
            .with_for_update()
        )
    attempt = await db.scalar(
        select(M1RunAttempt)
        .where(
            M1RunAttempt.run_id == run.id,
            M1RunAttempt.project_id == run.project_id,
        )
        .order_by(M1RunAttempt.number.desc())
        .limit(1)
        .with_for_update()
    )
    if attempt is None:
        raise AdmissionRejected(404, "RESOURCE_NOT_FOUND", "Resource not found.")
    return attempt


async def cancel(
    db: AsyncSession, run: M1Run, *, actor_id: str, organization_id: str
) -> dict:
    attempt = await lock_attempt(db, run)
    control = await db.get(M1AttemptResolution, attempt.id)
    if control is None or control.cancel_requested_at is None:
        progress = await db.get(M1WorkerProgress, attempt.id)
        if (control is not None and control.resolved_at is not None) or (
            progress and progress.submitted_at
        ):
            raise AdmissionRejected(
                409, "INVALID_STATE", "The attempt has already finished reporting."
            )
        if attempt.state not in {
            "ADMITTED",
            "PROVISIONING",
            "SOURCE_ACQUISITION",
            "PREPARING",
            "EXECUTING",
        }:
            raise AdmissionRejected(
                409,
                "INVALID_STATE",
                "The attempt cannot be cancelled in its current state.",
            )
        if control is None:
            control = M1AttemptResolution(
                attempt_id=attempt.id, run_id=run.id, project_id=run.project_id
            )
            db.add(control)
        control.cancel_requested_at = utc_now()
        lease = await db.get(M1RunnerLease, attempt.id)
        # No lease was ever issued: the serialized claim path cannot provision it.
        if lease is None:
            attempt.state = "CANCELLED"
            control.resolved_at = control.cancel_requested_at
        else:
            attempt.state = "CANCEL_REQUESTED"
        db.add(
            AuditEvent(
                actor_type="user",
                actor_id=actor_id,
                organization_id=organization_id,
                project_id=run.project_id,
                action="run.cancel_requested",
                resource_type="m1_run",
                resource_id=run.id,
                outcome="success",
            )
        )
    response = {
        "run_id": run.id,
        "attempt_id": attempt.id,
        "state": attempt.state,
        "cancel_requested": True,
        "requested_at": timestamp(control.cancel_requested_at),
    }
    await db.commit()
    return response
