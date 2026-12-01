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
