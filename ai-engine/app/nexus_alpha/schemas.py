"""Strict structured decision and configuration schemas for NEXUS ALPHA V4.0."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, model_validator

from app.brokers.adapters import MarketType


class SupportedAction(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    OPEN_LONG = "OPEN_LONG"
    OPEN_SHORT = "OPEN_SHORT"
    CLOSE_POSITION = "CLOSE_POSITION"
    WAIT = "WAIT"
    HOLD = "HOLD"
    REJECT = "REJECT"


class NexusAlphaConfig(BaseModel):
    """Unified runtime configuration for NEXUS ALPHA (Section 28)."""

    enabled: bool = True
    mode: str = "paper"  # paper | demo | observation
    auto_execution: bool = True
    forex_enabled: bool = True
    crypto_enabled: bool = True
    continuous_monitoring: bool = True
    auto_learning: bool = True
    auto_model_deployment: bool = False
    scan_interval_seconds: int = 30
    signal_interval_seconds: int = 60
    risk_interval_seconds: int = 5
    regime_interval_seconds: int = 900
    experimental_entry_score: float = 75.0
    positive_expectancy_required: bool = True
    risk_per_trade_percent: float = 0.25
    max_risk_per_trade_percent: float = 0.50
    max_daily_loss_percent: float = 1.0
    max_weekly_loss_percent: float = 3.0
    max_drawdown_percent: float = 8.0
    max_effective_leverage: float = 1.0
    max_forex_positions: int = 2
    max_crypto_positions: int = 2
    global_live_trading_enabled: bool = False
    forex_live_trading_enabled: bool = False
    crypto_live_trading_enabled: bool = False
    daily_llm_budget_usd: float = 2.0


class NexusAlphaDecision(BaseModel):
    """Strict 27-field AI trading decision proposal (Section 18)."""

    decision_id: str
    instrument: str
    market_type: MarketType
    broker: str
    strategy_identifier: str
    strategy_version: str = "1.0.0"
    model_version: str = "quant-v1"
    trading_direction: SupportedAction
    decision_timestamp: datetime
    market_regime: str
    current_market_price: Decimal
    proposed_entry_price: Decimal
    proposed_stop_loss: Decimal
    proposed_take_profit: Decimal
    expected_holding_duration_minutes: int = 240
    opportunity_score: float = Field(ge=0.0, le=100.0)
    calibrated_probability_of_profit: float = Field(ge=0.0, le=1.0)
    expected_gross_return: Decimal
    estimated_trading_costs: Decimal
    expected_net_return: Decimal
    estimated_downside: Decimal
    prediction_uncertainty: float = Field(ge=0.0, le=1.0)
    position_size_proposal: Decimal
    signal_expiration_timestamp: datetime
    supporting_evidence: List[str] = Field(default_factory=list)
    conflicting_evidence: List[str] = Field(default_factory=list)
    decision_explanation: str
    risk_approved: bool = False

    @model_validator(mode="after")
    def validate_safety_invariants(self) -> "NexusAlphaDecision":
        if self.signal_expiration_timestamp <= self.decision_timestamp:
            raise ValueError("signal_expiration_timestamp must be strictly after decision_timestamp")
        if self.market_type == MarketType.CRYPTO and self.trading_direction in {
            SupportedAction.SELL,
            SupportedAction.OPEN_SHORT,
        }:
            raise ValueError("Naked short positions are not permitted on Binance Spot")
        if self.trading_direction in {SupportedAction.BUY, SupportedAction.OPEN_LONG}:
            if self.proposed_stop_loss >= self.proposed_entry_price or self.proposed_take_profit <= self.proposed_entry_price:
                raise ValueError("Long proposal requires SL < entry < TP")
        if self.trading_direction in {SupportedAction.SELL, SupportedAction.OPEN_SHORT}:
            if self.proposed_stop_loss <= self.proposed_entry_price or self.proposed_take_profit >= self.proposed_entry_price:
                raise ValueError("Short proposal requires TP < entry < SL")
        return self

    def is_expired(self, now_utc: Optional[datetime] = None) -> bool:
        ref = now_utc or datetime.now(timezone.utc)
        exp = self.signal_expiration_timestamp
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if ref.tzinfo is None:
            ref = ref.replace(tzinfo=timezone.utc)
        return ref >= exp


class AgentAssessment(BaseModel):
    """Structured output returned by each specialized NEXUS ALPHA sub-agent."""

    agent_name: str
    status: str = "ok"  # ok | warning | blocked | stale
    confidence: float = Field(ge=0.0, le=1.0)
    bias: str = "neutral"  # bullish | bearish | neutral
    summary: str
    metrics: Dict[str, Any] = Field(default_factory=dict)
