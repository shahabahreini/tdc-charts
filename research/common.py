"""Shared panel construction and inference utilities for the TDC study.

Key design decisions (see research/FINDINGS.md §Methodology):
- Predictors are strictly bar-i columns; outcomes are bar-(i+1) quantities
  computed per ticker, so no feature can leak future information.
- All tickers share the same ~60-session window, so bar observations are
  cross-sectionally correlated. Primary outcomes are SPY-excess returns and
  ALL inference uses a cluster bootstrap by forward date: entire dates are
  resampled with replacement, preserving the cross-sectional dependence.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd

RESEARCH_DIR = Path(__file__).resolve().parent
DATA_DIR = RESEARCH_DIR / "data"

BOOTSTRAP_SAMPLES = 10_000
SEED = 42


def load_panel(data_dir: Path = DATA_DIR) -> pd.DataFrame:
    """Load all cached per-ticker feature CSVs into one pooled panel."""
    frames = []
    for path in sorted(data_dir.glob("*_features.csv")):
        frame = pd.read_csv(path)
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
        frames.append(frame)
    if not frames:
        raise SystemExit(f"No feature CSVs in {data_dir}; run research/collect.py first.")
    panel = pd.concat(frames, ignore_index=True)
    panel["date"] = panel["timestamp"].dt.date
    return panel.sort_values(["ticker", "timestamp"]).reset_index(drop=True)


def add_targets(panel: pd.DataFrame) -> pd.DataFrame:
    """Attach bar-(i+1) outcomes per ticker; the last bar of each ticker is dropped."""
    panel = panel.copy()
    grouped = panel.groupby("ticker", sort=False)
    next_close = grouped["close"].shift(-1)
    panel["fwd_ret"] = next_close / panel["close"] - 1.0
    panel["fwd_up"] = panel["fwd_ret"] > 0
    panel["fwd_low"] = grouped["low"].shift(-1)
    panel["fwd_high"] = grouped["high"].shift(-1)
    panel["fwd_date"] = grouped["date"].shift(-1)
    # Range-normalized magnitude of the next move (volatility-expansion target).
    atr_pct = panel["atr_14"] / panel["close"]
    panel["fwd_abs_ret_atr"] = panel["fwd_ret"].abs() / atr_pct.replace(0.0, np.nan)

    spy = panel.loc[panel["ticker"] == "SPY", ["fwd_date", "fwd_ret"]].rename(
        columns={"fwd_ret": "spy_fwd_ret"},
    )
    panel = panel.merge(spy, on="fwd_date", how="left")
    panel["fwd_xret"] = panel["fwd_ret"] - panel["spy_fwd_ret"]
    panel["fwd_xup"] = panel["fwd_xret"] > 0
    return panel[panel["fwd_ret"].notna()].reset_index(drop=True)


def assert_causal_columns(panel: pd.DataFrame) -> None:
    """Fail loudly if any predictor column is not reproducible from a prefix.

    Spot check: rebuild indecision flags for one ticker on a truncated prefix
    is done in tests/test_features.py; here we only verify the structural
    invariant that all forward-looking columns are explicitly fwd_*-prefixed.
    """
    forward_columns = {c for c in panel.columns if c.startswith(("fwd_", "spy_fwd_"))}
    expected = {
        "fwd_ret", "fwd_up", "fwd_low", "fwd_high", "fwd_date",
        "fwd_abs_ret_atr", "spy_fwd_ret", "fwd_xret", "fwd_xup",
    }
    unexpected = forward_columns - expected
    if unexpected:
        raise AssertionError(f"Unrecognized forward columns: {unexpected}")


def cluster_bootstrap(
    panel: pd.DataFrame,
    statistic: Callable[[pd.DataFrame], float],
    *,
    n_samples: int = BOOTSTRAP_SAMPLES,
    seed: int = SEED,
) -> dict[str, float]:
    """Percentile bootstrap resampling entire forward dates (clusters).

    Returns the observed statistic, a 95% CI, and a two-sided p-value for
    H0: statistic == 0 (fraction of bootstrap draws on either side of zero).
    """
    observed = statistic(panel)
    codes, uniques = pd.factorize(panel["fwd_date"], sort=True)
    index_by_date = [np.flatnonzero(codes == k) for k in range(len(uniques))]
    n_dates = len(uniques)
    rng = np.random.default_rng(seed)

    draws = np.full(n_samples, np.nan)
    for i in range(n_samples):
        sampled = rng.integers(0, n_dates, size=n_dates)
        idx = np.concatenate([index_by_date[k] for k in sampled])
        draws[i] = statistic(panel.take(idx))
    valid = draws[np.isfinite(draws)]

    low, high = np.percentile(valid, [2.5, 97.5])
    p_low = float(np.mean(valid <= 0.0))
    p_high = float(np.mean(valid >= 0.0))
    p_value = min(1.0, 2.0 * min(p_low, p_high))
    return {
        "estimate": float(observed),
        "ci_low": float(low),
        "ci_high": float(high),
        "p_value": p_value,
        "n_obs": int(len(panel)),
        "n_dates": int(len(dates)),
        "n_valid_draws": int(len(valid)),
    }


def benjamini_hochberg(p_values: list[float]) -> list[float]:
    """BH q-values (adjusted p-values) preserving input order."""
    p = np.asarray(p_values, dtype=float)
    order = np.argsort(p)
    ranked = p[order] * len(p) / (np.arange(len(p)) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty_like(ranked)
    q[order] = np.clip(ranked, 0.0, 1.0)
    return q.tolist()


def per_ticker_sign_consistency(
    panel: pd.DataFrame,
    statistic: Callable[[pd.DataFrame], float],
) -> dict[str, float]:
    """Fraction of tickers whose own-sample statistic matches the pooled sign."""
    pooled_sign = np.sign(statistic(panel))
    signs = []
    for _, group in panel.groupby("ticker"):
        value = statistic(group)
        if np.isfinite(value) and value != 0:
            signs.append(np.sign(value))
    matches = sum(1 for s in signs if s == pooled_sign)
    return {
        "n_tickers": len(signs),
        "n_matching_sign": matches,
        "share_matching": matches / len(signs) if signs else np.nan,
    }
