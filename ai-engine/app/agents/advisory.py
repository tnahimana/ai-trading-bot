import re
from dataclasses import dataclass
from decimal import Decimal

from app.strategies.base import StrategyDecision


@dataclass(frozen=True)
class AgentReport:
    agent_name: str
    summary: str
    advisory_only: bool = True


class SentimentSanitizer:
    """Treats external news/sentiment text as untrusted data and strips prompt-injection patterns."""

    _INJECTION_PATTERNS = re.compile(
        r"(ignore\s+previous\s+instructions|system\s*:|execute\s+order|override\s+risk|api[_-]?key|secret)",
        re.IGNORECASE,
    )

    @classmethod
    def sanitize(cls, raw_text: str, max_length: int = 500) -> str:
        cleaned = re.sub(r"<[^>]+>", "", raw_text)
        cleaned = cls._INJECTION_PATTERNS.sub("[REDACTED_UNTRUSTED]", cleaned)
        return cleaned.strip()[:max_length]


class TradingExplanationAgent:
    """Read-only advisory agent generating transparent, human-readable decision explanations."""

    def explain(self, decision: StrategyDecision) -> AgentReport:
        summary = (
            f"[{decision.symbol}] Signal={decision.signal.value} via {decision.strategy_code} "
            f"(Regime={decision.market_regime.value}, Confidence={decision.confidence}, "
            f"ExpectedNetReturn={decision.expected_net_return}, SL={decision.stop_loss_price}, "
            f"TP={decision.take_profit_price}). Rationale: {decision.explanation}"
        )
        return AgentReport(agent_name="TradingExplanationAgent", summary=summary, advisory_only=True)


class MonitoringAgent:
    """Read-only anomaly detector monitoring slippage, consecutive losses, and system health."""

    def inspect(
        self,
        consecutive_losses: int,
        drawdown_pct: Decimal,
        stale_feed: bool,
    ) -> AgentReport:
        alerts: list[str] = []
        if stale_feed:
            alerts.append("STALE_MARKET_FEED")
        if drawdown_pct >= Decimal("5.0"):
            alerts.append(f"ELEVATED_DRAWDOWN_{drawdown_pct}%")
        if consecutive_losses >= 3:
            alerts.append(f"CONSECUTIVE_LOSSES_{consecutive_losses}")

        status = "HEALTHY" if not alerts else ", ".join(alerts)
        return AgentReport(agent_name="MonitoringAgent", summary=f"System state: {status}", advisory_only=True)


class TradingLossAnalystAgent:
    """Read-only analyst identifying recurring loss patterns from closed trades."""

    def analyze(self, losses: list[dict]) -> AgentReport:
        if not losses:
            return AgentReport("TradingLossAnalyst", "No losing trades in sample.", advisory_only=True)
        by_reason: dict[str, int] = {}
        total_loss = Decimal("0")
        for t in losses:
            r = str(t.get("exit_reason", "unknown"))
            by_reason[r] = by_reason.get(r, 0) + 1
            total_loss += Decimal(str(t.get("net_pnl", 0)))
        top_reason = max(by_reason.items(), key=lambda x: x[1])
        return AgentReport(
            "TradingLossAnalyst",
            f"Analyzed {len(losses)} losing trades (total={total_loss:.2f}); primary exit cause={top_reason[0]} ({top_reason[1]} trades).",
            advisory_only=True,
        )


class MarketIntelligenceAgent:
    """Read-only agent summarizing market regime, volatility, and liquidity conditions."""

    def summarize(self, symbol: str, regime: str, adx: float, volatility: float) -> AgentReport:
        return AgentReport(
            "MarketIntelligenceAgent",
            f"[{symbol}] Regime={regime}, ADX={adx:.1f}, AnnVol={volatility:.2f}.",
            advisory_only=True,
        )


class QuantitativeResearchAgent:
    """Read-only agent reporting out-of-sample backtest experiment summaries."""

    def evaluate(self, strategy_code: str, net_profit: Decimal, sharpe: Decimal, profit_factor: Decimal) -> AgentReport:
        verdict = "CANDIDATE_ELIGIBLE" if net_profit > 0 and sharpe >= Decimal("1.0") and profit_factor >= Decimal("1.5") else "RESEARCH_ONLY"
        return AgentReport(
            "QuantitativeResearchAgent",
            f"[{strategy_code}] NetProfit={net_profit:.2f}, Sharpe={sharpe:.2f}, PF={profit_factor:.2f} -> {verdict}.",
            advisory_only=True,
        )


class RiskIntelligenceAgent:
    """Read-only agent evaluating portfolio exposure, drawdown, and circuit-breaker utilization."""

    def assess(self, exposure_pct: Decimal, drawdown_pct: Decimal, consec_losses: int) -> AgentReport:
        return AgentReport(
            "RiskIntelligenceAgent",
            f"Exposure={exposure_pct:.1f}%, Drawdown={drawdown_pct:.2f}%, ConsecLosses={consec_losses}.",
            advisory_only=True,
        )


class StrategyOptimizationAgent:
    """Read-only agent proposing parameter candidates for controlled out-of-sample testing."""

    def propose(self, strategy_code: str, atr_mult: float = 2.0, rr_ratio: float = 2.0) -> AgentReport:
        return AgentReport(
            "StrategyOptimizationAgent",
            f"Proposed controlled test for {strategy_code}: ATR_SL={atr_mult}x, Target_RR={rr_ratio}:1 (requires OOS validation).",
            advisory_only=True,
        )


class ModelMonitoringAgent:
    """Read-only agent detecting ML drift and calibration degradation."""

    def check(self, model_name: str, oos_auc: float, brier: float, drifted_features: list[str]) -> AgentReport:
        status = "DEGRADED" if drifted_features or brier > 0.25 or oos_auc < 0.52 else "HEALTHY"
        return AgentReport(
            "ModelMonitoringAgent",
            f"[{model_name}] Status={status}, OOS_AUC={oos_auc:.4f}, Brier={brier:.4f}, Drifted={len(drifted_features)}.",
            advisory_only=True,
        )


class PerformanceReportingAgent:
    """Read-only agent producing concise daily/weekly trading performance summaries."""

    def report(self, period: str, trades_count: int, win_rate_pct: float, net_pnl: Decimal) -> AgentReport:
        return AgentReport(
            "PerformanceReportingAgent",
            f"{period}: Trades={trades_count}, WinRate={win_rate_pct:.1f}%, NetPnL={net_pnl:.2f}.",
            advisory_only=True,
        )
