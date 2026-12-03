"""Plotly figure construction for the live Time-Weighted Price / TDC dashboard.

Uses the core TimeDensityCandle (TDC) logic from ``tdc``:
- ``tdc.density.compute_density_profile`` / ``compute_profile_stats`` for time-at-price
  density, Point of Control (POC), Value Area and density moments
- ``tdc.features.build_feature_frame`` for intraday parent TDC candle construction
"""

from __future__ import annotations

import datetime as dt
import threading
from collections import OrderedDict
from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from tdc.config import (
    AlgorithmConfig,
    AppConfig,
    DataConfig,
    FeaturesConfig,
    RenderingConfig,
    TDCConfig,
)
from tdc.density import _profile_centroid, compute_density_profile, compute_profile_stats
from tdc.features import build_feature_frame

VIEW_MODES = ("clean", "lines", "full")
TIMEFRAMES = {"5min": 5, "15min": 15, "30min": 30}
THEME_NAMES = ("dark", "light")
DEFAULT_SLOPE_DEADBAND = 0.1  # bps/min; |slope| below this counts as flat
FONT_FAMILY = "'IBM Plex Sans', Inter, -apple-system, 'Segoe UI', Roboto, sans-serif"

# Chart palettes. Keep in sync with the CSS tokens in dashboard.html.
THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "template": "plotly_dark",
        "paper": "#0c1424",
        "plot": "#0c1424",
        "grid": "rgba(148, 163, 184, 0.09)",
        "zero": "rgba(148, 163, 184, 0.35)",
        "text": "#c3cee0",
        "strong": "#eef3fb",
        "price": "rgba(226, 232, 240, {alpha})",
        # line hues validated for CVD + normal-vision separation (dataviz validator)
        "gold": "#e8b730",
        "orange": "#ff5fa2",  # running session POC (pink, dashed)
        "purple": "#e0e7f1",  # density centroid (neutral, dotted)
        "sky": "148, 163, 184",  # value areas are neutral so they never compete with lines
        "up": "#3d8bfd",  # TWAP rising (blue)
        "flat": "#8b98ad",
        "down": "#ee6a2a",  # TWAP falling (orange)
        "bar_va": "rgba(148, 163, 184, 0.55)",
        "profile": "38, 166, 154",
        "hover_bg": "rgba(12, 20, 36, 0.96)",
        "hover_border": "#2a3a57",
        "annot_bg": "rgba(12, 20, 36, 0.88)",
        "spike": "rgba(148, 163, 184, 0.5)",
        "heat_alpha": "0.58",
    },
    "light": {
        "template": "plotly_white",
        "paper": "#ffffff",
        "plot": "#ffffff",
        "grid": "rgba(15, 23, 42, 0.07)",
        "zero": "rgba(15, 23, 42, 0.35)",
        "text": "#3b4a63",
        "strong": "#0f1a2b",
        "price": "rgba(30, 41, 59, {alpha})",
        "gold": "#cfa300",
        "orange": "#b5179e",
        "purple": "#334155",
        "sky": "71, 85, 105",
        "up": "#2563eb",
        "flat": "#6b7891",
        "down": "#e0480b",
        "bar_va": "rgba(51, 65, 85, 0.45)",
        "profile": "38, 166, 154",
        "hover_bg": "rgba(255, 255, 255, 0.97)",
        "hover_border": "#cbd5e1",
        "annot_bg": "rgba(255, 255, 255, 0.92)",
        "spike": "rgba(15, 23, 42, 0.35)",
        "heat_alpha": "0.72",
    },
}
SLOPE_STATES = {1: "rising", 0: "flat", -1: "falling"}

_RUNNING_CACHE_LOCK = threading.Lock()
_RUNNING_CACHE: OrderedDict[tuple, tuple[pd.DataFrame, dict[str, Any]]] = OrderedDict()
_RUNNING_CACHE_MAX = 24


def price_decimals(price: float) -> int:
    """Decimals to show for a price: more precision for low-priced symbols."""
    return 4 if abs(price) < 5 else 2


def build_parent_intraday_frame(
    intrabar_df: pd.DataFrame,
    parent_freq: str = "15min",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Aggregate 1-minute intrabar rows into intraday parent bars for TDC."""
    work = intrabar_df.copy()
    work["bucket_start"] = work["timestamp"].dt.floor(parent_freq)

    agg: dict[str, str] = {"open": "first", "high": "max", "low": "min", "close": "last"}
    if "volume" in work.columns:
        agg["volume"] = "sum"

    parent = work.groupby("bucket_start", sort=True).agg(agg).reset_index()
    parent = parent.rename(columns={"bucket_start": "timestamp"})
    parent["bar_id"] = range(len(parent))

    bucket_to_id = dict(zip(parent["timestamp"], parent["bar_id"], strict=True))
    work["bar_id"] = work["bucket_start"].map(bucket_to_id)
    work = work.drop(columns=["bucket_start", "session_date"], errors="ignore")
    work.attrs["profile_source"] = "real_yahoo_intraday"
    work.attrs["volume_mode"] = "real_subbar"
    work.attrs["profile_warning"] = "subbar_1m_ohlcv"

    return parent.reset_index(drop=True), work.reset_index(drop=True)


def compute_twap_slope_bps(twap: np.ndarray, timestamps: pd.Series | np.ndarray) -> np.ndarray:
    """Instant slope of the running TWAP in basis points per minute.

    ``slope[i] = (twap[i] - twap[i-1]) / twap[i-1] * 1e4 / minutes(t[i] - t[i-1])``.
    Dividing by elapsed minutes keeps the units honest across data gaps.
    The first bar has no predecessor and gets slope 0.
    """
    twap = np.asarray(twap, dtype=float)
    slope = np.zeros(len(twap), dtype=float)
    if len(twap) < 2:
        return slope
    ts = pd.to_datetime(pd.Series(timestamps)).reset_index(drop=True)
    minutes = ts.diff().dt.total_seconds().to_numpy(dtype=float)[1:] / 60.0
    minutes = np.where(np.isfinite(minutes) & (minutes > 0), minutes, 1.0)
    prev = twap[:-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        rel = np.where(prev != 0, (twap[1:] - prev) / np.abs(prev), 0.0)
    slope[1:] = rel * 1e4 / minutes
    return np.nan_to_num(slope, nan=0.0, posinf=0.0, neginf=0.0)


def classify_slope(
    slope: np.ndarray | float, deadband: float = DEFAULT_SLOPE_DEADBAND
) -> np.ndarray:
    """Map slopes to +1 (rising), 0 (flat, ``|slope| < deadband``) or -1 (falling)."""
    arr = np.atleast_1d(np.asarray(slope, dtype=float))
    out = np.sign(arr).astype(int)
    out[np.abs(arr) < max(float(deadband), 0.0)] = 0
    return out


def _sign_runs(x: list[str], y: np.ndarray, signs: np.ndarray) -> dict[int, tuple[list, list]]:
    """Split a line into per-sign segments joined end-to-start so it stays continuous."""
    runs: dict[int, tuple[list, list]] = {1: ([], []), 0: ([], []), -1: ([], [])}
    n = len(y)
    i = 0
    while i < n:
        s = int(signs[i])
        j = i
        while j + 1 < n and int(signs[j + 1]) == s:
            j += 1
        start = max(i - 1, 0)  # overlap the previous point so segments connect
        xs, ys = runs[s]
        xs.extend([*x[start : j + 1], None])
        ys.extend([*y[start : j + 1].tolist(), None])
        i = j + 1
    return runs


def compute_running_session_twp(
    intrabar_df: pd.DataFrame,
    nbins: int = 20,
    enable_volume_weighting: bool = False,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Compute minute-by-minute cumulative TDC time-weighted metrics for the session."""
    prices = intrabar_df["price"].to_numpy(dtype=float)
    lows = intrabar_df["low"].to_numpy(dtype=float)
    highs = intrabar_df["high"].to_numpy(dtype=float)
    volumes = (
        intrabar_df["volume"].to_numpy(dtype=float)
        if enable_volume_weighting and "volume" in intrabar_df.columns
        else None
    )

    n = len(prices)
    running_twap = np.empty(n, dtype=float)
    running_poc = np.empty(n, dtype=float)
    running_centroid = np.empty(n, dtype=float)
    running_va_low = np.empty(n, dtype=float)
    running_va_high = np.empty(n, dtype=float)

    cum_low = float("inf")
    cum_high = float("-inf")
    last_density = np.ones(nbins, dtype=float)
    last_bins = np.linspace(prices[0], prices[0], nbins + 1)
    last_stats: dict[str, Any] = {}

    for i in range(n):
        cum_low = min(cum_low, float(lows[i]))
        cum_high = max(cum_high, float(highs[i]))
        slice_ticks = prices[: i + 1]
        slice_vol = volumes[: i + 1] if volumes is not None else None
        effective_vol = (
            slice_vol if (slice_vol is not None and float(np.sum(slice_vol)) > 0.0) else None
        )

        if effective_vol is not None:
            twap_val = float(np.average(slice_ticks, weights=effective_vol))
        else:
            twap_val = float(np.mean(slice_ticks))

        density, bins = compute_density_profile(
            slice_ticks, cum_low, cum_high, nbins, effective_vol
        )
        stats = compute_profile_stats(
            slice_ticks, density, bins, value_area_ratio=0.68, poc_tie_policy="midpoint"
        )

        running_twap[i] = twap_val
        running_poc[i] = float(stats["poc_price"])
        running_centroid[i] = float(_profile_centroid(density, bins))
        running_va_low[i] = float(stats["value_area_low"])
        running_va_high[i] = float(stats["value_area_high"])

        last_density, last_bins, last_stats = density, bins, stats

    slope_bps = compute_twap_slope_bps(running_twap, intrabar_df["timestamp"])

    running_df = pd.DataFrame(
        {
            "timestamp": intrabar_df["timestamp"].to_numpy(),
            "typical_price": prices,
            "close": intrabar_df["close"].to_numpy(dtype=float),
            "running_twap": running_twap,
            "running_poc": running_poc,
            "running_centroid": running_centroid,
            "running_va_low": running_va_low,
            "running_va_high": running_va_high,
            "twap_slope_bps": slope_bps,
        }
    )
    session_summary = {
        "density": last_density,
        "bins": last_bins,
        "stats": last_stats,
        "twap": float(running_twap[-1]),
        "twap_slope_bps": float(slope_bps[-1]),
        "poc": float(running_poc[-1]),
        "centroid": float(running_centroid[-1]),
        "va_low": float(running_va_low[-1]),
        "va_high": float(running_va_high[-1]),
        "session_low": float(cum_low),
        "session_high": float(cum_high),
    }
    return running_df, session_summary


def cached_running_session_twp(
    symbol: str,
    intrabar_df: pd.DataFrame,
    nbins: int,
    enable_volume_weighting: bool,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Memoised ``compute_running_session_twp``: polling without new bars costs nothing."""
    key = (
        symbol,
        str(intrabar_df["timestamp"].iloc[0]),
        str(intrabar_df["timestamp"].iloc[-1]),
        len(intrabar_df),
        float(intrabar_df["close"].iloc[-1]),
        nbins,
        bool(enable_volume_weighting),
    )
    with _RUNNING_CACHE_LOCK:
        if key in _RUNNING_CACHE:
            _RUNNING_CACHE.move_to_end(key)
            return _RUNNING_CACHE[key]
    result = compute_running_session_twp(intrabar_df, nbins, enable_volume_weighting)
    with _RUNNING_CACHE_LOCK:
        _RUNNING_CACHE[key] = result
        while len(_RUNNING_CACHE) > _RUNNING_CACHE_MAX:
            _RUNNING_CACHE.popitem(last=False)
    return result


def _session_x_range(intrabar_df: pd.DataFrame, meta: dict[str, Any]) -> list[str]:
    """Full regular-session x-range so the axis doesn't jump as new bars arrive."""
    first = pd.Timestamp(intrabar_df["timestamp"].iloc[0])
    last = pd.Timestamp(intrabar_df["timestamp"].iloc[-1])
    try:
        oh, om = (int(v) for v in meta.get("session_open", "09:30").split(":"))
        ch, cm = (int(v) for v in meta.get("session_close", "16:00").split(":"))
        start = first.normalize() + pd.Timedelta(hours=oh, minutes=om)
        end = first.normalize() + pd.Timedelta(hours=ch, minutes=cm)
    except (ValueError, AttributeError):
        start, end = first, last
    start = min(start, first) - pd.Timedelta(minutes=5)
    end = max(end, last) + pd.Timedelta(minutes=5)
    return [start.isoformat(), end.isoformat()]


def build_realtime_figure(
    intrabar_df: pd.DataFrame,
    meta: dict[str, Any],
    *,
    parent_freq: str = "15min",
    nbins: int = 20,
    enable_volume_weighting: bool = False,
    full_heatmap: bool = False,
    view_mode: str = "clean",
    slope_deadband: float = DEFAULT_SLOPE_DEADBAND,
    theme: str = "dark",
) -> tuple[go.Figure, dict[str, Any]]:
    """Build the interactive figure: price panel, TWAP-slope panel and session profile.

    view_mode:
      - 'clean': TDC heatmap candles + 1m price + POC Drift + Session TWAP + profile
      - 'lines': Time-Weighted Price curves only (1m price, TWAP, POC Drift, Session POC, VA)
      - 'full':  Clean view + Bar 68% VA boxes + Session VA envelope + Running POC staircase
    """
    if view_mode not in VIEW_MODES:
        view_mode = "clean"
    if parent_freq not in TIMEFRAMES:
        parent_freq = "15min"
    pal = THEMES.get(theme, THEMES["dark"])
    theme = theme if theme in THEMES else "dark"
    heat_alpha = float(pal["heat_alpha"])
    sky = pal["sky"]

    symbol = str(meta.get("symbol", "?"))
    currency = str(meta.get("currency", ""))
    tz_name = str(meta.get("timezone", "UTC"))
    show_candles = view_mode != "lines"
    show_diagnostic_overlays = view_mode == "full"

    last_price = float(meta["last_price"])
    dp = price_decimals(last_price)
    pfmt = f",.{dp}f"

    parent_df, mapped_intrabar = build_parent_intraday_frame(intrabar_df, parent_freq=parent_freq)
    tdc_config = TDCConfig(
        app=AppConfig(),
        data=DataConfig(
            ticker=symbol,
            interval=parent_freq,
            period="1d",
            session_timezone=tz_name,
            intrabar_source="yahoo",
            intrabar_interval="1m",
        ),
        algorithm=AlgorithmConfig(
            mode="real",
            nbins=nbins,
            enable_volume_weighting=enable_volume_weighting,
            value_area_ratio=0.68,
            poc_tie_policy="midpoint",
        ),
        features=FeaturesConfig(
            export_csv=False,
            enable_poc_marker=True,
            enable_poc_drift_line=True,
            enable_value_area=True,
            enable_indecision_flags=False,
        ),
        rendering=RenderingConfig(
            full_heatmap=full_heatmap,
            extend_to_tails=not full_heatmap,
            align_overlays_to_visible_heatmap=True,
            show_candles=show_candles,
            show_session_gaps=False,
            break_poc_drift_on_gaps=False,
        ),
    )

    feature_df = build_feature_frame(parent_df, tdc_config, mapped_intrabar)
    running_df, session_summary = cached_running_session_twp(
        symbol, intrabar_df, nbins, enable_volume_weighting
    )

    fig = make_subplots(
        rows=2,
        cols=2,
        shared_xaxes=True,
        column_widths=[0.82, 0.18],
        row_heights=[0.79, 0.21],
        horizontal_spacing=0.012,
        vertical_spacing=0.035,
        specs=[[{}, {}], [{}, None]],
    )
    # profile shares the price axis (y2 follows y)
    fig.update_yaxes(matches="y", row=1, col=2)

    bar_ms = TIMEFRAMES[parent_freq] * 60 * 1000
    render_cfg = tdc_config.rendering
    half_width = render_cfg.overlay_style.candle_half_width
    half_td = pd.Timedelta(milliseconds=int(bar_ms * half_width))
    body_bar_width_ms = bar_ms * half_width * 2.0
    tail_bar_width_ms = bar_ms * 0.08
    density_cols = sorted(c for c in feature_df.columns if c.startswith("density_"))

    heatmap_x: list[str] = []
    heatmap_y: list[float] = []
    heatmap_base: list[float] = []
    heatmap_width: list[float] = []
    heatmap_colors: list[str] = []
    fills: dict[bool, tuple[list, list]] = {True: ([], []), False: ([], [])}
    outlines: dict[bool, tuple[list, list]] = {True: ([], []), False: ([], [])}
    va_x: list[str | None] = []
    va_y: list[float | None] = []
    poc_x: list[str | None] = []
    poc_y: list[float | None] = []
    drift_x: list[str] = []
    drift_y: list[float] = []
    drift_text: list[str] = []

    for _, row in feature_df.iterrows():
        t_start = pd.Timestamp(row["timestamp"])
        t_center = t_start + pd.Timedelta(milliseconds=bar_ms // 2)
        t_left = (t_center - half_td).isoformat()
        t_right = (t_center + half_td).isoformat()
        t_center_iso = t_center.isoformat()

        open_p, high_p = float(row["open"]), float(row["high"])
        low_p, close_p = float(row["low"]), float(row["close"])
        is_bull = close_p >= open_p
        color_template = render_cfg.color_scheme.bull if is_bull else render_cfg.color_scheme.bear
        body_min, body_max = min(open_p, close_p), max(open_p, close_p)

        if show_candles:
            ox, oy = outlines[is_bull]
            fx, fy = fills[is_bull]
            if low_p < body_min:
                ox.extend([t_center_iso, t_center_iso, None])
                oy.extend([low_p, body_min, None])
            if body_max < high_p:
                ox.extend([t_center_iso, t_center_iso, None])
                oy.extend([body_max, high_p, None])
            box_x = [t_left, t_right, t_right, t_left, t_left, None]
            box_y = [body_min, body_min, body_max, body_max, body_min, None]
            ox.extend(box_x)
            oy.extend(box_y)
            fx.extend(box_x)
            fy.extend(box_y)

            density = row[density_cols].to_numpy(dtype=float)
            bins = np.linspace(low_p, high_p, len(density) + 1)
            tail_w = body_bar_width_ms if full_heatmap else tail_bar_width_ms
            for j, density_value in enumerate(density):
                bin_low, bin_high = float(bins[j]), float(bins[j + 1])
                parts = (
                    (bin_low, min(bin_high, body_min), tail_w),
                    (max(bin_low, body_min), min(bin_high, body_max), body_bar_width_ms),
                    (max(bin_low, body_max), bin_high, tail_w),
                )
                for draw_low, draw_high, width_ms in parts:
                    if draw_low >= draw_high:
                        continue
                    heatmap_x.append(t_center_iso)
                    heatmap_y.append(draw_high - draw_low)
                    heatmap_base.append(draw_low)
                    heatmap_width.append(width_ms)
                    alpha = float(density_value) * heat_alpha
                    heatmap_colors.append(color_template.format(alpha=alpha))

        va_low, va_high = float(row["value_area_low"]), float(row["value_area_high"])
        va_x.extend([t_left, t_right, t_right, t_left, t_left, None])
        va_y.extend([va_low, va_low, va_high, va_high, va_low, None])

        poc_price = float(row["poc_price"])
        poc_conf = float(row.get("poc_confidence", 0.0))
        bar_end = (t_start + pd.Timedelta(milliseconds=bar_ms)).strftime("%H:%M")
        drift_text.append(
            f"Bar {t_start.strftime('%H:%M')}–{bar_end} · conf {poc_conf:.2f}<br>"
            f"VA {va_low:{pfmt}}–{va_high:{pfmt}} · "
            f"O {open_p:{pfmt}} H {high_p:{pfmt}} L {low_p:{pfmt}} C {close_p:{pfmt}}"
        )
        poc_x.extend([t_left, t_right, None])
        poc_y.extend([poc_price, poc_price, None])
        drift_x.append(t_center_iso)
        drift_y.append(poc_price)

    def add_main(trace: go.BaseTraceType) -> None:
        fig.add_trace(trace, row=1, col=1)

    if show_candles:
        for is_bull in (True, False):
            fx, fy = fills[is_bull]
            if fx:
                tmpl = render_cfg.color_scheme.bull if is_bull else render_cfg.color_scheme.bear
                add_main(
                    go.Scatter(
                        x=fx, y=fy, mode="lines", fill="toself",
                        fillcolor=tmpl.format(alpha=0.08), line={"width": 0},
                        legendgroup="Candles", showlegend=False, hoverinfo="skip",
                    )
                )
        if heatmap_x:
            add_main(
                go.Bar(
                    x=heatmap_x, y=heatmap_y, base=heatmap_base, width=heatmap_width,
                    marker={"color": heatmap_colors, "line": {"width": 0}},
                    name="TDC Density", legendgroup="TDC Density", hoverinfo="skip",
                )
            )
        first_outline = True
        for is_bull in (True, False):
            ox, oy = outlines[is_bull]
            if ox:
                tmpl = render_cfg.color_scheme.bull if is_bull else render_cfg.color_scheme.bear
                add_main(
                    go.Scatter(
                        x=ox, y=oy, mode="lines",
                        line={"color": tmpl.format(alpha=0.55), "width": 1.1},
                        name="TDC Candles", legendgroup="Candles",
                        showlegend=first_outline, hoverinfo="skip",
                    )
                )
                first_outline = False

    if va_x:
        add_main(
            go.Scatter(
                x=va_x, y=va_y, mode="lines", fill="toself",
                fillcolor="rgba(0,0,0,0)",
                line={
                    "color": pal["bar_va"],
                    "width": 1.0,
                    "dash": "dot",
                },
                name="Bar 68% VA",
                visible=True if show_diagnostic_overlays else "legendonly",
                hoverinfo="skip",
            )
        )

    ts_iso = [pd.Timestamp(t).isoformat() for t in running_df["timestamp"]]
    va_band_visible: bool | str = True if view_mode in {"lines", "full"} else "legendonly"
    add_main(
        go.Scatter(
            x=ts_iso, y=running_df["running_va_high"].tolist(), mode="lines",
            line={"color": f"rgba({sky}, 0.35)", "width": 1, "dash": "dot"},
            name="Session 68% VA", legendgroup="SessionVA", visible=va_band_visible,
            hovertemplate=f"VA high %{{y:{pfmt}}}<extra></extra>",
        )
    )
    add_main(
        go.Scatter(
            x=ts_iso, y=running_df["running_va_low"].tolist(), mode="lines",
            fill="tonexty", fillcolor=f"rgba({sky}, 0.07)",
            line={"color": f"rgba({sky}, 0.35)", "width": 1, "dash": "dot"},
            name="Session 68% VA Low", legendgroup="SessionVA", visible=va_band_visible,
            showlegend=False, hovertemplate=f"VA low %{{y:{pfmt}}}<extra></extra>",
        )
    )

    add_main(
        go.Scatter(
            x=ts_iso, y=running_df["typical_price"].tolist(), mode="lines",
            line={
                "color": pal["price"].format(alpha=0.65 if view_mode == "lines" else 0.32),
                "width": 1.6 if view_mode == "lines" else 1.2,
            },
            name="1m Price (H+L+C)/3",
            hovertemplate=f"Price %{{y:{pfmt}}}<extra></extra>",
        )
    )

    if show_candles and poc_x:
        add_main(
            go.Scatter(
                x=poc_x, y=poc_y, mode="lines",
                line={"color": pal["gold"], "width": 2.6},
                name="Bar POC", hoverinfo="skip",
            )
        )

    if drift_x:
        add_main(
            go.Scatter(
                x=drift_x, y=drift_y, text=drift_text, mode="lines+markers",
                line={"color": pal["gold"], "width": 2.4},
                marker={
                    "size": 6, "color": pal["gold"],
                    "line": {"color": pal["paper"], "width": 1},
                },
                name="POC Drift (Bar TWP)",
                hovertemplate=f"Bar POC %{{y:{pfmt}}}<br><span style='font-size:10px'>"
                "%{text}</span><extra></extra>",
            )
        )

    # centroid sits near TWAP by construction; draw it underneath so it never speckles the line
    add_main(
        go.Scatter(
            x=ts_iso, y=running_df["running_centroid"].tolist(), mode="lines",
            line={"color": pal["purple"], "width": 1.6, "dash": "dot"},
            name="Density Centroid",
            visible=True if show_diagnostic_overlays else "legendonly",
            hovertemplate=f"Centroid %{{y:{pfmt}}}<extra></extra>",
        )
    )
    twap_label = "Session VWAP" if enable_volume_weighting else "Session TWAP"
    twap_short = twap_label.split()[1]
    slope_vals = running_df["twap_slope_bps"].to_numpy(dtype=float)
    slope_signs = classify_slope(slope_vals, slope_deadband)
    slope_color = {1: pal["up"], 0: pal["flat"], -1: pal["down"]}
    twap_vals = running_df["running_twap"].to_numpy(dtype=float)
    # invisible carrier trace: one clean hover row with value + slope
    add_main(
        go.Scatter(
            x=ts_iso, y=twap_vals.tolist(), mode="lines",
            customdata=slope_vals.tolist(),
            line={"color": "rgba(0,0,0,0)", "width": 0},
            name=twap_label, legendgroup="TWAP", showlegend=False,
            hovertemplate=f"{twap_short} %{{y:{pfmt}}} · slope %{{customdata:+.2f}} bps/min"
            "<extra></extra>",
        )
    )
    # dark casing under the coloured TWAP so it reads cleanly over candles and bands
    add_main(
        go.Scatter(
            x=ts_iso, y=twap_vals.tolist(), mode="lines",
            line={"color": pal["paper"], "width": 7.0},
            legendgroup="TWAP", showlegend=False, hoverinfo="skip", name="TWAP casing",
        )
    )
    first_twap = True
    for sign, (sx, sy) in _sign_runs(ts_iso, twap_vals, slope_signs).items():
        if not sx:
            continue
        add_main(
            go.Scatter(
                x=sx, y=sy, mode="lines",
                line={"color": slope_color[sign], "width": 3.2},
                name=twap_label, legendgroup="TWAP", showlegend=first_twap,
                hoverinfo="skip",
            )
        )
        first_twap = False

    add_main(
        go.Scatter(
            x=ts_iso, y=running_df["running_poc"].tolist(), mode="lines",
            line={"color": pal["orange"], "width": 2.0, "shape": "hv", "dash": "dash"},
            name="Running Session POC",
            visible=True if view_mode in {"lines", "full"} else "legendonly",
            hovertemplate=f"Session POC %{{y:{pfmt}}}<extra></extra>",
        )
    )

    fig.add_hline(
        y=last_price,
        line_dash="dot",
        line_color=pal["price"].format(alpha=0.55),
        line_width=1.1,
        annotation_text=f" {'Last' if meta.get('is_latest', True) else 'Close'} "
        f"{last_price:{pfmt}} ",
        annotation_position="top right",
        annotation_bgcolor=pal["annot_bg"],
        annotation_font={"color": pal["strong"], "size": 11},
        row=1,
        col=1,
    )

    # Lower panel: instant TWAP slope (bps/min), coloured by sign
    fig.add_trace(
        go.Bar(
            x=ts_iso, y=slope_vals.tolist(),
            marker={"color": [slope_color[int(v)] for v in slope_signs], "line": {"width": 0}},
            name=f"{twap_short} slope", showlegend=False,
            hovertemplate="Slope %{y:+.2f} bps/min<extra></extra>",
        ),
        row=2,
        col=1,
    )
    tail = np.abs(slope_vals[min(10, max(len(slope_vals) - 1, 0)) :])
    tail = tail[np.isfinite(tail)]
    span = float(np.quantile(tail, 0.98)) if tail.size else 0.0
    span = max(span * 1.25, slope_deadband * 3.0, 0.05)
    db = max(float(slope_deadband), 0.0)
    fig.add_hrect(
        y0=-db, y1=db, fillcolor=pal["flat"], opacity=0.12, line_width=0, row=2, col=1,
    )
    fig.add_hline(y=0, line_color=pal["zero"], line_width=1, row=2, col=1)

    # Right panel: session time-at-price density profile
    sess_density = session_summary["density"]
    sess_bins = session_summary["bins"]
    bin_centers = (sess_bins[:-1] + sess_bins[1:]) / 2.0
    bin_heights = np.diff(sess_bins) * 0.90
    poc_bin_idx = int(session_summary["stats"].get("poc_bin_index", int(np.argmax(sess_density))))
    profile_colors = [
        pal["gold"]
        if j == poc_bin_idx
        else f"rgba({pal['profile']}, {0.25 + 0.65 * float(d):.3f})"
        for j, d in enumerate(sess_density)
    ]
    fig.add_trace(
        go.Bar(
            x=sess_density.tolist(), y=bin_centers.tolist(), width=bin_heights.tolist(),
            orientation="h", marker={"color": profile_colors, "line": {"width": 0}},
            name="Session Time-Density", showlegend=False,
            hovertemplate=f"%{{y:{pfmt}}} · density %{{x:.2f}}<extra></extra>",
        ),
        row=1,
        col=2,
    )
    fig.add_hrect(
        y0=session_summary["va_low"], y1=session_summary["va_high"],
        fillcolor=f"rgba({sky}, 0.12)", line_width=0, row=1, col=2,
    )
    # Labels would collide in the narrow profile panel; the summary tiles carry the values.
    twap_now_color = slope_color[int(slope_signs[-1])]
    for y_val, color, dash in (
        (session_summary["poc"], pal["gold"], "dash"),
        (session_summary["twap"], twap_now_color, "solid"),
    ):
        fig.add_hline(y=y_val, line_dash=dash, line_color=color, line_width=1.8, row=1, col=2)

    # Zoom/pan survive refreshes and view switches; legend toggles reset per view mode.
    uirev = f"{symbol}|{parent_freq}|{meta.get('session_date', '')}"
    fig.update_traces(uirevision=f"{uirev}|{view_mode}")
    spike = {
        "showspikes": True,
        "spikemode": "across",
        "spikethickness": 1,
        "spikecolor": pal["spike"],
        "spikedash": "dot",
    }
    fig.update_layout(
        template=pal["template"],
        paper_bgcolor=pal["paper"],
        plot_bgcolor=pal["plot"],
        font={"family": FONT_FAMILY, "color": pal["text"], "size": 12},
        barmode="overlay",
        hovermode="x unified",
        hoverlabel={
            "bgcolor": pal["hover_bg"],
            "bordercolor": pal["hover_border"],
            "font": {"size": 12, "color": pal["strong"], "family": FONT_FAMILY},
        },
        uirevision=uirev,
        margin={"l": 64, "r": 12, "t": 40, "b": 32},
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.01,
            "xanchor": "left",
            "x": 0.0,
            "bgcolor": "rgba(0,0,0,0)",
            "font": {"size": 11},
            "itemclick": "toggle",
            "itemdoubleclick": "toggleothers",
        },
        dragmode="zoom",
        bargap=0.15,
    )
    x_range = _session_x_range(intrabar_df, meta)
    fig.update_xaxes(gridcolor=pal["grid"], zeroline=False, showline=False)
    fig.update_yaxes(gridcolor=pal["grid"], zeroline=False, showline=False)
    fig.update_xaxes(range=x_range, showticklabels=False, row=1, col=1, **spike)
    fig.update_xaxes(tickformat="%H:%M", range=x_range, row=2, col=1, **spike)
    fig.update_xaxes(range=[0, 1.38], tickvals=[0, 0.5, 1.0], row=1, col=2)
    # Explicit price range: Plotly's autorange fails when matched x *and* y axes
    # both carry bar traces, which leaves the price panel blank.
    y_lo = min(session_summary["session_low"], last_price)
    y_hi = max(session_summary["session_high"], last_price)
    y_pad = max((y_hi - y_lo) * 0.05, abs(y_hi) * 1e-4, 1e-9)
    fig.update_yaxes(
        title_text=f"Price ({currency})" if currency else "Price",
        tickformat=pfmt,
        range=[y_lo - y_pad, y_hi + y_pad],
        row=1,
        col=1,
        **spike,
    )
    fig.update_yaxes(showticklabels=False, row=1, col=2)
    fig.update_yaxes(
        title_text="Slope bps/min",
        title_font={"size": 11},
        range=[-span, span],
        tickformat="+.2f",
        nticks=5,
        row=2,
        col=1,
    )

    prev_close = meta.get("previous_close")
    day_change = (last_price - prev_close) if prev_close else None
    day_change_pct = (day_change / prev_close * 100.0) if (day_change is not None) else None
    last_bar = pd.Timestamp(intrabar_df["timestamp"].iloc[-1])

    kpis = {
        "symbol": symbol,
        "name": meta.get("name", symbol),
        "exchange": meta.get("exchange", ""),
        "currency": currency,
        "timezone": tz_name,
        "session_date": meta.get("session_date"),
        "is_today": bool(meta.get("is_today")),
        "is_latest": bool(meta.get("is_latest", True)),
        "available_dates": list(meta.get("available_dates", [])),
        "market_state": meta.get("market_state", "unknown"),
        "last_bar_time": last_bar.strftime("%H:%M %Z"),
        "last_bar_epoch": last_bar.timestamp(),
        "updated_local": dt.datetime.now().strftime("%H:%M:%S"),
        "minute_bars": int(len(intrabar_df)),
        "tdc_bars": int(len(feature_df)),
        "decimals": dp,
        "last_price": last_price,
        "previous_close": prev_close,
        "day_change": day_change,
        "day_change_pct": day_change_pct,
        "twap": session_summary["twap"],
        "twap_slope_bps": float(slope_vals[-1]),
        "twap_slope_state": SLOPE_STATES[int(slope_signs[-1])],
        "twap_slope_series": [round(float(v), 4) for v in slope_vals[-40:]],
        "slope_deadband": float(slope_deadband),
        "theme": theme,
        "poc": session_summary["poc"],
        "centroid": session_summary["centroid"],
        "va_low": session_summary["va_low"],
        "va_high": session_summary["va_high"],
        "session_low": session_summary["session_low"],
        "session_high": session_summary["session_high"],
        "concentration_ratio": float(session_summary["stats"].get("concentration_ratio", 0.0)),
        "profile_entropy": float(session_summary["stats"].get("profile_entropy", 0.0)),
        "skew": float(session_summary["stats"].get("skew", 0.0)),
        "weighting": "Volume-weighted" if enable_volume_weighting else "Time-only",
    }
    return fig, kpis
