"""Authentication layer for the Orion Sleep API."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

import aiohttp
from aiohttp import ClientResponse, ClientSession
from multidict import CIMultiDict

from .const import API_BASE_URL, DEFAULT_TIMEOUT
from .exceptions import OrionSleepConnectionError


class AbstractAuth(ABC):
    """Base auth handler; subclass to supply OAuth 2 or dynamic Bearer tokens."""

    def __init__(
        self,
        session: ClientSession,
        host: str = API_BASE_URL,
        *,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self.session = session
        self.host = host.rstrip("/")
        self.timeout = timeout

    @abstractmethod
    async def async_get_access_token(self) -> str:
        """Return a valid Bearer token."""

    async def request(
        self,
        method: str,
        path: str,
        **kwargs: Any,
    ) -> ClientResponse:
        headers: CIMultiDict[str] = CIMultiDict(kwargs.pop("headers", None) or {})
        access_token = await self.async_get_access_token()
        headers["Authorization"] = f"Bearer {access_token}"
        if "Accept" not in headers:
            headers["Accept"] = "application/json"

        kwargs.setdefault("timeout", aiohttp.ClientTimeout(total=self.timeout))
        url = f"{self.host}/{path.lstrip('/')}"

        try:
            return await self.session.request(method, url, **kwargs, headers=headers)
        except (aiohttp.ClientError, TimeoutError) as err:
            raise OrionSleepConnectionError(
                f"Error communicating with Orion Sleep API ({method.upper()} {path}): {err}"
            ) from err


class ApiKeyAuth(AbstractAuth):
    """Bearer auth using a personal API key (``os_...``) or static token."""

    def __init__(
        self,
        session: ClientSession,
        api_key: str,
        host: str = API_BASE_URL,
        *,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        cleaned = api_key.strip()
        if not cleaned:
            raise ValueError("api_key must be a non-empty string")
        super().__init__(session, host=host, timeout=timeout)
        self._api_key = cleaned

    async def async_get_access_token(self) -> str:
        return self._api_key
