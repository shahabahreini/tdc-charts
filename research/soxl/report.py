"""Build the visual report for the SOXL study from study.py's outputs.

Run: uv run --group research python research/soxl/report.py  ->  research/soxl/report.html
"""

from __future__ import annotations

import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from study import OUT, PRIMARY_H, STRETCH_ATR, build_panel, load, simulate

from tdc.signals import SignalParams, bar_table, classify

HERE = Path(__file__).resolve().parent
R = json.loads((OUT / "results.json").read_text())
# Local file written by study.py in this repo (trusted).
P = pickle.loads((OUT / "panels.pkl").read_bytes())
TH = R["thresholds"]
PARAMS = SignalParams(TH["slope_min"], TH["sharp_min"], TH["flat_slope"], TH["stretch_atr"])
RAW = {"ne": load("ne_1m"), "us": load("us_1m")}
NAMES = {"ne": "SOXL.NE", "us": "US SOXL"}
# Colour tokens, resolved per theme in the page.
S1, S2, S3, MUTED = "@s1", "@s2", "@s3", "@muted"


def r1(x) -> list:
    return [None if not np.isfinite(v) else round(float(v), 2) for v in np.asarray(x, float)]


# ------------------------------------------------------------------ figures


def fig_forest() -> list[dict]:
    out = []
    for title, keys, unit, scale in (
        ("Return claims (bps over 30 min)", ("S1", "S4"), "bps", 1.0),
        ("Probability claims (percentage points)", ("S2", "S3"), "pp", 100.0),
    ):
        labels, est, lo, hi, n_lo, n_hi = [], [], [], [], [], []
        for key in keys:
            for ds in ("ne_1m", "us_1m"):
                h = R["tests"][ds]["hyp"][key]
                null = h["null_flip"] if key == "S2" else h["null_block"]
                labels.append(f"{key} · {NAMES[ds[:2]]}")
                est.append(h["est"] * scale)
                lo.append(h["lo"] * scale)
                hi.append(h["hi"] * scale)
                n_lo.append(null[0] * scale)
                n_hi.append(null[1] * scale)
        data = []
        for i, lab in enumerate(labels):
            data.append(
                {
                    "type": "scatter",
                    "mode": "lines",
                    "x": [n_lo[i], n_hi[i]],
                    "y": [lab, lab],
                    "line": {"color": MUTED, "width": 14},
                    "opacity": 0.35,
                    "name": "Chance range (95% of simulated copies)",
                    "showlegend": i == 0,
                    "hoverinfo": "skip",
                }
            )
        data.append(
            {
                "type": "scatter",
                "mode": "markers",
                "x": r1(est),
                "y": labels,
                "name": "Measured, with 95% interval",
                "marker": {"color": S1, "size": 10},
                "error_x": {
                    "type": "data",
                    "symmetric": False,
                    "array": r1(np.array(hi) - est),
                    "arrayminus": r1(np.array(est) - lo),
                    "color": S1,
                    "thickness": 2,
                },
                "customdata": [
                    [a, b, c, d]
                    for a, b, c, d in zip(r1(lo), r1(hi), r1(n_lo), r1(n_hi), strict=True)
                ],
                "hovertemplate": "%{y}<br>measured %{x:.1f} "
                + unit
                + " (95% %{customdata[0]:.1f} to %{customdata[1]:.1f})<br>chance range "
                "%{customdata[2]:.1f} to %{customdata[3]:.1f}<extra></extra>",
            }
        )
        out.append(
            {
                "data": data,
                "layout": {
                    "title": {"text": title},
                    "height": 290,
                    "legend": {"orientation": "h", "y": -0.5},
                    "xaxis": {"title": {"text": unit}, "zeroline": True},
                    "yaxis": {"autorange": "reversed"},
                    "margin": {"l": 110},
                },
            }
        )
    return out


def paths(sym: str, mask_name: str, minutes: int = 60) -> np.ndarray:
    panel = P[f"{sym}_1m_15"]
    sess = dict(RAW[sym])
    mask = {
        "long": panel["signal"] == "long",
        "weak": panel["signal"] == "weak_cross",
        "down": panel["cross_down"],
        "all": panel["open"] > 0,
    }[mask_name]
    rows = []
    for _, ev in panel[mask].iterrows():
        s, j = sess[ev["date"]], int(ev["entry_idx"])
        if j < 0 or j + minutes > len(s):
            continue
        c = s["close"].to_numpy(float)[j : j + minutes]
        rows.append((c / s["open"].iloc[j] - 1.0) * 1e4)
    return np.array(rows)


def fig_event(sym: str) -> dict:
    data = []
    for key, label, color, dash in (
        ("long", "Strong up-cross (the rule)", S1, "solid"),
        ("weak", "Other up-crosses", S2, "solid"),
        ("down", "Down-cross", S3, "solid"),
        ("all", "Any bar (baseline)", MUTED, "dot"),
    ):
        m = paths(sym, key)
        if not len(m):
            continue
        mean, se = m.mean(0), m.std(0, ddof=1) / np.sqrt(len(m))
        x = list(range(1, m.shape[1] + 1))
        if key == "long":
            data.append(
                {
                    "type": "scatter",
                    "x": x + x[::-1],
                    "y": r1(np.concatenate([mean + 1.96 * se, (mean - 1.96 * se)[::-1]])),
                    "fill": "toself",
                    "fillcolor": S1,
                    "opacity": 0.12,
                    "line": {"width": 0},
                    "hoverinfo": "skip",
                    "showlegend": False,
                }
            )
        data.append(
            {
                "type": "scatter",
                "mode": "lines",
                "x": x,
                "y": r1(mean),
                "name": f"{label} (n={len(m)})",
                "line": {"color": color, "width": 2, "dash": dash},
                "hovertemplate": "%{y:.0f} bps<extra>" + label + "</extra>",
            }
        )
    return {
        "data": data,
        "layout": {
            "title": {"text": f"{NAMES[sym]}: average path after each event"},
            "height": 380,
            "hovermode": "x unified",
            "xaxis": {"title": {"text": "Minutes after entry"}},
            "yaxis": {"title": {"text": "Return since entry (bps)"}, "zeroline": True},
        },
    }


def fig_heat() -> dict:
    pooled = pd.concat([P["ne_5m_all_15"], P["us_5m_all_15"]], ignore_index=True)
    a = f"abn{PRIMARY_H}"
    up = pooled[pooled["cross_up"] & pooled[a].notna()]
    sl_edges, sh_edges = [-np.inf, 0.1, 0.5, 1.0, np.inf], [-np.inf, 0.25, 0.5, np.inf]
    sl_lab = ["flat (<0.1)", "0.1–0.5", "0.5–1", "≥1"]
    sh_lab = ["shallow (<0.25)", "0.25–0.5", "sharp (≥0.5)"]
    z, text = [], []
    for i in range(3):
        zr, tr = [], []
        for j in range(4):
            cell = up[
                (up["sharp"] > sh_edges[i])
                & (up["sharp"] <= sh_edges[i + 1])
                & (up["slope_bps"] > sl_edges[j])
                & (up["slope_bps"] <= sl_edges[j + 1])
            ]
            ok = len(cell) >= 5
            zr.append(round(float(cell[a].mean()), 1) if ok else None)
            tr.append(f"{cell[a].mean():+.0f} bps<br>n={len(cell)}" if ok else f"n={len(cell)}")
        z.append(zr)
        text.append(tr)
    return {
        "data": [
            {
                "type": "heatmap",
                "z": z,
                "x": sl_lab,
                "y": sh_lab,
                "text": text,
                "texttemplate": "%{text}",
                "zmid": 0,
                "zmin": -60,
                "zmax": 60,
                "colorscale": "@diverging",
                "xgap": 2,
                "ygap": 2,
                "colorbar": {"title": {"text": "bps"}, "thickness": 10},
                "hovertemplate": "slope %{x}, %{y}<br>%{text}<extra></extra>",
            }
        ],
        "layout": {
            "title": {
                "text": "Up-crosses: 30-minute return above the time-of-day "
                "average, by slope and sharpness"
            },
            "height": 330,
            "margin": {"l": 130},
            "xaxis": {"title": {"text": "TWAP slope at the cross (bps/min)"}},
            "yaxis": {"title": {"text": "POC jump (ATR)"}},
        },
    }


def reversion_curve(panel: pd.DataFrame, edges) -> tuple[list, list]:
    g = panel[panel["back4"].notna()]
    rate, n = [], []
    for a, b in zip(edges[:-1], edges[1:], strict=True):
        cell = g[(g["gap_atr"].abs() >= a) & (g["gap_atr"].abs() < b)]
        rate.append(cell["back4"].mean() * 100 if len(cell) >= 5 else np.nan)
        n.append(len(cell))
    return rate, n


def fig_reversion(bar_minutes: int) -> dict:
    edges = [0, 0.25, 0.5, 1.0, 1.5, 2.0, np.inf]
    labels = ["0–0.25", "0.25–0.5", "0.5–1", "1–1.5", "1.5–2", "≥2"]
    real = build_panel(RAW["ne"], bar_minutes, "ne", 1.0)
    rate, n = reversion_curve(real, edges)
    rng = np.random.default_rng(7)
    data = []
    for kind, label, color in (
        ("flip", "Random walk (sign-flip copies)", MUTED),
        ("block", "Block-shuffled copies", S2),
    ):
        sims = pd.concat(
            [
                build_panel(
                    [(d, simulate(s, rng, kind)) for d, s in RAW["ne"]], bar_minutes, "ne", 1.0
                )
                for _ in range(40)
            ]
        )
        nrate, _ = reversion_curve(sims, edges)
        data.append(
            {
                "type": "scatter",
                "mode": "lines+markers",
                "x": labels,
                "y": r1(nrate),
                "name": label,
                "line": {"color": color, "width": 2, "dash": "dot"},
                "marker": {"size": 8},
                "hovertemplate": "%{y:.0f}%<extra>" + label + "</extra>",
            }
        )
    data.append(
        {
            "type": "scatter",
            "mode": "lines+markers",
            "x": labels,
            "y": r1(rate),
            "name": "SOXL.NE, real",
            "line": {"color": S1, "width": 2},
            "marker": {"size": 9},
            "customdata": n,
            "hovertemplate": "%{y:.0f}% of %{customdata} bars<extra>SOXL.NE real</extra>",
        }
    )
    return {
        "data": data,
        "layout": {
            "title": {"text": f"{bar_minutes}-minute bars: POC back at TWAP within 4 bars"},
            "height": 360,
            "hovermode": "x unified",
            "xaxis": {"title": {"text": "Distance of bar POC from TWAP (ATR)"}, "type": "category"},
            "yaxis": {"title": {"text": "Returned within 4 bars (%)"}, "range": [0, 100]},
        },
    }


def fig_slope_decay() -> dict:
    p = P["ne_1m_15"]
    g = p.groupby("slot")["slope_bps"].agg(
        med=lambda s: s.abs().median(), share=lambda s: (s.abs() >= TH["slope_min"]).mean()
    )
    return {
        "data": [
            {
                "type": "bar",
                "x": list(g.index),
                "y": r1(g["share"] * 100),
                "name": "share",
                "marker": {"color": S1, "cornerradius": 4},
                "customdata": r1(g["med"]),
                "hovertemplate": "%{x}: %{y:.0f}% of days<br>median |slope| %{customdata:.2f} bps/min"
                "<extra></extra>",
            }
        ],
        "layout": {
            "title": {
                "text": f"Share of days on which the TWAP slope reaches "
                f"{TH['slope_min']} bps/min, by time of day"
            },
            "height": 300,
            "showlegend": False,
            "bargap": 0.25,
            "xaxis": {"title": {"text": "15-minute bar starting at"}, "type": "category"},
            "yaxis": {"title": {"text": "% of days"}, "range": [0, 100]},
        },
    }


def fig_trades() -> dict:
    rng = np.random.default_rng(1)
    data, f = [], f"fwd{PRIMARY_H}"
    for sym, color in (("ne", S1), ("us", S2)):
        p = P[f"{sym}_1m_15"]
        xs, ys, txt = [], [], []
        for k, (name, mask) in enumerate(
            (
                ("Strong up-cross", p["signal"] == "long"),
                ("Other up-cross", p["signal"] == "weak_cross"),
            )
        ):
            sub = p[mask & p[f].notna()]
            off = -0.17 if sym == "ne" else 0.17
            xs += list(k + off + rng.uniform(-0.1, 0.1, len(sub)))
            ys += r1(sub[f])
            txt += [
                f"{name}<br>{d} {t:%H:%M}" for d, t in zip(sub["date"], sub["t_close"], strict=True)
            ]
        data.append(
            {
                "type": "scatter",
                "mode": "markers",
                "x": xs,
                "y": ys,
                "text": txt,
                "name": NAMES[sym],
                "marker": {"color": color, "size": 9, "line": {"color": "@surface", "width": 2}},
                "hovertemplate": "%{text}<br>%{y:.0f} bps<extra>" + NAMES[sym] + "</extra>",
            }
        )
    return {
        "data": data,
        "layout": {
            "title": {"text": "Every up-cross trade in the test window: 30-minute return"},
            "height": 380,
            "xaxis": {
                "tickvals": [0, 1],
                "ticktext": ["Strong up-cross", "Other up-cross"],
                "range": [-0.6, 1.6],
            },
            "yaxis": {"title": {"text": "Return (bps, before costs)"}, "zeroline": True},
        },
    }


def fig_day(date, bar_minutes: int = 15) -> dict:
    s = dict(RAW["ne"])[date]
    typical = (s["high"] + s["low"] + s["close"]) / 3
    twap = typical.expanding().mean()
    bars = classify(bar_table(s, bar_minutes, tick_minutes=1.0), PARAMS)
    ts = lambda x: [t.strftime("%Y-%m-%d %H:%M") for t in x]  # noqa: E731
    data = [
        {
            "type": "scatter",
            "mode": "lines",
            "x": ts(s["timestamp"]),
            "y": r1(typical),
            "name": "1m price",
            "line": {"color": MUTED, "width": 1},
            "hovertemplate": "%{y:.2f}<extra>price</extra>",
        },
        {
            "type": "scatter",
            "mode": "lines",
            "x": ts(s["timestamp"]),
            "y": r1(twap),
            "name": "Session TWAP",
            "line": {"color": S1, "width": 2},
            "hovertemplate": "%{y:.2f}<extra>TWAP</extra>",
        },
        {
            "type": "scatter",
            "mode": "lines+markers",
            "x": ts(bars["t_start"] + pd.Timedelta(minutes=bar_minutes / 2)),
            "y": r1(bars["poc"]),
            "name": "Bar POC",
            "line": {"color": S2, "width": 2},
            "marker": {"size": 5},
            "hovertemplate": "%{y:.2f}<extra>bar POC</extra>",
        },
    ]
    for sig, name, sym, fill in (
        ("long", "Strong up-cross", "triangle-up", True),
        ("weak_cross", "Weak up-cross", "triangle-up-open", False),
        ("exit", "Down-cross", "triangle-down", True),
    ):
        b = bars[bars["signal"] == sig]
        if b.empty:
            continue
        data.append(
            {
                "type": "scatter",
                "mode": "markers",
                "x": ts(b["t_close"]),
                "y": r1(b["poc"]),
                "name": name,
                "marker": {
                    "symbol": sym,
                    "size": 13,
                    "color": S3 if sig != "exit" else "@text",
                    "line": {"color": "@surface" if fill else S3, "width": 2},
                },
                "customdata": [
                    [a, c] for a, c in zip(r1(b["slope_bps"]), r1(b["sharp"]), strict=True)
                ],
                "hovertemplate": name + "<br>slope %{customdata[0]:.2f} bps/min, jump "
                "%{customdata[1]:.2f} ATR<extra></extra>",
            }
        )
    return {
        "data": data,
        "layout": {
            "title": {"text": f"SOXL.NE {date}"},
            "height": 400,
            "hovermode": "x unified",
            "yaxis": {"title": {"text": "Price (CAD)"}},
        },
    }


# ------------------------------------------------------------------ tables


def fmt(d: dict | None, unit: str = "") -> str:
    if not d:
        return "–"
    return f"{d['est']:+.0f}{unit} <span class='ci'>({d['lo']:+.0f} to {d['hi']:+.0f})</span>"


def rules_table() -> str:
    rows = []
    for ds in ("ne_1m", "us_1m"):
        sym = ds[:2]
        net_key = "net12" if sym == "ne" else "net3"
        for key, label in (
            ("strong_cross_long", "Buy strong up-cross"),
            ("weak_cross_long", "Buy other up-crosses"),
            ("after_cross_down", "30 min after a down-cross"),
            ("all_bars", "Buy at any bar (baseline)"),
        ):
            x = R["tests"][ds]["rules"][key]
            rows.append(
                f"<tr><td>{NAMES[sym]}</td><td>{label}</td><td class='n'>{x['n']}</td>"
                f"<td class='n'>{x.get('win_rate', 0) * 100:.0f}%</td>"
                f"<td class='n'>{fmt(x.get('gross'))}</td>"
                f"<td class='n'>{fmt(x.get(net_key))}</td></tr>"
            )
    return "".join(rows)


def verdict_rows() -> str:
    ne = R["tests"]["ne_1m"]
    h = ne["hyp"]
    p15 = P["ne_1m_15"]
    n_stretch = int(((p15["gap_atr"].abs() >= STRETCH_ATR) & p15["back4"].notna()).sum())
    items = [
        (
            "S1",
            "A strong up-cross (sloped TWAP, sharp POC jump) continues; a weak one fails",
            f"Strong minus weak: {h['S1']['est']:+.0f} bps, 95% interval {h['S1']['lo']:+.0f} to "
            f"{h['S1']['hi']:+.0f}. Only {ne['n_strong']} strong crosses in 22 sessions.",
            "Not shown",
        ),
        (
            "S2",
            "The bar POC comes back to the TWAP",
            f"Near the TWAP it comes back about as often as a random walk does. Stretched "
            f"2+ ATR away ({n_stretch} bars), it came back within 4 bars 0% of the time.",
            "Mechanical",
        ),
        (
            "S3",
            "Flat TWAP means whipsaw crosses",
            f"Flat-regime crosses reversed {h['S3']['est'] * 100:+.0f} pp more often on SOXL.NE "
            f"and {R['tests']['us_1m']['hyp']['S3']['est'] * 100:+.0f} pp on US SOXL, both inside "
            "what shuffled data produces.",
            "Mechanical",
        ),
        (
            "S4",
            "A down-cross is a reason to exit",
            f"Return after a down-cross: {h['S4']['est']:+.0f} bps above average "
            f"({h['S4']['lo']:+.0f} to {h['S4']['hi']:+.0f}). Wrong sign.",
            "Not shown",
        ),
    ]
    return "".join(
        f"<tr><td><b>{a}</b></td><td>{b}</td><td>{c}</td>"
        f"<td><span class='pill'>{d}</span></td></tr>"
        for a, b, c, d in items
    )


def main() -> None:
    p = P["ne_1m_15"]
    days = sorted(p["date"].unique())
    trend_day = max(
        days[:-1],
        key=lambda d: abs(
            dict(RAW["ne"])[d]["close"].iloc[-1] / dict(RAW["ne"])[d]["open"].iloc[0] - 1
        ),
    )
    forest = fig_forest()
    figs = {
        "forest_ret": forest[0],
        "forest_prob": forest[1],
        "event_ne": fig_event("ne"),
        "event_us": fig_event("us"),
        "heat": fig_heat(),
        "rev15": fig_reversion(15),
        "rev5": fig_reversion(5),
        "decay": fig_slope_decay(),
        "trades": fig_trades(),
        "day_flat": fig_day(days[-1]),
        "day_trend": fig_day(trend_day),
    }
    html = (HERE / "report_template.tmpl").read_text()
    html = (
        html.replace("/*FIGS*/", json.dumps(figs))
        .replace("<!--VERDICT-->", verdict_rows())
        .replace("<!--RULES-->", rules_table())
        .replace("{{SLOPE}}", str(TH["slope_min"]))
        .replace("{{SHARP}}", str(TH["sharp_min"]))
        .replace("{{N_NE}}", str(R["sessions"]["ne_1m"]))
        .replace("{{N_DISC}}", str(R["sessions"]["discovery_ne"]))
        .replace("{{N_STRONG}}", str(R["tests"]["ne_1m"]["n_strong"]))
        .replace("{{N_UP}}", str(R["tests"]["ne_1m"]["n_cross_up"]))
        .replace("{{FLAT_DAY}}", str(days[-1]))
        .replace("{{TREND_DAY}}", str(trend_day))
    )
    (HERE / "report.html").write_text(html)
    print("wrote", HERE / "report.html", len(html) // 1024, "KB")


if __name__ == "__main__":
    main()
