"""Multi-market risk management, correlation, capital allocation, scoring, and position management."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional
import numpy as np
import pandas as pd

from app.brokers.adapters import MarketType


@dataclass(frozen=True)
class OpenPositionExposure:
    """Lightweight representation of an active Forex or Crypto position."""

    symbol: str
    market: MarketType
    side: str  # "buy" or "sell"
    notional_usd: float
    risk_usd: float
    strategy: str = ""
    entry_price: float = 0.0
    quantity: float = 0.0
    stop_loss: float = 0.0
    take_profit: float = 0.0
    commission_usd: float = 0.0
    financing_usd: float = 0.0
    spread_cost_usd: float = 0.0
    trailing_stop_distance: float = 0.0


@dataclass(frozen=True)
class GlobalRiskDecision:
    """Result of GlobalRiskManagementEngine evaluation."""

    approved: bool
    reason: str
    adjusted_risk_pct: float


class PortfolioCorrelationEngine:
    """Tracks net currency exposure across Forex/Crypto and rolling return correlation."""

    def __init__(
        self,
        max_single_currency_exposure_pct: float = 40.0,
        max_pairwise_correlation: float = 0.80,
    ) -> None:
        self.max_single_currency_exposure_pct = max_single_currency_exposure_pct
        self.max_pairwise_correlation = max_pairwise_correlation

    @staticmethod
    def net_currency_exposures(
        positions: List[OpenPositionExposure],
    ) -> Dict[str, float]:
        """Compute signed USD exposure per currency (+long, -short) across open positions."""
        exposures: Dict[str, float] = {}
        for pos in positions:
            if "/" not in pos.symbol:
                continue
            base, quote = pos.symbol.split("/", 1)
            sign = 1.0 if pos.side.lower() == "buy" else -1.0
            exposures[base] = round(exposures.get(base, 0.0) + sign * pos.notional_usd, 2)
            exposures[quote] = round(exposures.get(quote, 0.0) - sign * pos.notional_usd, 2)
        return exposures

    def check_new_position(
        self,
        candidate: OpenPositionExposure,
        existing_positions: List[OpenPositionExposure],
        total_equity_usd: float,
        return_series: Optional[Dict[str, pd.Series]] = None,
    ) -> tuple[bool, str]:
        """Verify currency concentration and rolling correlation limits."""
        if total_equity_usd <= 0:
            return False, "Total equity must be positive"

        projected = existing_positions + [candidate]
        exposures = self.net_currency_exposures(projected)
        for ccy, net_usd in exposures.items():
            exposure_pct = (abs(net_usd) / total_equity_usd) * 100.0
            if exposure_pct > self.max_single_currency_exposure_pct:
                return (
                    False,
                    f"Net {ccy} exposure {exposure_pct:.1f}% exceeds {self.max_single_currency_exposure_pct:.1f}% cap",
                )

        if return_series and candidate.symbol in return_series:
            cand_ret = return_series[candidate.symbol].dropna()
            for pos in existing_positions:
                if pos.symbol == candidate.symbol:
                    return False, f"Duplicate open position in {candidate.symbol}"
                if pos.symbol in return_series:
                    other_ret = return_series[pos.symbol].dropna()
                    aligned = pd.concat([cand_ret, other_ret], axis=1).dropna()
                    if len(aligned) >= 15:
                        corr = float(aligned.iloc[:, 0].corr(aligned.iloc[:, 1]))
                        if not np.isnan(corr):
                            same_dir = candidate.side.lower() == pos.side.lower()
                            effective_corr = corr if same_dir else -corr
                            if effective_corr >= self.max_pairwise_correlation:
                                return (
                                    False,
                                    f"Effective correlation {effective_corr:.2f} with {pos.symbol} exceeds {self.max_pairwise_correlation:.2f}",
                                )
        return True, "Currency exposure and correlation within limits"


class GlobalRiskManagementEngine:
    """Enforces cross-market position caps, drawdown limits, leverage cap, and live-trading lock."""

    def __init__(
        self,
        max_total_positions: int = 4,
        max_forex_positions: int = 2,
        max_crypto_positions: int = 2,
        default_risk_pct: float = 0.25,
        max_risk_pct: float = 0.50,
        max_daily_loss_pct: float = 1.0,
        max_weekly_loss_pct: float = 3.0,
        max_drawdown_pct: float = 8.0,
        max_effective_leverage: float = 1.0,
        global_live_trading_enabled: bool = False,
        forex_live_trading_enabled: bool = False,
        crypto_live_trading_enabled: bool = False,
    ) -> None:
        self.max_total_positions = max_total_positions
        self.max_forex_positions = max_forex_positions
        self.max_crypto_positions = max_crypto_positions
        self.default_risk_pct = default_risk_pct
        self.max_risk_pct = max_risk_pct
        self.max_daily_loss_pct = max_daily_loss_pct
        self.max_weekly_loss_pct = max_weekly_loss_pct
        self.max_drawdown_pct = max_drawdown_pct
        self.max_effective_leverage = max_effective_leverage
        self.global_live_trading_enabled = global_live_trading_enabled
        self.forex_live_trading_enabled = forex_live_trading_enabled
        self.crypto_live_trading_enabled = crypto_live_trading_enabled
        self.suspended_strategies: set[str] = set()

    def suspend_strategy(self, strategy_name: str) -> None:
        self.suspended_strategies.add(strategy_name)

    def can_execute_live_order(self, market: MarketType) -> tuple[bool, str]:
        """Hard safety lock preventing real-money execution unless explicitly unlocked."""
        if not self.global_live_trading_enabled:
            return False, "Blocked: GLOBAL_LIVE_TRADING_ENABLED is false"
        if market == MarketType.FOREX and not self.forex_live_trading_enabled:
            return False, "Blocked: FOREX_LIVE_TRADING_ENABLED is false"
        if market == MarketType.CRYPTO and not self.crypto_live_trading_enabled:
            return False, "Blocked: CRYPTO_LIVE_TRADING_ENABLED is false"
        return True, "Live order authorized"

    def evaluate_trade(
        self,
        candidate: OpenPositionExposure,
        open_positions: List[OpenPositionExposure],
        market_equity_usd: float,
        daily_loss_pct: float = 0.0,
        weekly_loss_pct: float = 0.0,
        drawdown_pct: float = 0.0,
        requested_risk_pct: Optional[float] = None,
        is_live_order: bool = False,
    ) -> GlobalRiskDecision:
        if is_live_order:
            live_ok, live_reason = self.can_execute_live_order(candidate.market)
            if not live_ok:
                return GlobalRiskDecision(False, live_reason, 0.0)

        if candidate.strategy in self.suspended_strategies:
            return GlobalRiskDecision(False, f"Strategy {candidate.strategy} is suspended", 0.0)

        if daily_loss_pct >= self.max_daily_loss_pct:
            return GlobalRiskDecision(False, f"Daily loss {daily_loss_pct:.2f}% reached {self.max_daily_loss_pct:.2f}% limit", 0.0)
        if weekly_loss_pct >= self.max_weekly_loss_pct:
            return GlobalRiskDecision(False, f"Weekly loss {weekly_loss_pct:.2f}% reached {self.max_weekly_loss_pct:.2f}% limit", 0.0)
        if drawdown_pct >= self.max_drawdown_pct:
            return GlobalRiskDecision(False, f"Portfolio drawdown {drawdown_pct:.2f}% reached {self.max_drawdown_pct:.2f}% limit", 0.0)

        if len(open_positions) >= self.max_total_positions:
            return GlobalRiskDecision(False, f"Max total positions ({self.max_total_positions}) reached", 0.0)

        forex_count = sum(1 for p in open_positions if p.market == MarketType.FOREX)
        crypto_count = sum(1 for p in open_positions if p.market == MarketType.CRYPTO)

        if candidate.market == MarketType.FOREX and forex_count >= self.max_forex_positions:
            return GlobalRiskDecision(False, f"Max Forex positions ({self.max_forex_positions}) reached", 0.0)
        if candidate.market == MarketType.CRYPTO and crypto_count >= self.max_crypto_positions:
            return GlobalRiskDecision(False, f"Max Crypto positions ({self.max_crypto_positions}) reached", 0.0)

        if market_equity_usd <= 0:
            return GlobalRiskDecision(False, "Market equity must be positive", 0.0)

        market_notional = sum(p.notional_usd for p in open_positions if p.market == candidate.market) + candidate.notional_usd
        effective_leverage = market_notional / market_equity_usd
        if effective_leverage > self.max_effective_leverage + 1e-6:
            return GlobalRiskDecision(
                False,
                f"Effective leverage {effective_leverage:.2f}x exceeds {self.max_effective_leverage:.2f}x cap",
                0.0,
            )

        risk_pct = self.default_risk_pct if requested_risk_pct is None else min(requested_risk_pct, self.max_risk_pct)
        return GlobalRiskDecision(True, "Approved by global risk controls", round(risk_pct, 4))


class AdaptiveCapitalAllocationEngine:
    """Manages independent $1,000 Forex + $1,000 Crypto virtual portfolios and dynamic allocation."""

    def __init__(
        self,
        forex_balance_usd: float = 1000.0,
        crypto_balance_usd: float = 1000.0,
    ) -> None:
        self.forex_balance_usd = round(forex_balance_usd, 2)
        self.crypto_balance_usd = round(crypto_balance_usd, 2)

    @property
    def total_capital_usd(self) -> float:
        return round(self.forex_balance_usd + self.crypto_balance_usd, 2)

    def allocate(
        self,
        mode: str = "equal",
        forex_volatility: float = 0.01,
        crypto_volatility: float = 0.03,
    ) -> Dict[str, float]:
        """Return target USD allocation weights across Forex and Crypto."""
        total = self.total_capital_usd
        if mode == "equal":
            return {
                "forex_usd": self.forex_balance_usd,
                "crypto_usd": self.crypto_balance_usd,
                "forex_weight": round(self.forex_balance_usd / max(total, 1e-9), 4),
                "crypto_weight": round(self.crypto_balance_usd / max(total, 1e-9), 4),
            }

        # Inverse-volatility / risk-parity weighting
        inv_fx = 1.0 / max(forex_volatility, 1e-6)
        inv_cr = 1.0 / max(crypto_volatility, 1e-6)
        denom = inv_fx + inv_cr
        fx_w = round(inv_fx / denom, 4)
        cr_w = round(1.0 - fx_w, 4)
        return {
            "forex_usd": round(total * fx_w, 2),
            "crypto_usd": round(total * cr_w, 2),
            "forex_weight": fx_w,
            "crypto_weight": cr_w,
        }


class MultiMarketOpportunityScoreEngine:
    """Scores Forex and Crypto opportunities uniformly on a 0-100 scale."""

    @staticmethod
    def score(
        confidence: float,
        risk_reward: float,
        regime_alignment: float,
        spread_cost_ratio: float,
        news_safe: bool = True,
    ) -> float:
        if not news_safe:
            return 0.0
        conf_pts = max(0.0, min(1.0, confidence)) * 40.0
        rr_pts = min(max(risk_reward, 0.0) / 3.0, 1.0) * 30.0
        regime_pts = max(0.0, min(1.0, regime_alignment)) * 20.0
        cost_penalty = min(max(spread_cost_ratio, 0.0) * 100.0, 10.0)
        total = max(0.0, min(100.0, conf_pts + rr_pts + regime_pts + (10.0 - cost_penalty)))
        return round(total, 2)


class UnifiedPositionManagementEngine:
    """Calculates long/short P&L, overnight swap financing, and break-even stop adjustments."""

    @staticmethod
    def calculate_net_pnl_usd(
        side: str,
        entry_price: float,
        exit_price: float,
        quantity: float,
        quote_to_usd_rate: float = 1.0,
        commission_usd: float = 0.0,
        financing_usd: float = 0.0,
        spread_cost_usd: float = 0.0,
    ) -> float:
        direction = Decimal("1") if side.lower() == "buy" else Decimal("-1")
        gross_quote = (
            (Decimal(str(exit_price)) - Decimal(str(entry_price)))
            * direction
            * Decimal(str(quantity))
        )
        gross_usd = gross_quote * Decimal(str(quote_to_usd_rate))
        net_usd = (
            gross_usd
            - Decimal(str(commission_usd))
            - Decimal(str(financing_usd))
            - Decimal(str(spread_cost_usd))
        )
        return float(net_usd.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    @staticmethod
    def calculate_overnight_financing_usd(
        notional_usd: float,
        daily_financing_rate: float,
        nights_held: int,
        is_triple_swap_wednesday: bool = False,
    ) -> float:
        if nights_held <= 0:
            return 0.0
        effective_nights = nights_held + (2 if is_triple_swap_wednesday else 0)
        fee = Decimal(str(notional_usd)) * Decimal(str(daily_financing_rate)) * Decimal(str(effective_nights))
        return float(fee.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    @staticmethod
    def evaluate_exit_and_breakeven(
        position: OpenPositionExposure,
        current_bid: float,
        current_ask: float,
        quote_to_usd_rate: float = 1.0,
    ) -> Dict[str, object]:
        """Check SL/TP triggers and move stop-loss to break-even once net profit covers 1.5x costs."""
        is_buy = position.side.lower() == "buy"
        mark_price = current_bid if is_buy else current_ask

        if position.stop_loss > 0:
            if (is_buy and mark_price <= position.stop_loss) or (not is_buy and mark_price >= position.stop_loss):
                return {"action": "close_stop_loss", "exit_price": mark_price, "new_stop_loss": position.stop_loss}

        if position.take_profit > 0:
            if (is_buy and mark_price >= position.take_profit) or (not is_buy and mark_price <= position.take_profit):
                return {"action": "close_take_profit", "exit_price": mark_price, "new_stop_loss": position.stop_loss}

        total_cost = position.commission_usd + position.financing_usd + position.spread_cost_usd
        unrealized = UnifiedPositionManagementEngine.calculate_net_pnl_usd(
            side=position.side,
            entry_price=position.entry_price,
            exit_price=mark_price,
            quantity=position.quantity,
            quote_to_usd_rate=quote_to_usd_rate,
            commission_usd=position.commission_usd,
            financing_usd=position.financing_usd,
            spread_cost_usd=position.spread_cost_usd,
        )

        new_sl = position.stop_loss
        if unrealized > max(total_cost * 1.5, 0.50) and position.quantity > 0 and quote_to_usd_rate > 0:
            cost_offset = total_cost / (position.quantity * quote_to_usd_rate)
            breakeven = position.entry_price + cost_offset if is_buy else position.entry_price - cost_offset
            if is_buy and (new_sl <= 0 or breakeven > new_sl):
                new_sl = round(breakeven, 5)
            elif not is_buy and (new_sl <= 0 or breakeven < new_sl):
                new_sl = round(breakeven, 5)
            return {"action": "move_breakeven", "exit_price": mark_price, "new_stop_loss": new_sl}

        return {"action": "hold", "exit_price": mark_price, "new_stop_loss": new_sl}
