"""Async API client for Orion Sleep."""

from __future__ import annotations

import json as json_lib
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from enum import Enum
from typing import Any
from urllib.parse import quote

import aiohttp

from .auth import AbstractAuth
from .const import API_VERSION
from .exceptions import OrionSleepConnectionError, error_from_response
from .models import (
    CancelTimelineEventResult,
    DeviceSettingsResponse,
    DevicesResponse,
    DeviceState,
    InsightsGranularity,
    InsightsResponse,
    IntelligenceAction,
    IntelligenceActionResult,
    IntelligenceChangesResponse,
    PushAwayBehavior,
    SchedulePhaseUpdate,
    SessionRating,
    SessionRatingResult,
    SleepConfiguration,
    SplitZonesResponse,
    ThermalReliefType,
    TimelineEvent,
    UserSleepSchedule,
    WeeklyScheduleDayUpdate,
    ZoneId,
    ZonesUpdateResponse,
    ZoneUpdate,
)


class _UnsetType(Enum):
    UNSET = object()


UNSET = _UnsetType.UNSET


def _parse_retry_after(headers: Mapping[str, str]) -> float | None:
    raw = headers.get("Retry-After")
    if raw is None:
        return None
    try:
        return max(0.0, float(raw))
    except ValueError:
        return None


def _quote_segment(value: str, name: str) -> str:
    if not value.strip():
        raise ValueError(f"'{name}' must be a non-empty string")
    return quote(value, safe="")


def _serialize_date(value: str | date) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    return value.isoformat() if isinstance(value, date) else value


def _serialize_datetime(value: str | datetime) -> str:
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("'at' datetime must include a timezone offset")
        return value.isoformat()
    return value


def _compact(**fields: Any) -> dict[str, Any]:
    return {k: v for k, v in fields.items() if v is not None}


def _to_dict(
    item: ZoneUpdate | SchedulePhaseUpdate | WeeklyScheduleDayUpdate | Mapping[str, Any],
) -> dict[str, Any]:
    return dict(item) if isinstance(item, Mapping) else item.to_dict()


def _batch_id_field(
    single_name: str,
    plural_name: str,
    single: str | None,
    plural: Sequence[str] | None,
) -> dict[str, Any]:
    if (single is None) == (plural is None):
        raise ValueError(f"Provide exactly one of '{single_name}' or '{plural_name}'")
    if single is not None:
        return {single_name: single}
    if not plural:
        raise ValueError(f"'{plural_name}' must contain at least one id")
    return {plural_name: list(plural)}


def _parse_schedules(data: Mapping[str, Any]) -> dict[str, UserSleepSchedule]:
    return {
        str(uid): UserSleepSchedule.from_dict(sched)
        for uid, sched in data.get("schedules", {}).items()
    }


class OrionSleepClient:
    """Async client for the Orion Sleep REST API (``/v1``)."""

    def __init__(self, auth: AbstractAuth) -> None:
        self.auth = auth

    async def _request(
        self,
        method: str,
        endpoint: str,
        *,
        params: Mapping[str, str] | None = None,
        json: Any | None = None,
    ) -> dict[str, Any]:
        path = f"{API_VERSION}/{endpoint.lstrip('/')}"
        kwargs: dict[str, Any] = {}
        if params:
            kwargs["params"] = params
        if json is not None:
            kwargs["json"] = json

        response = await self.auth.request(method, path, **kwargs)
        try:
            async with response:
                text = await response.text()
                payload: Any
                if not text:
                    payload = None
                else:
                    try:
                        payload = json_lib.loads(text)
                    except json_lib.JSONDecodeError:
                        payload = text

                if response.status >= 400:
                    raise error_from_response(
                        response.status,
                        payload,
                        retry_after=_parse_retry_after(response.headers),
                    )
                if not isinstance(payload, dict):
                    raise error_from_response(
                        response.status,
                        f"Expected JSON object response from {method.upper()} /{path}",
                    )
                return payload
        except (aiohttp.ClientError, TimeoutError) as err:
            raise OrionSleepConnectionError(
                f"Error reading response from Orion Sleep API ({method.upper()} /{path}): {err}"
            ) from err

    # --- Devices ---

    async def async_list_devices(self) -> DevicesResponse:
        """``GET /v1/devices``."""
        return DevicesResponse.from_dict(await self._request("GET", "devices"))

    async def async_get_device_state(self, device_id: str) -> DeviceState:
        """``GET /v1/devices/{device_id}``."""
        dev = _quote_segment(device_id, "device_id")
        return DeviceState.from_dict(await self._request("GET", f"devices/{dev}"))

    async def async_set_zone(
        self,
        device_id: str,
        zone_id: str | ZoneId,
        *,
        temp: float | None = None,
        on: bool | None = None,
    ) -> ZonesUpdateResponse:
        """``PUT /v1/devices/{device_id}/zones/{zone_id}``."""
        body = _compact(temp=temp, on=on)
        if not body:
            raise ValueError("Provide at least one of 'temp' or 'on'")
        dev = _quote_segment(device_id, "device_id")
        zone = _quote_segment(str(zone_id), "zone_id")
        return ZonesUpdateResponse.from_dict(
            await self._request("PUT", f"devices/{dev}/zones/{zone}", json=body)
        )

    async def async_set_zones(
        self,
        device_id: str,
        zones: Sequence[ZoneUpdate | Mapping[str, Any]],
    ) -> ZonesUpdateResponse:
        """``PUT /v1/devices/{device_id}/zones``."""
        if not zones:
            raise ValueError("'zones' must contain at least one zone update")
        dev = _quote_segment(device_id, "device_id")
        body = {"zones": [_to_dict(z) for z in zones]}
        return ZonesUpdateResponse.from_dict(
            await self._request("PUT", f"devices/{dev}/zones", json=body)
        )

    async def async_start_thermal_relief(
        self,
        device_id: str,
        type: str | ThermalReliefType,  # noqa: A002  # Exact API field name
        zones: Sequence[str | ZoneId],
        *,
        duration_minutes: int | None = None,
    ) -> ZonesUpdateResponse:
        """``POST /v1/devices/{device_id}/thermal-relief``."""
        if not zones:
            raise ValueError("'zones' must contain at least one zone id")
        dev = _quote_segment(device_id, "device_id")
        body = _compact(
            type=str(type),
            zones=[str(z) for z in zones],
            duration_minutes=duration_minutes,
        )
        return ZonesUpdateResponse.from_dict(
            await self._request("POST", f"devices/{dev}/thermal-relief", json=body)
        )

    async def async_cancel_thermal_relief(
        self,
        device_id: str,
        *,
        zones: Sequence[str | ZoneId] | None = None,
    ) -> ZonesUpdateResponse:
        """``DELETE /v1/devices/{device_id}/thermal-relief``."""
        if zones is not None and not zones:
            raise ValueError("'zones' must contain at least one zone id")
        dev = _quote_segment(device_id, "device_id")
        body = {"zones": [str(z) for z in zones]} if zones is not None else None
        return ZonesUpdateResponse.from_dict(
            await self._request("DELETE", f"devices/{dev}/thermal-relief", json=body)
        )

    async def async_update_device_settings(
        self,
        device_id: str,
        *,
        led_brightness: int | None = None,
        quiet_mode: bool | None = None,
    ) -> DeviceSettingsResponse:
        """``PATCH /v1/devices/{device_id}/settings``."""
        body = _compact(led_brightness=led_brightness, quiet_mode=quiet_mode)
        if not body:
            raise ValueError("Provide at least one of 'led_brightness' or 'quiet_mode'")
        dev = _quote_segment(device_id, "device_id")
        return DeviceSettingsResponse.from_dict(
            await self._request("PATCH", f"devices/{dev}/settings", json=body)
        )

    # --- Sleep configuration ---

    async def async_get_sleep_configuration(self) -> SleepConfiguration | None:
        """``GET /v1/sleep-configuration``."""
        raw_cfg = (await self._request("GET", "sleep-configuration")).get("configuration")
        return SleepConfiguration.from_dict(raw_cfg) if isinstance(raw_cfg, Mapping) else None

    async def async_set_away(
        self,
        is_away: bool,
        *,
        return_date: str | date | None | _UnsetType = UNSET,
        user_id: str | None = None,
    ) -> bool:
        """``POST /v1/sleep-configuration/away``."""
        body: dict[str, Any] = _compact(is_away=is_away, user_id=user_id)
        if return_date is not UNSET:
            body["return_date"] = (
                _serialize_date(return_date) if return_date is not None else None
            )
        return bool((await self._request("POST", "sleep-configuration/away", json=body))["success"])

    async def async_assign_zone(
        self,
        device_id: str,
        zone_ids: Sequence[str | ZoneId],
        *,
        user_id: str | None = None,
        push_away_behavior: str | PushAwayBehavior | None = None,
    ) -> bool:
        """``POST /v1/sleep-configuration/assign``."""
        if not zone_ids:
            raise ValueError("'zone_ids' must contain at least one zone id")
        body = _compact(
            device_id=device_id,
            zone_ids=[str(z) for z in zone_ids],
            user_id=user_id,
            push_away_behavior=str(push_away_behavior) if push_away_behavior is not None else None,
        )
        return bool(
            (await self._request("POST", "sleep-configuration/assign", json=body))["success"]
        )

    async def async_swap_zones(self, user_id: str) -> bool:
        """``POST /v1/sleep-configuration/swap``."""
        resp = await self._request("POST", "sleep-configuration/swap", json={"user_id": user_id})
        return bool(resp["success"])

    async def async_split_zones(self, *, user_id: str | None = None) -> SplitZonesResponse:
        """``POST /v1/sleep-configuration/split``."""
        body = {"user_id": user_id} if user_id is not None else None
        return SplitZonesResponse.from_dict(
            await self._request("POST", "sleep-configuration/split", json=body)
        )

    # --- Schedules ---

    async def async_get_sleep_schedules(
        self,
        *,
        user_id: str | None = None,
        days: int | None = None,
    ) -> dict[str, UserSleepSchedule]:
        """``GET /v1/schedules``."""
        params = _compact(user_id=user_id, days=str(days) if days is not None else None)
        return _parse_schedules(await self._request("GET", "schedules", params=params or None))

    async def async_update_sleep_schedules(
        self,
        week: Sequence[WeeklyScheduleDayUpdate | Mapping[str, Any]],
        *,
        user_id: str | None = None,
    ) -> dict[str, UserSleepSchedule]:
        """``PUT /v1/schedules``."""
        if not week:
            raise ValueError("'week' must contain at least one day update")
        body = _compact(week=[_to_dict(d) for d in week], user_id=user_id)
        return _parse_schedules(await self._request("PUT", "schedules", json=body))

    async def async_override_sleep_schedule_tonight(
        self,
        *,
        sleep_day: str | date | None = None,
        enabled: bool | None = None,
        alarm_enabled: bool | None = None,
        phases: Sequence[SchedulePhaseUpdate | Mapping[str, Any]] | None = None,
        user_id: str | None = None,
    ) -> dict[str, UserSleepSchedule]:
        """``PUT /v1/schedules/nights``."""
        if enabled is None and alarm_enabled is None and phases is None:
            raise ValueError("Provide at least one of 'enabled', 'alarm_enabled', or 'phases'")
        body = _compact(
            sleep_day=_serialize_date(sleep_day) if sleep_day is not None else None,
            enabled=enabled,
            alarm_enabled=alarm_enabled,
            phases=[_to_dict(p) for p in phases] if phases is not None else None,
            user_id=user_id,
        )
        return _parse_schedules(await self._request("PUT", "schedules/nights", json=body))

    async def async_revert_sleep_schedule_override(
        self,
        *,
        sleep_day: str | date | None = None,
        user_id: str | None = None,
    ) -> dict[str, UserSleepSchedule]:
        """``DELETE /v1/schedules/nights``."""
        body = _compact(
            sleep_day=_serialize_date(sleep_day) if sleep_day is not None else None,
            user_id=user_id,
        )
        return _parse_schedules(
            await self._request("DELETE", "schedules/nights", json=body or None)
        )

    # --- Insights & Sleep Sessions ---

    async def async_get_insights(
        self,
        *,
        granularity: str | InsightsGranularity | None = None,
        anchor: str | date | None = None,
        count: int | None = None,
        include_all_sessions: bool | None = None,
    ) -> InsightsResponse:
        """``GET /v1/insights``."""
        params = _compact(
            granularity=str(granularity) if granularity is not None else None,
            anchor=_serialize_date(anchor) if anchor is not None else None,
            count=str(count) if count is not None else None,
            include_all_sessions=(
                ("true" if include_all_sessions else "false")
                if include_all_sessions is not None
                else None
            ),
        )
        return InsightsResponse.from_dict(
            await self._request("GET", "insights", params=params or None)
        )

    async def async_rate_sleep_sessions(
        self,
        rating: str | SessionRating,
        *,
        session_id: str | None = None,
        session_ids: Sequence[str] | None = None,
    ) -> list[SessionRatingResult]:
        """``POST /v1/sleep-sessions/ratings``."""
        body = {
            "rating": str(rating),
            **_batch_id_field("session_id", "session_ids", session_id, session_ids),
        }
        data = await self._request("POST", "sleep-sessions/ratings", json=body)
        return [SessionRatingResult.from_dict(r) for r in data.get("results", [])]

    # --- Orion Intelligence ---

    async def async_list_intelligence_changes(
        self,
        *,
        limit: int | None = None,
        before: str | None = None,
    ) -> IntelligenceChangesResponse:
        """``GET /v1/intelligence/changes``."""
        params = _compact(limit=str(limit) if limit is not None else None, before=before)
        return IntelligenceChangesResponse.from_dict(
            await self._request("GET", "intelligence/changes", params=params or None)
        )

    async def async_act_on_intelligence_changes(
        self,
        action: str | IntelligenceAction,
        *,
        change_id: str | None = None,
        change_ids: Sequence[str] | None = None,
    ) -> list[IntelligenceActionResult]:
        """``POST /v1/intelligence/changes``."""
        body = {
            "action": str(action),
            **_batch_id_field("change_id", "change_ids", change_id, change_ids),
        }
        data = await self._request("POST", "intelligence/changes", json=body)
        return [IntelligenceActionResult.from_dict(r) for r in data.get("results", [])]

    # --- Timeline Events ---

    async def async_list_timeline_events(self, device_id: str) -> list[TimelineEvent]:
        """``GET /v1/timeline-events``."""
        data = await self._request("GET", "timeline-events", params={"device_id": device_id})
        return [TimelineEvent.from_dict(e) for e in data.get("events", [])]

    async def async_schedule_timeline_event(
        self,
        device_id: str,
        at: str | datetime,
        zones: Sequence[ZoneUpdate | Mapping[str, Any]],
        *,
        label: str | None = None,
    ) -> TimelineEvent:
        """``POST /v1/timeline-events``."""
        if not zones:
            raise ValueError("'zones' must contain at least one zone update")
        body = _compact(
            device_id=device_id,
            at=_serialize_datetime(at),
            zones=[_to_dict(z) for z in zones],
            label=label,
        )
        return TimelineEvent.from_dict(await self._request("POST", "timeline-events", json=body))

    async def async_cancel_timeline_events(
        self,
        device_id: str,
        *,
        event_id: str | None = None,
        event_ids: Sequence[str] | None = None,
    ) -> list[CancelTimelineEventResult]:
        """``DELETE /v1/timeline-events``."""
        body = {
            "device_id": device_id,
            **_batch_id_field("event_id", "event_ids", event_id, event_ids),
        }
        data = await self._request("DELETE", "timeline-events", json=body)
        return [CancelTimelineEventResult.from_dict(r) for r in data.get("results", [])]
