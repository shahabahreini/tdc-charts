"""Bar-POC / session-TWAP signals for one intraday session.

Everything here is causal: a bar's values are stamped at the bar's *close* (``t_close``)
and use only ticks up to that time. The bar POC drawn on the chart sits at the bar's
centre, but it is not known until the bar has finished, so a signal can only be acted on
from ``t_close`` onwards.

Used by both the live dashboard (``tdc.live.figure``) and the SOXL study
(``research/soxl``), so the chart shows exactly what was backtested.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from tdc.density import _compute_poc, compute_density_profile


@dataclass(frozen=True)
class SignalParams:
    """Thresholds for classifying bar events. Defaults are the frozen study values."""

    slope_min: float = 0.5  # bps/min: bar-average TWAP slope needed for a "strong" cross
    sharp_min: float = 0.5  # POC jump over the crossing bar, in units of the session ATR
    flat_slope: float = 0.1  # bps/min: |slope| below this is the flat (no-trade) regime
    stretch_atr: float = 2.0  # |POC - TWAP| in ATR units that counts as stretched


def _tick_minutes(ts: pd.Series) -> float:
    if len(ts) < 2:
        return 1.0
    step = ts.diff().dt.total_seconds().dropna() / 60.0
    return float(max(step.median(), 1.0))


def bar_table(
    session: pd.DataFrame,
    bar_minutes: int = 15,
    nbins: int = 20,
    *,
    tick_minutes: float | None = None,
) -> pd.DataFrame:
    """One row per *completed* bar of a single session.

    ``session`` holds one session of sub-bars (``timestamp, open, high, low, close``),
    sorted by time. Columns returned:

    - ``t_start``, ``t_close``: bar bucket start and end (the time the row becomes known)
    - ``open, high, low, close``; ``poc`` (bar time-at-price POC, same maths as the chart)
    - ``twap``: session TWAP at the bar's last tick; ``gap_bps`` = (poc - twap) / twap
    - ``slope_bps``: change of the TWAP over the bar, bps per minute
    - ``atr_bps``: expanding mean of bar ranges so far this session
    - ``poc_chg_bps`` and ``sharp`` (= poc_chg_bps / atr_bps)
    - ``gap_atr`` = gap_bps / atr_bps; ``minutes``: minutes from session open to ``t_close``
    - ``cross_up`` / ``cross_down``: POC moved from one side of the TWAP to the other
    - ``entry_idx``: row in ``session`` of the first tick at or after ``t_close`` (-1 if none)
    """
    ts = session["timestamp"].reset_index(drop=True)
    o, h, lo, c = (session[k].to_numpy(dtype=float) for k in ("open", "high", "low", "close"))
    typical = (h + lo + c) / 3.0
    twap_run = np.cumsum(typical) / np.arange(1, len(typical) + 1)
    tick = tick_minutes or _tick_minutes(ts)

    freq = f"{bar_minutes}min"
    bucket = ts.dt.floor(freq)
    starts = np.flatnonzero((bucket != bucket.shift()).to_numpy())
    ends = np.append(starts[1:], len(ts))  # exclusive
    step = pd.Timedelta(minutes=bar_minutes)

    rows = []
    for a, b in zip(starts, ends, strict=True):
        t_start = bucket.iloc[a]
        t_close = t_start + step
        # The session's last bucket is complete only once its final tick has printed.
        if b == len(ts) and ts.iloc[b - 1] + pd.Timedelta(minutes=tick) < t_close:
            break
        low, high = float(lo[a:b].min()), float(h[a:b].max())
        density, bins = compute_density_profile(typical[a:b], low, high, nbins)
        rows.append(
            {
                "t_start": t_start,
                "t_close": t_close,
                "open": o[a],
                "high": high,
                "low": low,
                "close": c[b - 1],
                "poc": _compute_poc(density, bins, "midpoint").price,
                "twap": twap_run[b - 1],
                "last_idx": b - 1,
                "entry_idx": b if b < len(ts) else -1,
            }
        )
    bars = pd.DataFrame(rows)
    if bars.empty:
        return bars

    bars["gap_bps"] = (bars["poc"] / bars["twap"] - 1.0) * 1e4
    bars["slope_bps"] = bars["twap"].pct_change() * 1e4 / bar_minutes
    bars["atr_bps"] = ((bars["high"] - bars["low"]) / bars["close"] * 1e4).expanding().mean()
    atr = bars["atr_bps"].where(bars["atr_bps"] > 0)
    bars["poc_chg_bps"] = bars["poc"].pct_change() * 1e4
    bars["sharp"] = bars["poc_chg_bps"] / atr
    bars["gap_atr"] = bars["gap_bps"] / atr
    bars["minutes"] = (bars["t_close"] - ts.iloc[0].floor(freq)).dt.total_seconds() / 60.0
    prev_gap = bars["gap_bps"].shift()
    bars["cross_up"] = (prev_gap <= 0) & (bars["gap_bps"] > 0)
    bars["cross_down"] = (prev_gap >= 0) & (bars["gap_bps"] < 0)
    return bars


def classify(bars: pd.DataFrame, params: SignalParams | None = None) -> pd.DataFrame:
    """Add ``regime`` and ``signal`` columns to a :func:`bar_table` frame.

    ``regime``: ``up`` / ``down`` / ``flat`` from the bar-average TWAP slope.
    ``signal``: ``long`` (up-cross with a rising TWAP and a sharp POC jump),
    ``weak_cross`` (any other up-cross), ``exit`` (down-cross), ``stretch_low`` /
    ``stretch_high`` (POC far from the TWAP), or ``""``.
    """
    p = params or SignalParams()
    out = bars.copy()
    if out.empty:
        out["regime"] = pd.Series(dtype=object)
        out["signal"] = pd.Series(dtype=object)
        return out
    slope = out["slope_bps"].fillna(0.0)
    out["regime"] = np.select(
        [slope >= p.flat_slope, slope <= -p.flat_slope], ["up", "down"], "flat"
    )
    strong = out["cross_up"] & (slope >= p.slope_min) & (out["sharp"] >= p.sharp_min)
    out["signal"] = np.select(
        [
            strong,
            out["cross_up"],
            out["cross_down"],
            out["gap_atr"] <= -p.stretch_atr,
            out["gap_atr"] >= p.stretch_atr,
        ],
        ["long", "weak_cross", "exit", "stretch_low", "stretch_high"],
        "",
    )
    return out
