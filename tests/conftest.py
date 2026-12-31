"""Shared test fixtures for the Orion Sleep client test suite."""

from __future__ import annotations

import json as json_lib
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import aiohttp
import pytest

from orionsleep import AbstractAuth, ApiKeyAuth, OrionSleepClient


@dataclass
class RecordedRequest:
    """HTTP request captured by :class:`FakeSession`."""

    method: str
    url: str
    params: Mapping[str, Any] | None
    json: Any
    headers: dict[str, str]
    timeout: Any


class FakeResponse:
    """Minimal async-context-manager stand-in for ``aiohttp.ClientResponse``."""

    def __init__(
        self,
        *,
        status: int = 200,
        json_data: Any = None,
        text_data: str | None = None,
        headers: Mapping[str, str] | None = None,
        read_error: Exception | None = None,
    ) -> None:
        self.status = status
        self.headers = dict(headers or {})
        self._json_data = json_data
        self._text_data = (
            text_data
            if text_data is not None
            else (json_lib.dumps(json_data) if json_data is not None else "")
        )
        self._read_error = read_error

    async def __aenter__(self) -> FakeResponse:
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None

    async def text(self) -> str:
        if self._read_error is not None:
            raise self._read_error
        return self._text_data


class FakeSession:
    """Fake ``aiohttp.ClientSession`` recording calls and returning queued responses."""

    def __init__(self) -> None:
        self.requests: list[RecordedRequest] = []
        self._responses: list[FakeResponse | Exception] = []

    def add_response(
        self,
        *,
        status: int = 200,
        json_data: Any = None,
        text_data: str | None = None,
        headers: Mapping[str, str] | None = None,
        read_error: Exception | None = None,
    ) -> None:
        self._responses.append(
            FakeResponse(
                status=status,
                json_data=json_data,
                text_data=text_data,
                headers=headers,
                read_error=read_error,
            )
        )

    def add_error(self, error: Exception) -> None:
        self._responses.append(error)

    async def request(
        self,
        method: str,
        url: str,
        *,
        params: Mapping[str, Any] | None = None,
        json: Any = None,
        headers: Mapping[str, str] | None = None,
        timeout: Any = None,
        **kwargs: Any,
    ) -> FakeResponse:
        self.requests.append(
            RecordedRequest(
                method=method,
                url=url,
                params=params,
                json=json,
                headers=dict(headers or {}),
                timeout=timeout,
            )
        )
        if not self._responses:
            raise AssertionError(f"No fake response queued for {method} {url}")
        next_item = self._responses.pop(0)
        if isinstance(next_item, Exception):
            raise next_item
        return next_item


class CustomOAuthAuth(AbstractAuth):
    """Test subclass returning queued access tokens."""

    def __init__(self, session: aiohttp.ClientSession, tokens: list[str]) -> None:
        super().__init__(session)
        self._tokens = list(tokens)

    async def async_get_access_token(self) -> str:
        return self._tokens.pop(0)


@pytest.fixture
def fake_session() -> FakeSession:
    return FakeSession()


@pytest.fixture
def client(fake_session: FakeSession) -> OrionSleepClient:
    auth = ApiKeyAuth(fake_session, "os_test_key")  # type: ignore[arg-type]
    return OrionSleepClient(auth)
