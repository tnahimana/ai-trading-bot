from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Any
import pandas as pd

from app.regimes.classifier import MarketRegime


class SignalType(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


@dataclass(frozen=True)
class StrategyDecision:
    symbol: str
    signal: SignalType
    strategy_code: str
    market_regime: MarketRegime
    confidence: Decimal
    expected_net_return: Decimal
    estimated_downside_risk: Decimal
    entry_price: Decimal
    stop_loss_price: Decimal
    take_profit_price: Decimal
    indicators: dict[str, float]
    explanation: str
    model_version: str = "baseline-v1"


class BaseStrategy(ABC):
    code: str
    allowed_regimes: set[MarketRegime]

    def is_eligible(self, regime: MarketRegime) -> bool:
        return regime in self.allowed_regimes

    @abstractmethod
    def evaluate(
        self,
        symbol: str,
        df: pd.DataFrame,
        regime: MarketRegime,
        ml_prob_positive: float | None = None,
        estimated_cost_pct: Decimal = Decimal("0.0025"),
    ) -> StrategyDecision:
        raise NotImplementedError

    @staticmethod
    def _hold(
        symbol: str,
        strategy_code: str,
        regime: MarketRegime,
        price: Decimal,
        reason: str,
        indicators: dict[str, float] | None = None,
    ) -> StrategyDecision:
        return StrategyDecision(
            symbol=symbol,
            signal=SignalType.HOLD,
            strategy_code=strategy_code,
            market_regime=regime,
            confidence=Decimal("0.0"),
            expected_net_return=Decimal("0.0"),
            estimated_downside_risk=Decimal("0.0"),
            entry_price=price,
            stop_loss_price=Decimal("0.0"),
            take_profit_price=Decimal("0.0"),
            indicators=indicators or {},
            explanation=reason,
        )
