"""Unit tests covering all 23 endpoints of the Orion Sleep API client."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from orionsleep import (
    API_BASE_URL,
    DayOfWeek,
    InsightsGranularity,
    IntelligenceAction,
    OrionSleepClient,
    PushAwayBehavior,
    SchedulePhaseName,
    SchedulePhaseUpdate,
    SessionRating,
    ShapeAnchor,
    ShapePoint,
    ThermalReliefType,
    WeeklyScheduleDayUpdate,
    ZoneId,
    ZoneUpdate,
)
from tests.conftest import FakeSession

DEVICE_ID = "3f6c2a9e-8b1d-4c57-9a0e-2d4b7f1c6e85"
USER_ID = "9b2e4f10-5a7c-4d3b-8e61-0c9d2a4b7f33"
PARTNER_ID = "c41d8e27-3f6a-4b90-a2d5-7e18f0b6c954"

SAMPLE_SCHEDULE_RESPONSE = {
    "schedules": {
        USER_ID: {
            "user_id": USER_ID,
            "timezone": "America/New_York",
            "today": "2026-12-05",
            "week": [
                {
                    "day": "monday",
                    "enabled": True,
                    "alarm_enabled": True,
                    "phases": [
                        {"phase": "bedtime", "time": "22:15", "temp_c": 21},
                        {"phase": "night", "time": "23:00", "temp_c": 18.5},
                        {"phase": "dawn", "time": "05:45", "temp_c": 21.5},
                        {"phase": "alarm", "time": "07:00", "temp_c": 25},
                    ],
                }
            ],
            "nights": [
                {
                    "sleep_day": "2026-12-05",
                    "enabled": True,
                    "alarm_enabled": True,
                    "phases": [
                        {"phase": "bedtime", "time": "22:15", "temp_c": 21},
                        {"phase": "night", "time": None, "temp_c": None},
                        {"phase": "dawn", "time": None, "temp_c": None},
                        {"phase": "alarm", "time": "08:30", "temp_c": 25},
                    ],
                }
            ],
        }
    }
}


# ---------------------------------------------------------------------------
# Devices (7 endpoints)
# ---------------------------------------------------------------------------


async def test_list_devices(fake_session: FakeSession, client: OrionSleepClient) -> None:
    fake_session.add_response(
        json_data={
            "devices": [
                {
                    "id": DEVICE_ID,
                    "serial_number": "SN0012345",
                    "name": "Bedroom",
                    "zones": [
                        {"id": "zone_a", "user": {"id": USER_ID}},
                        {"id": "zone_b", "user": {"id": PARTNER_ID}},
                    ],
                    "temperature_range": {"min": 10, "max": 45},
                    "permissions": {"role": "owner", "can": {"device": {"control": True}}},
                }
            ],
            "shared_with": [{"user": {"id": PARTNER_ID}, "is_away": False}],
            "user_id": USER_ID,
        }
    )

    resp = await client.async_list_devices()

    assert fake_session.requests[0].method == "GET"
    assert fake_session.requests[0].url == f"{API_BASE_URL}/v1/devices"
    assert resp.user_id == USER_ID
    assert len(resp.devices) == 1
    device = resp.devices[0]
    assert device.id == DEVICE_ID
    assert device.serial_number == "SN0012345"
    assert device.name == "Bedroom"
    assert device.zones[0].id == "zone_a"
    assert device.zones[0].user is not None
    assert device.zones[0].user.id == USER_ID
    assert device.temperature_range.min == 10.0
    assert device.temperature_range.max == 45.0
    assert device.permissions.role == "owner"
    assert device.permissions.can == {"device": {"control": True}}
    assert resp.shared_with[0].user.id == PARTNER_ID
    assert resp.shared_with[0].is_away is False


async def test_get_device_state(fake_session: FakeSession, client: OrionSleepClient) -> None:
    fake_session.add_response(
        json_data={
            "serial_number": "SN0012345",
            "zones": [
                {
                    "id": "zone_a",
                    "temp": 10,
                    "on": True,
                    "thermal_relief": {"type": "cool", "end_time": 1764912000000},
                },
                {"id": "zone_b", "temp": 24, "on": True},
            ],
            "led_brightness": 40,
            "quiet_mode": False,
            "water_fill": "unknown",
            "status": {
                "online": True,
                "zones": [
                    {"id": "zone_a", "temp": 26.8},
                    {"id": "zone_b", "temp": 28.1},
                ],
            },
        }
    )

    state = await client.async_get_device_state(DEVICE_ID)

    assert fake_session.requests[0].method == "GET"
    assert fake_session.requests[0].url == f"{API_BASE_URL}/v1/devices/{DEVICE_ID}"
    assert state.serial_number == "SN0012345"
    assert state.led_brightness == 40.0
    assert state.quiet_mode is False
    assert state.water_fill == "unknown"
    assert state.zones[0].thermal_relief is not None
    assert state.zones[0].thermal_relief.type == "cool"
    assert state.zones[0].thermal_relief.end_time == 1764912000000
    assert state.status is not None
    assert state.status.online is True
    assert state.status.zones[0].temp == 26.8

    with pytest.raises(ValueError, match="device_id"):
        await client.async_get_device_state("   ")


async def test_set_zone(fake_session: FakeSession, client: OrionSleepClient) -> None:
    fake_session.add_response(
        json_data={
            "success": True,
            "zones": [
                {"id": "zone_a", "temp": 20, "on": True},
                {"id": "zone_b", "temp": 24, "on": True},
            ],
        }
    )

    resp = await client.async_set_zone(DEVICE_ID, ZoneId.ZONE_A, temp=20)

    req = fake_session.requests[0]
    assert req.method == "PUT"
    assert req.url == f"{API_BASE_URL}/v1/devices/{DEVICE_ID}/zones/zone_a"
    assert req.json == {"temp": 20}
    assert resp.success is True
    assert resp.zones[0].temp == 20.0

    with pytest.raises(ValueError, match="at least one"):
        await client.async_set_zone(DEVICE_ID, ZoneId.ZONE_A)
    with pytest.raises(ValueError, match="zone_id"):
        await client.async_set_zone(DEVICE_ID, "", temp=20)


async def test_set_zones(fake_session: FakeSession, client: OrionSleepClient) -> None:
    fake_session.add_response(
        json_data={
            "success": True,
            "zones": [
                {"id": "zone_a", "temp": 18, "on": True},
                {"id": "zone_b", "temp": 24, "on": False},
            ],
        }
    )

    resp = await client.async_set_zones(
        DEVICE_ID,
        [ZoneUpdate(ZoneId.ZONE_A, temp=18, on=True), {"id": "zone_b", "on": False}],
    )

    req = fake_session.requests[0]
    assert req.method == "PUT"
    assert req.url == f"{API_BASE_URL}/v1/devices/{DEVICE_ID}/zones"
    assert req.json == {
        "zones": [
            {"id": "zone_a", "temp": 18, "on": True},
            {"id": "zone_b", "on": False},
        ]
    }
    assert resp.zones[1].on is False

    with pytest.raises(ValueError, match="at least one"):
        await client.async_set_zones(DEVICE_ID, [])


async def test_start_and_cancel_thermal_relief(
    fake_session: FakeSession, client: OrionSleepClient
) -> None:
    fake_session.add_response(
        json_data={"success": True, "zones": [{"id": "zone_a", "temp": 10, "on": True}]}
    )
    fake_session.add_response(
        json_data={"success": True, "zones": [{"id": "zone_a", "temp": 20, "on": True}]}
    )
    fake_session.add_response(
        json_data={"success": True, "zones": [{"id": "zone_a", "temp": 20, "on": True}]}
    )

    start_resp = await client.async_start_thermal_relief(
        DEVICE_ID, ThermalReliefType.COOL, [ZoneId.ZONE_A], duration_minutes=45
    )
    assert start_resp.zones[0].temp == 10.0
    assert fake_session.requests[0].method == "POST"
    assert fake_session.requests[0].url == f"{API_BASE_URL}/v1/devices/{DEVICE_ID}/thermal-relief"
    assert fake_session.requests[0].json == {
        "type": "cool",
        "zones": ["zone_a"],
        "duration_minutes": 45,
    }

    await client.async_cancel_thermal_relief(DEVICE_ID)
    assert fake_session.requests[1].method == "DELETE"
    assert fake_session.requests[1].json is None

    await client.async_cancel_thermal_relief(DEVICE_ID, zones=[ZoneId.ZONE_A])
    assert fake_session.requests[2].json == {"zones": ["zone_a"]}

    with pytest.raises(ValueError, match="at least one"):
        await client.async_cancel_thermal_relief(DEVICE_ID, zones=[])


async def test_update_device_settings(
    fake_session: FakeSession, client: OrionSleepClient
) -> None:
    fake_session.add_response(
        json_data={"success": True, "led_brightness": 10, "quiet_mode": True}
    )

    resp = await client.async_update_device_settings(
        DEVICE_ID, led_brightness=10, quiet_mode=True
    )

    req = fake_session.requests[0]
    assert req.method == "PATCH"
    assert req.url == f"{API_BASE_URL}/v1/devices/{DEVICE_ID}/settings"
    assert req.json == {"led_brightness": 10, "quiet_mode": True}
    assert resp.led_brightness == 10.0
    assert resp.quiet_mode is True

    with pytest.raises(ValueError, match="at least one"):
        await client.async_update_device_settings(DEVICE_ID)


# ---------------------------------------------------------------------------
# Sleep configuration (5 endpoints)
# ---------------------------------------------------------------------------


async def test_get_sleep_configuration(
    fake_session: FakeSession, client: OrionSleepClient
) -> None:
    fake_session.add_response(
        json_data={
            "configuration": {
                "away": {
                    "is_away": True,
                    "returns_at": "2026-12-12",
                    "return_device_id": DEVICE_ID,
                },
                "zone_split_mode": "combined",
                "temperature": {"unit": "c"},
            }
        }
    )

    cfg = await client.async_get_sleep_configuration()

    assert fake_session.requests[0].method == "GET"
    assert fake_session.requests[0].url == f"{API_BASE_URL}/v1/sleep-configuration"
    assert cfg is not None
    assert cfg.away is not None
    assert cfg.away.is_away is True
    assert cfg.away.returns_at == "2026-12-12"
    assert cfg.away.return_device_id == DEVICE_ID
    assert cfg.zone_split_mode == "combined"
    assert cfg.temperature == {"unit": "c"}

    # Sparse away object without required keys does not crash
    fake_session.add_response(json_data={"configuration": {"away": {}}})
    sparse = await client.async_get_sleep_configuration()
    assert sparse is not None
    assert sparse.away is not None
    assert sparse.away.is_away is False


async def test_set_away_unset_vs_explicit_null(
    fake_session: FakeSession, client: OrionSleepClient
) -> None:
    fake_session.add_response(json_data={"success": True})
    fake_session.add_response(json_data={"success": True})
    fake_session.add_response(json_data={"success": True})

    await client.async_set_away(True)
    assert fake_session.requests[0].json == {"is_away": True}

    await client.async_set_away(True, return_date=date(2026, 12, 12), user_id=PARTNER_ID)
    assert fake_session.requests[1].json == {
        "is_away": True,
        "return_date": "2026-12-12",
        "user_id": PARTNER_ID,
    }

    resp = await client.async_set_away(True, return_date=None)
    assert resp is True
    assert fake_session.requests[2].json == {"is_away": True, "return_date": None}


async def test_assign_swap_and_split_zones(
    fake_session: FakeSession, client: OrionSleepClient
) -> None:
    fake_session.add_response(json_data={"success": True})
    fake_session.add_response(json_data={"success": True})
    fake_session.add_response(
        json_data={"success": True, "anonymousUserId": "7d0a5c3e-1b84-4f6d-9c27-5e3a8b1f4d60"}
    )

    assign_resp = await client.async_assign_zone(
        DEVICE_ID,
        [ZoneId.ZONE_A],
        user_id=PARTNER_ID,
        push_away_behavior=PushAwayBehavior.ONLY_AWAY,
    )
    assert assign_resp is True
    assert fake_session.requests[0].url == f"{API_BASE_URL}/v1/sleep-configuration/assign"
    assert fake_session.requests[0].json == {
        "device_id": DEVICE_ID,
        "zone_ids": ["zone_a"],
        "user_id": PARTNER_ID,
        "push_away_behavior": "only_away",
    }

    swap_resp = await client.async_swap_zones(USER_ID)
    assert swap_resp is True
    assert fake_session.requests[1].url == f"{API_BASE_URL}/v1/sleep-configuration/swap"
    assert fake_session.requests[1].json == {"user_id": USER_ID}

    split_resp = await client.async_split_zones()
    assert split_resp.success is True
    assert split_resp.anonymousUserId == "7d0a5c3e-1b84-4f6d-9c27-5e3a8b1f4d60"
    assert fake_session.requests[2].url == f"{API_BASE_URL}/v1/sleep-configuration/split"
    assert fake_session.requests[2].json is None


# ---------------------------------------------------------------------------
# Schedules (4 endpoints)
# ---------------------------------------------------------------------------


async def test_schedules_endpoints(fake_session: FakeSession, client: OrionSleepClient) -> None:
    for _ in range(4):
        fake_session.add_response(json_data=SAMPLE_SCHEDULE_RESPONSE)

    got = await client.async_get_sleep_schedules(user_id=USER_ID, days=7)
    assert fake_session.requests[0].method == "GET"
    assert fake_session.requests[0].params == {"user_id": USER_ID, "days": "7"}
    assert got[USER_ID].timezone == "America/New_York"
    assert got[USER_ID].week[0].phases[1].temp_c == 18.5

    await client.async_update_sleep_schedules(
        [
            WeeklyScheduleDayUpdate(
                day=DayOfWeek.MONDAY,
                enabled=True,
                phases=[
                    SchedulePhaseUpdate(
                        phase=SchedulePhaseName.NIGHT,
                        temp_c=19.0,
                        shape=[ShapePoint(from_=ShapeAnchor.START, minutes=30, delta_c=-1.5)],
                    )
                ],
            )
        ],
        user_id=USER_ID,
    )
    assert fake_session.requests[1].method == "PUT"
    assert fake_session.requests[1].url == f"{API_BASE_URL}/v1/schedules"
    assert fake_session.requests[1].json == {
        "week": [
            {
                "day": "monday",
                "enabled": True,
                "phases": [
                    {
                        "phase": "night",
                        "temp_c": 19.0,
                        "shape": [{"from": "start", "minutes": 30, "delta_c": -1.5}],
                    }
                ],
            }
        ],
        "user_id": USER_ID,
    }

    await client.async_override_sleep_schedule_tonight(
        sleep_day=date(2026, 12, 6),
        phases=[SchedulePhaseUpdate(phase=SchedulePhaseName.ALARM, time="08:30")],
    )
    assert fake_session.requests[2].method == "PUT"
    assert fake_session.requests[2].url == f"{API_BASE_URL}/v1/schedules/nights"
    assert fake_session.requests[2].json == {
        "sleep_day": "2026-12-06",
        "phases": [{"phase": "alarm", "time": "08:30"}],
    }

    await client.async_revert_sleep_schedule_override(sleep_day="2026-12-06")
    assert fake_session.requests[3].method == "DELETE"
    assert fake_session.requests[3].url == f"{API_BASE_URL}/v1/schedules/nights"
    assert fake_session.requests[3].json == {"sleep_day": "2026-12-06"}

    with pytest.raises(ValueError, match="at least one"):
        await client.async_override_sleep_schedule_tonight()


# ---------------------------------------------------------------------------
# Insights & Sleep Sessions (2 endpoints)
# ---------------------------------------------------------------------------


async def test_insights_and_ratings(fake_session: FakeSession, client: OrionSleepClient) -> None:
    fake_session.add_response(
        json_data={
            "user_id": USER_ID,
            "timezone": "America/Los_Angeles",
            "granularities": {
                "day": {
                    "range": {"start_date": "2026-12-04", "end_date": "2026-12-04", "count": 1},
                    "data": {
                        "2026-12-04": {
                            "period_key": "2026-12-04",
                            "granularity": "day",
                            "start_date": "2026-12-04",
                            "end_date": "2026-12-04",
                            "overview": {"score": 84, "rating": "Good"},
                            "days_with_data": 1,
                            "metrics": {"sleep_duration": {"value": 452, "unit": "min"}},
                            "sessions": [
                                {
                                    "session_id": "5d0c7a3e-1f4b-4e8a-9c62-b7a1e3f09d24",
                                    "zone_id": "zone_a",
                                    "is_in_progress": False,
                                    "start_time": "2026-12-04T06:42:00.000Z",
                                    "end_time": "2026-12-04T14:30:00.000Z",
                                    "user_rating": None,
                                }
                            ],
                        }
                    },
                    "overview": {"2026-12-04": {"score": 84, "rating": "Good"}},
                }
            },
        }
    )
    fake_session.add_response(
        json_data={
            "results": [
                {
                    "session_id": "5d0c7a3e-1f4b-4e8a-9c62-b7a1e3f09d24",
                    "ok": True,
                    "status": "rated",
                }
            ]
        }
    )

    insights = await client.async_get_insights(
        granularity=InsightsGranularity.DAY,
        anchor=date(2026, 12, 4),
        count=1,
        include_all_sessions=True,
    )
    assert fake_session.requests[0].params == {
        "granularity": "day",
        "anchor": "2026-12-04",
        "count": "1",
        "include_all_sessions": "true",
    }
    day_period = insights.granularities["day"].data["2026-12-04"]
    assert day_period.overview is not None
    assert day_period.overview.score == 84.0
    assert day_period.sessions[0].session_id == "5d0c7a3e-1f4b-4e8a-9c62-b7a1e3f09d24"

    rated = await client.async_rate_sleep_sessions(
        SessionRating.GOOD,
        session_id="5d0c7a3e-1f4b-4e8a-9c62-b7a1e3f09d24",
    )
    assert fake_session.requests[1].json == {
        "rating": "good",
        "session_id": "5d0c7a3e-1f4b-4e8a-9c62-b7a1e3f09d24",
    }
    assert rated[0].ok is True
    assert rated[0].status == "rated"

    with pytest.raises(ValueError, match="exactly one"):
        await client.async_rate_sleep_sessions(SessionRating.GOOD)
    with pytest.raises(ValueError, match="exactly one"):
        await client.async_rate_sleep_sessions(
            SessionRating.GOOD, session_id="a", session_ids=["b"]
        )
    with pytest.raises(ValueError, match="at least one"):
        await client.async_rate_sleep_sessions(SessionRating.GOOD, session_ids=[])

    # Sparse insights period without period_key/granularity does not crash
    fake_session.add_response(
        json_data={
            "user_id": USER_ID,
            "timezone": "America/Los_Angeles",
            "granularities": {"day": {"range": {"count": 1}, "data": {"2026-12-04": {}}}},
        }
    )
    sparse = await client.async_get_insights()
    assert sparse.granularities["day"].data["2026-12-04"].period_key == ""
    assert sparse.granularities["day"].data["2026-12-04"].granularity == ""


# ---------------------------------------------------------------------------
# Orion Intelligence (2 endpoints)
# ---------------------------------------------------------------------------


async def test_intelligence_changes(
    fake_session: FakeSession, client: OrionSleepClient
) -> None:
    change_id = "2b8e6a04-c3d7-4f19-8a52-6e0f9b1d3c75.bedtime.time.saturday"
    decision_id = "2b8e6a04-c3d7-4f19-8a52-6e0f9b1d3c75"
    fake_session.add_response(
        json_data={
            "changes": [
                {
                    "id": change_id,
                    "decision_id": decision_id,
                    "phase": "bedtime",
                    "status": "suggested",
                    "actions": ["accept", "reject"],
                }
            ],
            "next": "cursor-1",
        }
    )
    fake_session.add_response(
        json_data={
            "results": [
                {
                    "change_id": change_id,
                    "decision_id": decision_id,
                    "ok": True,
                    "status": "accepted",
                }
            ]
        }
    )

    listed = await client.async_list_intelligence_changes(limit=10, before="prev-cursor")
    assert fake_session.requests[0].params == {"limit": "10", "before": "prev-cursor"}
    assert listed.next == "cursor-1"
    assert listed.changes[0].actions == ["accept", "reject"]

    acted = await client.async_act_on_intelligence_changes(
        IntelligenceAction.ACCEPT, change_ids=[change_id]
    )
    assert fake_session.requests[1].json == {
        "action": "accept",
        "change_ids": [change_id],
    }
    assert acted[0].ok is True
    assert acted[0].status == "accepted"

    with pytest.raises(ValueError, match="exactly one"):
        await client.async_act_on_intelligence_changes(IntelligenceAction.UNDO)
    with pytest.raises(ValueError, match="at least one"):
        await client.async_act_on_intelligence_changes(IntelligenceAction.UNDO, change_ids=[])


# ---------------------------------------------------------------------------
# Timeline Events (3 endpoints)
# ---------------------------------------------------------------------------


async def test_timeline_events(fake_session: FakeSession, client: OrionSleepClient) -> None:
    sample_event = {
        "id": "8Kq2mX9cP4vR7tLs",
        "label": "pre_nap_cooling",
        "scheduledTime": "2026-12-05T06:30:00.000Z",
        "status": "pending",
        "zones": [{"id": "zone_a"}],
    }
    fake_session.add_response(json_data={"events": [sample_event]})
    fake_session.add_response(json_data=sample_event)
    fake_session.add_response(
        json_data={
            "results": [
                {"event_id": "8Kq2mX9cP4vR7tLs", "ok": True, "status": "cancelled"},
                {
                    "event_id": "bad_id",
                    "ok": False,
                    "status": "error",
                    "message": "failed",
                },
            ]
        }
    )

    listed = await client.async_list_timeline_events(DEVICE_ID)
    assert fake_session.requests[0].params == {"device_id": DEVICE_ID}
    assert listed[0].scheduledTime == "2026-12-05T06:30:00.000Z"

    pst = timezone(timedelta(hours=-8))
    scheduled = await client.async_schedule_timeline_event(
        DEVICE_ID,
        datetime(2026, 12, 4, 22, 30, tzinfo=pst),
        [ZoneUpdate(ZoneId.ZONE_A, temp=18)],
        label="pre_nap_cooling",
    )
    assert scheduled.id == "8Kq2mX9cP4vR7tLs"
    assert fake_session.requests[1].json == {
        "device_id": DEVICE_ID,
        "at": "2026-12-04T22:30:00-08:00",
        "zones": [{"id": "zone_a", "temp": 18}],
        "label": "pre_nap_cooling",
    }

    cancelled = await client.async_cancel_timeline_events(
        DEVICE_ID, event_ids=["8Kq2mX9cP4vR7tLs", "bad_id"]
    )
    assert fake_session.requests[2].method == "DELETE"
    assert fake_session.requests[2].json == {
        "device_id": DEVICE_ID,
        "event_ids": ["8Kq2mX9cP4vR7tLs", "bad_id"],
    }
    assert cancelled[0].ok is True
    assert cancelled[1].message == "failed"

    with pytest.raises(ValueError, match="timezone offset"):
        await client.async_schedule_timeline_event(
            DEVICE_ID,
            datetime(2026, 12, 4, 22, 30),  # naive datetime
            [ZoneUpdate(ZoneId.ZONE_A, temp=18)],
        )

    # Aware UTC datetime works
    fake_session.add_response(json_data=sample_event)
    await client.async_schedule_timeline_event(
        DEVICE_ID,
        datetime(2026, 12, 5, 6, 30, tzinfo=UTC),
        [ZoneUpdate(ZoneId.ZONE_A, on=True)],
    )
    assert fake_session.requests[3].json["at"] == "2026-12-05T06:30:00+00:00"

    with pytest.raises(ValueError, match="at least one"):
        await client.async_cancel_timeline_events(DEVICE_ID, event_ids=[])
