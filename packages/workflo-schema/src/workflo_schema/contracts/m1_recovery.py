"""Independent cleanup authority for M1 cancellation and fenced recovery.

This statement releases capacity only. It makes no QA or runtime trust claim.
"""

from typing import Annotated, Literal

from pydantic import Field

from workflo_schema.contracts.common import DigestString, IdString
from workflo_schema.contracts.m1_evidence import (
    AttemptID,
    EvidenceWireModel,
    RunID,
    SandboxID,
)
from workflo_schema.contracts.receipt import TeardownVerificationV1

CLEANUP_DOMAIN = b"workflo-m1-attempt-cleanup-v1\0"


class AttemptCleanup(EvidenceWireModel):
    format: Literal["m1-attempt-cleanup-v1"] = "m1-attempt-cleanup-v1"
    project_id: IdString
    run_id: RunID
    attempt_id: AttemptID
    sandbox_id: SandboxID
    runner_id: IdString
    fencing_token: Annotated[int, Field(ge=1, le=2**31 - 1)]
    teardown: TeardownVerificationV1


class SignedAttemptCleanup(EvidenceWireModel):
    observation: AttemptCleanup
    key_id: DigestString
    signature: Annotated[str, Field(pattern=r"^[A-Za-z0-9+/]{86}==$")]
