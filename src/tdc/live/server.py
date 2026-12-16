"""``tdc-live``: real-time Time-Weighted Price & TimeDensityCandle dashboard for any symbol.

Run from the repo with ``uv run tdc-live NVDA`` or, once installed with
``uv tool install .``, from anywhere with ``tdc-live SOXL.NE``.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse

import plotly.offline as pyo

from tdc.exceptions import DataFetchError
from tdc.live.data import (
    DEFAULT_SYMBOL,
    SymbolNotFoundError,
    fetch_session,
    normalize_symbol,
    parse_day,
)
from tdc.live.figure import (
    DEFAULT_SLOPE_DEADBAND,
    THEME_NAMES,
    TIMEFRAMES,
    VIEW_MODES,
    build_realtime_figure,
)
from tdc.logger import configure_logger, logger

DEFAULT_PORT = 8789
DEFAULT_VIEW = "full"
DEFAULT_TF = "5min"
REFRESH_CHOICES = (0, 5, 15, 30, 60)

_STATIC_CACHE: dict[str, bytes] = {}


def _static(name: str) -> bytes:
    if name not in _STATIC_CACHE:
        if name == "plotly.js":
            _STATIC_CACHE[name] = pyo.get_plotlyjs().encode("utf-8")
        else:
            _STATIC_CACHE[name] = (resources.files("tdc.live") / name).read_bytes()
    return _STATIC_CACHE[name]


def parse_request_params(qs: dict[str, list[str]]) -> dict[str, Any]:
    """Validate /api/data query params; unknown values fall back to defaults."""

    def first(key: str, default: str) -> str:
        return qs.get(key, [default])[0]

    view = first("view", DEFAULT_VIEW)
    tf = first("tf", DEFAULT_TF)
    try:
        nbins = max(5, min(80, int(first("nbins", "20"))))
    except ValueError:
        nbins = 20
    try:
        deadband = float(first("deadband", str(DEFAULT_SLOPE_DEADBAND)))
        if deadband != deadband:  # NaN
            raise ValueError
        deadband = max(0.0, min(5.0, deadband))
    except ValueError:
        deadband = DEFAULT_SLOPE_DEADBAND
    theme = first("theme", "dark")
    return {
        "symbol": normalize_symbol(first("symbol", DEFAULT_SYMBOL)),
        "day": parse_day(first("day", "")),
        "view_mode": view if view in VIEW_MODES else DEFAULT_VIEW,
        "parent_freq": tf if tf in TIMEFRAMES else DEFAULT_TF,
        "nbins": nbins,
        "enable_volume_weighting": first("vw", "0") == "1",
        "full_heatmap": first("full", "0") == "1",
        "force": first("force", "0") == "1",
        "slope_deadband": deadband,
        "theme": theme if theme in THEME_NAMES else "dark",
    }


def build_payload(params: dict[str, Any]) -> dict[str, Any]:
    session = fetch_session(params["symbol"], day=params["day"], force_refresh=params["force"])
    fig, kpis = build_realtime_figure(
        session.intrabar,
        session.meta,
        parent_freq=params["parent_freq"],
        nbins=params["nbins"],
        enable_volume_weighting=params["enable_volume_weighting"],
        full_heatmap=params["full_heatmap"],
        view_mode=params["view_mode"],
        slope_deadband=params["slope_deadband"],
        theme=params["theme"],
    )
    return {"kpis": kpis, "figure": json.loads(fig.to_json())}


class RealtimeHandler(BaseHTTPRequestHandler):
    """Serves the dashboard page, Plotly bundle and JSON data API."""

    server_version = "tdc-live"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        logger.debug(f"HTTP {self.address_string()} - {format % args}")

    def _send(self, content: bytes, content_type: str, status: int = 200, cache: bool = False):
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "max-age=86400" if cache else "no-store")
            self.end_headers()
            self.wfile.write(content)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # The page cancels in-flight requests when settings change; nothing to report.
            logger.debug(f"Client closed the connection before {self.path} finished")

    def _json(self, obj: Any, status: int = 200) -> None:
        self._send(json.dumps(obj).encode("utf-8"), "application/json; charset=utf-8", status)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path

        if path in {"/", "/index.html"}:
            self._send(_static("dashboard.html"), "text/html; charset=utf-8")
        elif path == "/plotly.js":
            self._send(_static("plotly.js"), "application/javascript; charset=utf-8", cache=True)
        elif path == "/api/health":
            self._json({"status": "ok"})
        elif path == "/api/data":
            try:
                params = parse_request_params(parse_qs(parsed.query))
                payload = build_payload(params)
            except SymbolNotFoundError as exc:
                self._json({"error": str(exc), "kind": "symbol"}, status=404)
            except DataFetchError as exc:
                self._json({"error": str(exc), "kind": "fetch"}, status=502)
            except Exception as exc:
                logger.exception("Failed to build realtime payload")
                self._json({"error": f"Internal error: {exc}", "kind": "internal"}, status=500)
            else:
                self._json(payload)
        else:
            self._send(b"Not found", "text/plain; charset=utf-8", status=404)


def _bind(host: str, port: int) -> ThreadingHTTPServer:
    """Bind ``port``; if busy try the next 10, then any free port."""
    candidates = [port + i for i in range(11)] if port else []
    for p in [*candidates, 0]:
        try:
            return ThreadingHTTPServer((host, p), RealtimeHandler)
        except OSError:
            continue
    raise OSError(f"Could not bind to {host}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tdc-live",
        description="Live Time-Weighted Price & TimeDensityCandle dashboard for any Yahoo symbol.",
        epilog="Examples: tdc-live NVDA | tdc-live SOXL.NE --tf 15min --view lines"
        " | tdc-live AAPL --day 2026-11-28",
    )
    parser.add_argument(
        "symbol",
        nargs="?",
        default=DEFAULT_SYMBOL,
        help=f"Yahoo Finance ticker (default: {DEFAULT_SYMBOL}), e.g. AAPL, SHOP.TO, BTC-USD",
    )
    parser.add_argument(
        "--day",
        default="",
        metavar="YYYY-MM-DD",
        help="Open a past session (Yahoo keeps ~30 days of 1m bars); default: live",
    )
    parser.add_argument("--tf", choices=list(TIMEFRAMES), default=DEFAULT_TF, help="TDC bar size")
    parser.add_argument("--bins", type=int, default=20, help="Density bins per bar (5-80)")
    parser.add_argument("--view", choices=list(VIEW_MODES), default=DEFAULT_VIEW, help="View preset")
    parser.add_argument("--vw", action="store_true", help="Volume-weight the profile (VWAP)")
    parser.add_argument(
        "--theme",
        choices=list(THEME_NAMES),
        default=None,
        help="Colour theme (default: follow the browser; snapshots use dark)",
    )
    parser.add_argument(
        "--slope-deadband",
        type=float,
        default=DEFAULT_SLOPE_DEADBAND,
        metavar="BPS",
        help="TWAP slope below this many bps/min counts as flat (default: 0.1)",
    )
    parser.add_argument(
        "--refresh",
        type=int,
        choices=REFRESH_CHOICES,
        default=15,
        help="Auto-refresh seconds (0 = paused)",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Port (0 = any free port)")
    parser.add_argument("--no-browser", action="store_true", help="Don't open a browser tab")
    parser.add_argument(
        "--snapshot",
        type=Path,
        metavar="PATH",
        help="Write a standalone HTML (+PNG) snapshot to PATH and exit",
    )
    parser.add_argument("--debug", action="store_true", help="Verbose logging")
    return parser


def write_snapshot(path: Path, params: dict[str, Any]) -> dict[str, Any]:
    session = fetch_session(params["symbol"], day=params["day"], force_refresh=True)
    fig, kpis = build_realtime_figure(
        session.intrabar,
        session.meta,
        parent_freq=params["parent_freq"],
        nbins=params["nbins"],
        enable_volume_weighting=params["enable_volume_weighting"],
        view_mode=params["view_mode"],
        slope_deadband=params["slope_deadband"],
        theme=params["theme"],
    )
    fig.update_layout(
        title={
            "text": f"{kpis['symbol']} · {kpis['name']} · {kpis['session_date']}",
            "x": 0.01,
            "y": 0.985,
            "font": {"size": 14},
        },
        margin={"t": 80},
        legend={"y": 1.04},
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(str(path), include_plotlyjs=True)
    try:
        fig.write_image(str(path.with_suffix(".png")), width=1500, height=760, scale=1.5)
    except Exception as exc:
        logger.warning(f"Could not write PNG preview: {exc}")
    return kpis


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    configure_logger(debug=args.debug, level_name="DEBUG" if args.debug else "INFO")

    try:
        params = parse_request_params(
            {
                "symbol": [args.symbol],
                "view": [args.view],
                "tf": [args.tf],
                "nbins": [str(args.bins)],
                "vw": ["1" if args.vw else "0"],
                "day": [args.day],
                "theme": [args.theme or "dark"],
                "deadband": [str(args.slope_deadband)],
            }
        )
        logger.info(f"Loading {params['symbol']}...")
        if args.snapshot:
            kpis = write_snapshot(args.snapshot, params)
            logger.info(
                f"Saved {args.snapshot} | Last {kpis['last_price']} "
                f"TWAP {kpis['twap']:.4f} POC {kpis['poc']:.4f}"
            )
            return
        session = fetch_session(params["symbol"], day=params["day"])  # validate + warm cache
    except DataFetchError as exc:
        logger.error(str(exc))
        sys.exit(1)

    server = _bind(args.host, args.port)
    port = server.server_address[1]
    query = urlencode(
        {
            "symbol": params["symbol"],
            "view": params["view_mode"],
            "tf": params["parent_freq"],
            "nbins": params["nbins"],
            "vw": int(params["enable_volume_weighting"]),
            "refresh": args.refresh,
            "deadband": params["slope_deadband"],
        }
    )
    if args.theme:
        query += f"&theme={args.theme}"
    if params["day"]:
        query += f"&day={params['day']}"
    url = f"http://{args.host}:{port}/?{query}"
    meta = session.meta
    logger.info(
        f"{meta['symbol']} · {meta['name']} · {meta['exchange']} · "
        f"{len(session.intrabar)} bars ({meta['session_date']}, market {meta['market_state']})"
    )
    logger.info(f"Dashboard: {url}   (Ctrl+C to stop)")

    if not args.no_browser:
        threading.Timer(0.3, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
