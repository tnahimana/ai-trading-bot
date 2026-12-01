from decimal import Decimal
import numpy as np
import pandas as pd

from app.indicators.technical import compute_all_indicators
from app.regimes.classifier import MarketRegime, RegimeClassifier
from app.strategies.base import SignalType
from app.strategies.baseline import AdaptiveStrategySelector, MeanReversionStrategy


def _make_ohlcv(prices: list[float], volume: float = 100.0) -> pd.DataFrame:
    rows = []
    for i, p in enumerate(prices):
        rows.append(
            {
                "open": p * 0.999,
                "high": p * 1.005,
                "low": p * 0.995,
                "close": p,
                "volume": volume + (i % 5) * 5.0,
            }
        )
    return pd.DataFrame(rows)


def test_indicators_are_strictly_causal_no_lookahead():
    prices = [100.0 + i * 0.5 + np.sin(i / 3.0) for i in range(250)]
    df_full = compute_all_indicators(_make_ohlcv(prices))
    df_prefix = compute_all_indicators(_make_ohlcv(prices[:220]))

    # Row 219 must be identical whether future candles exist or not
    for col in ("ema_9", "ema_21", "ema_50", "ema_200", "rsi_14", "macd_hist", "atr_14", "adx_14", "resistance_50"):
        assert np.isclose(df_full.iloc[219][col], df_prefix.iloc[219][col], equal_nan=True)


def test_regime_classifier_detects_strong_bull_and_low_liquidity():
    prices = [100.0 * (1.003 ** i) for i in range(240)]
    df = compute_all_indicators(_make_ohlcv(prices))

    classifier = RegimeClassifier()
    bull = classifier.classify(df, spread_bps=Decimal("4.0"), orderbook_depth_usdt=Decimal("250000"))
    assert bull.regime in (MarketRegime.STRONG_BULL, MarketRegime.WEAK_BULL)

    low_liq = classifier.classify(df, spread_bps=Decimal("120.0"), orderbook_depth_usdt=Decimal("2000"))
    assert low_liq.regime == MarketRegime.LOW_LIQUIDITY


def test_mean_reversion_is_disabled_in_strong_bull_regime():
    prices = [100.0 + i * 0.4 for i in range(220)]
    df = compute_all_indicators(_make_ohlcv(prices))
    strat = MeanReversionStrategy()

    decision = strat.evaluate("BTC/USDT", df, MarketRegime.STRONG_BULL)
    assert decision.signal == SignalType.HOLD
    assert "disabled" in decision.explanation.lower()


def test_adaptive_selector_refuses_to_trade_in_strong_bear_regime():
    prices = [200.0 - i * 0.4 for i in range(220)]
    df = compute_all_indicators(_make_ohlcv(prices))
    selector = AdaptiveStrategySelector()

    decision = selector.select("BTC/USDT", df, MarketRegime.STRONG_BEAR)
    assert decision.signal == SignalType.HOLD
    assert "unfavorable regime" in decision.explanation.lower()
