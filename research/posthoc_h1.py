"""POST-HOC diagnostic for the H1 reversal (not pre-registered).

The pre-registered H1 tests found next-bar price crosses the prior POC
MORE often than a uniform placebo level — the opposite of support/resistance,
suggesting a "POC magnet" (reversion to the value node). But POC occupies a
systematic location inside the bar, so the uniform placebo may lose simply
because of WHERE POCs sit, not because the own-bar POC is special.

Diagnostic: location-matched permutation. Keep every bar's outcome, but swap
the RELATIVE POC positions between bars (within the conditioning subset).
If the observed statistic is typical of the permutation distribution, the
magnet effect is a mechanical location artifact; if it is significantly more
negative, the own-bar POC specifically attracts next-bar price.

Usage:
    uv run --group research python research/posthoc_h1.py
"""

from __future__ import annotations

import argparse

import numpy as np
import pandas as pd
from study import prepare

N_PERMUTATIONS = 10_000
SEED = 42


def h1a_frame(panel: pd.DataFrame) -> pd.DataFrame:
    s = panel[(panel["close"] > panel["poc_price"]) & (panel["close"] > panel["low"])].copy()
    s["poc_rel"] = (s["poc_price"] - s["low"]) / (s["close"] - s["low"])
    return s


def h1b_frame(panel: pd.DataFrame) -> pd.DataFrame:
    s = panel[(panel["close"] < panel["poc_price"]) & (panel["high"] > panel["close"])].copy()
    s["poc_rel"] = (s["high"] - s["poc_price"]) / (s["high"] - s["close"])
    return s


def statistic_a(s: pd.DataFrame, poc_rel: np.ndarray) -> float:
    level = s["low"].to_numpy() + poc_rel * (s["close"].to_numpy() - s["low"].to_numpy())
    observed = float((s["fwd_low"].to_numpy() > level).mean())
    placebo = np.clip(
        (s["fwd_low"].to_numpy() - s["low"].to_numpy())
        / (s["close"].to_numpy() - s["low"].to_numpy()),
        0.0,
        1.0,
    )
    return observed - float(placebo.mean())


def statistic_b(s: pd.DataFrame, poc_rel: np.ndarray) -> float:
    level = s["high"].to_numpy() - poc_rel * (s["high"].to_numpy() - s["close"].to_numpy())
    observed = float((s["fwd_high"].to_numpy() < level).mean())
    placebo = np.clip(
        (s["high"].to_numpy() - s["fwd_high"].to_numpy())
        / (s["high"].to_numpy() - s["close"].to_numpy()),
        0.0,
        1.0,
    )
    return observed - float(placebo.mean())


def permutation_test(s: pd.DataFrame, statistic, label: str) -> dict[str, float]:
    rng = np.random.default_rng(SEED)
    poc_rel = s["poc_rel"].to_numpy()
    observed = statistic(s, poc_rel)

    draws = np.empty(N_PERMUTATIONS)
    for i in range(N_PERMUTATIONS):
        draws[i] = statistic(s, rng.permutation(poc_rel))
    # One-sided: is the own-bar POC MORE magnetic (more negative stat) than
    # location-matched levels from other bars?
    p_value = float(np.mean(draws <= observed))
    result = {
        "observed": observed,
        "perm_mean": float(draws.mean()),
        "perm_p2.5": float(np.percentile(draws, 2.5)),
        "perm_p97.5": float(np.percentile(draws, 97.5)),
        "p_one_sided": p_value,
        "n_bars": len(s),
        "mean_poc_rel": float(poc_rel.mean()),
    }
    print(f"{label}: observed={observed:+.4f} perm_mean={result['perm_mean']:+.4f} "
          f"perm95%=[{result['perm_p2.5']:+.4f},{result['perm_p97.5']:+.4f}] "
          f"p={p_value:.4f} mean_poc_rel={result['mean_poc_rel']:.3f} n={len(s)}")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interval", default="30m")
    args = parser.parse_args()

    panel = prepare(args.interval, raw_returns=False)
    results = {
        "H1a (support side)": permutation_test(h1a_frame(panel), statistic_a, "H1a"),
        "H1b (resistance side)": permutation_test(h1b_frame(panel), statistic_b, "H1b"),
    }
    rows = pd.DataFrame(results).T.reset_index(names="test")
    out_path = __import__("pathlib").Path(__file__).resolve().parent / "figures"
    out_path.mkdir(parents=True, exist_ok=True)
    (out_path / f"posthoc_h1_{args.interval}.md").write_text(
        "# Post-hoc H1 location-matched permutation (NOT pre-registered)\n\n"
        + rows.to_markdown(index=False, floatfmt=".4f")
        + "\n\nIf `observed` lies inside the permutation 95% band, the POC-magnet\n"
        "effect is explained by WHERE POCs sit inside the bar (mechanical),\n"
        "not by the own-bar POC being specifically attractive.\n",
    )


if __name__ == "__main__":
    main()
