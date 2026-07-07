"""Walk-forward ML sanity check: do TDC features add value over plain candles?

Compares out-of-sample AUC for predicting next-bar (excess) direction using
(a) baseline OHLC-derived features, (b) TDC profile features, (c) both.
Walk-forward splits are by forward DATE (never within a date) with an
expanding training window. This is a sanity check, not a headline result:
~59 forward dates is a tiny effective sample.

Usage:
    uv run --group research python research/ml_check.py
    uv run --group research python research/ml_check.py --interval 5m
"""

from __future__ import annotations

import argparse

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from common import RESEARCH_DIR
from study import prepare

BASELINE_FEATURES = ["ret_1", "gap_pct", "body_to_range", "close_location", "range_atr"]
TDC_FEATURES = [
    "poc_delta_atr",
    "close_minus_poc_atr",
    "va_break_up",
    "va_break_down",
    "profile_entropy",
    "profile_hhi",
    "skew",
    "kurtosis",
    "indecision_score",
    "value_area_width_pct",
    "poc_slope_atr",
]

MIN_TRAIN_DATES = 30
N_FOLDS = 5
BOOTSTRAP_SAMPLES = 5_000


def add_model_features(panel: pd.DataFrame) -> pd.DataFrame:
    panel = panel.copy()
    atr = panel["atr_14"].replace(0.0, np.nan)
    panel["range_atr"] = (panel["high"] - panel["low"]) / atr
    panel["close_minus_poc_atr"] = (panel["close"] - panel["poc_price"]) / atr
    panel["va_break_up"] = (panel["close"] > panel["value_area_high"]).astype(float)
    panel["va_break_down"] = (panel["close"] < panel["value_area_low"]).astype(float)
    panel["poc_slope_atr"] = panel["poc_slope_3"] / atr
    columns = set(BASELINE_FEATURES + TDC_FEATURES)
    return panel.dropna(subset=sorted(columns | {"xup"})).reset_index(drop=True)


def make_models() -> dict[str, object]:
    return {
        "logistic": make_pipeline(
            StandardScaler(),
            LogisticRegression(max_iter=2000, C=1.0),
        ),
        "hist_gbm": HistGradientBoostingClassifier(
            max_iter=150,
            max_depth=3,
            learning_rate=0.05,
            random_state=42,
        ),
    }


def walk_forward_predictions(
    panel: pd.DataFrame,
    features: list[str],
    model_name: str,
) -> pd.DataFrame:
    dates = np.sort(panel["fwd_date"].unique())
    test_dates = dates[MIN_TRAIN_DATES:]
    blocks = np.array_split(test_dates, N_FOLDS)

    predictions = []
    for block in blocks:
        if len(block) == 0:
            continue
        train = panel[panel["fwd_date"] < block[0]]
        test = panel[panel["fwd_date"].isin(block)]
        model = make_models()[model_name]
        model.fit(train[features], train["xup"].astype(int))
        scores = model.predict_proba(test[features])[:, 1]
        predictions.append(
            pd.DataFrame(
                {
                    "fwd_date": test["fwd_date"].to_numpy(),
                    "y": test["xup"].astype(int).to_numpy(),
                    "score": scores,
                },
            ),
        )
    return pd.concat(predictions, ignore_index=True)


def pooled_auc(predictions: pd.DataFrame) -> float:
    if predictions["y"].nunique() < 2:
        return np.nan
    return float(roc_auc_score(predictions["y"], predictions["score"]))


def auc_diff_bootstrap(
    predictions_a: pd.DataFrame,
    predictions_b: pd.DataFrame,
    seed: int = 42,
) -> dict[str, float]:
    """Date-cluster bootstrap CI for AUC(a) - AUC(b) on identical test rows."""
    dates = np.sort(predictions_a["fwd_date"].unique())
    a_by_date = dict(tuple(predictions_a.groupby("fwd_date")))
    b_by_date = dict(tuple(predictions_b.groupby("fwd_date")))
    rng = np.random.default_rng(seed)

    draws = np.full(BOOTSTRAP_SAMPLES, np.nan)
    for i in range(BOOTSTRAP_SAMPLES):
        sampled = rng.choice(dates, size=len(dates), replace=True)
        sample_a = pd.concat([a_by_date[d] for d in sampled], ignore_index=True)
        sample_b = pd.concat([b_by_date[d] for d in sampled], ignore_index=True)
        draws[i] = pooled_auc(sample_a) - pooled_auc(sample_b)
    valid = draws[np.isfinite(draws)]
    low, high = np.percentile(valid, [2.5, 97.5])
    return {"ci_low": float(low), "ci_high": float(high)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interval", default="30m")
    parser.add_argument("--raw", action="store_true")
    args = parser.parse_args()

    label = f"{args.interval}{'-raw' if args.raw else '-excess'}"
    panel = add_model_features(prepare(args.interval, args.raw))
    print(f"[{label}] modeling panel: {len(panel)} obs, {panel['fwd_date'].nunique()} dates")

    feature_sets = {
        "baseline_ohlc": BASELINE_FEATURES,
        "tdc_only": TDC_FEATURES,
        "combined": BASELINE_FEATURES + TDC_FEATURES,
    }

    rows = []
    all_predictions: dict[tuple[str, str], pd.DataFrame] = {}
    for model_name in ("logistic", "hist_gbm"):
        for set_name, features in feature_sets.items():
            predictions = walk_forward_predictions(panel, features, model_name)
            all_predictions[(model_name, set_name)] = predictions
            rows.append(
                {
                    "model": model_name,
                    "features": set_name,
                    "auc": pooled_auc(predictions),
                    "accuracy": float(((predictions["score"] > 0.5) == predictions["y"]).mean()),
                    "n_test": len(predictions),
                },
            )

    diff_rows = []
    for model_name in ("logistic", "hist_gbm"):
        for challenger in ("tdc_only", "combined"):
            diff = auc_diff_bootstrap(
                all_predictions[(model_name, challenger)],
                all_predictions[(model_name, "baseline_ohlc")],
            )
            observed = (
                pooled_auc(all_predictions[(model_name, challenger)])
                - pooled_auc(all_predictions[(model_name, "baseline_ohlc")])
            )
            diff_rows.append(
                {
                    "model": model_name,
                    "comparison": f"{challenger} - baseline_ohlc",
                    "auc_diff": observed,
                    "ci_low": diff["ci_low"],
                    "ci_high": diff["ci_high"],
                },
            )

    auc_table = pd.DataFrame(rows)
    diff_table = pd.DataFrame(diff_rows)
    out_path = RESEARCH_DIR / "figures" / f"ml_check_{label}.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        f"# Walk-forward ML check ({label})\n\n"
        f"Panel: {len(panel)} observations; expanding train, {N_FOLDS} date-blocked folds.\n\n"
        "## Pooled out-of-sample AUC\n\n"
        + auc_table.to_markdown(index=False, floatfmt=".4f")
        + "\n\n## AUC difference vs baseline (date-cluster bootstrap 95% CI)\n\n"
        + diff_table.to_markdown(index=False, floatfmt=".4f")
        + "\n",
    )
    print(auc_table.to_string(index=False))
    print(diff_table.to_string(index=False))
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
