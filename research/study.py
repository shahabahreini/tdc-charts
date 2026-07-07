"""Pre-registered hypothesis tests for TDC predictive value.

Hypotheses H1-H5 are frozen in research/FINDINGS.md BEFORE this script's
first results run (see git history). All predictors are bar-i features; all
outcomes are bar-(i+1) quantities. SPY is used only as the excess-return
benchmark and is excluded from every test subset. Inference: cluster
bootstrap by forward date (research/common.py), Benjamini-Hochberg across
the 8 primary hypotheses.

Usage:
    uv run --group research python research/study.py                # 30m panel, excess returns
    uv run --group research python research/study.py --interval 5m  # sensitivity
    uv run --group research python research/study.py --raw          # raw instead of excess returns
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from common import (
    DATA_DIR,
    RESEARCH_DIR,
    add_targets,
    assert_causal_columns,
    benjamini_hochberg,
    cluster_bootstrap,
    load_panel,
    per_ticker_sign_consistency,
)

MIN_SUBSET = 20


def prepare(interval: str, raw_returns: bool) -> pd.DataFrame:
    data_dir = DATA_DIR if interval == "30m" else DATA_DIR / interval
    panel = add_targets(load_panel(data_dir))
    assert_causal_columns(panel)
    panel = panel.groupby("ticker", group_keys=False).apply(_add_ret_1)
    if raw_returns:
        panel["xret"] = panel["fwd_ret"]
        panel["xup"] = panel["fwd_up"]
    else:
        panel["xret"] = panel["fwd_xret"]
        panel["xup"] = panel["fwd_xup"]
    panel = panel[panel["ticker"] != "SPY"]
    panel = panel[~panel["profile_degenerate"].astype(bool)]
    return panel[panel["xret"].notna()].reset_index(drop=True)


def _add_ret_1(group: pd.DataFrame) -> pd.DataFrame:
    group = group.copy()
    group["ret_1"] = group["close"].pct_change()
    return group


# --- Hypothesis statistics (each returns NaN when a subgroup is too small) ---


def h1a_poc_support(df: pd.DataFrame) -> float:
    s = df[(df["close"] > df["poc_price"]) & (df["close"] > df["low"])]
    if len(s) < MIN_SUBSET:
        return np.nan
    observed = (s["fwd_low"] > s["poc_price"]).mean()
    # Analytic placebo: level drawn U[low, close] gives P(fwd_low > level)
    # = clip((fwd_low - low) / (close - low), 0, 1) per bar.
    placebo = ((s["fwd_low"] - s["low"]) / (s["close"] - s["low"])).clip(0.0, 1.0)
    return float(observed - placebo.mean())


def h1b_poc_resistance(df: pd.DataFrame) -> float:
    s = df[(df["close"] < df["poc_price"]) & (df["high"] > df["close"])]
    if len(s) < MIN_SUBSET:
        return np.nan
    observed = (s["fwd_high"] < s["poc_price"]).mean()
    placebo = ((s["high"] - s["fwd_high"]) / (s["high"] - s["close"])).clip(0.0, 1.0)
    return float(observed - placebo.mean())


def h2_poc_drift(df: pd.DataFrame) -> float:
    up = df[df["poc_delta"] > 0]
    down = df[df["poc_delta"] < 0]
    if min(len(up), len(down)) < MIN_SUBSET:
        return np.nan
    return float(up["xup"].mean() - down["xup"].mean())


def h2_baseline_momentum(df: pd.DataFrame) -> float:
    up = df[df["ret_1"] > 0]
    down = df[df["ret_1"] < 0]
    if min(len(up), len(down)) < MIN_SUBSET:
        return np.nan
    return float(up["xup"].mean() - down["xup"].mean())


def h3a_va_breakout_up(df: pd.DataFrame) -> float:
    outside = df[df["close"] > df["value_area_high"]]
    inside = df[(df["close"] <= df["value_area_high"]) & (df["close"] >= df["value_area_low"])]
    if min(len(outside), len(inside)) < MIN_SUBSET:
        return np.nan
    return float(outside["xret"].mean() - inside["xret"].mean())


def h3b_va_breakout_down(df: pd.DataFrame) -> float:
    outside = df[df["close"] < df["value_area_low"]]
    inside = df[(df["close"] <= df["value_area_high"]) & (df["close"] >= df["value_area_low"])]
    if min(len(outside), len(inside)) < MIN_SUBSET:
        return np.nan
    return float(outside["xret"].mean() - inside["xret"].mean())


def h4a_indecision_volatility(df: pd.DataFrame) -> float:
    scored = df[df["indecision_threshold"].notna() & df["fwd_abs_ret_atr"].notna()]
    flagged = scored[scored["indecision_flag"].astype(bool)]
    calm = scored[~scored["indecision_flag"].astype(bool)]
    if min(len(flagged), len(calm)) < MIN_SUBSET:
        return np.nan
    return float(flagged["fwd_abs_ret_atr"].median() - calm["fwd_abs_ret_atr"].median())


def h4b_indecision_direction(df: pd.DataFrame) -> float:
    scored = df[df["indecision_threshold"].notna()]
    flagged = scored[scored["indecision_flag"].astype(bool)]
    calm = scored[~scored["indecision_flag"].astype(bool)]
    if min(len(flagged), len(calm)) < MIN_SUBSET:
        return np.nan
    return float(flagged["xret"].mean() - calm["xret"].mean())


def h5_skew_exhaustion(df: pd.DataFrame) -> float:
    s = df[df["skew"].notna() & df["xret"].notna()]
    if len(s) < MIN_SUBSET or s["skew"].nunique() < 3:
        return np.nan
    rho, _ = spearmanr(s["skew"], s["xret"])
    return float(rho)


def h5_skew_terciles(df: pd.DataFrame) -> float:
    s = df[df["skew"].notna()]
    if len(s) < 3 * MIN_SUBSET:
        return np.nan
    low_cut, high_cut = s["skew"].quantile([1 / 3, 2 / 3])
    top = s[s["skew"] >= high_cut]
    bottom = s[s["skew"] <= low_cut]
    if min(len(top), len(bottom)) < MIN_SUBSET:
        return np.nan
    return float(top["xup"].mean() - bottom["xup"].mean())


PRIMARY: list[tuple[str, str, Callable[[pd.DataFrame], float]]] = [
    ("H1a", "POC acts as support (vs placebo level)", h1a_poc_support),
    ("H1b", "POC acts as resistance (vs placebo level)", h1b_poc_resistance),
    ("H2", "POC drift sign predicts next-bar direction", h2_poc_drift),
    ("H3a", "Close above VA -> upward continuation", h3a_va_breakout_up),
    ("H3b", "Close below VA -> downward continuation", h3b_va_breakout_down),
    ("H4a", "Indecision flag -> volatility expansion", h4a_indecision_volatility),
    ("H4b", "Indecision flag -> directional edge", h4b_indecision_direction),
    ("H5", "Profile skew predicts next-bar return (rho)", h5_skew_exhaustion),
]

SECONDARY: list[tuple[str, str, Callable[[pd.DataFrame], float]]] = [
    ("H2-base", "Plain momentum baseline for H2", h2_baseline_momentum),
    ("H5-terc", "Skew top-vs-bottom tercile dP(up)", h5_skew_terciles),
]


def run(panel: pd.DataFrame, label: str) -> pd.DataFrame:
    rows = []
    for code, description, stat in PRIMARY + SECONDARY:
        result = cluster_bootstrap(panel, stat)
        consistency = per_ticker_sign_consistency(panel, stat)
        rows.append(
            {
                "id": code,
                "hypothesis": description,
                "estimate": result["estimate"],
                "ci_low": result["ci_low"],
                "ci_high": result["ci_high"],
                "p_value": result["p_value"],
                "n_obs": result["n_obs"],
                "n_dates": result["n_dates"],
                "tickers_same_sign": f"{consistency['n_matching_sign']}/{consistency['n_tickers']}",
            },
        )
        print(f"[{label}] {code}: est={result['estimate']:+.4f} p={result['p_value']:.4f}")

    table = pd.DataFrame(rows)
    n_primary = len(PRIMARY)
    q_values = benjamini_hochberg(table["p_value"].iloc[:n_primary].tolist())
    table["bh_q"] = q_values + [np.nan] * len(SECONDARY)
    table["verdict"] = [
        "supported"
        if (q is not None and not np.isnan(q) and q < 0.05 and (low > 0 or high < 0))
        else ("secondary" if i >= n_primary else "not supported")
        for i, (q, low, high) in enumerate(
            zip(table["bh_q"], table["ci_low"], table["ci_high"], strict=True),
        )
    ]
    return table


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interval", default="30m")
    parser.add_argument("--raw", action="store_true", help="Raw returns instead of SPY-excess")
    args = parser.parse_args()

    label = f"{args.interval}{'-raw' if args.raw else '-excess'}"
    panel = prepare(args.interval, args.raw)
    print(f"[{label}] panel: {len(panel)} obs, {panel['ticker'].nunique()} tickers, "
          f"{panel['fwd_date'].nunique()} forward dates")

    table = run(panel, label)
    out_dir = RESEARCH_DIR / "figures"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = Path(out_dir / f"study_results_{label}.md")
    out_path.write_text(
        f"# Hypothesis test results ({label})\n\n"
        f"Panel: {len(panel)} observations, {panel['ticker'].nunique()} tickers, "
        f"{panel['fwd_date'].nunique()} forward dates.\n\n"
        + table.to_markdown(index=False, floatfmt=".4f")
        + "\n",
    )
    print(table.to_string(index=False))
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
