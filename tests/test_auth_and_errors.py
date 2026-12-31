"""Tests for authentication, connection handling, and API error mapping."""

from __future__ import annotations

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from orionsleep import (
    API_BASE_URL,
    ApiKeyAuth,
    OrionSleepApiError,
    OrionSleepAuthError,
    OrionSleepClient,
    OrionSleepConnectionError,
    OrionSleepRateLimitError,
)
from tests.conftest import CustomOAuthAuth, FakeSession


async def test_api_key_auth_rejects_blank_key(fake_session: FakeSession) -> None:
    with pytest.raises(ValueError, match="non-empty"):
        ApiKeyAuth(fake_session, "   ")  # type: ignore[arg-type]


async def test_api_key_auth_sends_bearer_header_and_custom_host(fake_session: FakeSession) -> None:
    fake_session.add_response(
        json_data={"devices": [], "shared_with": [], "user_id": "u-1"}
    )
    auth = ApiKeyAuth(
        fake_session,  # type: ignore[arg-type]
        " os_secret_123 ",
        host="https://custom.example.com/",
    )
    client = OrionSleepClient(auth)

    result = await client.async_list_devices()

    assert result.user_id == "u-1"
    req = fake_session.requests[0]
    assert req.url == "https://custom.example.com/v1/devices"
    assert req.headers["Authorization"] == "Bearer os_secret_123"
    assert req.headers["Accept"] == "application/json"


async def test_abstract_auth_fetches_fresh_token_per_request(fake_session: FakeSession) -> None:
    fake_session.add_response(
        json_data={"devices": [], "shared_with": [], "user_id": "u-1"}
    )
    fake_session.add_response(
        json_data={"devices": [], "shared_with": [], "user_id": "u-1"}
    )
    auth = CustomOAuthAuth(fake_session, ["tok-1", "tok-2"])  # type: ignore[arg-type]
    client = OrionSleepClient(auth)

    await client.async_list_devices()
    await client.async_list_devices()

    assert fake_session.requests[0].url == f"{API_BASE_URL}/v1/devices"
    assert fake_session.requests[0].headers["Authorization"] == "Bearer tok-1"
    assert fake_session.requests[1].headers["Authorization"] == "Bearer tok-2"


async def test_auth_request_replaces_headers_case_insensitively(
    fake_session: FakeSession,
) -> None:
    fake_session.add_response(json_data={"devices": [], "shared_with": [], "user_id": "u-1"})
    auth = ApiKeyAuth(fake_session, "os_fresh")  # type: ignore[arg-type]

    await auth.request(
        "GET",
        "v1/devices",
        headers={"authorization": "Bearer stale", "accept": "text/plain"},
    )

    sent = fake_session.requests[0].headers
    assert list(k.lower() for k in sent).count("authorization") == 1
    assert list(k.lower() for k in sent).count("accept") == 1
    assert sent["Authorization"] == "Bearer os_fresh"
    assert sent["accept"] == "text/plain"


@pytest.mark.parametrize(
    ("status", "code", "expected_exc"),
    [
        (400, "invalid", OrionSleepApiError),
        (401, "unauthorized", OrionSleepAuthError),
        (403, "forbidden", OrionSleepApiError),
        (404, "not_found", OrionSleepApiError),
        (429, "rate_limited", OrionSleepRateLimitError),
        (500, "internal", OrionSleepApiError),
        (503, "unavailable", OrionSleepApiError),
    ],
)
async def test_api_error_envelope_mapping(
    fake_session: FakeSession,
    client: OrionSleepClient,
    status: int,
    code: str,
    expected_exc: type[OrionSleepApiError],
) -> None:
    headers = {"Retry-After": "42"} if status == 429 else None
    fake_session.add_response(
        status=status,
        json_data={"error": {"code": code, "message": "Something went wrong"}},
        headers=headers,
    )

    with pytest.raises(expected_exc) as exc_info:
        await client.async_list_devices()

    err = exc_info.value
    assert err.status == status
    assert err.code == code
    assert err.message == "Something went wrong"
    if status == 429:
        assert err.retry_after == 42.0
    else:
        assert err.retry_after is None


async def test_non_json_error_body(fake_session: FakeSession, client: OrionSleepClient) -> None:
    fake_session.add_response(status=503, text_data="Service Temporarily Unavailable")

    with pytest.raises(OrionSleepApiError) as exc_info:
        await client.async_list_devices()

    assert exc_info.value.status == 503
    assert exc_info.value.code is None
    assert "Service Temporarily Unavailable" in exc_info.value.message


async def test_connection_error_wrapping(
    fake_session: FakeSession, client: OrionSleepClient
) -> None:
    fake_session.add_error(aiohttp.ClientError("network down"))

    with pytest.raises(OrionSleepConnectionError, match="network down"):
        await client.async_list_devices()


async def test_timeout_error_wrapping(
    fake_session: FakeSession, client: OrionSleepClient
) -> None:
    fake_session.add_error(TimeoutError("timed out"))

    with pytest.raises(OrionSleepConnectionError, match="timed out"):
        await client.async_list_devices()


@pytest.mark.parametrize("text_data", ["<html>oops</html>", "", "[]"])
async def test_ok_response_with_non_object_body_raises_api_error(
    fake_session: FakeSession,
    client: OrionSleepClient,
    text_data: str,
) -> None:
    fake_session.add_response(status=200, text_data=text_data)

    with pytest.raises(OrionSleepApiError) as exc_info:
        await client.async_list_devices()

    assert exc_info.value.status == 200


async def test_real_aiohttp_session_and_server() -> None:
    seen_auth_headers: list[list[str]] = []
    seen_delete_body: list[dict[str, object]] = []

    async def handle_devices(request: web.Request) -> web.Response:
        seen_auth_headers.append(request.headers.getall("Authorization", []))
        return web.json_response({"devices": [], "shared_with": [], "user_id": "u-real"})

    async def handle_cancel_relief(request: web.Request) -> web.Response:
        seen_delete_body.append(await request.json())
        return web.json_response(
            {"success": True, "zones": [{"id": "zone_a", "temp": 20, "on": True}]}
        )

    async def handle_rate_limited(_request: web.Request) -> web.Response:
        return web.json_response(
            {"error": {"code": "rate_limited", "message": "Slow down"}},
            status=429,
            headers={"Retry-After": "15"},
        )

    app = web.Application()
    app.router.add_get("/v1/devices", handle_devices)
    app.router.add_delete("/v1/devices/{device_id}/thermal-relief", handle_cancel_relief)
    app.router.add_get("/v1/sleep-configuration", handle_rate_limited)

    async with TestServer(app) as server, aiohttp.ClientSession() as session:
        host = str(server.make_url("/")).rstrip("/")
        auth = ApiKeyAuth(session, "os_live_key", host=host)
        client = OrionSleepClient(auth)

        # Verify case-insensitive header replacement over real HTTP
        async with await auth.request(
            "GET", "v1/devices", headers={"authorization": "Bearer stale"}
        ) as resp:
            assert resp.status == 200
        assert seen_auth_headers == [["Bearer os_live_key"]]

        # Verify client GET and DELETE-with-body end-to-end
        devices = await client.async_list_devices()
        assert devices.user_id == "u-real"

        relief = await client.async_cancel_thermal_relief("dev-1", zones=["zone_a"])
        assert relief.success is True
        assert seen_delete_body == [{"zones": ["zone_a"]}]

        # Verify 429 Retry-After header parsing over real HTTP
        with pytest.raises(OrionSleepRateLimitError) as exc_info:
            await client.async_get_sleep_configuration()
        assert exc_info.value.retry_after == 15.0
