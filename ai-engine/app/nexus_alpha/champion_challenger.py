"""Champion-vs-Challenger shadow evaluator and Daily Profitability Recommendation Engine."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List


@dataclass(frozen=True)
class StrategyPerformanceSnapshot:
    strategy_name: str
    role: str  # "champion" or "challenger_shadow"
    trades: int
    net_profit_usd: float
    profit_factor: float
    sharpe_ratio: float
    max_drawdown_pct: float
    total_costs_usd: float


@dataclass(frozen=True)
class PromotionDecision:
    promote_challenger: bool
    champion_name: str
    challenger_name: str
    reason: str


@dataclass(frozen=True)
class DailyRecommendation:
    category: str  # strategy | timing | cost | risk | calibration
    priority: str  # high | medium | low
    title: str
    evidence: str
    proposed_action: str
    auto_apply_allowed: bool = False


class ChampionChallengerEngine:
    """Evaluates shadow challengers against the active champion without risking paper capital."""

    def __init__(
        self,
        min_challenger_trades: int = 10,
        max_allowed_drawdown_pct: float = 8.0,
    ) -> None:
        self.min_challenger_trades = min_challenger_trades
        self.max_allowed_drawdown_pct = max_allowed_drawdown_pct

    def evaluate(
        self,
        champion: StrategyPerformanceSnapshot,
        challenger: StrategyPerformanceSnapshot,
    ) -> PromotionDecision:
        if challenger.trades < self.min_challenger_trades:
            return PromotionDecision(
                False,
                champion.strategy_name,
                challenger.strategy_name,
                f"Insufficient challenger shadow trades ({challenger.trades} < {self.min_challenger_trades})",
            )
        if challenger.max_drawdown_pct > self.max_allowed_drawdown_pct:
            return PromotionDecision(
                False,
                champion.strategy_name,
                challenger.strategy_name,
                f"Challenger drawdown {challenger.max_drawdown_pct:.2f}% exceeds {self.max_allowed_drawdown_pct:.2f}% cap",
            )
        if challenger.net_profit_usd <= champion.net_profit_usd or challenger.sharpe_ratio <= champion.sharpe_ratio:
            return PromotionDecision(
                False,
                champion.strategy_name,
                challenger.strategy_name,
                "Challenger did not outperform champion on both net profit and Sharpe ratio",
            )
        if challenger.max_drawdown_pct > champion.max_drawdown_pct * 1.25 and champion.max_drawdown_pct > 0:
            return PromotionDecision(
                False,
                champion.strategy_name,
                challenger.strategy_name,
                "Challenger increased drawdown >25% relative to champion",
            )
        return PromotionDecision(
            True,
            champion.strategy_name,
            challenger.strategy_name,
            f"Challenger {challenger.strategy_name} outperformed {champion.strategy_name} OOS without excess drawdown (requires admin approval)",
        )


class DailyRecommendationEngine:
    """Generates daily evidence-based profitability recommendations (never auto-increases risk)."""

    @staticmethod
    def generate(
        snapshots: List[StrategyPerformanceSnapshot],
        rejected_counts: Dict[str, int],
        shadow_missed_net_usd: float = 0.0,
    ) -> List[DailyRecommendation]:
        recs: List[DailyRecommendation] = []
        for snap in snapshots:
            if snap.trades >= 10 and snap.net_profit_usd < 0 and snap.total_costs_usd > abs(snap.net_profit_usd) * 0.4:
                recs.append(
                    DailyRecommendation(
                        category="cost",
                        priority="high",
                        title=f"Reduce turnover on {snap.strategy_name}",
                        evidence=f"{snap.trades} trades incurred ${snap.total_costs_usd:.2f} costs with ${snap.net_profit_usd:.2f} net PnL",
                        proposed_action=f"Keep {snap.strategy_name} in research/shadow mode or require >=2.0R targets",
                        auto_apply_allowed=False,
                    )
                )
            elif snap.trades >= 8 and snap.net_profit_usd > 0 and snap.sharpe_ratio >= 1.0:
                recs.append(
                    DailyRecommendation(
                        category="strategy",
                        priority="medium",
                        title=f"Maintain {snap.strategy_name} as validated champion",
                        evidence=f"Net ${snap.net_profit_usd:.2f}, PF={snap.profit_factor:.2f}, Sharpe={snap.sharpe_ratio:.2f}, DD={snap.max_drawdown_pct:.2f}%",
                        proposed_action="Continue controlled paper trading under 0.25% risk/trade",
                        auto_apply_allowed=False,
                    )
                )

        if rejected_counts.get("opportunity_score", 0) > 10 and shadow_missed_net_usd > 5.0:
            recs.append(
                DailyRecommendation(
                    category="calibration",
                    priority="medium",
                    title="Review opportunity score normalization",
                    evidence=f"{rejected_counts['opportunity_score']} rejected setups generated ${shadow_missed_net_usd:.2f} hypothetical shadow net",
                    proposed_action="Evaluate risk-adjusted R-multiple normalization in walk-forward test",
                    auto_apply_allowed=False,
                )
            )

        if not recs:
            recs.append(
                DailyRecommendation(
                    category="risk",
                    priority="low",
                    title="Hold defensive posture",
                    evidence="No material anomalies or validated promotion candidates detected today",
                    proposed_action="Continue collecting paper and shadow observations",
                    auto_apply_allowed=False,
                )
            )
        return recs
