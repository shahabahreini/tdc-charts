from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from tdc.config import AlgorithmConfig, AppConfig, DataConfig, FeaturesConfig, TDCConfig
from tdc.features import build_feature_frame
from tdc.live.figure import build_parent_intraday_frame
from tdc.signals import SignalParams, bar_table, classify


def _session(n: int = 120, seed: int = 3, base: float = 50.0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = base + np.cumsum(rng.normal(0, 0.05, n))
    open_ = np.concatenate([[base], close[:-1]])
    high = np.maximum(open_, close) + rng.uniform(0.01, 0.08, n)
    low = np.minimum(open_, close) - rng.uniform(0.01, 0.08, n)
    ts = pd.date_range("2026-06-01 09:30", periods=n, freq="1min", tz="America/New_York")
    df = pd.DataFrame(
        {"timestamp": ts, "open": open_, "high": high, "low": low, "close": close, "volume": 100.0}
    )
    df["price"] = (df["high"] + df["low"] + df["close"]) / 3
    return df


def test_bar_table_matches_dashboard_poc_and_twap():
    df = _session()
    bars = bar_table(df, 15)
    parent, mapped = build_parent_intraday_frame(df, "15min")
    cfg = TDCConfig(
        app=AppConfig(),
        data=DataConfig(
            ticker="T",
            interval="15min",
            period="1d",
            intrabar_source="yahoo",
            intrabar_interval="1m",
        ),
        algorithm=AlgorithmConfig(
            mode="real", nbins=20, value_area_ratio=0.68, poc_tie_policy="midpoint"
        ),
        features=FeaturesConfig(export_csv=False, enable_indecision_flags=False),
    )
    feat = build_feature_frame(parent, cfg, mapped)
    assert len(bars) == 8
    np.testing.assert_allclose(bars["poc"], feat["poc_price"])
    np.testing.assert_allclose(bars["twap"].iloc[-1], df["price"].mean())


def test_only_completed_bars_and_no_lookahead():
    df = _session()
    full = bar_table(df, 15)
    part = bar_table(df.iloc[:52], 15)  # 09:30..10:21 -> three complete bars, one forming
    assert len(part) == 3
    assert part["t_close"].iloc[-1] == pd.Timestamp("2026-06-01 10:15", tz="America/New_York")
    cols = ["poc", "twap", "gap_bps", "slope_bps", "sharp", "cross_up", "cross_down"]
    pd.testing.assert_frame_equal(part[cols], full[cols].iloc[:3])
    # the bar closing at 10:15 can be acted on from the 10:15 tick
    assert df["timestamp"].iloc[part["entry_idx"].iloc[-1]] == part["t_close"].iloc[-1]


def test_cross_and_classification():
    n = 90
    ts = pd.date_range("2026-06-01 09:30", periods=n, freq="1min", tz="America/New_York")
    # 30 min falling, then a sharp sustained rise through the session mean
    price = np.concatenate([np.linspace(100, 99, 30), np.linspace(99, 110, 60)])
    df = pd.DataFrame(
        {"timestamp": ts, "open": price, "high": price + 0.02, "low": price - 0.02, "close": price}
    )
    bars = classify(bar_table(df, 15), SignalParams(slope_min=0.5, sharp_min=0.5))
    ups = bars[bars["cross_up"]]
    assert len(ups) == 1
    assert ups["signal"].iloc[0] == "long"
    assert ups["regime"].iloc[0] == "up"
    # with an unreachable slope requirement the same cross is only a weak one
    weak = classify(bar_table(df, 15), SignalParams(slope_min=1e6, sharp_min=0.5))
    assert weak.loc[weak["cross_up"], "signal"].iloc[0] == "weak_cross"


def test_five_minute_ticks_and_empty():
    df = _session(n=78)
    df["timestamp"] = pd.date_range(
        "2026-06-01 09:30", periods=78, freq="5min", tz="America/New_York"
    )
    bars = bar_table(df, 15)
    assert len(bars) == 26
    assert bars["slope_bps"].iloc[1] == pytest.approx(
        (bars["twap"].iloc[1] / bars["twap"].iloc[0] - 1) * 1e4 / 15
    )
    assert classify(bar_table(df.iloc[:1], 15)).empty
