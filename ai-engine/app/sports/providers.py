"""Sports data provider interfaces, competition registry, and configuration."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class SportsBetConfig(BaseModel):
    """Section 27 configuration with real-money betting strictly disabled."""

    enabled: bool = True
    sports_prediction_enabled: bool = True
    football_enabled: bool = True
    basketball_enabled: bool = False
    tennis_enabled: bool = False
    auto_analysis_enabled: bool = True
    daily_report_enabled: bool = True
    timezone_name: str = "Africa/Kigali"
    daily_report_time: str = "06:30"
    odds_refresh_minutes: int = 30
    model_auto_evaluation: bool = True
    model_auto_deployment: bool = False
    virtual_betting_enabled: bool = True
    real_money_betting_enabled: bool = False
    sports_data_api_key: str = ""
    sports_odds_api_key: str = ""
    telegram_notifications_enabled: bool = False
    daily_llm_budget_usd: float = 1.50


SUPPORTED_FOOTBALL_COMPETITIONS: tuple[dict[str, Any], ...] = (
    {"code": "EPL", "name": "English Premier League", "country": "England", "tier": 1, "enabled": True},
    {"code": "UCL", "name": "UEFA Champions League", "country": "Europe", "tier": 1, "enabled": True},
    {"code": "UEL", "name": "UEFA Europa League", "country": "Europe", "tier": 1, "enabled": True},
    {"code": "PD", "name": "Spanish La Liga", "country": "Spain", "tier": 1, "enabled": True},
    {"code": "BL1", "name": "German Bundesliga", "country": "Germany", "tier": 1, "enabled": True},
    {"code": "SA", "name": "Italian Serie A", "country": "Italy", "tier": 1, "enabled": True},
    {"code": "FL1", "name": "French Ligue 1", "country": "France", "tier": 1, "enabled": True},
    {"code": "PPL", "name": "Portuguese Primeira Liga", "country": "Portugal", "tier": 1, "enabled": True},
    {"code": "DED", "name": "Dutch Eredivisie", "country": "Netherlands", "tier": 1, "enabled": True},
    {"code": "BPL", "name": "Belgian Pro League", "country": "Belgium", "tier": 1, "enabled": True},
    {"code": "ELC", "name": "English Championship", "country": "England", "tier": 2, "enabled": True},
    {"code": "WC", "name": "FIFA World Cup", "country": "International", "tier": 1, "enabled": True},
    {"code": "AFCON", "name": "Africa Cup of Nations", "country": "Africa", "tier": 1, "enabled": True},
    {"code": "CAFCL", "name": "CAF Champions League", "country": "Africa", "tier": 1, "enabled": True},
    {"code": "RPL", "name": "Rwanda Premier League", "country": "Rwanda", "tier": 1, "enabled": True},
)


@dataclass(frozen=True)
class SportsFixture:
    fixture_uid: str
    sport: str
    competition_code: str
    home_team: str
    away_team: str
    kickoff_utc: datetime
    status: str = "scheduled"  # scheduled | live | finished | postponed | void
    home_goals: Optional[int] = None
    away_goals: Optional[int] = None
    source: str = "unknown"


@dataclass(frozen=True)
class BookmakerOddsQuote:
    fixture_uid: str
    bookmaker: str
    market: str  # 1x2 | over_under_2_5 | btts | double_chance | asian_handicap
    outcomes: Dict[str, float]  # e.g. {"home": 1.90, "draw": 3.50, "away": 4.20}
    captured_utc: datetime
    is_stale: bool = False


class SportsDataProviderInterface(ABC):
    """Replaceable sports data & odds provider contract (never fabricates missing data)."""

    name: str = "base"

    @abstractmethod
    def fetch_upcoming_fixtures(self, competition_code: str) -> List[SportsFixture]: ...

    @abstractmethod
    def fetch_historical_results(self, competition_code: str, limit: int = 200) -> List[SportsFixture]: ...

    @abstractmethod
    def fetch_odds(self, fixture_uid: str) -> List[BookmakerOddsQuote]: ...


class FootballDataOrgProvider(SportsDataProviderInterface):
    """football-data.org REST v4 adapter (free tier: 10 req/min, major European leagues)."""

    name = "football_data_org"

    def __init__(self, api_key: str = "") -> None:
        self.api_key = api_key
        self.rate_limit_per_min = 10

    def fetch_upcoming_fixtures(self, competition_code: str) -> List[SportsFixture]:
        if not self.api_key:
            return []
        import httpx

        r = httpx.get(
            f"https://api.football-data.org/v4/competitions/{competition_code}/matches?status=SCHEDULED",
            headers={"X-Auth-Token": self.api_key},
            timeout=10.0,
        )
        if r.status_code == 429 or r.status_code >= 400:
            return []
        out: List[SportsFixture] = []
        for m in r.json().get("matches", []):
            out.append(
                SportsFixture(
                    fixture_uid=f"fd-{m['id']}",
                    sport="football",
                    competition_code=competition_code,
                    home_team=m["homeTeam"]["name"],
                    away_team=m["awayTeam"]["name"],
                    kickoff_utc=datetime.fromisoformat(m["utcDate"].replace("Z", "+00:00")),
                    status="scheduled",
                    source=self.name,
                )
            )
        return out

    def fetch_historical_results(self, competition_code: str, limit: int = 200) -> List[SportsFixture]:
        return []

    def fetch_odds(self, fixture_uid: str) -> List[BookmakerOddsQuote]:
        return []


class ApiFootballProvider(SportsDataProviderInterface):
    """API-Football v3 adapter (100 req/day free tier; broad coverage incl. CAF/Rwanda)."""

    name = "api_football"

    def __init__(self, api_key: str = "") -> None:
        self.api_key = api_key

    def fetch_upcoming_fixtures(self, competition_code: str) -> List[SportsFixture]:
        return []

    def fetch_historical_results(self, competition_code: str, limit: int = 200) -> List[SportsFixture]:
        return []

    def fetch_odds(self, fixture_uid: str) -> List[BookmakerOddsQuote]:
        return []


class TheOddsApiProvider(SportsDataProviderInterface):
    """The Odds API v4 adapter (500 credits/mo free tier; decimal bookmaker odds)."""

    name = "the_odds_api"

    def __init__(self, api_key: str = "") -> None:
        self.api_key = api_key

    def fetch_upcoming_fixtures(self, competition_code: str) -> List[SportsFixture]:
        return []

    def fetch_historical_results(self, competition_code: str, limit: int = 200) -> List[SportsFixture]:
        return []

    def fetch_odds(self, fixture_uid: str) -> List[BookmakerOddsQuote]:
        return []
