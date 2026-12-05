"""Durable cancellation must not confuse a stop request with clean teardown."""

import asyncio
import json
from base64 import b64encode
from datetime import timedelta
from threading import Event

import httpx
import pytest
from app.core.config import settings
from app.core.crypto import utc_now
from app.db.database import set_tenant_context
from app.db.models import M1AttemptResolution, M1RunnerLease, M1RunnerPresence
from app.main import create_app
from app.services.m1_trust import M1Trust, hash_bytes
from app.services.native_oauth import OPERATOR_SCOPE
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sqlalchemy import select
from test_m1_admission_postgres import keyed
from test_m1_runner_claims_postgres import (
    configure,
    mock_github,
    runner_update,
    signed_claim,
)
from test_v2_authorization_postgres import (
    POSTGRES_URL,
    approve,
    bearer,
    poll,
    request_device,
)
from test_v2_authorization_postgres import postgres_api as postgres_api  # noqa: PLC0414 - pytest fixture registration
from test_v2_authorization_postgres import (
    strict_admission_authority as strict_admission_authority,  # noqa: PLC0414 - pytest fixture registration
)
from workflo_schema.contracts.canonical import canonical_bytes
from workflo_schema.contracts.m1_lease import CLAIM_PATH
from workflo_schema.contracts.m1_recovery import CLEANUP_DOMAIN
from workflo_schema.contracts.receipt import TeardownCheckId

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(not POSTGRES_URL, reason="requires PostgreSQL runtime database"),
]


async def test_cancel_unclaimed_is_scoped_idempotent_and_not_claimable(
    postgres_api, tmp_path
):
    base, _ = postgres_api
    path, signer, _, _, accounts = await configure(base, tmp_path, tenants=2)
    (_, token, payload, runner, key), (_, foreign, _, _, _) = accounts
    trust = M1Trust(str(path), str(signer), mock_github({"calls": 0}))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(m1_trust=trust)),
        base_url="https://m1.test",
    ) as client:
        assert (
            await client.post(CLAIM_PATH, headers=signed_claim(runner, key))
        ).status_code == 204
        admitted = (
            await client.post("/v2/runs", headers=keyed(token), json=payload)
        ).json()
        run = f"/v2/runs/{admitted['run_id']}"
        assert (
            await client.post(run + "/cancel", headers=bearer(foreign))
        ).status_code == 404
        replies = await asyncio.gather(
            *(client.post(run + "/cancel", headers=bearer(token)) for _ in range(2))
        )
        assert [reply.status_code for reply in replies] == [200, 200]
        assert replies[0].json() == replies[1].json()
        assert replies[0].json()["state"] == "CANCELLED"
        assert (
            await client.post(CLAIM_PATH, headers=signed_claim(runner, key))
        ).status_code == 204
        status = (await client.get(run, headers=bearer(token))).json()
        assert status["state"] == "CANCELLED" and status["cancel_requested"] is True
        assert status["receipt_available"] is False and status["outcome"] is None
        for index in range(2):
            assert (
                await client.post(
                    "/v2/runs", headers=keyed(token, f"next-{index}"), json=payload
                )
            ).status_code == 201


async def operator_token(client, account):
    login = await client.post(
        "/v1/auth/login",
        data={"email": account["email"], "password": "Fixture-only-password-42!"},
    )
    device = await request_device(client, OPERATOR_SCOPE)
    assert (
        "Authorization successful"
        in (await approve(client, login.json(), device, "allow_operator")).text
    )
    return (await poll(client, device)).json()


def cleanup_proof(claim, key, *, observed_at=None, **overrides):
    assignment = claim["assignment"]
    data = {
        name: assignment[name]
        for name in ("project_id", "run_id", "attempt_id", "sandbox_id", "runner_id")
    }
    data.update(
        format="m1-attempt-cleanup-v1",
        fencing_token=claim["lease"]["fencing_token"],
        teardown={
            "verification_id": "synthetic-independent-cleanup",
            "outcome": "verified_clean",
            "observed_at": observed_at
            or utc_now().isoformat(timespec="milliseconds") + "Z",
            "verifier": {
                "component": "host_worker",
                "instance_id": "independent-fixture-observer",
                "version": "1",
            },
            "checks": [
                {"check_id": item.value, "passed": True} for item in TeardownCheckId
            ],
        },
    )
    data.update(overrides)
    # Schema adds explicit nulls to teardown checks before signing.
    from workflo_schema.contracts.m1_recovery import AttemptCleanup

    observation = AttemptCleanup.model_validate_json(canonical_bytes(data))
    return {
        "observation": observation.model_dump(mode="json"),
        "key_id": hash_bytes(key.public_key().public_bytes_raw()),
        "signature": b64encode(
            key.sign(CLEANUP_DOMAIN + observation.canonical())
        ).decode(),
    }


async def test_independent_cleanup_releases_slot_and_fences_old_updates(
    postgres_api, tmp_path, monkeypatch
):
    base, sessions = postgres_api
    path, signer_path, registry, _, accounts = await configure(base, tmp_path)
    account, token, payload, runner, key = accounts[0]
    operator = await operator_token(base, account)
    observer = Ed25519PrivateKey.generate()
    public = tmp_path / "observer.pem"
    public.write_bytes(
        observer.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
    )
    monkeypatch.setattr(settings, "m1_evidence_observer_key_path", str(public))
    trust = M1Trust(str(path), str(signer_path), mock_github({"calls": 0}))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(m1_trust=trust)),
        base_url="https://m1.test",
    ) as client:
        await client.post(CLAIM_PATH, headers=signed_claim(runner, key))
        admitted = (
            await client.post("/v2/runs", headers=keyed(token), json=payload)
        ).json()
        claim = (
            await client.post(CLAIM_PATH, headers=signed_claim(runner, key))
        ).json()
        run = f"/v2/runs/{admitted['run_id']}"
        endpoint = run + "/recovery"
        proof = cleanup_proof(claim, observer)
        assert (
            await client.post(endpoint, headers=bearer(token), json=proof)
        ).status_code == 403
        assert (
            await client.post(endpoint, headers=bearer(operator), json=proof)
        ).status_code == 422  # Active lease.
        await client.post(run + "/cancel", headers=bearer(token))
        beat = {"fencing_token": 1, "sequence": 1}
        attempt = f"/v2/attempts/{admitted['attempt_id']}"
        assert (
            await runner_update(client, runner, key, attempt + "/heartbeat", beat)
        ).status_code == 200
        report = {**beat, "sequence": 2, "result": {"status": "cancelled"}}
        assert (
            await runner_update(client, runner, key, attempt + "/complete", report)
        ).status_code == 200

        for overrides in (
            {"sandbox_id": "sbx_" + "f" * 32},
            {"fencing_token": 2},
            {"project_id": "other-project"},
        ):
            bad = cleanup_proof(claim, observer, **overrides)
            assert (
                await client.post(endpoint, headers=bearer(operator), json=bad)
            ).status_code == 422
        forged = cleanup_proof(claim, Ed25519PrivateKey.generate())
        assert (
            await client.post(endpoint, headers=bearer(operator), json=forged)
        ).status_code == 422
        future = cleanup_proof(
            claim,
            observer,
            observed_at=(utc_now() + timedelta(minutes=1)).isoformat(
                timespec="milliseconds"
            )
            + "Z",
        )
        assert (
            await client.post(endpoint, headers=bearer(operator), json=future)
        ).status_code == 422
        bad = cleanup_proof(claim, observer)
        bad["observation"]["teardown"]["checks"][0]["passed"] = False
        assert (
            await client.post(endpoint, headers=bearer(operator), json=bad)
        ).status_code == 400
        # Configuring the runner itself as observer cannot grant recovery power.
        public.write_bytes(
            key.public_key().public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
        )
        assert (
            await client.post(
                endpoint, headers=bearer(operator), json=cleanup_proof(claim, key)
            )
        ).status_code == 422
        retired_key = key
        key = Ed25519PrivateKey.generate()
        registry["runners"][runner]["public_key_hex"] = (
            key.public_key().public_bytes_raw().hex()
        )
        path.write_text(json.dumps(registry))
        assert (
            await client.post(CLAIM_PATH, headers=signed_claim(runner, key))
        ).status_code == 204
        # A retired runner key remains forbidden even after presence is refreshed.
        assert (
            await client.post(
                endpoint,
                headers=bearer(operator),
                json=cleanup_proof(claim, retired_key),
            )
        ).status_code == 422
        public.write_bytes(
            observer.public_key().public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
        )
        assert (
            await client.post(CLAIM_PATH, headers=signed_claim(runner, key))
        ).status_code == 204
        proof = cleanup_proof(claim, observer)
        replies = await asyncio.gather(
            *(
                client.post(endpoint, headers=bearer(operator), json=proof)
                for _ in range(2)
            )
        )
        assert [item.status_code for item in replies] == [200, 200]
        assert replies[0].json() == replies[1].json()
        assert (
            replies[0].json()["state"] == "CANCELLED"
            and replies[0].json()["slot_released"] is True
        )
        assert (
            await client.post(
                endpoint, headers=bearer(operator), json=cleanup_proof(claim, observer)
            )
        ).status_code == 409
        # Even an identical old completion is no longer authoritative after release.
        for action, body in (
            ("complete", report),
            ("heartbeat", {**beat, "sequence": 3}),
        ):
            assert (
                await runner_update(client, runner, key, attempt + "/" + action, body)
            ).status_code == 409
        queued = await client.post(
            "/v2/runs", headers=keyed(token, "after-recovery"), json=payload
        )
        assert queued.status_code == 201
        new = (await client.post(CLAIM_PATH, headers=signed_claim(runner, key))).json()
        assert new["assignment"]["attempt_id"] != admitted["attempt_id"]
        assert new["assignment"]["sandbox_id"] != claim["assignment"]["sandbox_id"]
    async with sessions.begin() as db:
        await set_tenant_context(db, account["project_id"])
        old = await db.get(M1RunnerLease, admitted["attempt_id"])
        resolution = await db.get(M1AttemptResolution, admitted["attempt_id"])
        assert old.fencing_token == 2 and resolution.observation_json == proof
        await set_tenant_context(db, "foreign-project")
        assert not await db.scalar(select(M1AttemptResolution.attempt_id))


@pytest.mark.parametrize("registration", ["claimed_runner", "other_project_runner"])
async def test_current_runner_key_cannot_recover_with_stale_presence(
    postgres_api, tmp_path, monkeypatch, registration
):
    base, sessions = postgres_api
    path, signer_path, registry, _, accounts = await configure(base, tmp_path, tenants=2)
    account, token, payload, runner, key_a = accounts[0]
    operator = await operator_token(base, account)
    trust = M1Trust(str(path), str(signer_path), mock_github({"calls": 0}))
    public = tmp_path / "observer.pem"
    monkeypatch.setattr(settings, "m1_evidence_observer_key_path", str(public))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(m1_trust=trust)),
        base_url="https://m1.test",
    ) as client:
        assert (
            await client.post(CLAIM_PATH, headers=signed_claim(runner, key_a))
        ).status_code == 204
        admitted = (
            await client.post("/v2/runs", headers=keyed(token), json=payload)
        ).json()
        claim = (
            await client.post(CLAIM_PATH, headers=signed_claim(runner, key_a))
        ).json()
        run = f"/v2/runs/{admitted['run_id']}"
        assert (
            await client.post(run + "/cancel", headers=bearer(token))
        ).status_code == 200
        attempt = f"/v2/attempts/{admitted['attempt_id']}"
        beat = {"fencing_token": 1, "sequence": 1}
        assert (
            await runner_update(client, runner, key_a, attempt + "/heartbeat", beat)
        ).status_code == 200
        assert (
            await runner_update(client, runner, key_a, attempt + "/complete", {
                **beat, "sequence": 2, "result": {"status": "cancelled"},
            })
        ).status_code == 200

        # Rotate configuration only. Do not refresh either runner's presence.
        key_b = Ed25519PrivateKey.generate()
        configured_runner = runner if registration == "claimed_runner" else accounts[1][3]
        registry["runners"][configured_runner]["public_key_hex"] = (
            key_b.public_key().public_bytes_raw().hex()
        )
        path.write_text(json.dumps(registry))
        public.write_bytes(key_b.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo,
        ))
        original_digest = hash_bytes(key_a.public_key().public_bytes_raw())
        async with sessions.begin() as db:
            await set_tenant_context(db, account["project_id"])
            presence = await db.get(M1RunnerPresence, (account["project_id"], runner))
            assert presence.key_digest == original_digest

        rejected = await client.post(run + "/recovery", headers=bearer(operator),
                                     json=cleanup_proof(claim, key_b))
        assert rejected.status_code == 422
        assert rejected.json()["error"]["code"] == "TEARDOWN_NOT_VERIFIED"
        async with sessions.begin() as db:
            await set_tenant_context(db, account["project_id"])
            assert (await db.get(M1RunnerPresence, (account["project_id"], runner))).key_digest == original_digest
            resolution = await db.get(M1AttemptResolution, admitted["attempt_id"])
            assert resolution.resolved_at is None and resolution.observation_digest is None
            assert (await db.get(M1RunnerLease, admitted["attempt_id"])).fencing_token == 1
        status = (await client.get(run, headers=bearer(token))).json()
        assert status["state"] == "CANCEL_REQUESTED" and status["receipt_available"] is False

        independent = Ed25519PrivateKey.generate()
        public.write_bytes(independent.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo,
        ))
        recovered = await client.post(run + "/recovery", headers=bearer(operator),
                                      json=cleanup_proof(claim, independent))
        assert recovered.status_code == 200 and recovered.json()["slot_released"] is True


async def test_expired_runner_requires_new_independent_cleanup(
    postgres_api, tmp_path, monkeypatch
):
    base, sessions = postgres_api
    path, signer_path, _, _, accounts = await configure(base, tmp_path)
    account, token, payload, runner, key = accounts[0]
    operator = await operator_token(base, account)
    observer = Ed25519PrivateKey.generate()
    public = tmp_path / "observer.pem"
    public.write_bytes(
        observer.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
    )
    monkeypatch.setattr(settings, "m1_evidence_observer_key_path", str(public))
    trust = M1Trust(str(path), str(signer_path), mock_github({"calls": 0}))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(m1_trust=trust)),
        base_url="https://m1.test",
    ) as client:
        await client.post(CLAIM_PATH, headers=signed_claim(runner, key))
        admitted = (
            await client.post("/v2/runs", headers=keyed(token), json=payload)
        ).json()
        claim = (
            await client.post(CLAIM_PATH, headers=signed_claim(runner, key))
        ).json()
        endpoint = f"/v2/runs/{admitted['run_id']}/recovery"
        async with sessions.begin() as db:
            await set_tenant_context(db, account["project_id"])
            (await db.get(M1RunnerLease, admitted["attempt_id"])).expires_at = (
                utc_now() - timedelta(seconds=1)
            )
        stale = cleanup_proof(
            claim,
            observer,
            observed_at=(utc_now() - timedelta(minutes=5)).isoformat(
                timespec="milliseconds"
            )
            + "Z",
        )
        assert (
            await client.post(endpoint, headers=bearer(operator), json=stale)
        ).status_code == 422
        assert (
            await client.post(CLAIM_PATH, headers=signed_claim(runner, key))
        ).status_code == 204
        recovered = await client.post(
            endpoint, headers=bearer(operator), json=cleanup_proof(claim, observer)
        )
        assert (
            recovered.status_code == 200
            and recovered.json()["state"] == "INFRASTRUCTURE_FAILED"
        )
        status = (
            await client.get(f"/v2/runs/{admitted['run_id']}", headers=bearer(token))
        ).json()
        assert status["outcome"] is None and status["receipt_available"] is False


async def test_cancel_claim_race_has_no_cancelled_assignment(postgres_api, tmp_path):
    base, _ = postgres_api
    path, signer, _, _, accounts = await configure(base, tmp_path)
    _, token, payload, runner, key = accounts[0]
    trust = M1Trust(str(path), str(signer), mock_github({"calls": 0}))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(m1_trust=trust)),
        base_url="https://m1.test",
    ) as client:
        await client.post(CLAIM_PATH, headers=signed_claim(runner, key))
        admitted = (
            await client.post("/v2/runs", headers=keyed(token), json=payload)
        ).json()
        run = f"/v2/runs/{admitted['run_id']}"
        claim, cancellation = await asyncio.gather(
            client.post(CLAIM_PATH, headers=signed_claim(runner, key)),
            client.post(run + "/cancel", headers=bearer(token)),
        )
        assert cancellation.status_code == 200
        if claim.status_code == 204:
            assert cancellation.json()["state"] == "CANCELLED"
        else:
            assert (
                claim.status_code == 200
                and cancellation.json()["state"] == "CANCEL_REQUESTED"
            )
            attempt = f"/v2/attempts/{admitted['attempt_id']}/heartbeat"
            beat = await runner_update(
                client, runner, key, attempt, {"fencing_token": 1, "sequence": 1}
            )
            assert beat.status_code == 200 and beat.json()["cancel_requested"] is True


async def test_signed_worker_obeys_live_cancellation_and_preserves_fence(postgres_api, tmp_path):
    from workflo_schema.contracts.m1_lease import WorkerCompletion
    from workflo_worker_host.m1_runner import M1RunnerClient, M1Worker

    base, _ = postgres_api
    path, signer_path, _, signer, accounts = await configure(base, tmp_path)
    account, token, payload, runner, key = accounts[0]
    trust = M1Trust(str(path), str(signer_path), mock_github({"calls": 0}))
    started, cleaned = Event(), Event()

    def workload(claim, should_stop):
        started.set()
        for _ in range(200):
            if should_stop():
                cleaned.set()  # Synthetic lifecycle adapter, not real host observation.
                return WorkerCompletion(status="execution_failed")
            cleaned.wait(0.01)
        raise AssertionError("signed heartbeat did not deliver cancellation")

    transport = httpx.ASGITransport(app=create_app(m1_trust=trust))
    agent = M1RunnerClient("https://m1.test", runner, key, transport=transport)
    worker = M1Worker(agent, project_id=account["project_id"],
                      assignment_keys={hash_bytes(signer.public_key().public_bytes_raw()): signer.public_key()},
                      execute=workload, heartbeat_seconds=0.02)
    try:
        assert await worker.run_once() is None
        async with httpx.AsyncClient(transport=transport, base_url="https://m1.test") as client:
            admitted = (await client.post("/v2/runs", headers=keyed(token), json=payload)).json()
            task = asyncio.create_task(worker.run_once())
            try:
                assert await asyncio.to_thread(started.wait, 2)
                run = f"/v2/runs/{admitted['run_id']}"
                assert (await client.post(run + "/cancel", headers=bearer(token))).status_code == 200
                assert (await task)["completion_status"] == "recorded"
            finally:
                if not task.done():
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
            assert cleaned.is_set()
            status = (await client.get(run, headers=bearer(token))).json()
            assert status["state"] == "CANCEL_REQUESTED" and status["outcome"] is None
            assert (await client.get(run + "/evidence", headers=bearer(token))).json()["worker_observation"]["status"] == "cancelled"
            assert await worker.run_once() is None
    finally:
        await agent.aclose()


async def test_cancel_claimed_before_first_heartbeat_keeps_slot_fenced(
    postgres_api, tmp_path
):
    base, _ = postgres_api
    path, signer, _, _, accounts = await configure(base, tmp_path)
    _, token, payload, runner, key = accounts[0]
    trust = M1Trust(str(path), str(signer), mock_github({"calls": 0}))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(m1_trust=trust)),
        base_url="https://m1.test",
    ) as client:
        await client.post(CLAIM_PATH, headers=signed_claim(runner, key))
        admitted = (
            await client.post("/v2/runs", headers=keyed(token), json=payload)
        ).json()
        claim = (
            await client.post(CLAIM_PATH, headers=signed_claim(runner, key))
        ).json()
        run = f"/v2/runs/{admitted['run_id']}"
        response = await client.post(run + "/cancel", headers=bearer(token))
        assert (
            response.status_code == 200
            and response.json()["state"] == "CANCEL_REQUESTED"
        )
        attempt = f"/v2/attempts/{admitted['attempt_id']}"
        payload = {"fencing_token": claim["lease"]["fencing_token"], "sequence": 1}
        beat = await runner_update(client, runner, key, attempt + "/heartbeat", payload)
        assert beat.status_code == 200 and beat.json()["cancel_requested"] is True
        result = await runner_update(
            client,
            runner,
            key,
            attempt + "/complete",
            {
                **payload,
                "sequence": 2,
                "result": {"status": "cancelled"},
            },
        )
        assert result.status_code == 200
        status = (await client.get(run, headers=bearer(token))).json()
        assert (
            status["state"] == "CANCEL_REQUESTED"
            and status["receipt_available"] is False
        )
        assert (
            await client.post(CLAIM_PATH, headers=signed_claim(runner, key))
        ).status_code == 204
