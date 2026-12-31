"""Data models and enums for the Orion Sleep API.

Models mirror Orion Sleep REST API field names and Celsius units directly.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from mashumaro import DataClassDictMixin, field_options
from mashumaro.config import BaseConfig


class _BaseModel(DataClassDictMixin):
    class Config(BaseConfig):
        omit_none = True
        serialize_by_alias = True


class ZoneId(StrEnum):
    ZONE_A = "zone_a"
    ZONE_B = "zone_b"


class ThermalReliefType(StrEnum):
    HEAT = "heat"
    COOL = "cool"


class PushAwayBehavior(StrEnum):
    ONLY_AWAY = "only_away"
    SWITCH_ZONE_FIRST = "switch_zone_first"


class DayOfWeek(StrEnum):
    MONDAY = "monday"
    TUESDAY = "tuesday"
    WEDNESDAY = "wednesday"
    THURSDAY = "thursday"
    FRIDAY = "friday"
    SATURDAY = "saturday"
    SUNDAY = "sunday"


class SchedulePhaseName(StrEnum):
    BEDTIME = "bedtime"
    NIGHT = "night"
    DAWN = "dawn"
    ALARM = "alarm"


class ShapeAnchor(StrEnum):
    START = "start"
    END = "end"


class InsightsGranularity(StrEnum):
    DAY = "day"
    WEEK = "week"
    MONTH = "month"


class SessionRating(StrEnum):
    GOOD = "good"
    BAD = "bad"


class IntelligenceAction(StrEnum):
    SEEN = "seen"
    UNDO = "undo"
    ACCEPT = "accept"
    REJECT = "reject"


# ---------------------------------------------------------------------------
# Devices
# ---------------------------------------------------------------------------


@dataclass(slots=True, frozen=True)
class UserRef(_BaseModel):
    id: str


@dataclass(slots=True, frozen=True)
class TemperatureRange(_BaseModel):
    min: float
    max: float


@dataclass(slots=True, frozen=True)
class DevicePermissions(_BaseModel):
    role: str
    can: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True, frozen=True)
class DeviceZone(_BaseModel):
    id: str
    user: UserRef | None = None


@dataclass(slots=True, frozen=True)
class Device(_BaseModel):
    id: str
    serial_number: str
    name: str | None
    zones: list[DeviceZone]
    temperature_range: TemperatureRange
    permissions: DevicePermissions


@dataclass(slots=True, frozen=True)
class SharedUser(_BaseModel):
    user: UserRef
    is_away: bool


@dataclass(slots=True, frozen=True)
class DevicesResponse(_BaseModel):
    devices: list[Device]
    shared_with: list[SharedUser]
    user_id: str


@dataclass(slots=True, frozen=True)
class ThermalReliefState(_BaseModel):
    type: str
    end_time: int | None = None


@dataclass(slots=True, frozen=True)
class ZoneState(_BaseModel):
    id: str
    temp: float | None = None
    on: bool | None = None
    thermal_relief: ThermalReliefState | None = None


@dataclass(slots=True, frozen=True)
class ZoneMeasuredStatus(_BaseModel):
    id: str
    temp: float | None = None


@dataclass(slots=True, frozen=True)
class DeviceStatus(_BaseModel):
    online: bool | None = None
    zones: list[ZoneMeasuredStatus] = field(default_factory=list)


@dataclass(slots=True, frozen=True)
class DeviceState(_BaseModel):
    serial_number: str
    zones: list[ZoneState]
    led_brightness: float | None = None
    quiet_mode: bool | None = None
    water_fill: str | None = None
    status: DeviceStatus | None = None


@dataclass(slots=True, frozen=True)
class ZoneUpdate(_BaseModel):
    id: str | ZoneId
    temp: float | None = None
    on: bool | None = None

    def __post_init__(self) -> None:
        if self.temp is None and self.on is None:
            raise ValueError("ZoneUpdate requires at least one of 'temp' or 'on'")


@dataclass(slots=True, frozen=True)
class ZonesUpdateResponse(_BaseModel):
    success: bool
    zones: list[ZoneState]


@dataclass(slots=True, frozen=True)
class DeviceSettingsResponse(_BaseModel):
    success: bool
    led_brightness: float | None = None
    quiet_mode: bool | None = None


# ---------------------------------------------------------------------------
# Sleep configuration
# ---------------------------------------------------------------------------


@dataclass(slots=True, frozen=True)
class AwayConfiguration(_BaseModel):
    is_away: bool = False
    returns_at: str | None = None
    return_device_id: str | None = None


@dataclass(slots=True, frozen=True)
class SleepConfiguration(_BaseModel):
    away: AwayConfiguration | None = None
    zone_split_mode: str | None = None
    temperature: Any = None


@dataclass(slots=True, frozen=True)
class SplitZonesResponse(_BaseModel):
    success: bool
    anonymousUserId: str  # noqa: N815  # Exact API field name


# ---------------------------------------------------------------------------
# Schedules
# ---------------------------------------------------------------------------


@dataclass(slots=True, frozen=True)
class SchedulePhase(_BaseModel):
    phase: str
    time: str | None = None
    temp_c: float | None = None


@dataclass(slots=True, frozen=True)
class WeeklyScheduleDay(_BaseModel):
    day: str
    enabled: bool
    alarm_enabled: bool
    phases: list[SchedulePhase]


@dataclass(slots=True, frozen=True)
class NightSchedule(_BaseModel):
    sleep_day: str
    enabled: bool
    alarm_enabled: bool
    phases: list[SchedulePhase]


@dataclass(slots=True, frozen=True)
class UserSleepSchedule(_BaseModel):
    user_id: str
    timezone: str
    today: str
    week: list[WeeklyScheduleDay]
    nights: list[NightSchedule]


@dataclass(slots=True, frozen=True)
class ShapePoint(_BaseModel):
    from_: str | ShapeAnchor = field(metadata=field_options(alias="from"))
    minutes: int
    delta_c: float


@dataclass(slots=True, frozen=True)
class SchedulePhaseUpdate(_BaseModel):
    phase: str | SchedulePhaseName
    time: str | None = None
    temp_c: float | None = None
    remove: bool | None = None
    shape: list[ShapePoint] | None = None


@dataclass(slots=True, frozen=True)
class WeeklyScheduleDayUpdate(_BaseModel):
    day: str | DayOfWeek
    enabled: bool | None = None
    alarm_enabled: bool | None = None
    phases: list[SchedulePhaseUpdate] | None = None


# ---------------------------------------------------------------------------
# Insights & Sleep Sessions
# ---------------------------------------------------------------------------


@dataclass(slots=True, frozen=True)
class InsightsRange(_BaseModel):
    start_date: str | None = None
    end_date: str | None = None
    count: int = 0


@dataclass(slots=True, frozen=True)
class PeriodOverview(_BaseModel):
    score: float | None = None
    rating: str | None = None


@dataclass(slots=True, frozen=True)
class SleepSessionSummary(_BaseModel):
    session_id: str
    zone_id: str | None = None
    is_in_progress: bool | None = None
    start_time: str | None = None
    end_time: str | None = None
    user_rating: str | None = None


@dataclass(slots=True, frozen=True)
class InsightsPeriod(_BaseModel):
    period_key: str = ""
    granularity: str = ""
    start_date: str | None = None
    end_date: str | None = None
    overview: PeriodOverview | None = None
    days_with_data: int | None = None
    metrics: dict[str, Any] = field(default_factory=dict)
    sessions: list[SleepSessionSummary] = field(default_factory=list)


@dataclass(slots=True, frozen=True)
class InsightsGranularityData(_BaseModel):
    range: InsightsRange = field(default_factory=InsightsRange)
    data: dict[str, InsightsPeriod] = field(default_factory=dict)
    overview: dict[str, PeriodOverview] = field(default_factory=dict)


@dataclass(slots=True, frozen=True)
class InsightsResponse(_BaseModel):
    user_id: str
    timezone: str
    granularities: dict[str, InsightsGranularityData] = field(default_factory=dict)


@dataclass(slots=True, frozen=True)
class SessionRatingResult(_BaseModel):
    session_id: str
    ok: bool
    status: str


# ---------------------------------------------------------------------------
# Orion Intelligence
# ---------------------------------------------------------------------------


@dataclass(slots=True, frozen=True)
class IntelligenceChange(_BaseModel):
    id: str
    decision_id: str
    phase: str | None
    status: str
    actions: list[str] = field(default_factory=list)


@dataclass(slots=True, frozen=True)
class IntelligenceChangesResponse(_BaseModel):
    changes: list[IntelligenceChange]
    next: str | None = None


@dataclass(slots=True, frozen=True)
class IntelligenceActionResult(_BaseModel):
    change_id: str
    decision_id: str
    ok: bool
    status: str


# ---------------------------------------------------------------------------
# Timeline Events
# ---------------------------------------------------------------------------


@dataclass(slots=True, frozen=True)
class TimelineEventZone(_BaseModel):
    id: str
    temp: float | None = None
    on: bool | None = None


@dataclass(slots=True, frozen=True)
class TimelineEvent(_BaseModel):
    id: str
    scheduledTime: str  # noqa: N815  # Exact API field name
    status: str
    zones: list[TimelineEventZone]
    label: str | None = None


@dataclass(slots=True, frozen=True)
class CancelTimelineEventResult(_BaseModel):
    event_id: str
    ok: bool
    status: str
    message: str | None = None
