from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from zoneinfo import ZoneInfo


class ForexSession(str, Enum):
    SYDNEY = "sydney"
    TOKYO = "tokyo"
    LONDON = "london"
    NEW_YORK = "new_york"
    LONDON_NY_OVERLAP = "london_ny_overlap"
    ASIAN = "asian"
    ROLLOVER = "rollover"
    WEEKEND_CLOSED = "weekend_closed"


@dataclass(frozen=True)
class SessionStatus:
    active_sessions: list[ForexSession]
    primary_session: ForexSession
    market_open: bool
    is_rollover: bool
    reason: str


class ForexSessionEngine:
    """Daylight-saving-aware Forex session intelligence using IANA timezones."""

    _TZ_SYDNEY = ZoneInfo("Australia/Sydney")
    _TZ_TOKYO = ZoneInfo("Asia/Tokyo")
    _TZ_LONDON = ZoneInfo("Europe/London")
    _TZ_NY = ZoneInfo("America/New_York")

    def evaluate(self, now_utc: datetime | None = None) -> SessionStatus:
        ref = now_utc or datetime.now(timezone.utc)
        if ref.tzinfo is None:
            ref = ref.replace(tzinfo=timezone.utc)

        ny = ref.astimezone(self._TZ_NY)
        lon = ref.astimezone(self._TZ_LONDON)
        tok = ref.astimezone(self._TZ_TOKYO)
        syd = ref.astimezone(self._TZ_SYDNEY)

        # Forex week: Sun 17:00 NY -> Fri 17:00 NY
        ny_wd = ny.weekday()  # Mon=0 .. Sun=6
        if ny_wd == 5 or (ny_wd == 4 and ny.hour >= 17) or (ny_wd == 6 and ny.hour < 17):
            return SessionStatus([ForexSession.WEEKEND_CLOSED], ForexSession.WEEKEND_CLOSED, False, False, "Forex market closed for weekend.")

        # Rollover window: 17:00 - 17:15 NY time
        is_rollover = ny.hour == 17 and ny.minute < 15
        if is_rollover:
            return SessionStatus([ForexSession.ROLLOVER], ForexSession.ROLLOVER, True, True, "Daily broker rollover spread-widening window.")

        active: list[ForexSession] = []
        if 8 <= syd.hour < 17:
            active.append(ForexSession.SYDNEY)
        if 9 <= tok.hour < 18:
            active.append(ForexSession.TOKYO)
        if 8 <= lon.hour < 17:
            active.append(ForexSession.LONDON)
        if 8 <= ny.hour < 17:
            active.append(ForexSession.NEW_YORK)

        if ForexSession.LONDON in active and ForexSession.NEW_YORK in active:
            primary = ForexSession.LONDON_NY_OVERLAP
        elif ForexSession.LONDON in active:
            primary = ForexSession.LONDON
        elif ForexSession.NEW_YORK in active:
            primary = ForexSession.NEW_YORK
        elif ForexSession.TOKYO in active or ForexSession.SYDNEY in active:
            primary = ForexSession.ASIAN
        else:
            primary = ForexSession.SYDNEY

        return SessionStatus(active or [primary], primary, True, False, f"Active session: {primary.value}")


@dataclass(frozen=True)
class EconomicEvent:
    event_name: str
    currency: str
    scheduled_utc: datetime
    published_utc: datetime | None
    importance: str  # high, medium, low
    expected_value: float | None = None
    previous_value: float | None = None
    actual_value: float | None = None


@dataclass(frozen=True)
class EconomicRiskCheck:
    allowed: bool
    reason: str
    blocking_event: str | None = None


class EconomicIntelligenceEngine:
    """Tracks macro releases, enforces anti-lookahead publication checks, and applies news blackout windows."""

    def __init__(self, pre_minutes: int = 30, post_minutes: int = 30, max_calendar_age_hours: int = 24) -> None:
        self.pre_minutes = pre_minutes
        self.post_minutes = post_minutes
        self.max_calendar_age_hours = max_calendar_age_hours

    def check_entry_allowed(
        self,
        symbol: str,
        events: list[EconomicEvent],
        now_utc: datetime | None = None,
        last_calendar_sync_utc: datetime | None = None,
    ) -> EconomicRiskCheck:
        now = now_utc or datetime.now(timezone.utc)
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)

        if last_calendar_sync_utc is not None:
            sync_ts = last_calendar_sync_utc.replace(tzinfo=timezone.utc) if last_calendar_sync_utc.tzinfo is None else last_calendar_sync_utc
            if (now - sync_ts) > timedelta(hours=self.max_calendar_age_hours):
                return EconomicRiskCheck(False, "Economic calendar data is stale; calendar-dependent entries suspended.")

        parts = symbol.replace("-", "/").split("/")
        currencies = set(parts)

        for ev in events:
            if ev.importance.lower() != "high" or ev.currency not in currencies:
                continue
            sched = ev.scheduled_utc.replace(tzinfo=timezone.utc) if ev.scheduled_utc.tzinfo is None else ev.scheduled_utc
            if (sched - timedelta(minutes=self.pre_minutes)) <= now <= (sched + timedelta(minutes=self.post_minutes)):
                return EconomicRiskCheck(
                    False,
                    f"Blocked by high-impact news window ({ev.currency}: {ev.event_name}).",
                    blocking_event=ev.event_name,
                )

        return EconomicRiskCheck(True, "No high-impact economic blackout active.")

    @staticmethod
    def filter_published_events(events: list[EconomicEvent], decision_ts_utc: datetime) -> list[EconomicEvent]:
        """Anti-lookahead guard: backtests may only read actual values published on or before decision_ts_utc."""
        ref = decision_ts_utc.replace(tzinfo=timezone.utc) if decision_ts_utc.tzinfo is None else decision_ts_utc
        visible: list[EconomicEvent] = []
        for ev in events:
            if ev.published_utc is None:
                continue
            pub = ev.published_utc.replace(tzinfo=timezone.utc) if ev.published_utc.tzinfo is None else ev.published_utc
            if pub <= ref:
                visible.append(ev)
        return visible
