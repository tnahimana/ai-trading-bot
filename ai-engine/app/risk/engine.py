from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Sequence

from app.exchange.filters import ExchangeFilterValidator
from app.strategies.base import SignalType, StrategyDecision


@dataclass(frozen=True)
class RiskPolicy:
    risk_per_trade_pct: Decimal = Decimal("0.005")          # 0.5%
    max_risk_per_trade_pct: Decimal = Decimal("0.010")      # 1.0% hard cap
    max_daily_loss_pct: Decimal = Decimal("0.020")          # 2.0%
    max_weekly_loss_pct: Decimal = Decimal("0.050")         # 5.0%
    max_portfolio_drawdown_pct: Decimal = Decimal("0.100")  # 10.0%
    max_simultaneous_positions: int = 3
    max_asset_allocation_pct: Decimal = Decimal("0.200")    # 20.0%
    min_reward_to_risk_ratio: Decimal = Decimal("2.0")      # 2:1
    consecutive_loss_limit: int = 3
    cooldown_minutes: int = 240
    stale_data_max_seconds: int = 15
    fee_buffer_pct: Decimal = Decimal("0.002")              # 20 bps reserve


@dataclass(frozen=True)
class PortfolioState:
    total_equity_usdt: Decimal
    available_balance_usdt: Decimal
    peak_equity_usdt: Decimal
    daily_pnl_usdt: Decimal
    weekly_pnl_usdt: Decimal
    open_positions_symbols: Sequence[str]
    consecutive_losses: int = 0
    last_loss_utc: datetime | None = None
    emergency_stop_active: bool = False


@dataclass(frozen=True)
class RiskApproval:
    approved: bool
    reason: str
    position_qty: Decimal
    risk_amount_usdt: Decimal
    reward_to_risk_ratio: Decimal


class RiskEngine:
    """
    Independent, deterministic risk management authority.
    AI models and LLM agents cannot override these limits.
    """

    def __init__(
        self,
        policy: RiskPolicy | None = None,
        filter_validator: ExchangeFilterValidator | None = None,
    ) -> None:
        self.policy = policy or RiskPolicy()
        self.filter_validator = filter_validator

    def evaluate_entry(
        self,
        decision: StrategyDecision,
        portfolio: PortfolioState,
        market_data_timestamp_utc: datetime,
        now_utc: datetime | None = None,
    ) -> RiskApproval:
        now = now_utc or datetime.now(timezone.utc)

        if portfolio.emergency_stop_active:
            return self._reject("Emergency stop is active; all new entries are halted.")

        if decision.signal != SignalType.BUY:
            return self._reject(f"Signal is {decision.signal.value}, not an entry BUY.")

        data_age = (now - market_data_timestamp_utc).total_seconds()
        if data_age > self.policy.stale_data_max_seconds or data_age < -30:
            return self._reject(f"Stale or invalid market data (age={data_age:.1f}s).")

        if portfolio.total_equity_usdt <= Decimal("0") or portfolio.available_balance_usdt <= Decimal("0"):
            return self._reject("Account equity or available balance is non-positive.")

        # Drawdown circuit breaker
        if portfolio.peak_equity_usdt > Decimal("0"):
            drawdown = (portfolio.peak_equity_usdt - portfolio.total_equity_usdt) / portfolio.peak_equity_usdt
            if drawdown >= self.policy.max_portfolio_drawdown_pct:
                return self._reject(f"Max portfolio drawdown reached ({drawdown * 100:.2f}%).")

        # Daily and weekly loss limits
        daily_loss_limit = -(portfolio.total_equity_usdt * self.policy.max_daily_loss_pct)
        if portfolio.daily_pnl_usdt <= daily_loss_limit:
            return self._reject("Daily loss limit reached; trading suspended.")

        weekly_loss_limit = -(portfolio.total_equity_usdt * self.policy.max_weekly_loss_pct)
        if portfolio.weekly_pnl_usdt <= weekly_loss_limit:
            return self._reject("Weekly loss limit reached; trading suspended.")

        # Consecutive-loss cooldown
        if (
            portfolio.consecutive_losses >= self.policy.consecutive_loss_limit
            and portfolio.last_loss_utc is not None
            and (now - portfolio.last_loss_utc) < timedelta(minutes=self.policy.cooldown_minutes)
        ):
            return self._reject("Consecutive-loss cooldown period is active.")

        # Position count & anti-averaging-down check
        if len(portfolio.open_positions_symbols) >= self.policy.max_simultaneous_positions:
            return self._reject("Maximum simultaneous positions limit reached.")

        if decision.symbol in portfolio.open_positions_symbols:
            return self._reject(f"Position already open for {decision.symbol}; averaging down is prohibited.")

        # Stop-loss & Reward-to-Risk check
        entry = decision.entry_price
        sl = decision.stop_loss_price
        tp = decision.take_profit_price
        if entry <= Decimal("0") or sl <= Decimal("0") or sl >= entry or tp <= entry:
            return self._reject("Invalid entry, stop-loss, or take-profit price levels.")

        risk_per_unit = entry - sl
        reward_per_unit = tp - entry
        rr_ratio = reward_per_unit / risk_per_unit
        if rr_ratio < self.policy.min_reward_to_risk_ratio:
            return self._reject(
                f"Reward-to-risk ratio {rr_ratio:.2f} is below minimum {self.policy.min_reward_to_risk_ratio}."
            )

        # Deterministic position sizing: Risk amount = Equity * min(risk_pct, hard_cap)
        effective_risk_pct = min(self.policy.risk_per_trade_pct, self.policy.max_risk_per_trade_pct)
        risk_amount = portfolio.total_equity_usdt * effective_risk_pct
        raw_qty = risk_amount / risk_per_unit

        # Cap by max asset allocation (20%) and available cash (accounting for fee buffer)
        max_alloc_notional = portfolio.total_equity_usdt * self.policy.max_asset_allocation_pct
        max_cash_notional = portfolio.available_balance_usdt / (Decimal("1") + self.policy.fee_buffer_pct)
        capped_notional = min(raw_qty * entry, max_alloc_notional, max_cash_notional)
        final_qty = capped_notional / entry

        if self.filter_validator is not None and self.filter_validator.get(decision.symbol) is not None:
            flt_res = self.filter_validator.validate_order(decision.symbol, entry, final_qty)
            if not flt_res.is_valid:
                return self._reject(f"Exchange filter rejection: {flt_res.reason}")
            final_qty = flt_res.rounded_qty

        if final_qty <= Decimal("0"):
            return self._reject("Calculated position quantity is zero after constraints.")

        return RiskApproval(
            approved=True,
            reason="Approved by deterministic risk engine.",
            position_qty=final_qty.quantize(Decimal("0.00000001")),
            risk_amount_usdt=risk_amount.quantize(Decimal("0.0001")),
            reward_to_risk_ratio=rr_ratio.quantize(Decimal("0.01")),
        )

    @staticmethod
    def _reject(reason: str) -> RiskApproval:
        return RiskApproval(
            approved=False,
            reason=reason,
            position_qty=Decimal("0"),
            risk_amount_usdt=Decimal("0"),
            reward_to_risk_ratio=Decimal("0"),
        )
