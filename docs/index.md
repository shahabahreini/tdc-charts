---
title: "TimeDensityCandle (TDC): time-at-price heatmap candlestick charts in Python"
description: TimeDensityCandle (TDC) is a free, open-source Python library and live dashboard that shades every candlestick by where price spent its time, with a per-bar point of control, value area and ML-ready intrabar features.
hide:
  - navigation
  - toc
---

<div class="tdc-hero" markdown>

# Time<em>Density</em>Candle

<p class="tdc-tagline">Candlestick charts that show <strong>where price spent its time</strong> inside every bar: an intrabar volume profile, point of control and value area for each candle.</p>

[Get started](quickstart.md){ .md-button .md-button--primary }
[Live dashboard](live_dashboard.md){ .md-button }
[View on GitHub](https://github.com/shahabahreini/tdc-charts){ .md-button }

</div>

<div class="tdc-shot" markdown>
![tdc-live dashboard for NVDA in the light theme: TimeDensityCandles, POC drift, slope-coloured session TWAP, slope panel and time-at-price profile](assets/live-dashboard-light.png#only-light)
![tdc-live dashboard for NVDA in the dark theme: TimeDensityCandles, POC drift, slope-coloured session TWAP, slope panel and time-at-price profile](assets/live-dashboard-dark.png#only-dark)
</div>

**TimeDensityCandle (TDC)** is an open-source Python library and command-line tool that replaces the flat body of an OHLC candlestick with a **time-at-price density heatmap** built from the bar's intrabar prices. Each candle shows its own **point of control (POC)**, **value area**, and profile shape. TDC renders these as interactive charts, streams them in a live dashboard for any Yahoo Finance ticker, and exports them as features for quantitative research and machine learning.

```bash
uv tool install git+https://github.com/shahabahreini/tdc-charts
tdc-live NVDA
```

<div class="grid cards" markdown>

-   :material-fire:{ .lg .middle } **A heatmap in every candle**

    ---

    Each body is shaded by how long price traded at each level. You see a market profile per bar without losing the time axis.

    [:octicons-arrow-right-24: What is a TimeDensityCandle?](concepts.md)

-   :material-chart-timeline-variant:{ .lg .middle } **Live dashboard**

    ---

    `tdc-live AAPL` opens an auto-refreshing session view with POC drift, session TWAP/VWAP coloured by its instant slope, light and dark themes, a built-in metric reference and a time-at-price profile, for stocks, crypto, forex, futures and international markets.

    [:octicons-arrow-right-24: Live dashboard](live_dashboard.md)

-   :material-table-arrow-right:{ .lg .middle } **ML-ready features**

    ---

    Get causal, lookahead-free density bins, POC, value area, skew, kurtosis, entropy, HHI and drift for every bar, exported to CSV or Parquet.

    [:octicons-arrow-right-24: User guide](user_guide.md#exports)

-   :material-shield-check:{ .lg .middle } **Honest about evidence**

    ---

    Every row is graded by data source. A pre-registered study tests whether TDC predicts anything, and reports that it doesn't.

    [:octicons-arrow-right-24: Research](research.md)

</div>

## Why TimeDensityCandle?

A standard candle reduces a bar to four prices. Two bars with identical open, high, low and close can hide opposite stories. One may have spent hours accepting price near its high, while the other spiked there for a single minute. **Volume profiles** and **market profiles** reveal that internal structure, but only for a whole session or range, and they drop the time axis. TDC computes a profile **for every bar** and keeps the bars in sequence, so you get both views at once.

[Compare TDC with volume profile and market profile :octicons-arrow-right-24:](comparison.md)

## Works with

Any symbol Yahoo Finance serves: US and international stocks (`AAPL`, `SHOP.TO`, `VOD.L`, `7203.T`), ETFs, indices (`^GSPC`), crypto (`BTC-USD`), forex (`EURUSD=X`) and futures (`ES=F`). It also works with your own tick or sub-bar files, and with Alpha Vantage for multi-month intraday history.

!!! note "Not financial advice"
    TDC is a visualization and feature-engineering tool. Its own [pre-registered study](research.md) found no predictive edge in classic POC and value-area trading rules.
