"""Offline tests for the ``tdc-live`` dashboard (no network)."""

import json
import threading
import urllib.error
import urllib.request

import numpy as np
import pandas as pd
import pytest

from tdc.live import server
from tdc.live.data import SymbolNotFoundError, _market_state, normalize_symbol
from tdc.live.figure import (
    build_realtime_figure,
    compute_running_session_twp,
    price_decimals,
)


def _session(n: int = 120, seed: int = 3, base: float = 50.0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = base + np.cumsum(rng.normal(0, 0.05, n))
    open_ = np.concatenate([[base], close[:-1]])
    spread = rng.uniform(0.01, 0.08, n)
    high = np.maximum(open_, close) + spread
    low = np.minimum(open_, close) - spread
    ts = pd.date_range("2026-06-01 09:30", periods=n, freq="1min", tz="America/New_York")
    df = pd.DataFrame(
        {
            "timestamp": ts,
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": rng.uniform(1e3, 5e3, n),
        }
    )
    df["price"] = (df["high"] + df["low"] + df["close"]) / 3
    df["session_date"] = df["timestamp"].dt.date
    return df


def _meta(df: pd.DataFrame, symbol: str = "TEST.X") -> dict:
    return {
        "symbol": symbol,
        "name": "Test Corp",
        "exchange": "Test Exchange",
        "currency": "EUR",
        "timezone": "America/New_York",
        "session_date": "2026-06-01",
        "is_today": True,
        "session_open": "09:30",
        "session_close": "16:00",
        "market_state": "open",
        "last_price": float(df["close"].iloc[-1]),
        "previous_close": 49.0,
    }


@pytest.mark.parametrize("view", ["clean", "lines", "full"])
def test_build_realtime_figure_any_symbol(view: str) -> None:
    df = _session()
    fig, kpis = build_realtime_figure(df, _meta(df), view_mode=view, parent_freq="15min")

    names = {t.name for t in fig.data}
    assert {"Session TWAP", "POC Drift (Bar TWP)", "1m Price (H+L+C)/3"} <= names
    assert ("TDC Density" in names) == (view != "lines")
    assert kpis["symbol"] == "TEST.X"
    assert kpis["currency"] == "EUR"
    assert kpis["tdc_bars"] == 8
    assert fig.layout.yaxis.title.text == "Price (EUR)"
    assert kpis["session_low"] <= kpis["poc"] <= kpis["session_high"]


def test_running_twap_matches_mean_typical_price() -> None:
    df = _session(60)
    running, summary = compute_running_session_twp(df, nbins=20)
    assert summary["twap"] == pytest.approx(df["price"].mean())
    assert running["running_twap"].iloc[0] == pytest.approx(df["price"].iloc[0])
    assert (running["running_va_low"] <= running["running_va_high"]).all()


def test_price_decimals() -> None:
    assert price_decimals(1.2345) == 4
    assert price_decimals(150.0) == 2


@pytest.mark.parametrize(
    "raw,expected",
    [("nvda", "NVDA"), (" soxl.ne ", "SOXL.NE"), ("BTC-USD", "BTC-USD"), ("^GSPC", "^GSPC")],
)
def test_normalize_symbol_ok(raw: str, expected: str) -> None:
    assert normalize_symbol(raw) == expected


@pytest.mark.parametrize("raw", ["", "bad!!", "A" * 16, "../etc", "<script>"])
def test_normalize_symbol_rejects(raw: str) -> None:
    with pytest.raises(SymbolNotFoundError):
        normalize_symbol(raw)


def test_market_state() -> None:
    assert _market_state(150, 100, 200) == "open"
    assert _market_state(50, 100, 200) == "pre"
    assert _market_state(250, 100, 200) == "closed"
    assert _market_state(250, None, None) == "unknown"


def test_parse_request_params_clamps_and_defaults() -> None:
    p = server.parse_request_params(
        {"symbol": ["aapl"], "view": ["bogus"], "tf": ["7min"], "nbins": ["999"], "vw": ["1"]}
    )
    assert p["symbol"] == "AAPL"
    assert p["view_mode"] == "full"
    assert p["parent_freq"] == "5min"
    assert p["full_heatmap"] is False
    assert p["nbins"] == 80
    assert p["enable_volume_weighting"] is True


def test_cli_accepts_positional_symbol() -> None:
    args = server.build_parser().parse_args(["NVDA", "--tf", "5min", "--view", "lines"])
    assert (args.symbol, args.tf, args.view) == ("NVDA", "5min", "lines")
    assert server.build_parser().parse_args([]).symbol == "SOXL.NE"


@pytest.fixture
def live_server(monkeypatch):
    df = _session()

    def fake_fetch(symbol, day=None, force_refresh=False):
        from tdc.live.data import SessionData

        if normalize_symbol(symbol) == "NOPE":
            raise SymbolNotFoundError("No Yahoo Finance data for 'NOPE'.")
        return SessionData(symbol=symbol, intrabar=df, meta=_meta(df, symbol))

    monkeypatch.setattr(server, "fetch_session", fake_fetch)
    httpd = server._bind("127.0.0.1", 0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def _get(url: str) -> tuple[int, bytes]:
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_http_endpoints(live_server: str) -> None:
    status, body = _get(f"{live_server}/")
    assert status == 200 and b"TDC Live" in body

    assert _get(f"{live_server}/api/health")[0] == 200

    status, body = _get(f"{live_server}/api/data?symbol=abc&view=lines")
    payload = json.loads(body)
    assert status == 200
    assert payload["kpis"]["symbol"] == "ABC"
    assert payload["figure"]["data"]

    status, body = _get(f"{live_server}/api/data?symbol=NOPE")
    assert status == 404 and json.loads(body)["kind"] == "symbol"

    status, body = _get(f"{live_server}/api/data?symbol=bad!!")
    assert status == 404

    assert _get(f"{live_server}/nope")[0] == 404


def test_session_window_accepts_epoch_and_timestamp() -> None:
    from zoneinfo import ZoneInfo

    from tdc.live.data import _session_window

    tz = ZoneInfo("America/New_York")
    start = pd.Timestamp("2026-12-03 09:30", tz=tz)
    end = pd.Timestamp("2026-12-03 16:00", tz=tz)
    for s, e in [(start, end), (int(start.timestamp()), int(end.timestamp()))]:
        meta = {"currentTradingPeriod": {"regular": {"start": s, "end": e}}}
        assert _session_window(meta, tz)[:2] == ("09:30", "16:00")
    assert _session_window({}, tz)[:2] == ("09:30", "16:00")


def _multi_day() -> pd.DataFrame:
    days = [_session(60, seed=i) for i in range(3)]
    for i, df in enumerate(days):
        df["timestamp"] = df["timestamp"] + pd.Timedelta(days=i * 2)  # Jun 1, 3, 5
        df["session_date"] = df["timestamp"].dt.date
    return pd.concat(days, ignore_index=True)


def test_parse_day() -> None:
    import datetime as dt

    from tdc.exceptions import DataFetchError
    from tdc.live.data import parse_day

    assert parse_day("") is None and parse_day("latest") is None
    assert parse_day("2026-11-28") == dt.date(2026, 11, 28)
    for bad in ("2026-13-01", "yesterday", "2026/11/28"):
        with pytest.raises(DataFetchError):
            parse_day(bad)


def test_select_session_snaps_to_earlier_trading_day() -> None:
    import datetime as dt

    from tdc.exceptions import DataFetchError
    from tdc.live.data import select_session

    df = _multi_day()
    today = dt.date(2026, 6, 5)
    assert select_session(df, None, today)[0] == dt.date(2026, 6, 5)
    assert select_session(df, dt.date(2026, 6, 3), today)[0] == dt.date(2026, 6, 3)
    assert select_session(df, dt.date(2026, 6, 4), today)[0] == dt.date(2026, 6, 3)
    assert len(select_session(df, None, today)[1]) == 3
    with pytest.raises(DataFetchError):
        select_session(df, dt.date(2026, 5, 1), today)


def test_fetch_session_past_day(monkeypatch) -> None:
    import datetime as dt
    from zoneinfo import ZoneInfo

    from tdc.live import data

    df = _multi_day()
    frames = data._Frames(
        df,
        {"previousClose": 1.0, "regularMarketPrice": 2.0},
        ZoneInfo("America/New_York"),
        "09:30",
        "16:00",
        None,
        None,
    )
    monkeypatch.setattr(data, "_load_frames", lambda symbol, force: frames)
    past = data.fetch_session("abc", day=dt.date(2026, 6, 3))
    m = past.meta
    assert m["session_date"] == "2026-06-03" and not m["is_latest"]
    assert m["market_state"] == "history"
    assert m["available_dates"] == ["2026-06-01", "2026-06-03", "2026-06-05"]
    assert m["last_price"] == pytest.approx(past.intrabar["close"].iloc[-1])
    june1_close = df[df["session_date"] == dt.date(2026, 6, 1)]["close"].iloc[-1]
    assert m["previous_close"] == pytest.approx(june1_close)
    assert (past.intrabar["session_date"] == dt.date(2026, 6, 3)).all()

    _, kpis = build_realtime_figure(past.intrabar, m)
    assert kpis["is_latest"] is False and len(kpis["available_dates"]) == 3


def test_http_day_param(live_server: str) -> None:
    status, body = _get(f"{live_server}/api/data?symbol=abc&day=garbage")
    assert status == 502 and "valid day" in json.loads(body)["error"]


def test_twap_slope_bps_and_gaps() -> None:
    from tdc.live.figure import compute_twap_slope_bps

    ts = pd.to_datetime(["2026-06-01 09:30", "2026-06-01 09:31", "2026-06-01 09:33"])
    slope = compute_twap_slope_bps(np.array([100.0, 100.1, 100.1]), ts)
    assert slope[0] == 0.0
    assert slope[1] == pytest.approx(10.0)  # +0.1% in one minute = 10 bps/min
    assert slope[2] == 0.0
    # a 2-minute gap halves the per-minute slope
    gap = compute_twap_slope_bps(np.array([100.0, 100.0, 100.2]), ts)
    assert gap[2] == pytest.approx(10.0)


def test_running_slope_sign_follows_prices() -> None:
    df = _session(30)
    df["price"] = np.linspace(50, 53, len(df))
    df["low"], df["high"] = df["price"] - 0.05, df["price"] + 0.05
    running, summary = compute_running_session_twp(df)
    assert (running["twap_slope_bps"].iloc[1:] > 0).all()
    assert summary["twap_slope_bps"] == pytest.approx(running["twap_slope_bps"].iloc[-1])

    df["price"] = 50.0
    df["low"], df["high"] = 49.9, 50.1
    running, _ = compute_running_session_twp(df)
    assert (running["twap_slope_bps"] == 0).all()


def test_classify_slope_deadband() -> None:
    from tdc.live.figure import classify_slope

    got = classify_slope(np.array([0.5, 0.1, 0.09, 0.0, -0.09, -0.1, -2.0]), 0.1)
    assert got.tolist() == [1, 1, 0, 0, 0, -1, -1]
    assert classify_slope(0.01, 0.0).tolist() == [1]


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_figure_theme_and_slope_panel(theme: str) -> None:
    from tdc.live.figure import THEMES

    df = _session()
    fig, kpis = build_realtime_figure(df, _meta(df), theme=theme, slope_deadband=0.2)
    assert fig.layout.paper_bgcolor == THEMES[theme]["paper"]
    slope_bars = [t for t in fig.data if t.name == "TWAP slope"]
    assert len(slope_bars) == 1 and slope_bars[0].yaxis == "y3"
    twap = [t for t in fig.data if t.name == "Session TWAP"]
    assert sum(1 for t in twap if t.showlegend is not False) == 1
    assert kpis["theme"] == theme
    assert kpis["twap_slope_state"] in {"rising", "flat", "falling"}
    assert kpis["slope_deadband"] == 0.2
    assert len(kpis["twap_slope_series"]) <= 40
    lo, hi = fig.layout.yaxis.range
    assert lo < kpis["session_low"] and hi > kpis["session_high"]


def test_parse_request_params_theme_and_deadband() -> None:
    p = server.parse_request_params({"theme": ["light"], "deadband": ["0.25"]})
    assert (p["theme"], p["slope_deadband"]) == ("light", 0.25)
    p = server.parse_request_params({"theme": ["neon"], "deadband": ["nan"]})
    assert (p["theme"], p["slope_deadband"]) == ("dark", 0.1)
    assert server.parse_request_params({"deadband": ["99"]})["slope_deadband"] == 5.0
    assert server.parse_request_params({"deadband": ["x"]})["slope_deadband"] == 0.1


def test_session_archive_round_trip(tmp_path, monkeypatch):
    from zoneinfo import ZoneInfo

    from tdc.live import data

    monkeypatch.setenv("TDC_CACHE_DIR", str(tmp_path))
    monkeypatch.setattr(data, "_ARCHIVED", {})
    tz = ZoneInfo("America/New_York")
    multi = _multi_day()
    out = data._archive_sessions("ARCH.X", multi, tz)
    files = sorted(p.name for p in data.archive_dir("ARCH.X").glob("*.csv.gz"))
    assert files == ["2026-06-01.csv.gz", "2026-06-03.csv.gz", "2026-06-05.csv.gz"]
    assert len(out) == len(multi)

    # Yahoo has since dropped the two oldest days: they come back from disk.
    recent = multi[multi["session_date"] == multi["session_date"].max()]
    merged = data._archive_sessions("ARCH.X", recent, tz)
    assert sorted(merged["session_date"].unique()) == sorted(multi["session_date"].unique())
    assert len(merged) == len(multi)
    assert merged["timestamp"].is_monotonic_increasing
    np.testing.assert_allclose(merged["price"].to_numpy(), multi["price"].to_numpy())
