from dataclasses import dataclass
import numpy as np
import pandas as pd

from app.indicators.technical import compute_all_indicators

FEATURE_COLUMNS: list[str] = [
    "rsi_14",
    "stoch_rsi_k",
    "macd_hist_pct",
    "bb_pct_b",
    "bb_width",
    "atr_pct",
    "adx_14",
    "ema_9_21_diff",
    "ema_21_50_diff",
    "volume_zscore_20",
    "hist_vol_20",
    "orderbook_imbalance",
    "ret_1",
    "ret_4",
    "ret_12",
]


@dataclass(frozen=True)
class ChronologicalSplit:
    X_train: pd.DataFrame
    y_train: pd.Series
    X_val: pd.DataFrame
    y_val: pd.Series
    X_test: pd.DataFrame
    y_test: pd.Series
    train_end_idx: int
    val_end_idx: int


class FeatureDatasetBuilder:
    """
    Builds strictly causal ML features and fee/spread/slippage-adjusted targets.
    Never shuffles time-series rows and enforces a purge gap between splits.
    """

    def __init__(
        self,
        holding_period_bars: int = 12,
        round_trip_cost_pct: float = 0.0035,  # 20 bps fees + 15 bps spread/slippage
        min_net_return: float = 0.0020,       # 20 bps safety margin above costs
    ) -> None:
        self.holding_period_bars = holding_period_bars
        self.round_trip_cost_pct = round_trip_cost_pct
        self.min_net_return = min_net_return

    def build(self, df_raw: pd.DataFrame) -> pd.DataFrame:
        df = compute_all_indicators(df_raw)
        close = df["close"].astype(float)
        open_px = df["open"].astype(float)

        df["macd_hist_pct"] = df["macd_hist"] / close.replace(0.0, np.nan)
        df["atr_pct"] = df["atr_14"] / close.replace(0.0, np.nan)
        df["ema_9_21_diff"] = (df["ema_9"] - df["ema_21"]) / close.replace(0.0, np.nan)
        df["ema_21_50_diff"] = (df["ema_21"] - df["ema_50"]) / close.replace(0.0, np.nan)
        df["ret_1"] = close.pct_change(1)
        df["ret_4"] = close.pct_change(4)
        df["ret_12"] = close.pct_change(12)

        # Target: entry at next bar open (t+1), exit at close(t + holding_period)
        entry_next_open = open_px.shift(-1)
        exit_future_close = close.shift(-self.holding_period_bars)
        gross_forward_ret = (exit_future_close - entry_next_open) / entry_next_open.replace(0.0, np.nan)
        net_forward_ret = gross_forward_ret - self.round_trip_cost_pct

        df["target_net_return"] = net_forward_ret
        df["target_net_positive"] = (net_forward_ret > self.min_net_return).astype(int)

        required_cols = FEATURE_COLUMNS + ["target_net_return", "target_net_positive"]
        clean = df.dropna(subset=required_cols).reset_index(drop=True)
        return clean

    def chronological_split(
        self,
        df_features: pd.DataFrame,
        train_ratio: float = 0.60,
        val_ratio: float = 0.20,
        purge_bars: int | None = None,
    ) -> ChronologicalSplit:
        n = len(df_features)
        gap = purge_bars if purge_bars is not None else self.holding_period_bars

        train_end = int(n * train_ratio)
        val_start = train_end + gap
        val_end = val_start + int(n * val_ratio)
        test_start = val_end + gap

        if test_start >= n:
            raise ValueError("Dataset too small for chronological split with purge gap.")

        X = df_features[FEATURE_COLUMNS]
        y = df_features["target_net_positive"]

        return ChronologicalSplit(
            X_train=X.iloc[:train_end],
            y_train=y.iloc[:train_end],
            X_val=X.iloc[val_start:val_end],
            y_val=y.iloc[val_start:val_end],
            X_test=X.iloc[test_start:],
            y_test=y.iloc[test_start:],
            train_end_idx=train_end,
            val_end_idx=val_end,
        )
