---
description: Answers to common questions about TimeDensityCandle (TDC), including time-at-price candles, volume profile differences, supported markets, data and API keys, POC as support or resistance, TWAP vs VWAP, ML use and licensing.
---

# Frequently asked questions

## What is a TimeDensityCandle?

A TimeDensityCandle (TDC) is a candlestick whose body is shaded by how much time, or volume, price spent at each level inside that bar. It keeps the open, high, low and close of a normal candle and adds the bar's internal price distribution, its point of control (POC) and its value area. It works like a small market profile drawn inside every candle.

## What is tdc-charts?

tdc-charts is the open-source Python package that implements TimeDensityCandle. It provides the `tdc` command for static charts and feature export, the `tdc-live` command for a live browser dashboard, and a Python API (`tdc.density`, `tdc.features`, `tdc.render`). It is free under the Apache 2.0 license.

## How is TDC different from a volume profile or market profile?

A volume profile or TPO market profile summarizes a whole session or price range as one histogram, which loses the time axis. TDC computes a separate profile for every bar and keeps the bars in time order. You get the trend view of a candlestick chart and the internal structure of a profile at once.

## How do I install TimeDensityCandle?

Run `uv tool install git+https://github.com/shahabahreini/tdc-charts` or `pip install git+https://github.com/shahabahreini/tdc-charts`. Python 3.10 or newer is required. Then run `tdc-live AAPL` to open the live dashboard.

## Do I need tick data or an API key?

No. By default TDC uses free Yahoo Finance sub-bars, such as 5-minute or 30-minute bars inside daily candles, with no key. Your own tick or sub-bar CSV/Parquet files give higher-fidelity profiles. Alpha Vantage, with a free API key, adds multi-month intraday history.

## Which markets does TDC support?

Any symbol Yahoo Finance serves: US and international stocks (AAPL, SHOP.TO, VOD.L, 7203.T), ETFs, indices (^GSPC), crypto (BTC-USD), forex (EURUSD=X) and futures (ES=F). The live dashboard detects each exchange's timezone, currency and session hours automatically.

## Is the point of control a support or resistance level?

Not in TDC's own testing. A pre-registered study on 23 tickers found that next bars cross the prior POC no more often than they cross any level placed where POCs typically sit. The apparent "POC magnet" effect is a placement artifact.

## Can TimeDensityCandle predict price?

No predictive edge was found. None of the eight pre-registered hypotheses (POC support or resistance, POC drift momentum, value-area breakouts, indecision, skew) was supported, and a walk-forward ML check showed TDC features add no out-of-sample directional information over plain candles. TDC is a visualization and feature-engineering tool, not a trading signal.

## What is the difference between time-weighted and volume-weighted profiles?

A time-weighted profile (TWAP-style) counts every sampled moment equally, so it shows where the market lingered. A volume-weighted profile (VWAP-style) counts every traded share equally, so it shows where the market transacted. The live dashboard is time-weighted by default. Use `tdc-live SYMBOL --vw` for volume weighting.

## Can I use TDC features for machine learning?

Yes. The `tdc` command exports one causal, lookahead-free row per bar to CSV or Parquet. Each row has density bins, POC, value area, skew, kurtosis, entropy, HHI, POC drift, session gaps and confidence columns. Filter on `confidence_level`, and do not train on synthetic rows as if they were real market microstructure.

## How accurate are TDC profiles?

It depends on the data source, and every row says which one it used. Your own tick files give high confidence. Yahoo Finance or Alpha Vantage sub-bars give medium confidence, because they are real but sampled at the sub-bar interval. Synthetic OHLC-bridge profiles are low confidence and meant only for visualization.

## Can I use TimeDensityCandle commercially?

Yes. TDC is licensed under Apache 2.0, which permits commercial use, modification and redistribution as long as the license and notices are kept. Market data from Yahoo Finance and Alpha Vantage is subject to those providers' own terms.

## How do I cite TimeDensityCandle?

Use the "Cite this repository" button on GitHub, which reads `CITATION.cff`, or cite: Bahreini, S. *TimeDensityCandle (TDC): time-at-price heatmap candlesticks and intrabar profile features*, https://github.com/shahabahreini/tdc-charts (Apache-2.0).
