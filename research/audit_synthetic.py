"""Audit the synthetic OHLC-bridge tick generator against real intraday profiles.

docs/TDC_project_plan.md §9.7 requires validating synthetic profiles against
real data before using them for anything predictive. This script builds TDC
features twice for the SAME daily bars — once from real Yahoo 30m sub-bars
(cached by research/collect.py) and once from `algorithm.mode="synthetic"` —
then compares profile-shape distributions.

Outputs:
    research/figures/synthetic_vs_real_<metric>.png   overlaid histograms
    research/figures/synthetic_audit_results.md       KS + Spearman tables

Run after `uv run python research/collect.py`:
    uv run python research/audit_synthetic.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy.stats import ks_2samp, spearmanr

from tdc.config import TDCConfig
from tdc.features import build_feature_frame
from tdc.logger import logger

RESEARCH_DIR = Path(__file__).resolve().parent
DATA_DIR = RESEARCH_DIR / "data"
FIGURES_DIR = RESEARCH_DIR / "figures"

TICKERS = ["AAPL", "SPY", "TSLA", "XOM", "JPM"]
METRICS = ["profile_entropy", "poc_location", "value_area_width_pct", "skew"]


def synthetic_config(ticker: str) -> TDCConfig:
    return TDCConfig(
        data={"ticker": ticker},
        algorithm={
            "mode": "synthetic",
            "nbins": 20,
            "synthetic_tick_count": 100,
            "random_seed": 42,
            "enable_volume_weighting": True,
            "value_area_ratio": 0.68,
            "poc_tie_policy": "midpoint",
        },
        rendering={"enable_chart": False},
    )


def add_poc_location(features: pd.DataFrame) -> pd.DataFrame:
    price_range = features["high"] - features["low"]
    features = features.copy()
    features["poc_location"] = np.where(
        price_range > 0,
        (features["poc_price"] - features["low"]) / price_range,
        np.nan,
    )
    return features


def load_pairs() -> tuple[pd.DataFrame, pd.DataFrame]:
    real_frames: list[pd.DataFrame] = []
    synth_frames: list[pd.DataFrame] = []
    for ticker in TICKERS:
        real_path = DATA_DIR / f"{ticker}_features.csv"
        parent_path = DATA_DIR / f"{ticker}_parent.csv"
        if not real_path.exists() or not parent_path.exists():
            logger.warning("%s: cached data missing, run research/collect.py first", ticker)
            continue
        real = pd.read_csv(real_path)
        parent = pd.read_csv(parent_path)
        synth = build_feature_frame(parent, synthetic_config(ticker))
        synth.insert(0, "ticker", ticker)
        real_frames.append(add_poc_location(real))
        synth_frames.append(add_poc_location(synth))
    if not real_frames:
        raise SystemExit("No cached ticker data found under research/data/.")
    return pd.concat(real_frames, ignore_index=True), pd.concat(synth_frames, ignore_index=True)


def ks_table(real: pd.DataFrame, synth: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for metric in METRICS:
        real_values = real[metric].dropna()
        synth_values = synth[metric].dropna()
        result = ks_2samp(real_values, synth_values)
        rows.append(
            {
                "metric": metric,
                "real_mean": real_values.mean(),
                "synthetic_mean": synth_values.mean(),
                "ks_stat": result.statistic,
                "p_value": result.pvalue,
            },
        )
    return pd.DataFrame(rows)


def paired_spearman(real: pd.DataFrame, synth: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for metric in ("poc_location", "value_area_width_pct"):
        merged = pd.merge(
            real[["ticker", "timestamp", metric]],
            synth[["ticker", "timestamp", metric]],
            on=["ticker", "timestamp"],
            suffixes=("_real", "_synth"),
        ).dropna()
        rho, p_value = spearmanr(merged[f"{metric}_real"], merged[f"{metric}_synth"])
        rows.append(
            {"metric": metric, "n_bars": len(merged), "spearman_rho": rho, "p_value": p_value},
        )
    return pd.DataFrame(rows)


def write_histograms(real: pd.DataFrame, synth: pd.DataFrame) -> None:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    for metric in METRICS:
        figure = go.Figure()
        figure.add_trace(
            go.Histogram(x=real[metric], name="real (30m sub-bars)", opacity=0.6, nbinsx=30),
        )
        figure.add_trace(
            go.Histogram(x=synth[metric], name="synthetic (OHLC bridge)", opacity=0.6, nbinsx=30),
        )
        figure.update_layout(
            barmode="overlay",
            title=f"Real vs synthetic profile: {metric}",
            xaxis_title=metric,
            yaxis_title="bars",
        )
        figure.write_image(FIGURES_DIR / f"synthetic_vs_real_{metric}.png", scale=2)


def main() -> None:
    real, synth = load_pairs()
    ks_results = ks_table(real, synth)
    spearman_results = paired_spearman(real, synth)
    write_histograms(real, synth)

    lines = [
        "# Synthetic-vs-real profile audit",
        "",
        f"Tickers: {', '.join(TICKERS)}; bars compared: {len(real)}",
        "",
        "## Distribution comparison (two-sample KS)",
        "",
        ks_results.to_markdown(index=False, floatfmt=".4f"),
        "",
        "## Paired per-bar agreement (Spearman)",
        "",
        spearman_results.to_markdown(index=False, floatfmt=".4f"),
        "",
    ]
    output_path = FIGURES_DIR / "synthetic_audit_results.md"
    output_path.write_text("\n".join(lines))
    logger.info("Wrote %s", output_path)
    print(ks_results.to_string(index=False))
    print(spearman_results.to_string(index=False))


if __name__ == "__main__":
    main()
