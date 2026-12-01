import numpy as np
import pandas as pd


def ema(series: pd.Series, period: int) -> pd.Series:
    return series.ewm(span=period, adjust=False, min_periods=period).mean()


def sma(series: pd.Series, period: int) -> pd.Series:
    return series.rolling(window=period, min_periods=period).mean()


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    result = 100.0 - (100.0 / (1.0 + rs))
    return result.fillna(100.0).where(avg_gain > 0, 0.0).where(series.notna(), np.nan)


def stoch_rsi(
    series: pd.Series,
    rsi_period: int = 14,
    stoch_period: int = 14,
    k_smooth: int = 3,
    d_smooth: int = 3,
) -> tuple[pd.Series, pd.Series]:
    r = rsi(series, rsi_period)
    min_r = r.rolling(window=stoch_period, min_periods=stoch_period).min()
    max_r = r.rolling(window=stoch_period, min_periods=stoch_period).max()
    denom = (max_r - min_r).replace(0.0, np.nan)
    raw_k = ((r - min_r) / denom) * 100.0
    k = raw_k.rolling(window=k_smooth, min_periods=k_smooth).mean()
    d = k.rolling(window=d_smooth, min_periods=d_smooth).mean()
    return k, d


def macd(
    series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9
) -> tuple[pd.Series, pd.Series, pd.Series]:
    macd_line = ema(series, fast) - ema(series, slow)
    signal_line = ema(macd_line, signal)
    hist = macd_line - signal_line
    return macd_line, signal_line, hist


def bollinger_bands(
    series: pd.Series, period: int = 20, std_dev: float = 2.0
) -> tuple[pd.Series, pd.Series, pd.Series, pd.Series, pd.Series]:
    mid = sma(series, period)
    std = series.rolling(window=period, min_periods=period).std(ddof=0)
    upper = mid + std_dev * std
    lower = mid - std_dev * std
    width = (upper - lower) / mid.replace(0.0, np.nan)
    pct_b = (series - lower) / (upper - lower).replace(0.0, np.nan)
    return upper, mid, lower, width, pct_b


def atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    prev_close = df["close"].shift(1)
    tr1 = df["high"] - df["low"]
    tr2 = (df["high"] - prev_close).abs()
    tr3 = (df["low"] - prev_close).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()


def adx(df: pd.DataFrame, period: int = 14) -> tuple[pd.Series, pd.Series, pd.Series]:
    up_move = df["high"].diff()
    down_move = -df["low"].diff()

    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)

    atr_val = atr(df, period).replace(0.0, np.nan)
    plus_di = 100.0 * (
        pd.Series(plus_dm, index=df.index).ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean() / atr_val
    )
    minus_di = 100.0 * (
        pd.Series(minus_dm, index=df.index).ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean() / atr_val
    )
    dx = 100.0 * ((plus_di - minus_di).abs() / (plus_di + minus_di).replace(0.0, np.nan))
    adx_val = dx.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    return adx_val, plus_di, minus_di


def vwap(df: pd.DataFrame, window: int = 24) -> pd.Series:
    typical_price = (df["high"] + df["low"] + df["close"]) / 3.0
    tp_vol = (typical_price * df["volume"]).rolling(window=window, min_periods=1).sum()
    vol_sum = df["volume"].rolling(window=window, min_periods=1).sum().replace(0.0, np.nan)
    return tp_vol / vol_sum


def obv(df: pd.DataFrame) -> pd.Series:
    direction = np.sign(df["close"].diff().fillna(0.0))
    return (direction * df["volume"]).cumsum()


def mfi(df: pd.DataFrame, period: int = 14) -> pd.Series:
    typical_price = (df["high"] + df["low"] + df["close"]) / 3.0
    raw_mf = typical_price * df["volume"]
    tp_diff = typical_price.diff()
    pos_mf = raw_mf.where(tp_diff > 0, 0.0).rolling(window=period, min_periods=period).sum()
    neg_mf = raw_mf.where(tp_diff < 0, 0.0).rolling(window=period, min_periods=period).sum()
    mf_ratio = pos_mf / neg_mf.replace(0.0, np.nan)
    return 100.0 - (100.0 / (1.0 + mf_ratio))


def support_resistance_levels(
    df: pd.DataFrame, lookback: int = 50
) -> tuple[pd.Series, pd.Series]:
    # Strictly causal: uses shifted rolling window so current candle never leaks into its own level
    support = df["low"].shift(1).rolling(window=lookback, min_periods=lookback).min()
    resistance = df["high"].shift(1).rolling(window=lookback, min_periods=lookback).max()
    return support, resistance


def volume_zscore(df: pd.DataFrame, window: int = 20) -> pd.Series:
    vol_mean = df["volume"].rolling(window=window, min_periods=window).mean()
    vol_std = df["volume"].rolling(window=window, min_periods=window).std(ddof=0).replace(0.0, np.nan)
    return (df["volume"] - vol_mean) / vol_std


def historical_volatility(
    series: pd.Series, window: int = 20, annualization_factor: float = 8760.0
) -> pd.Series:
    log_returns = np.log(series / series.shift(1))
    return log_returns.rolling(window=window, min_periods=window).std(ddof=0) * np.sqrt(annualization_factor)


def compute_all_indicators(
    df: pd.DataFrame, orderbook_imbalance: float = 0.0
) -> pd.DataFrame:
    """
    Compute all technical indicators strictly causally (no look-ahead bias).
    Expects columns: open, high, low, close, volume.
    """
    out = df.copy()
    close = out["close"].astype(float)

    for p in (9, 21, 50, 200):
        out[f"ema_{p}"] = ema(close, p)

    out["sma_20"] = sma(close, 20)
    out["sma_50"] = sma(close, 50)
    out["rsi_14"] = rsi(close, 14)
    out["stoch_rsi_k"], out["stoch_rsi_d"] = stoch_rsi(close)
    out["macd_line"], out["macd_signal"], out["macd_hist"] = macd(close)
    (
        out["bb_upper"],
        out["bb_mid"],
        out["bb_lower"],
        out["bb_width"],
        out["bb_pct_b"],
    ) = bollinger_bands(close)
    out["atr_14"] = atr(out, 14)
    out["adx_14"], out["plus_di"], out["minus_di"] = adx(out, 14)
    out["vwap_24"] = vwap(out, 24)
    out["obv"] = obv(out)
    out["mfi_14"] = mfi(out, 14)
    out["support_50"], out["resistance_50"] = support_resistance_levels(out, 50)
    out["volume_zscore_20"] = volume_zscore(out, 20)
    out["hist_vol_20"] = historical_volatility(close, 20)
    out["orderbook_imbalance"] = float(orderbook_imbalance)

    return out
