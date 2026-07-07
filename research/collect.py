"""Collect per-ticker TDC feature frames for the research panel.

Reuses the library pipeline directly (no CLI): fetch Yahoo intraday sub-bars,
build daily parent bars, compute the TDC feature frame, and cache everything
under research/data/ so downstream scripts never refetch.

Usage:
    uv run python research/collect.py                 # 24 tickers, 30m intrabar
    uv run python research/collect.py --interval 5m   # sparsity-sensitivity set
    uv run python research/collect.py --force         # ignore cache
    uv run python research/collect.py --tickers AAPL SPY
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from tdc.config import TDCConfig
from tdc.exceptions import TDCBaseError
from tdc.features import build_feature_frame
from tdc.intrabar import fetch_yahoo_intrabar_bars
from tdc.logger import logger

TICKERS = [
    # Index ETFs
    "SPY", "QQQ", "IWM",
    # Mega-cap tech
    "AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA",
    # Financials / energy
    "JPM", "XOM", "CVX",
    # Health care
    "UNH", "LLY", "JNJ",
    # Staples / industrials / communication
    "PG", "WMT", "CAT", "BA", "DIS",
    # High-volatility names
    "AMD", "COIN", "PLTR",
]

RESEARCH_DIR = Path(__file__).resolve().parent


def build_config(ticker: str, interval: str, period: str) -> TDCConfig:
    return TDCConfig(
        data={
            "ticker": ticker,
            "source": "yahoo",
            "interval": "1d",
            "period": period,
            "session_timezone": "America/New_York",
            "intrabar_source": "yahoo",
            "intrabar_interval": interval,
            "include_extended_hours": False,
        },
        algorithm={
            "mode": "real",
            "nbins": 20,
            "enable_volume_weighting": True,
            "value_area_ratio": 0.68,
            "poc_tie_policy": "midpoint",
            "random_seed": 42,
        },
        features={
            "indecision_quantile": 0.25,
            "indecision_min_samples": 20,
        },
        rendering={"enable_chart": False},
    )


def data_dir_for(interval: str) -> Path:
    base = RESEARCH_DIR / "data"
    return base if interval == "30m" else base / interval


def collect_ticker(ticker: str, interval: str, period: str, out_dir: Path, force: bool) -> str:
    features_path = out_dir / f"{ticker}_features.csv"
    if features_path.exists() and not force:
        return "cached"

    config = build_config(ticker, interval, period)
    parent, intrabar = fetch_yahoo_intrabar_bars(config.data)
    features = build_feature_frame(parent, config, intrabar)
    features.insert(0, "ticker", ticker)

    parent.to_csv(out_dir / f"{ticker}_parent.csv", index=False)
    intrabar.to_csv(out_dir / f"{ticker}_intrabar.csv", index=False)
    features.to_csv(features_path, index=False)
    logger.info(
        "%s: %s bars, %s intrabar rows -> %s", ticker, len(parent), len(intrabar), features_path,
    )
    return "fetched"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tickers", nargs="+", default=TICKERS)
    parser.add_argument("--interval", default="30m", help="Intrabar interval (30m or 5m)")
    parser.add_argument("--period", default="60d")
    parser.add_argument("--force", action="store_true", help="Refetch even if cached")
    args = parser.parse_args()

    out_dir = data_dir_for(args.interval)
    out_dir.mkdir(parents=True, exist_ok=True)

    results: dict[str, str] = {}
    for ticker in args.tickers:
        try:
            results[ticker] = collect_ticker(
                ticker, args.interval, args.period, out_dir, args.force,
            )
        except TDCBaseError as error:
            logger.error("%s: skipped (%s)", ticker, error)
            results[ticker] = f"failed: {error}"
        except Exception as error:  # noqa: BLE001 - keep the batch alive
            logger.error("%s: skipped (unexpected: %s)", ticker, error)
            results[ticker] = f"failed: {error}"
        if results[ticker] == "fetched":
            time.sleep(2)

    fetched = [t for t, r in results.items() if r == "fetched"]
    cached = [t for t, r in results.items() if r == "cached"]
    failed = {t: r for t, r in results.items() if r.startswith("failed")}
    logger.info("Done. fetched=%s cached=%s failed=%s", len(fetched), len(cached), len(failed))
    for ticker, reason in failed.items():
        logger.warning("  %s -> %s", ticker, reason)


if __name__ == "__main__":
    main()
