"""Session data loading for the live TDC dashboard.

Works for any Yahoo Finance symbol: the exchange timezone, currency and regular-session
window are read from Yahoo's chart metadata instead of being hardcoded.
"""

from __future__ import annotations

import datetime as dt
import logging
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf

from tdc.config import DataConfig
from tdc.exceptions import DataFetchError
from tdc.intrabar import _prepare_yahoo_intrabar
from tdc.logger import logger

SYMBOL_RE = re.compile(r"^[A-Z0-9.\-^=]{1,15}$")
DEFAULT_SYMBOL = "SOXL.NE"
CACHE_TTL_SECONDS = 4.0
LIVE_WINDOW_DAYS = 5  # refreshed on every poll
HISTORY_DAYS = 29  # Yahoo serves 1m bars for ~30 days, at most 8 days per request
HISTORY_TTL_SECONDS = 30 * 60  # older sessions don't change
# How yfinance (across versions) signals an unknown symbol.
_NOT_FOUND_MARKERS = ("delisted", "not found", "no data found", "exchangetimezonename")

# yfinance logs every unknown symbol at ERROR level; we report it ourselves.
logging.getLogger("yfinance").setLevel(logging.CRITICAL)


class SymbolNotFoundError(DataFetchError):
    """Raised when Yahoo Finance has no data for the requested symbol."""


def normalize_symbol(raw: str | None) -> str:
    """Upper-case and validate a ticker symbol; raise ``SymbolNotFoundError`` if malformed."""
    symbol = (raw or "").strip().upper()
    if not SYMBOL_RE.match(symbol):
        raise SymbolNotFoundError(f"'{raw}' is not a valid ticker symbol.")
    return symbol


@dataclass
class SessionData:
    """One regular trading session of 1-minute bars plus symbol metadata."""

    symbol: str
    intrabar: pd.DataFrame
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class _Frames:
    """Regular-session 1m bars for every available day, plus Yahoo metadata."""

    intrabar: pd.DataFrame
    meta: dict[str, Any]
    tz: ZoneInfo
    open_hm: str
    close_hm: str
    start_epoch: int | None
    end_epoch: int | None


_CACHE_LOCK = threading.Lock()
_CACHE: dict[str, tuple[float, _Frames]] = {}
_HISTORY: dict[str, tuple[float, pd.DataFrame]] = {}
DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_day(raw: str | None) -> dt.date | None:
    """'' / None / 'latest' -> None (the live session); 'YYYY-MM-DD' -> date."""
    text = (raw or "").strip().lower()
    if text in {"", "latest", "live", "today"}:
        return None
    if not DAY_RE.match(text):
        raise DataFetchError(f"'{raw}' is not a valid day (expected YYYY-MM-DD).")
    try:
        return dt.date.fromisoformat(text)
    except ValueError as exc:
        raise DataFetchError(f"'{raw}' is not a valid day (expected YYYY-MM-DD).") from exc


def _fetch_history(ticker: yf.Ticker, symbol: str) -> pd.DataFrame:
    """Best-effort 1m bars older than the live window (Yahoo: ~30 days, 8 per request)."""
    now = time.monotonic()
    with _CACHE_LOCK:
        hit = _HISTORY.get(symbol)
        if hit and (now - hit[0]) < HISTORY_TTL_SECONDS:
            return hit[1]

    today = dt.date.today()
    windows = []
    end = today - dt.timedelta(days=LIVE_WINDOW_DAYS - 1)
    while (today - end).days < HISTORY_DAYS:
        start = max(end - dt.timedelta(days=7), today - dt.timedelta(days=HISTORY_DAYS))
        windows.append((start, end))
        end = start

    def one(window: tuple[dt.date, dt.date]) -> pd.DataFrame | None:
        try:
            df = ticker.history(interval="1m", start=window[0], end=window[1], prepost=False)
        except Exception as exc:
            logger.debug(f"History chunk {window} for {symbol} failed: {exc}")
            return None
        return df if df is not None and not df.empty else None

    with ThreadPoolExecutor(max_workers=len(windows) or 1) as pool:
        parts = [df for df in pool.map(one, windows) if df is not None]
    history = pd.concat(parts).sort_index() if parts else pd.DataFrame()
    with _CACHE_LOCK:
        _HISTORY[symbol] = (time.monotonic(), history)
    return history


_ARCHIVE_COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]
_ARCHIVED: dict[str, pd.DataFrame] = {}


def archive_dir(symbol: str) -> Path:
    """Where completed 1m sessions are kept on disk (override with ``TDC_CACHE_DIR``)."""
    root = os.environ.get("TDC_CACHE_DIR") or Path.home() / ".cache" / "tdc"
    return Path(root) / "intraday" / symbol


def _archive_sessions(symbol: str, intrabar: pd.DataFrame, tz: ZoneInfo) -> pd.DataFrame:
    """Save completed sessions to disk and return ``intrabar`` plus older archived ones.

    Yahoo drops 1m bars after ~30 days; the archive lets history accumulate from the first
    time a symbol is opened. Failures are logged and never break the dashboard.
    """
    try:
        folder = archive_dir(symbol)
        folder.mkdir(parents=True, exist_ok=True)
        today = dt.datetime.now(tz).date()
        cols = [c for c in _ARCHIVE_COLUMNS if c in intrabar.columns]
        for day, group in intrabar.groupby("session_date"):
            path = folder / f"{day}.csv.gz"
            if day < today and not path.exists():
                group[cols].to_csv(path, index=False)

        have = set(intrabar["session_date"].unique())
        with _CACHE_LOCK:
            old = _ARCHIVED.get(symbol)
        wanted = sorted(
            f for f in folder.glob("*.csv.gz") if dt.date.fromisoformat(f.name[:10]) not in have
        )
        if old is None or len(wanted) != old["session_date"].nunique():
            parts = []
            for f in wanted:
                part = pd.read_csv(f)
                part["timestamp"] = pd.to_datetime(part["timestamp"], utc=True).dt.tz_convert(tz)
                parts.append(part)
            old = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
            if not old.empty:
                old["price"] = (old["high"] + old["low"] + old["close"]) / 3
                old["session_date"] = old["timestamp"].dt.date
            else:
                old = pd.DataFrame({"session_date": []})
            with _CACHE_LOCK:
                _ARCHIVED[symbol] = old
        if len(old):
            intrabar = pd.concat([old, intrabar], ignore_index=True).sort_values("timestamp")
    except Exception as exc:  # disk problems must not take the chart down
        logger.debug(f"Session archive for {symbol} unavailable: {exc}")
    return intrabar


def _load_frames(symbol: str, force_refresh: bool) -> _Frames:
    now = time.monotonic()
    with _CACHE_LOCK:
        hit = _CACHE.get(symbol)
        if hit and not force_refresh and (now - hit[0]) < CACHE_TTL_SECONDS:
            return hit[1]

    ticker = yf.Ticker(symbol)
    try:
        raw_df = ticker.history(interval="1m", period=f"{LIVE_WINDOW_DAYS}d", prepost=False)
        meta = dict(ticker.history_metadata or {})
    except Exception as exc:  # yfinance raises a zoo of exception types
        text = f"{type(exc).__name__} {exc}".lower()
        if isinstance(exc, KeyError) or any(m in text for m in _NOT_FOUND_MARKERS):
            raise SymbolNotFoundError(f"No Yahoo Finance data for '{symbol}'.") from exc
        raise DataFetchError(f"Yahoo Finance request for '{symbol}' failed: {exc}") from exc
    if raw_df is None or raw_df.empty or not meta.get("exchangeTimezoneName"):
        raise SymbolNotFoundError(f"No Yahoo Finance data for '{symbol}'.")

    history = _fetch_history(ticker, symbol)
    if not history.empty:
        raw_df = pd.concat([history, raw_df])
        raw_df = raw_df[~raw_df.index.duplicated(keep="last")].sort_index()

    tz_name = str(meta["exchangeTimezoneName"])
    tz = ZoneInfo(tz_name)
    open_hm, close_hm, start_epoch, end_epoch = _session_window(meta, tz)

    data_cfg = DataConfig(
        ticker=symbol,
        interval="1d",
        period="5d",
        session_timezone=tz_name,
        intrabar_source="yahoo",
        intrabar_interval="1m",
        include_extended_hours=True,  # session filtering is done below per exchange
    )
    intrabar = _prepare_yahoo_intrabar(data_cfg, raw_df)
    hm = intrabar["timestamp"].dt.strftime("%H:%M")
    intrabar = intrabar[(hm >= open_hm) & (hm < close_hm)]
    if intrabar.empty:
        raise DataFetchError(f"No regular-session 1m bars for '{symbol}'.")
    intrabar = _archive_sessions(symbol, intrabar, tz)

    frames = _Frames(intrabar, meta, tz, open_hm, close_hm, start_epoch, end_epoch)
    with _CACHE_LOCK:
        _CACHE[symbol] = (time.monotonic(), frames)
    return frames


def select_session(
    intrabar: pd.DataFrame, day: dt.date | None, today: dt.date
) -> tuple[dt.date, list[dt.date]]:
    """Pick the session to show: ``day`` (or the closest earlier one), else today/latest."""
    dates = sorted(intrabar["session_date"].unique())
    if day is None:
        return (today if today in dates else dates[-1]), dates
    earlier = [d for d in dates if d <= day]
    if not earlier:
        raise DataFetchError(
            f"No 1-minute data for {day}: Yahoo only keeps about {HISTORY_DAYS} days and "
            f"the local archive starts at {dates[0]}."
        )
    return earlier[-1], dates


def _session_window(meta: dict[str, Any], tz: ZoneInfo) -> tuple[str, str, int | None, int | None]:
    """Return (open 'HH:MM', close 'HH:MM', start epoch, end epoch) of the regular session."""
    regular = (meta.get("currentTradingPeriod") or {}).get("regular") or {}
    start, end = _to_epoch(regular.get("start")), _to_epoch(regular.get("end"))
    if start is not None and end is not None:
        open_local = dt.datetime.fromtimestamp(start, tz).strftime("%H:%M")
        close_local = dt.datetime.fromtimestamp(end, tz).strftime("%H:%M")
        if open_local < close_local:
            return open_local, close_local, start, end
    return "09:30", "16:00", None, None


def _to_epoch(value: Any) -> int | None:
    """Epoch seconds from an int (older yfinance) or a Timestamp/datetime (yfinance >= 1.x)."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    try:
        return int(pd.Timestamp(value).timestamp())
    except (TypeError, ValueError):
        return None


def _market_state(now_epoch: float, start: int | None, end: int | None) -> str:
    if start is None or end is None:
        return "unknown"
    if start <= now_epoch < end:
        return "open"
    if now_epoch < start and (start - now_epoch) < 18 * 3600:
        return "pre"
    return "closed"


def fetch_session(
    symbol: str, *, day: dt.date | None = None, force_refresh: bool = False
) -> SessionData:
    """Fetch one regular session of 1-minute bars for ``symbol``.

    ``day=None`` gives the live (today's or most recent) session; a past date gives that
    session, or the closest earlier trading day, from the ~30 days Yahoo keeps.
    """
    symbol = normalize_symbol(symbol)
    frames = _load_frames(symbol, force_refresh)
    intrabar, meta, tz = frames.intrabar, frames.meta, frames.tz
    today_local = dt.datetime.now(tz).date()
    target, dates = select_session(intrabar, day, today_local)
    latest = today_local if today_local in dates else dates[-1]
    is_latest = target == latest

    session_df = (
        intrabar[intrabar["session_date"] == target].sort_values("timestamp").reset_index(drop=True)
    )

    idx = dates.index(target)
    prior_close = (
        float(intrabar[intrabar["session_date"] == dates[idx - 1]]["close"].iloc[-1])
        if idx > 0
        else None
    )
    prev_close = meta.get("previousClose") if is_latest else None
    if prev_close is None:
        prev_close = prior_close

    last_price = meta.get("regularMarketPrice")
    if target != today_local or last_price is None:
        last_price = float(session_df["close"].iloc[-1])

    session_meta: dict[str, Any] = {
        "symbol": symbol,
        "name": meta.get("longName") or meta.get("shortName") or symbol,
        "exchange": meta.get("fullExchangeName") or meta.get("exchangeName") or "",
        "currency": meta.get("currency") or "",
        "timezone": str(tz),
        "session_date": str(target),
        "is_today": target == today_local,
        "is_latest": is_latest,
        "available_dates": [str(d) for d in dates],
        "session_open": frames.open_hm,
        "session_close": frames.close_hm,
        "market_state": (
            _market_state(time.time(), frames.start_epoch, frames.end_epoch)
            if is_latest
            else "history"
        ),
        "last_price": float(last_price),
        "previous_close": float(prev_close) if prev_close is not None else None,
    }
    logger.debug(f"Selected {len(session_df)} 1m bars for {symbol} ({target}, {tz})")
    return SessionData(symbol=symbol, intrabar=session_df, meta=session_meta)
