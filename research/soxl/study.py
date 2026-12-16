"""SOXL.NE bar-POC / session-TWAP signal study. Procedure: research/soxl/FINDINGS.md §1.

Run: uv run --group research python research/soxl/study.py
Writes research/soxl/out/results.json and panels.pkl (inputs of report.py).
"""

from __future__ import annotations

import json
import pickle
import sys
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common import benjamini_hochberg  # noqa: E402

from tdc.signals import SignalParams, bar_table, classify  # noqa: E402

DATA, OUT = HERE / "data", HERE / "out"
TZ = "America/Toronto"
CUTOFF = pd.Timestamp("2026-11-09").date()  # first day with 1m coverage
HORIZONS = (15, 30, 60)
PRIMARY_BAR, PRIMARY_H = 15, 30
COST_BPS = {"ne": (12.0, 24.0), "us": (3.0, 6.0)}
SLOPE_GRID, SHARP_GRID = (0.25, 0.5, 1.0, 2.0), (0.25, 0.5, 1.0)
FLAT_SLOPE, STRETCH_ATR = 0.1, 2.0
MIN_EVENTS = 30
N_BOOT, N_NULL, SEED = 5000, 300, 42
BLOCK = 5


# ---------------------------------------------------------------- data


def load(tag: str) -> list[tuple[object, pd.DataFrame]]:
    df = pd.read_csv(DATA / f"{tag}.csv.gz")
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True).dt.tz_convert(TZ)
    df = df.sort_values("timestamp")
    return [(d, g.reset_index(drop=True)) for d, g in df.groupby(df["timestamp"].dt.date)]


def session_events(sess: pd.DataFrame, bar_minutes: int, tick: float) -> pd.DataFrame:
    """bar_table plus forward outcomes (the only place future data is read)."""
    bars = bar_table(sess, bar_minutes, tick_minutes=tick)
    if len(bars) < 3:
        return bars.iloc[0:0]
    o, c = sess["open"].to_numpy(float), sess["close"].to_numpy(float)
    hi, lo = sess["high"].to_numpy(float), sess["low"].to_numpy(float)
    n, j = len(sess), bars["entry_idx"].to_numpy()
    for h in HORIZONS:
        k = j + int(round(h / tick)) - 1
        ok = (j >= 0) & (k < n)
        fwd = np.full(len(bars), np.nan)
        fwd[ok] = (c[k[ok]] / o[j[ok]] - 1.0) * 1e4
        bars[f"fwd{h}"] = fwd
    mfe, mae = np.full(len(bars), np.nan), np.full(len(bars), np.nan)
    span = int(round(PRIMARY_H / tick))
    for i, jj in enumerate(j):
        if jj >= 0 and jj + span <= n:
            mfe[i] = (hi[jj : jj + span].max() / o[jj] - 1.0) * 1e4
            mae[i] = (lo[jj : jj + span].min() / o[jj] - 1.0) * 1e4
    bars["mfe"], bars["mae"] = mfe, mae

    side = np.sign(bars["gap_bps"].to_numpy())
    nb = len(bars)
    back4, rev2 = np.full(nb, np.nan), np.full(nb, np.nan)
    for i in range(nb):
        if i + 4 < nb and side[i] != 0:
            back4[i] = float(np.any(side[i + 1 : i + 5] != side[i]))
        if i + 2 < nb and side[i] != 0:
            rev2[i] = float(np.any(side[i + 1 : i + 3] != side[i]))
    bars["back4"], bars["rev2"] = back4, rev2
    bars["slot"] = bars["t_start"].dt.strftime("%H:%M")
    return bars


def build_panel(sessions, bar_minutes: int, symbol: str, tick: float) -> pd.DataFrame:
    parts = []
    for date, sess in sessions:
        ev = session_events(sess, bar_minutes, tick)
        if len(ev):
            ev["date"], ev["symbol"] = date, symbol
            parts.append(ev)
    panel = pd.concat(parts, ignore_index=True)
    for h in HORIZONS:
        panel[f"abn{h}"] = panel[f"fwd{h}"] - panel.groupby("slot")[f"fwd{h}"].transform("mean")
    return panel


# ---------------------------------------------------------------- nulls


def simulate(sess: pd.DataFrame, rng: np.random.Generator, kind: str) -> pd.DataFrame:
    """Sign-flip (driftless random walk) or block-shuffled copy of one session."""
    o, h, lo, c = (np.log(sess[k].to_numpy(float)) for k in ("open", "high", "low", "close"))
    prev = np.concatenate([[o[0]], c[:-1]])
    moves = np.stack([o - prev, h - prev, lo - prev, c - prev])  # 4 x n
    n = moves.shape[1]
    if kind == "flip":
        s = rng.choice([-1.0, 1.0], size=n)
        flipped = moves * s
        neg = s < 0
        flipped[1, neg], flipped[2, neg] = -moves[2, neg], -moves[1, neg]
        moves = flipped
    else:
        blocks = [np.arange(a, min(a + BLOCK, n)) for a in range(0, n, BLOCK)]
        order = rng.permutation(len(blocks))
        moves = moves[:, np.concatenate([blocks[i] for i in order])]
    base = o[0] + np.concatenate([[0.0], np.cumsum(moves[3])[:-1]])
    out = sess[["timestamp"]].copy()
    for name, row in zip(("open", "high", "low", "close"), moves, strict=True):
        out[name] = np.exp(base + row)
    return out


# ---------------------------------------------------------------- statistics


def strong_mask(p: pd.DataFrame, slope_min: float, sharp_min: float) -> pd.Series:
    return p["cross_up"] & (p["slope_bps"] >= slope_min) & (p["sharp"] >= sharp_min)


def make_stats(slope_min: float, sharp_min: float, null_back4: float = 0.0) -> dict[str, Callable]:
    a = f"abn{PRIMARY_H}"

    def s1(p):
        up = p[p["cross_up"] & p[a].notna()]
        m = strong_mask(up, slope_min, sharp_min)
        return up.loc[m, a].mean() - up.loc[~m, a].mean()

    def s2(p):
        st = p[(p["gap_atr"].abs() >= STRETCH_ATR) & p["back4"].notna()]
        return st["back4"].mean() - null_back4

    def s3(p):
        x = p[(p["cross_up"] | p["cross_down"]) & p["rev2"].notna()]
        flat = x["slope_bps"].abs() < FLAT_SLOPE
        return x.loc[flat, "rev2"].mean() - x.loc[~flat, "rev2"].mean()

    def s4(p):
        return p.loc[p["cross_down"], a].mean()

    return {"S1": s1, "S2": s2, "S3": s3, "S4": s4}


def boot(panel: pd.DataFrame, stat: Callable, seed: int = SEED) -> dict[str, float]:
    codes, uniq = pd.factorize(panel["date"], sort=True)
    idx = [np.flatnonzero(codes == k) for k in range(len(uniq))]
    rng = np.random.default_rng(seed)
    draws = np.array(
        [
            stat(
                panel.take(np.concatenate([idx[k] for k in rng.integers(0, len(uniq), len(uniq))]))
            )
            for _ in range(N_BOOT)
        ]
    )
    v = draws[np.isfinite(draws)]
    lo, hi = np.percentile(v, [2.5, 97.5])
    p = min(1.0, 2.0 * min(np.mean(v <= 0), np.mean(v >= 0)))
    return {"est": float(stat(panel)), "lo": float(lo), "hi": float(hi), "p": float(p)}


def null_runs(
    sessions, symbol: str, tick: float, kind: str, stats: dict, seed: int
) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(N_NULL):
        sim = [(d, simulate(s, rng, kind)) for d, s in sessions]
        p = build_panel(sim, PRIMARY_BAR, symbol, tick)
        row = {k: f(p) for k, f in stats.items()}
        st = p[(p["gap_atr"].abs() >= STRETCH_ATR) & p["back4"].notna()]
        row["back4_rate"] = st["back4"].mean()
        rows.append(row)
    return pd.DataFrame(rows)


def rule_returns(panel: pd.DataFrame, mask: pd.Series, costs) -> dict:
    sub = panel[mask & panel[f"fwd{PRIMARY_H}"].notna()]
    out = {"n": int(len(sub)), "n_days": int(sub["date"].nunique())}
    if len(sub) < 5:
        return out
    f = f"fwd{PRIMARY_H}"
    out["gross"] = boot(sub, lambda p: p[f].mean())
    out["abnormal"] = boot(sub, lambda p: p[f"abn{PRIMARY_H}"].mean())
    for cost in costs:
        out[f"net{int(cost)}"] = boot(sub, lambda p, cost=cost: p[f].mean() - cost)
    out["win_rate"] = float((sub[f] > 0).mean())
    out["mfe"], out["mae"] = float(sub["mfe"].mean()), float(sub["mae"].mean())
    return out


# ---------------------------------------------------------------- main


def choose_thresholds(disc: pd.DataFrame) -> tuple[float, float, list[dict]]:
    a = f"abn{PRIMARY_H}"
    up = disc[disc["cross_up"] & disc[a].notna()]
    grid, best = [], None
    for sl in SLOPE_GRID:
        for sh in SHARP_GRID:
            m = strong_mask(up, sl, sh)
            cell = {
                "slope_min": sl,
                "sharp_min": sh,
                "n": int(m.sum()),
                "abn": float(up.loc[m, a].mean()) if m.any() else None,
            }
            grid.append(cell)
            if cell["n"] >= MIN_EVENTS and (best is None or cell["abn"] > best["abn"] + 1e-9):
                best = cell
    if best is None:
        best = {"slope_min": SLOPE_GRID[0], "sharp_min": SHARP_GRID[0]}
    return best["slope_min"], best["sharp_min"], grid


def main() -> None:
    OUT.mkdir(exist_ok=True)
    raw = {tag: load(tag) for tag in ("ne_1m", "us_1m", "ne_5m", "us_5m")}
    disc_sessions = {s: [x for x in raw[f"{s}_5m"] if x[0] < CUTOFF] for s in ("ne", "us")}
    late5 = {s: [x for x in raw[f"{s}_5m"] if x[0] >= CUTOFF] for s in ("ne", "us")}

    disc = pd.concat(
        [build_panel(disc_sessions[s], PRIMARY_BAR, s, 5.0) for s in ("ne", "us")],
        ignore_index=True,
    )
    slope_min, sharp_min, grid = choose_thresholds(disc)
    print(f"Frozen thresholds: slope_min={slope_min} sharp_min={sharp_min}")
    params = SignalParams(slope_min, sharp_min, FLAT_SLOPE, STRETCH_ATR)

    results: dict = {
        "thresholds": {
            "slope_min": slope_min,
            "sharp_min": sharp_min,
            "flat_slope": FLAT_SLOPE,
            "stretch_atr": STRETCH_ATR,
        },
        "grid": grid,
        "sessions": {k: len(v) for k, v in raw.items()}
        | {"discovery_ne": len(disc_sessions["ne"]), "discovery_us": len(disc_sessions["us"])},
        "tests": {},
    }
    panels = {"disc_15": classify(disc, params)}

    test_sets = {
        "ne_1m": (raw["ne_1m"], "ne", 1.0),
        "us_1m": (raw["us_1m"], "us", 1.0),
        "ne_5m_late": (late5["ne"], "ne", 5.0),
        "us_5m_late": (late5["us"], "us", 5.0),
    }
    for name, (sessions, sym, tick) in test_sets.items():
        panel = classify(build_panel(sessions, PRIMARY_BAR, sym, tick), params)
        panels[f"{name}_15"] = panel
        res: dict = {
            "n_sessions": len(sessions),
            "n_bars": int(len(panel)),
            "n_cross_up": int(panel["cross_up"].sum()),
            "n_strong": int((panel["signal"] == "long").sum()),
        }
        if tick == 1.0:  # nulls only on the 1m test sets
            base = make_stats(slope_min, sharp_min)
            nulls = {
                k: null_runs(sessions, sym, tick, k, base, SEED + i)
                for i, k in enumerate(("flip", "block"))
            }
            null_back4 = float(nulls["flip"]["back4_rate"].mean())
            stats = make_stats(slope_min, sharp_min, null_back4)
            res["null_back4_flip"] = null_back4
            res["null_back4_block"] = float(nulls["block"]["back4_rate"].mean())
            res["hyp"] = {}
            for key, fn in stats.items():
                h = boot(panel, fn)
                for kind, nd in nulls.items():
                    col = nd[key] - (null_back4 if key == "S2" and kind == "flip" else 0.0)
                    if key == "S2" and kind == "block":
                        col = nd["back4_rate"] - null_back4
                    v = col.dropna()
                    h[f"null_{kind}"] = [
                        float(np.percentile(v, 2.5)),
                        float(np.percentile(v, 97.5)),
                    ]
                res["hyp"][key] = h
            q = benjamini_hochberg([res["hyp"][k]["p"] for k in ("S1", "S2", "S3", "S4")])
            for k, qv in zip(("S1", "S2", "S3", "S4"), q, strict=True):
                res["hyp"][k]["q"] = qv
            panels[f"{name}_nulls"] = nulls
        else:
            res["hyp"] = {
                k: {"est": float(f(panel))} for k, f in make_stats(slope_min, sharp_min).items()
            }

        costs = COST_BPS[sym]
        res["rules"] = {
            "strong_cross_long": rule_returns(panel, panel["signal"] == "long", costs),
            "weak_cross_long": rule_returns(panel, panel["signal"] == "weak_cross", costs),
            "any_cross_up_long": rule_returns(panel, panel["cross_up"], costs),
            "stretch_low_long": rule_returns(
                panel, (panel["gap_atr"] <= -STRETCH_ATR) & (panel["regime"] != "down"), costs
            ),
            "after_cross_down": rule_returns(panel, panel["cross_down"], costs),
            "all_bars": rule_returns(panel, panel["cross_up"] | ~panel["cross_up"], costs),
        }
        results["tests"][name] = res
        print(name, json.dumps(res["hyp"], indent=None, default=float)[:600])

    # Sensitivity panels (exploratory): other bar sizes on the 1m sets.
    for name in ("ne_1m", "us_1m"):
        sessions, sym, tick = test_sets[name]
        for bm in (5, 30):
            panels[f"{name}_{bm}"] = classify(build_panel(sessions, bm, sym, tick), params)
    for s in ("ne", "us"):
        panels[f"{s}_5m_all_15"] = classify(build_panel(raw[f"{s}_5m"], 15, s, 5.0), params)

    (OUT / "results.json").write_text(json.dumps(results, indent=1, default=float))
    with open(OUT / "panels.pkl", "wb") as fh:
        pickle.dump(panels, fh)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
