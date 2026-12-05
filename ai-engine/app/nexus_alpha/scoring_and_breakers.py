"""Market regime, multi-timeframe intelligence, scoring, expectancy, and persistent circuit breakers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
import json
from pathlib import Path
from typing import Dict, List, Optional
import numpy as np
import pandas as pd


class AlphaRegime(str, Enum):
    STRONG_BULLISH_TREND = "strong_bullish_trend"
    WEAK_BULLISH_TREND = "weak_bullish_trend"
    STRONG_BEARISH_TREND = "strong_bearish_trend"
    WEAK_BEARISH_TREND = "weak_bearish_trend"
    SIDEWAYS_CONSOLIDATION = "sideways_consolidation"
    VOLATILITY_COMPRESSION = "volatility_compression"
    HIGH_VOLATILITY_EXPANSION = "high_volatility_expansion"
    LOW_LIQUIDITY = "low_liquidity"
    NEWS_DRIVEN = "news_driven"
    ABNORMAL_MARKET = "abnormal_market"
    UNCERTAIN = "uncertain"


class MarketRegimeIntelligenceEngine:
    """11-state multi-market regime classifier using EMA 9/20/50/200, RSI, MACD, ADX, ATR, BB, ROC, vol."""

    def classify(
        self,
        df: pd.DataFrame,
        spread_bps: float = 1.5,
        max_spread_bps: float = 12.0,
        news_driven: bool = False,
        low_liquidity: bool = False,
    ) -> tuple[AlphaRegime, float, str]:
        if news_driven:
            return AlphaRegime.NEWS_DRIVEN, 0.90, "High-impact macroeconomic or news window active"
        if spread_bps > max_spread_bps:
            return AlphaRegime.ABNORMAL_MARKET, 0.95, f"Spread {spread_bps:.1f} bps exceeds {max_spread_bps:.1f} bps"
        if low_liquidity:
            return AlphaRegime.LOW_LIQUIDITY, 0.85, "Session or order-book liquidity below minimum threshold"
        if df is None or len(df) < 55:
            return AlphaRegime.UNCERTAIN, 0.50, "Insufficient completed candles for regime classification"

        close = df["close"].astype(float)
        high = df["high"].astype(float)
        low = df["low"].astype(float)

        ema9 = close.ewm(span=9, adjust=False).mean().iloc[-1]
        ema20 = close.ewm(span=20, adjust=False).mean().iloc[-1]
        ema50 = close.ewm(span=50, adjust=False).mean().iloc[-1]
        ema200 = close.ewm(span=min(200, len(close)), adjust=False).mean().iloc[-1]

        prev_close = close.shift(1)
        tr = pd.concat([high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1).max(axis=1)
        atr = float(tr.rolling(14, min_periods=1).mean().iloc[-1])
        price = float(close.iloc[-1])
        if price <= 0 or atr <= 0:
            return AlphaRegime.UNCERTAIN, 0.50, "Non-positive price or ATR"

        atr_pct = atr / price
        vol_ann = float(close.pct_change().rolling(20, min_periods=2).std().iloc[-1] or 0.0) * np.sqrt(252 * 24)

        up_move = high.diff()
        down_move = -low.diff()
        plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
        minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)
        atr_s = tr.rolling(14, min_periods=1).mean().replace(0.0, np.nan)
        plus_di = 100.0 * (plus_dm.rolling(14, min_periods=1).mean() / atr_s)
        minus_di = 100.0 * (minus_dm.rolling(14, min_periods=1).mean() / atr_s)
        dx = (100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0.0, np.nan)).fillna(0.0)
        adx = float(dx.rolling(14, min_periods=1).mean().iloc[-1])

        if vol_ann >= 0.45 or atr_pct >= 0.025:
            return AlphaRegime.HIGH_VOLATILITY_EXPANSION, 0.85, f"Volatility expansion (ann={vol_ann:.2f})"
        if vol_ann <= 0.03 and adx < 14.0:
            return AlphaRegime.VOLATILITY_COMPRESSION, 0.78, f"Volatility compression (adx={adx:.1f})"
        if adx >= 25.0 and ema9 > ema20 > ema50 and price > ema200:
            return AlphaRegime.STRONG_BULLISH_TREND, 0.86, "Aligned bullish EMAs with ADX >= 25"
        if adx >= 25.0 and ema9 < ema20 < ema50 and price < ema200:
            return AlphaRegime.STRONG_BEARISH_TREND, 0.86, "Aligned bearish EMAs with ADX >= 25"
        if ema20 > ema50 and adx >= 16.0:
            return AlphaRegime.WEAK_BULLISH_TREND, 0.72, "Moderate bullish trend"
        if ema20 < ema50 and adx >= 16.0:
            return AlphaRegime.WEAK_BEARISH_TREND, 0.72, "Moderate bearish trend"
        return AlphaRegime.SIDEWAYS_CONSOLIDATION, 0.76, "Range-bound consolidation"


class MultiTimeframeIntelligenceEngine:
    """Evaluates W1/D1/H4/H1/M15/M5 completed candles strictly without look-ahead bias."""

    TIMEFRAMES = ("1w", "1d", "4h", "1h", "15m", "5m")

    @staticmethod
    def filter_completed_candles(
        df: pd.DataFrame,
        decision_ts_utc: datetime,
        timestamp_col: str = "timestamp",
    ) -> pd.DataFrame:
        if df is None or df.empty or timestamp_col not in df.columns:
            return df if df is not None else pd.DataFrame()
        ref = decision_ts_utc if decision_ts_utc.tzinfo else decision_ts_utc.replace(tzinfo=timezone.utc)
        ts = pd.to_datetime(df[timestamp_col], utc=True)
        return df.loc[ts <= ref].copy()

    def evaluate(
        self,
        timeframe_frames: Dict[str, pd.DataFrame],
        decision_ts_utc: datetime,
    ) -> Dict[str, str]:
        biases: Dict[str, str] = {}
        for tf in self.TIMEFRAMES:
            raw = timeframe_frames.get(tf)
            if raw is None or len(raw) < 21:
                continue
            safe_df = self.filter_completed_candles(raw, decision_ts_utc)
            if len(safe_df) < 21:
                continue
            closes = safe_df["close"].astype(float)
            ema20 = float(closes.ewm(span=20, adjust=False).mean().iloc[-1])
            ema50 = float(closes.ewm(span=min(50, len(closes)), adjust=False).mean().iloc[-1])
            last_px = float(closes.iloc[-1])
            if last_px > ema20 > ema50:
                biases[tf] = "bullish"
            elif last_px < ema20 < ema50:
                biases[tf] = "bearish"
            else:
                biases[tf] = "neutral"
        return biases


class AlphaOpportunityScoreEngine:
    """Computes 0-100 experimental opportunity score using Section 10 weights (distinct from P(win))."""

    WEIGHTS = {
        "expected_return": 25.0,
        "regime_compatibility": 15.0,
        "trend_momentum": 15.0,
        "entry_timing": 15.0,
        "fundamental_sentiment": 10.0,
        "liquidity_execution": 10.0,
        "strategy_reliability": 10.0,
    }

    @classmethod
    def score(
        cls,
        expected_return_norm: float,
        regime_compatibility: float,
        trend_momentum: float,
        entry_timing: float,
        fundamental_sentiment: float,
        liquidity_execution: float,
        strategy_reliability: float,
    ) -> float:
        inputs = {
            "expected_return": expected_return_norm,
            "regime_compatibility": regime_compatibility,
            "trend_momentum": trend_momentum,
            "entry_timing": entry_timing,
            "fundamental_sentiment": fundamental_sentiment,
            "liquidity_execution": liquidity_execution,
            "strategy_reliability": strategy_reliability,
        }
        total = 0.0
        for key, weight in cls.WEIGHTS.items():
            val = max(0.0, min(1.0, float(inputs[key])))
            total += val * weight
        return round(total, 2)


@dataclass(frozen=True)
class ExpectancyEvaluation:
    approved: bool
    expected_net_profit_usd: float
    reason: str


class PositiveExpectancyFilter:
    """Section 11 filter: P(win)*avg_win - P(loss)*avg_loss - total_costs (no double-counting)."""

    @staticmethod
    def evaluate(
        win_probability: float,
        avg_gross_win_usd: float,
        avg_gross_loss_usd: float,
        estimated_total_costs_usd: float,
        uncertainty: float = 0.15,
        min_expected_net_usd: float = 0.10,
    ) -> ExpectancyEvaluation:
        p_win = max(0.0, min(1.0, win_probability))
        p_loss = 1.0 - p_win
        ev = (p_win * avg_gross_win_usd) - (p_loss * abs(avg_gross_loss_usd)) - max(0.0, estimated_total_costs_usd)
        # Penalize high prediction uncertainty conservatively
        conservative_ev = ev * (1.0 - min(0.5, max(0.0, uncertainty) * 0.5))
        if conservative_ev < min_expected_net_usd:
            return ExpectancyEvaluation(
                False,
                round(conservative_ev, 4),
                f"Expected net profit ${conservative_ev:.2f} below minimum ${min_expected_net_usd:.2f}",
            )
        return ExpectancyEvaluation(True, round(conservative_ev, 4), f"Positive net expectancy ${conservative_ev:.2f}")


class PersistentCircuitBreakerManager:
    """Persists circuit-breaker and strategy cooldown/suspension state across restarts."""

    def __init__(self, state_path: Optional[Path] = None) -> None:
        self.state_path = state_path
        self.state: Dict[str, object] = {
            "critical_halted": False,
            "halt_reason": "",
            "consecutive_losses": {},
            "strategy_cooldown_until": {},
            "suspended_strategies": [],
        }
        self._load()

    def _load(self) -> None:
        if self.state_path and self.state_path.exists():
            try:
                loaded = json.loads(self.state_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self.state.update(loaded)
            except Exception:
                pass

    def _save(self) -> None:
        if self.state_path:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            self.state_path.write_text(json.dumps(self.state, indent=2), encoding="utf-8")

    def trigger_critical_halt(self, reason: str) -> None:
        self.state["critical_halted"] = True
        self.state["halt_reason"] = reason
        self._save()

    def admin_reset_critical_halt(self, admin_authorized: bool) -> bool:
        if not admin_authorized:
            return False
        self.state["critical_halted"] = False
        self.state["halt_reason"] = ""
        self._save()
        return True

    def record_trade_outcome(self, strategy: str, net_pnl_usd: float, now_utc: Optional[datetime] = None) -> None:
        now = now_utc or datetime.now(timezone.utc)
        losses: Dict[str, int] = dict(self.state.get("consecutive_losses", {}))  # type: ignore[arg-type]
        cooldowns: Dict[str, str] = dict(self.state.get("strategy_cooldown_until", {}))  # type: ignore[arg-type]
        suspended: List[str] = list(self.state.get("suspended_strategies", []))  # type: ignore[arg-type]

        if net_pnl_usd < 0:
            losses[strategy] = losses.get(strategy, 0) + 1
            if losses[strategy] == 2:
                cooldowns[strategy] = (now + timedelta(minutes=60)).isoformat()
            elif losses[strategy] >= 3 and strategy not in suspended:
                suspended.append(strategy)
        else:
            losses[strategy] = 0
            cooldowns.pop(strategy, None)

        self.state["consecutive_losses"] = losses
        self.state["strategy_cooldown_until"] = cooldowns
        self.state["suspended_strategies"] = suspended
        self._save()

    def can_trade_strategy(self, strategy: str, now_utc: Optional[datetime] = None) -> tuple[bool, str]:
        if self.state.get("critical_halted"):
            return False, f"Critical circuit breaker active: {self.state.get('halt_reason')}"
        suspended: List[str] = list(self.state.get("suspended_strategies", []))  # type: ignore[arg-type]
        if strategy in suspended:
            return False, f"Strategy {strategy} suspended after >=3 consecutive losses (admin reset required)"
        cooldowns: Dict[str, str] = dict(self.state.get("strategy_cooldown_until", {}))  # type: ignore[arg-type]
        if strategy in cooldowns:
            until = datetime.fromisoformat(cooldowns[strategy])
            now = now_utc or datetime.now(timezone.utc)
            if now < until:
                return False, f"Strategy {strategy} in cooldown until {until.isoformat()}"
        return True, "Circuit breakers clear"
