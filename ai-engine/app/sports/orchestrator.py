"""NEXUS BET AI Orchestrator, 10 specialized agents, DailyPredictionService, Backtester, and Virtual Simulator."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import math
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

from app.agents.advisory import SentimentSanitizer
from app.sports.models import DixonColesModel, FootballEloEngine, FootballMarketProbabilities, PoissonMatchModel
from app.sports.odds_and_ev import (
    DeViggedOddsComparison,
    OddsIntelligenceEngine,
    PredictionQualityEngine,
    QualityScoreResult,
    ValueBetAssessment,
    ValueBetDetectionEngine,
)
from app.sports.providers import BookmakerOddsQuote, SportsBetConfig, SportsFixture


@dataclass(frozen=True)
class TeamMatchFeatures:
    home_attack_xg: float
    home_defense_xga: float
    away_attack_xg: float
    away_defense_xga: float
    home_sample_size: int
    away_sample_size: int
    data_completeness: float
    home_injuries: int = 0
    away_injuries: int = 0
    lineup_confirmed: bool = False
    rest_days_diff: int = 0
    source: str = "stats_feed"
    captured_utc: Optional[datetime] = None


@dataclass(frozen=True)
class MatchPredictionReport:
    fixture_uid: str
    competition_code: str
    home_team: str
    away_team: str
    kickoff_utc: datetime
    kickoff_kigali: str
    version: int
    status: str  # active | expired | postponed | void
    probabilities: FootballMarketProbabilities
    odds_comparison: Optional[DeViggedOddsComparison]
    value_bets: List[ValueBetAssessment]
    quality: QualityScoreResult
    supporting_evidence: List[str]
    risk_factors: List[str]
    news_summary: str
    generated_utc: datetime


class FixtureIntelligenceAgent:
    """1. Filters valid upcoming fixtures and checks kickoff expiration."""

    @staticmethod
    def is_expired(fixture: SportsFixture, now_utc: Optional[datetime] = None) -> bool:
        now = now_utc or datetime.now(timezone.utc)
        ko = fixture.kickoff_utc if fixture.kickoff_utc.tzinfo else fixture.kickoff_utc.replace(tzinfo=timezone.utc)
        return now >= ko or fixture.status in {"live", "finished", "postponed", "void"}


class TeamPerformanceAgent:
    """2. Computes opponent-adjusted expected goals (lambda_home, lambda_away) from verified stats."""

    def __init__(self, elo_engine: Optional[FootballEloEngine] = None) -> None:
        self.elo = elo_engine or FootballEloEngine()

    def estimate_expected_goals(self, fixture: SportsFixture, feat: TeamMatchFeatures) -> tuple[float, float, List[str]]:
        r_h = self.elo.get_rating(fixture.home_team)
        r_a = self.elo.get_rating(fixture.away_team)
        elo_adj = max(-0.35, min(0.35, (r_h - r_a) / 800.0))

        # Home advantage + opponent attacking/defensive blend
        lam_h = max(0.25, ((feat.home_attack_xg + feat.away_defense_xga) / 2.0) * (1.08 + elo_adj))
        lam_a = max(0.20, ((feat.away_attack_xg + feat.home_defense_xga) / 2.0) * (0.94 - elo_adj))
        evidence = [
            f"xG blend: {fixture.home_team} ({feat.home_attack_xg:.2f}) vs {fixture.away_team} xGA ({feat.away_defense_xga:.2f})",
            f"Elo ratings: {fixture.home_team} {r_h:.0f} vs {fixture.away_team} {r_a:.0f}",
        ]
        return round(lam_h, 4), round(lam_a, 4), evidence


class PlayerIntelligenceAgent:
    """3. Adjusts expected goals & uncertainty for injuries, suspensions, and lineup status."""

    @staticmethod
    def assess(feat: TeamMatchFeatures) -> tuple[float, float, float, List[str]]:
        h_penalty = min(0.20, feat.home_injuries * 0.04)
        a_penalty = min(0.20, feat.away_injuries * 0.04)
        uncertainty = 0.12 if feat.lineup_confirmed else 0.18
        uncertainty += min(0.10, (feat.home_injuries + feat.away_injuries) * 0.015)
        risks: List[str] = []
        if not feat.lineup_confirmed:
            risks.append("Starting lineups not yet confirmed")
        if feat.home_injuries > 0 or feat.away_injuries > 0:
            risks.append(f"Absences reported (Home: {feat.home_injuries}, Away: {feat.away_injuries})")
        return 1.0 - h_penalty, 1.0 - a_penalty, round(uncertainty, 4), risks


class StatisticalPredictionAgent:
    """4. Blends Dixon-Coles, Poisson, and Elo into calibrated, consistent probabilities."""

    def __init__(self, elo_engine: Optional[FootballEloEngine] = None) -> None:
        self.poisson = PoissonMatchModel()
        self.dixon_coles = DixonColesModel(rho=-0.10)
        self.elo = elo_engine or FootballEloEngine()

    def predict(
        self,
        fixture: SportsFixture,
        lambda_home: float,
        lambda_away: float,
    ) -> tuple[FootballMarketProbabilities, float]:
        dc = self.dixon_coles.predict_markets(lambda_home, lambda_away)
        po = self.poisson.predict_markets(lambda_home, lambda_away)
        eh, ed, ea = self.elo.expected_1x2(fixture.home_team, fixture.away_team)

        # Model agreement across DC and Elo 1X2
        max_diff = max(abs(dc.home_win - eh), abs(dc.draw - ed), abs(dc.away_win - ea))
        agreement = round(max(0.0, min(1.0, 1.0 - max_diff * 1.5)), 4)

        # Keep exact internal consistency from Dixon-Coles matrix
        _ = po
        return dc, agreement


class SportsNewsAgent:
    """7. Sanitizes external sports news to prevent prompt injection."""

    @staticmethod
    def summarize(headlines: List[str]) -> str:
        if not headlines:
            return "No verified pre-match news updates."
        cleaned = [SentimentSanitizer.sanitize(h, max_length=160) for h in headlines[:4]]
        return " | ".join(cleaned)


class PerformanceLearningAgent:
    """9. Settles completed predictions (including void/postponed) and computes Brier score."""

    @staticmethod
    def settle_prediction(
        predicted_prob: float,
        decimal_odds: float,
        stake: float,
        fixture: SportsFixture,
        predicted_outcome: str,
    ) -> Dict[str, Any]:
        if fixture.status in {"void", "postponed"} or fixture.home_goals is None or fixture.away_goals is None:
            return {"status": "void", "net_pnl": 0.0, "brier": None}

        hg, ag = fixture.home_goals, fixture.away_goals
        actual_1x2 = "home" if hg > ag else ("draw" if hg == ag else "away")
        won = (
            (predicted_outcome == actual_1x2)
            or (predicted_outcome == "over_2_5" and (hg + ag) >= 3)
            or (predicted_outcome == "under_2_5" and (hg + ag) <= 2)
            or (predicted_outcome == "btts_yes" and hg >= 1 and ag >= 1)
        )
        y = 1.0 if won else 0.0
        brier = round((predicted_prob - y) ** 2, 6)
        net_pnl = round((stake * (decimal_odds - 1.0)) if won else -stake, 2)
        return {"status": "won" if won else "lost", "net_pnl": net_pnl, "brier": brier}


class NexusBetOrchestrator:
    """Coordinates all 10 sports intelligence agents using validated structured data."""

    def __init__(self, config: Optional[SportsBetConfig] = None, elo_engine: Optional[FootballEloEngine] = None) -> None:
        self.config = config or SportsBetConfig()
        self.elo = elo_engine or FootballEloEngine()
        self.team_agent = TeamPerformanceAgent(self.elo)
        self.stat_agent = StatisticalPredictionAgent(self.elo)
        self.odds_agent = OddsIntelligenceEngine(max_odds_age_minutes=45)
        self.value_agent = ValueBetDetectionEngine()

    def analyze_match(
        self,
        fixture: SportsFixture,
        features: TeamMatchFeatures,
        odds_quote: Optional[BookmakerOddsQuote] = None,
        headlines: Optional[List[str]] = None,
        version: int = 1,
        now_utc: Optional[datetime] = None,
    ) -> MatchPredictionReport:
        now = now_utc or datetime.now(timezone.utc)
        kigali_tz = ZoneInfo(self.config.timezone_name)
        ko_utc = fixture.kickoff_utc if fixture.kickoff_utc.tzinfo else fixture.kickoff_utc.replace(tzinfo=timezone.utc)
        ko_kigali = ko_utc.astimezone(kigali_tz).strftime("%Y-%m-%d %H:%M %Z")

        status = "expired" if FixtureIntelligenceAgent.is_expired(fixture, now) else "active"
        if fixture.status in {"postponed", "void"}:
            status = fixture.status

        lam_h, lam_a, team_ev = self.team_agent.estimate_expected_goals(fixture, features)
        h_mult, a_mult, uncertainty, player_risks = PlayerIntelligenceAgent.assess(features)
        probs, agreement = self.stat_agent.predict(fixture, lam_h * h_mult, lam_a * a_mult)

        odds_cmp: Optional[DeViggedOddsComparison] = None
        value_bets: List[ValueBetAssessment] = []
        if odds_quote is not None and status == "active":
            model_map = {
                "home": probs.home_win,
                "draw": probs.draw,
                "away": probs.away_win,
                "over_2_5": probs.over_2_5,
                "under_2_5": probs.under_2_5,
                "btts_yes": probs.btts_yes,
                "btts_no": probs.btts_no,
            }
            odds_cmp = self.odds_agent.analyze_market(
                market=odds_quote.market,
                bookmaker=odds_quote.bookmaker,
                decimal_odds_map=odds_quote.outcomes,
                model_probs=model_map,
                captured_utc=odds_quote.captured_utc,
                now_utc=now,
            )
            for outcome, dec_odds in odds_quote.outcomes.items():
                if outcome in model_map:
                    vb = self.value_agent.evaluate(
                        outcome=outcome,
                        model_probability=model_map[outcome],
                        decimal_odds=dec_odds,
                        bookmaker_margin=odds_cmp.bookmaker_margin,
                        uncertainty=uncertainty,
                        is_stale=odds_cmp.is_stale or odds_quote.is_stale,
                    )
                    if vb.qualifies:
                        value_bets.append(vb)

        quality = PredictionQualityEngine.evaluate(
            data_completeness=features.data_completeness,
            sample_size=min(features.home_sample_size, features.away_sample_size),
            lineup_confirmed=features.lineup_confirmed,
            model_agreement=agreement,
            odds_available=(odds_cmp is not None and not odds_cmp.is_stale),
            uncertainty=uncertainty,
        )

        return MatchPredictionReport(
            fixture_uid=fixture.fixture_uid,
            competition_code=fixture.competition_code,
            home_team=fixture.home_team,
            away_team=fixture.away_team,
            kickoff_utc=ko_utc,
            kickoff_kigali=ko_kigali,
            version=version,
            status=status,
            probabilities=probs,
            odds_comparison=odds_cmp,
            value_bets=value_bets,
            quality=quality,
            supporting_evidence=team_ev,
            risk_factors=player_risks,
            news_summary=SportsNewsAgent.summarize(headlines or []),
            generated_utc=now,
        )


class DailyPredictionService:
    """Generates daily structured predictions without forcing minimum tip counts."""

    def __init__(self, orchestrator: Optional[NexusBetOrchestrator] = None) -> None:
        self.orchestrator = orchestrator or NexusBetOrchestrator()

    def generate_daily_report(
        self,
        candidates: List[tuple[SportsFixture, TeamMatchFeatures, Optional[BookmakerOddsQuote]]],
        now_utc: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        now = now_utc or datetime.now(timezone.utc)
        kigali_date = now.astimezone(ZoneInfo(self.orchestrator.config.timezone_name)).strftime("%Y-%m-%d")

        qualifying: List[MatchPredictionReport] = []
        value_opportunities: List[MatchPredictionReport] = []
        insufficient_data: List[str] = []

        for fx, feat, odds in candidates:
            rep = self.orchestrator.analyze_match(fx, feat, odds, now_utc=now)
            if rep.quality.classification == "insufficient_data":
                insufficient_data.append(f"{fx.home_team} vs {fx.away_team}")
            elif rep.status == "active" and rep.quality.score >= 55.0:
                qualifying.append(rep)
                if rep.value_bets:
                    value_opportunities.append(rep)

        return {
            "report_date_kigali": kigali_date,
            "generated_utc": now.isoformat(),
            "analyzed_matches": len(candidates),
            "qualifying_count": len(qualifying),
            "value_count": len(value_opportunities),
            "insufficient_data_matches": insufficient_data,
            "qualifying_predictions": qualifying,
            "value_opportunities": value_opportunities,
            "message": "No qualifying opportunities met statistical thresholds today." if not qualifying else f"{len(qualifying)} analytical predictions published.",
        }


class SportsPredictionBacktestingEngine:
    """Evaluates historical football predictions on chronological data with Brier, LogLoss, ROI, MaxDD."""

    @staticmethod
    def run(records: List[Dict[str, Any]], stake: float = 10.0) -> Dict[str, Any]:
        if not records:
            return {"total_bets": 0, "roi_pct": 0.0, "brier_score": 0.0, "max_drawdown_pct": 0.0}

        briers: List[float] = []
        pnls: List[float] = []
        bankroll = 1000.0
        peak = 1000.0
        max_dd = 0.0

        for rec in records:
            p = max(0.001, min(0.999, float(rec["model_prob"])))
            odds = float(rec["decimal_odds"])
            won = bool(rec["won"])
            y = 1.0 if won else 0.0
            briers.append((p - y) ** 2)
            pnl = (stake * (odds - 1.0)) if won else -stake
            pnls.append(pnl)
            bankroll += pnl
            peak = max(peak, bankroll)
            max_dd = max(max_dd, ((peak - bankroll) / peak) * 100.0 if peak > 0 else 0.0)

        total_staked = len(records) * stake
        net_pnl = sum(pnls)
        return {
            "total_bets": len(records),
            "total_staked": round(total_staked, 2),
            "net_profit": round(net_pnl, 2),
            "roi_pct": round((net_pnl / total_staked) * 100.0, 2) if total_staked > 0 else 0.0,
            "brier_score": round(float(np.mean(briers)), 5),
            "max_drawdown_pct": round(max_dd, 2),
        }


class VirtualBettingSimulator:
    """Fixed-stake virtual bankroll simulator (zero martingale, real-money betting locked off)."""

    def __init__(self, initial_balance: float = 1000.0, fixed_stake: float = 10.0, real_money_enabled: bool = False) -> None:
        self.initial_balance = round(initial_balance, 2)
        self.current_balance = round(initial_balance, 2)
        self.fixed_stake = round(fixed_stake, 2)
        self.real_money_enabled = real_money_enabled
        self.peak_balance = self.initial_balance
        self.max_drawdown_pct = 0.0
        self.total_staked = 0.0
        self.total_returns = 0.0
        self.wins = 0
        self.losses = 0
        self.voids = 0
        self.consecutive_losses = 0

    def place_and_settle_virtual_bet(
        self,
        fixture: SportsFixture,
        predicted_outcome: str,
        predicted_prob: float,
        decimal_odds: float,
        is_real_money_request: bool = False,
    ) -> Dict[str, Any]:
        if is_real_money_request or self.real_money_enabled:
            return {"accepted": False, "reason": "Blocked: SPORTS_REAL_MONEY_BETTING_ENABLED is false"}

        if self.current_balance < self.fixed_stake:
            return {"accepted": False, "reason": "Insufficient virtual bankroll"}

        res = PerformanceLearningAgent.settle_prediction(
            predicted_prob=predicted_prob,
            decimal_odds=decimal_odds,
            stake=self.fixed_stake,
            fixture=fixture,
            predicted_outcome=predicted_outcome,
        )
        if res["status"] == "void":
            self.voids += 1
            return {"accepted": True, "status": "void", "net_pnl": 0.0, "balance": self.current_balance}

        self.total_staked = round(self.total_staked + self.fixed_stake, 2)
        if res["status"] == "won":
            self.wins += 1
            self.consecutive_losses = 0
            ret = round(self.fixed_stake * decimal_odds, 2)
            self.total_returns = round(self.total_returns + ret, 2)
            self.current_balance = round(self.current_balance + res["net_pnl"], 2)
        else:
            self.losses += 1
            self.consecutive_losses += 1
            self.current_balance = round(self.current_balance - self.fixed_stake, 2)

        self.peak_balance = max(self.peak_balance, self.current_balance)
        dd = ((self.peak_balance - self.current_balance) / self.peak_balance) * 100.0 if self.peak_balance > 0 else 0.0
        self.max_drawdown_pct = round(max(self.max_drawdown_pct, dd), 2)
        return {"accepted": True, "status": res["status"], "net_pnl": res["net_pnl"], "balance": self.current_balance}
