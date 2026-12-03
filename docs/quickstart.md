---
description: Install TimeDensityCandle (TDC) with uv or pip and render your first time-at-price heatmap candlestick chart, live dashboard and feature export in under a minute.
---

# Quick start

TimeDensityCandle needs **Python 3.10 or newer**. No API key is needed, because Yahoo Finance is the default data source.

## Install

=== "uv (recommended)"

    ```bash
    uv tool install git+https://github.com/shahabahreini/tdc-charts
    ```

=== "pip"

    ```bash
    pip install git+https://github.com/shahabahreini/tdc-charts
    ```

=== "From source"

    ```bash
    git clone https://github.com/shahabahreini/tdc-charts.git
    cd tdc-charts
    uv sync --dev
    # prefix commands with `uv run`, e.g. `uv run tdc-live AAPL`
    ```

This installs two commands: `tdc-live` (live dashboard) and `tdc` (batch charts and feature export).

## 1. Open the live dashboard

```bash
tdc-live NVDA
```

A browser tab opens with today's session as 15-minute TimeDensityCandles. See [Live dashboard](live_dashboard.md) for every option.

## 2. Render a static chart and export features

```bash
tdc                       # reads ./tdc.yaml (defaults: AAPL, daily bars, Yahoo sub-bars)
tdc --config my.yaml
```

The output lands in `./output/`: an interactive `TICKER_chart.html`, a `TICKER_chart.png`, and the per-bar feature table (CSV and/or Parquet). Every key is listed in the [configuration reference](user_guide.md#configuration-reference).

## 3. Use it from Python

```python
import numpy as np
from tdc.density import compute_density_profile, compute_profile_stats

prices = 100 + np.cumsum(np.random.default_rng(7).normal(0, 0.05, 390))

density, bins = compute_density_profile(prices, low=prices.min(), high=prices.max(), nbins=20)
stats = compute_profile_stats(prices, density, bins, value_area_ratio=0.68)
print(stats["poc_price"], stats["value_area_low"], stats["value_area_high"])
```

Full pipeline in a notebook:

```python
from tdc.config import load_config
from tdc.intrabar import fetch_yahoo_intrabar_bars
from tdc.features import build_feature_frame
from tdc.render import build_heatmap_chart

cfg = load_config("tdc.yaml")
cfg.data.ticker = "MSFT"
bars, intrabar = fetch_yahoo_intrabar_bars(cfg.data)
features = build_feature_frame(bars, cfg, intrabar)
build_heatmap_chart(features, cfg.rendering, cfg.features).show()
```

## Next steps

- [What is a TimeDensityCandle?](concepts.md): how to read the chart
- [Accuracy and confidence](accuracy_and_confidence.md): which rows to trust
- [FAQ](faq.md)
