"""Collect intraday data for the SOXL.NE bar-POC / session-TWAP signal study.

Three layers (see research/soxl/FINDINGS.md):
- ``ne_1m`` / ``us_1m``  SOXL.NE and US SOXL 1-minute bars, ~29 days (Yahoo)
- ``ne_5m`` / ``us_5m``  the same symbols at 5 minutes, ~60 days (Yahoo)
- ``av_1m_*``            optional: 6 months of 1-minute bars from Alpha Vantage.
                         Needs a premium key (the free tier refuses intraday).

Run: uv run --group research python research/soxl/collect.py [yahoo] [av]
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd
import requests
import yfinance as yf
from dotenv import load_dotenv

from tdc.data import _get_api_key
from tdc.exceptions import DataFetchError
from tdc.intrabar import _fetch_single_av_url
from tdc.live.data import _load_frames

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
YAHOO_SYMBOLS = {"SOXL.NE": "ne", "SOXL": "us"}
AV_CANDIDATES = ("SOXL.NE", "SOXL.NEO", "SOXL.TRT", "SOXL.TO")
AV_PROXY = "SOXL"
AV_MONTHS = 7  # current partial month + 6 full months
COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]


def _save(df: pd.DataFrame, name: str) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / f"{name}.csv.gz"
    df[COLUMNS].to_csv(path, index=False)
    days = df["timestamp"].dt.date.nunique()
    print(
        f"{name}: {len(df)} rows, {days} sessions, "
        f"{df['timestamp'].min()} -> {df['timestamp'].max()} -> {path}"
    )


def collect_1m(symbol: str, tag: str) -> tuple[str, str, str]:
    frames = _load_frames(symbol, force_refresh=True)
    _save(frames.intrabar, f"{tag}_1m")
    return str(frames.tz), frames.open_hm, frames.close_hm


def collect_5m(symbol: str, tag: str, tz: str, open_hm: str, close_hm: str) -> None:
    raw = yf.Ticker(symbol).history(interval="5m", period="60d", prepost=False)
    df = raw.reset_index().rename(columns=str.lower).rename(columns={"datetime": "timestamp"})
    df["timestamp"] = pd.to_datetime(df["timestamp"]).dt.tz_convert(tz)
    hm = df["timestamp"].dt.strftime("%H:%M")
    df = df[(hm >= open_hm) & (hm < close_hm)].dropna(subset=["open", "high", "low", "close"])
    _save(df, f"{tag}_5m")


def _av_month(symbol: str, month: str, key: str) -> pd.DataFrame:
    url = (
        "https://www.alphavantage.co/query?function=TIME_SERIES_INTRADAY"
        f"&symbol={symbol}&interval=1min&month={month}&outputsize=full"
        f"&extended_hours=false&adjusted=false&apikey={key}"
    )
    return _fetch_single_av_url(url)


def collect_av() -> None:
    key = _get_api_key()
    months = [
        p.strftime("%Y-%m")
        for p in pd.period_range(end=pd.Timestamp.now(), periods=AV_MONTHS, freq="M")
    ]
    symbol = AV_PROXY
    for cand in AV_CANDIDATES:
        try:
            probe = _av_month(cand, months[-1], key)
        except (DataFetchError, requests.RequestException) as exc:
            print(f"Alpha Vantage does not serve {cand}: {str(exc)[:120]}")
            time.sleep(1.5)
            continue
        if not probe.empty:
            symbol = cand
            break
    print(f"Alpha Vantage symbol: {symbol}")

    parts = []
    for month in months:
        try:
            parts.append(_av_month(symbol, month, key))
            print(f"  {month}: {len(parts[-1])} rows")
        except DataFetchError as exc:
            print(f"  {month}: FAILED {str(exc)[:160]}")
        time.sleep(1.5)
    if not parts:
        raise SystemExit("Alpha Vantage returned no data.")
    df = pd.concat(parts).sort_index()
    df = df[~df.index.duplicated(keep="first")]
    df = df.reset_index().rename(columns=str.lower).rename(columns={"datetime": "timestamp"})
    # Alpha Vantage intraday timestamps are US/Eastern wall-clock, bar-start labelled.
    df["timestamp"] = df["timestamp"].dt.tz_localize("America/New_York")
    hm = df["timestamp"].dt.strftime("%H:%M")
    df = df[(hm >= "09:30") & (hm < "16:00")]
    _save(df, f"av_1m_{symbol.replace('.', '_')}")


def main() -> None:
    load_dotenv(HERE.parents[1] / ".env")
    what = set(sys.argv[1:]) or {"yahoo"}
    if "yahoo" in what:
        for symbol, tag in YAHOO_SYMBOLS.items():
            collect_5m(symbol, tag, *collect_1m(symbol, tag))
    if "av" in what:
        collect_av()


if __name__ == "__main__":
    main()
