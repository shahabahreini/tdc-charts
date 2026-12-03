<!-- TimeDensityCandle (TDC): time-at-price heatmap candlestick charts, intrabar volume profile, POC, value area, live TWAP/VWAP dashboard, ML feature engineering. Python, Apache-2.0. -->

<p align="center">
  <a href="https://shahabahreini.github.io/tdc-charts/">
    <img src="docs/assets/social-preview.png" alt="TimeDensityCandle (TDC): candlestick charts with a time-at-price heatmap inside every bar, showing the point of control (POC) and value area per candle" width="100%">
  </a>
</p>

<h1 align="center">TimeDensityCandle (TDC)</h1>

<p align="center">
  <strong>Candlestick charts that show <em>where price spent its time</em> inside every bar.</strong><br>
  An intrabar volume profile, point of control (POC), and value area for each candle, plus a live dashboard and ML-ready features. Built in Python.
</p>

<p align="center">
  <a href="https://github.com/shahabahreini/tdc-charts/actions/workflows/tests.yml"><img src="https://github.com/shahabahreini/tdc-charts/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="https://github.com/shahabahreini/tdc-charts/actions/workflows/ruff.yml"><img src="https://github.com/shahabahreini/tdc-charts/actions/workflows/ruff.yml/badge.svg" alt="Ruff lint"></a>
  <a href="https://shahabahreini.github.io/tdc-charts/"><img src="https://img.shields.io/badge/docs-online-26a69a.svg" alt="Documentation"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-3776ab.svg" alt="Python 3.10 to 3.13"></a>
  <a href="LICENSE.md"><img src="https://img.shields.io/badge/license-Apache%202.0-blue.svg" alt="License: Apache 2.0"></a>
  <a href="https://github.com/astral-sh/ruff"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json" alt="Code style: Ruff"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#live-dashboard-tdc-live">Live dashboard</a> ·
  <a href="#python-api">Python API</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#faq">FAQ</a> ·
  <a href="https://shahabahreini.github.io/tdc-charts/">Docs</a>
</p>

---

**TimeDensityCandle (TDC)** is an open-source Python library and command-line tool that replaces the flat body of an OHLC candlestick with a **time-at-price density heatmap**. That heatmap is built from the bar's intrabar (sub-bar or tick) prices. Each candle then shows its own **point of control (POC)**, **value area (VA)**, and profile shape (skew, entropy, concentration). TDC renders these as interactive Plotly charts, streams them in a live browser dashboard for any Yahoo Finance ticker, and exports them as tabular features for quantitative research and machine learning.

A normal candle shows four numbers: open, high, low and close. Two candles with the same OHLC can hide very different sessions. One might have spent hours pinned near its high, the other might have sliced through the whole range in minutes. TDC shows that difference.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/live-dashboard-light.png">
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/live-dashboard-dark.png">
    <img src="docs/assets/live-dashboard-dark.png" alt="tdc-live dashboard for NVDA: 15-minute TimeDensityCandles with heatmap bodies, gold POC drift, a session TWAP line coloured by its slope, a TWAP-slope panel and a session time-at-price profile" width="100%">
  </picture>
  <br><sub><code>tdc-live NVDA</code>: heatmap candles, POC drift (gold), session TWAP coloured by its instant slope, the slope panel below, and the session time-at-price profile (right). The image follows your GitHub light or dark theme.</sub>
</p>

## Contents

- [Highlights](#highlights)
- [Quick start](#quick-start)
- [Live dashboard (`tdc-live`)](#live-dashboard-tdc-live)
- [Static charts and feature exports (`tdc`)](#static-charts-and-feature-exports-tdc)
- [Python API](#python-api)
- [How it works](#how-it-works)
- [TDC vs. candlesticks, volume profile and market profile](#tdc-vs-candlesticks-volume-profile-and-market-profile)
- [Machine-learning feature exports](#machine-learning-feature-exports)
- [Accuracy and confidence](#accuracy-and-confidence)
- [Research: does TDC predict anything?](#research-does-tdc-predict-anything)
- [Configuration reference](#configuration-reference)
- [FAQ](#faq)
- [Documentation](#documentation)
- [Contributing](#contributing) · [Citation](#citation) · [License](#license)

## Highlights

- **Heatmap candles.** Each candle body (or its full high–low range) is shaded by how long price traded at each level, in teal for bull bars and red for bear bars.
- **Point of control (POC) per bar.** The highest-density price in every candle is marked, with four tie policies (`midpoint`, `first`, `centroid`, `ambiguous`).
- **POC drift line.** Links consecutive POCs to show where value is migrating, and breaks automatically at session gaps and ambiguous bars.
- **Value area (VA).** The narrowest price band holding 68% of the bar's density (configurable).
- **Indecision flags.** Flat, high-entropy, low-concentration bars are marked, using a causal (no-lookahead) threshold.
- **Live dashboard.** `tdc-live AAPL` opens an auto-refreshing browser dashboard with session TWAP/VWAP, an **instant TWAP slope** coloured rising / flat / falling, light and dark themes, a built-in reference for every metric, and keyboard shortcuts. It works for stocks, ETFs, indices, crypto, and non-US exchanges.
- **ML feature engineering.** Exports density bins, POC/VA, skew, kurtosis, entropy, HHI, drift and confidence columns to CSV or Parquet.
- **Three data sources.** Yahoo Finance (no key needed), Alpha Vantage (multi-month intraday history), or your own tick or sub-bar CSV/Parquet files.
- **Honest by design.** Every row carries a confidence grade and its data source, and the project ships a [pre-registered study](research/FINDINGS.md) that tests its own claims.

## Quick start

TDC needs **Python 3.10+**. The fastest route uses [uv](https://docs.astral.sh/uv/):

```bash
# Install the commands globally, straight from GitHub
uv tool install git+https://github.com/shahabahreini/tdc-charts

tdc-live NVDA        # live dashboard in your browser
```

Prefer pip? `pip install git+https://github.com/shahabahreini/tdc-charts` installs the same `tdc` and `tdc-live` commands.

To work from a clone:

```bash
git clone https://github.com/shahabahreini/tdc-charts.git
cd tdc-charts
uv sync --dev
uv run tdc            # static chart + feature export for AAPL into ./output
uv run tdc-live MSFT  # live dashboard
```

No API key is needed. Yahoo Finance is the default data source.

## Live dashboard (`tdc-live`)

An auto-refreshing browser dashboard of today's session. It shows TDC heatmap candles, the bar-to-bar POC drift, the running session TWAP/VWAP coloured by its slope, a slope panel, the session value area, and a time-at-price profile. It works with any Yahoo Finance symbol, and detects the exchange timezone, currency and session hours automatically.

<p align="center">
  <img src="docs/assets/demo.gif" alt="Animated tour of tdc-live: switching between the Clean, Lines and Full views, toggling the light theme, and opening the reference drawer on the TWAP slope entry" width="100%">
</p>

```bash
tdc-live AAPL
tdc-live SHOP.TO --tf 5min --view lines
tdc-live BTC-USD --vw --slope-deadband 0.25   # VWAP, wider "flat" band for a noisy symbol
tdc-live ^GSPC --snapshot spx.html --theme light   # write spx.html + spx.png and exit
```

A browser tab opens at `http://127.0.0.1:8789/`. If that port is busy, the next free one is used.

| Option | Default | Description |
| --- | --- | --- |
| `SYMBOL` | `SOXL.NE` | Yahoo ticker (`AAPL`, `SHOP.TO`, `VOD.L`, `7203.T`, `^GSPC`, `BTC-USD`) |
| `--tf` | `15min` | TDC bar size: `5min`, `15min`, `30min` |
| `--view` | `clean` | `clean` (TDC + TWP), `lines` (TWP lines only), `full` (all diagnostics) |
| `--bins` | `20` | Density bins per bar |
| `--vw` | off | Volume-weight the profile (VWAP instead of TWAP) |
| `--slope-deadband` | `0.1` | TWAP slopes within ±this many bps/min count as flat |
| `--theme` | browser | `dark` or `light` (default: follow the OS / browser) |
| `--refresh` | `15` | Auto-refresh seconds (`0` = paused) |
| `--day` | latest | Open a past session (`YYYY-MM-DD`, about 30 days back) |
| `--port` / `--host` | `8789` / `127.0.0.1` | Server address |
| `--no-browser` | off | Don't open a browser tab |
| `--snapshot PATH` | none | Write a standalone HTML + PNG snapshot and exit |

### Instant TWAP slope

The session TWAP line is drawn in three colours by its **instant slope**, the one-minute change of the running average in basis points per minute:

$$\text{slope}_t = \frac{\text{TWAP}_t - \text{TWAP}_{t-1}}{\text{TWAP}_{t-1}} \cdot \frac{10^4}{\Delta\text{minutes}}$$

Blue means rising, orange falling, and grey **flat** (|slope| inside the deadband, ±0.1 bps/min by default). The same values appear as bars in the panel under the price chart and as the headline *TWAP slope* tile with a 40-minute sparkline. Because each new minute is only $1/t$ of a running average, slopes shrink as the session goes on; compare them with nearby minutes rather than with the open.

### In the dashboard

<table>
  <tr>
    <td width="33%"><img src="docs/assets/feature-reference.png" alt="Reference drawer open on the TWAP slope entry, with plain-English meaning, how to read it and the formula"></td>
    <td width="33%"><img src="docs/assets/feature-lines-light.png" alt="Light theme, Lines view: price, POC drift, session TWAP, running POC and the session value-area band"></td>
    <td width="33%"><img src="docs/assets/feature-full-dark.png" alt="Dark theme, Full view on 5-minute bars with bar value areas, session value area, running POC and centroid"></td>
  </tr>
  <tr>
    <td><sub><b>Reference drawer.</b> Every line, number and control explained, with formulas. Open it with <kbd>G</kbd> or any ⓘ.</sub></td>
    <td><sub><b>Light and dark themes.</b> Follows your OS until you press <kbd>T</kbd>.</sub></td>
    <td><sub><b>Full view.</b> Bar and session value areas, running POC and density centroid.</sub></td>
  </tr>
</table>

- The summary strip reads left to right: last price, TWAP slope, TWAP, POC, a range track (day low–high with the value area, POC, TWAP and last price on one rail), and profile shape.
- Type any ticker in the symbol box and press Enter. Recent symbols are suggested.
- Settings live in the URL, so you can bookmark or share a view, and reloads keep it.
- Auto-refresh pauses while the tab is hidden or the market is closed. Click the status badge to pause or resume.

| Key | Action | | Key | Action |
| --- | --- | --- | --- | --- |
| `/` | Change symbol | | `1` `2` `3` | Clean / Lines / Full view |
| `R` | Refresh now | | `[` `]` | Smaller / larger TDC bar |
| `Space` | Pause or resume | | `←` `→` `L` | Previous / next / latest session |
| `T` | Light or dark theme | | `G` | Open or close the reference |
| `F` | Fullscreen chart | | `?` | Show shortcuts |

## Static charts and feature exports (`tdc`)

`tdc` runs the batch pipeline. It fetches bars, builds the density profile of every bar, writes an interactive HTML chart and a PNG, and exports the feature table.

```bash
uv run tdc                         # uses ./tdc.yaml
uv run tdc --config my_config.yaml
```

<table>
  <tr>
    <td width="40%"><img src="docs/assets/single-candle.png" alt="Anatomy of a single TimeDensityCandle: heatmap body, point of control and value area"></td>
    <td width="60%"><img src="docs/assets/series-candles.png" alt="Multi-bar TDC chart with POC drift line, value area overlays, session gap divider and indecision flags"></td>
  </tr>
  <tr>
    <td align="center"><sub>Anatomy of one TimeDensityCandle</sub></td>
    <td align="center"><sub>POC drift, value areas, session gaps and indecision flags</sub></td>
  </tr>
</table>

## Python API

Compute a time-at-price profile from any array of prices:

```python
import numpy as np
from tdc.density import compute_density_profile, compute_profile_stats

prices = 100 + np.cumsum(np.random.default_rng(7).normal(0, 0.05, 390))  # one session of 1-min prices

density, bins = compute_density_profile(prices, low=prices.min(), high=prices.max(), nbins=20)
stats = compute_profile_stats(prices, density, bins, value_area_ratio=0.68)

stats["poc_price"], stats["value_area_low"], stats["value_area_high"], stats["profile_entropy"]
```

Or run the full pipeline (fetch, features, chart) in a notebook:

```python
from tdc.config import load_config
from tdc.intrabar import fetch_yahoo_intrabar_bars
from tdc.features import build_feature_frame
from tdc.render import build_heatmap_chart

cfg = load_config("tdc.yaml")
cfg.data.ticker = "MSFT"

bars, intrabar = fetch_yahoo_intrabar_bars(cfg.data)
features = build_feature_frame(bars, cfg, intrabar)        # one row per parent bar
build_heatmap_chart(features, cfg.rendering, cfg.features).show()
```

## How it works

```mermaid
flowchart LR
    A["Intrabar prices<br/>(1m bars, ticks, or synthetic bridge)"] --> B["Density profile<br/>time or volume per price bin"]
    B --> C["POC and 68% value area"]
    B --> D["Shape metrics<br/>skew, entropy, HHI, concentration"]
    C --> E["TimeDensityCandle<br/>heatmap body + POC + VA"]
    D --> E
    E --> F["Interactive charts<br/><code>tdc</code>"]
    E --> G["Live dashboard<br/><code>tdc-live</code>: TWAP, slope, profile"]
    E --> H["Feature export<br/>CSV / Parquet for ML"]
```

**1. Density profile.** The bar's high–low range is split into $N$ price bins (`nbins`, default 20). Every intrabar price is assigned to its bin and, if volume is available, weighted by volume. The counts are normalized to the busiest bin:

$$\text{bins} = \text{linspace}(\text{low}, \text{high}, N + 1), \qquad \text{density}_j = \frac{\text{count}_j}{\max(\text{counts})}$$

**2. Point of control (POC).** This is the center of the highest-density bin. When bins tie, a configurable policy decides: `midpoint`, `first`, `centroid`, or `ambiguous` (no single POC, and the drift line breaks).

**3. Value area (VA).** This is the smallest *contiguous* set of bins holding at least 68% (`value_area_ratio`) of the density mass. It is the bar's core pricing zone.

**4. Shape and indecision.** TDC computes density-weighted skew and kurtosis, normalized profile entropy (0 = one spike, 1 = flat), the Herfindahl–Hirschman index (HHI), and the concentration ratio. Bars whose combined indecision score is in the top quantile of a causal, expanding window get flagged.

**5. Synthetic OHLC bridge (fallback).** When no intrabar data exists, TDC simulates seedable Brownian-bridge paths that are forced to touch the exact high and low and stay clipped to the bar's range. These profiles are labeled `synthetic` with low confidence. They are a visualization aid, not data.

## TDC vs. candlesticks, volume profile and market profile

| | Candlestick | Volume profile | Market profile (TPO) | **TimeDensityCandle** |
| --- | :---: | :---: | :---: | :---: |
| Shows open, high, low and close | ✅ | ❌ | partial | ✅ |
| Shows distribution *inside* the bar | ❌ | ✅ (one range) | ✅ (one session) | ✅ **every bar** |
| Keeps the time axis and bar sequence | ✅ | ❌ | partial | ✅ |
| POC and value area per bar | ❌ | per range | per session | ✅ |
| Time-weighted *and* volume-weighted | n/a | volume | time | ✅ both |
| Works without tick data | ✅ | needs volume | needs TPO data | ✅ (sub-bars or synthetic) |
| Exports ML features | ❌ | rarely | rarely | ✅ |

In short, TDC puts a **market profile inside every candlestick** without losing the time axis that makes candlestick charts readable.

## Machine-learning feature exports

Every parent bar becomes one row in CSV or Parquet:

```text
├── Parent OHLCV:      timestamp, open, high, low, close, volume
├── Density bins:      density_00 … density_NN
├── Point of control:  poc_price, poc_bin_index, poc_confidence, poc_is_ambiguous, poc_tie_count
├── Value area:        value_area_low, value_area_high, value_area_width_pct, value_area_confidence
├── Shape:             skew, kurtosis, profile_entropy, profile_hhi, concentration_ratio
├── Drift & gaps:      poc_delta, poc_delta_pct, poc_delta_atr, poc_slope_3, session_gap
└── Confidence:        profile_source, volume_mode, profile_confidence, confidence_level, profile_warning
```

The density bins also work as a per-bar image or vector representation for CNN, YOLO-style or sequence models. All features are computed causally (no lookahead), so they are safe for walk-forward backtests.

## Accuracy and confidence

TDC keeps the calculated values separate from how much to trust them. Every row is graded:

| Level | Source | Meaning |
| --- | --- | --- |
| **High** | Your tick or sub-bar file that matches the parent bars | Close to true time-at-price |
| **Medium** | Yahoo Finance or Alpha Vantage sub-bars (e.g. 5m inside 1d) | Real data, but sub-bar typical prices rather than tick prints |
| **Low** | Synthetic OHLC bridge | Visualization only. Never train on it as if it were real order flow. |

Details: [docs/accuracy_and_confidence.md](docs/accuracy_and_confidence.md).

## Research: does TDC predict anything?

We tested it, and in this sample the answer was **no**. A [pre-registered study](research/FINDINGS.md) tested 8 classic market-profile hypotheses on 23 US tickers × 60 sessions. The hypotheses included POC as support or resistance, POC-drift momentum, value-area breakouts, indecision leading to volatility, and skew leading to returns. The study used cluster-bootstrap inference and Benjamini–Hochberg correction.

- **None of the 8 hypotheses was supported.** A walk-forward ML check found that TDC features add no measurable out-of-sample directional edge over plain OHLC candles (AUC ≈ 0.48–0.50).
- **The apparent "POC magnet" effect is a placement artifact.** A location-matched permutation test reproduces it fully. Any level sitting where POCs usually sit gets crossed just as often. This is a methods lesson: uniform-placebo tests of support and resistance levels are biased.
- The only lead worth following up is **indecision followed by next-bar volatility expansion**. It was positive but not significant, and needs deeper history.

TDC is a **visualization and feature-engineering tool**, not a trading signal. The full methodology, a data audit, and reproduction scripts are in [`research/`](research/README.md).

## Configuration reference

TDC reads `tdc.yaml`. These are the most-used keys. The full reference is in the [User Guide](docs/user_guide.md#configuration-reference).

| Key | Default | Purpose |
| :--- | :---: | :--- |
| `data.ticker` | `"AAPL"` | Ticker to fetch |
| `data.source` | `"yahoo"` | Parent-bar provider: `yahoo` or `alphavantage` (needs `ALPHA_VANTAGE_API_KEY`) |
| `data.intrabar_source` | `"yahoo"` | `yahoo`, `alphavantage`, or `file` |
| `data.intrabar_path` | `null` | CSV/Parquet path when `intrabar_source: file` |
| `algorithm.mode` | `"real"` | `real` (intrabar data) or `synthetic` (OHLC bridge) |
| `algorithm.nbins` | `20` | Density bins per candle |
| `algorithm.value_area_ratio` | `0.68` | Value-area mass |
| `algorithm.poc_tie_policy` | `"midpoint"` | `midpoint`, `first`, `centroid`, `ambiguous` |
| `features.export_formats` | `["csv"]` | `csv` and/or `parquet` |
| `rendering.full_heatmap` | `false` | Shade the whole high–low range, not just the body |
| `rendering.show_candles` | `true` | Draw classic bodies and wicks on top |
| `rendering.break_poc_drift_on_gaps` | `true` | Break the drift line across session gaps |

## FAQ

<details open>
<summary><strong>What is a TimeDensityCandle?</strong></summary>

A TimeDensityCandle is a candlestick whose body is shaded by **how much time (or volume) price spent at each level inside that bar**. You can read it as a tiny market profile or volume profile drawn inside every candle. It keeps the open, high, low and close and adds the bar's internal price distribution, point of control, and value area.
</details>

<details>
<summary><strong>How is TDC different from a volume profile or market profile?</strong></summary>

A volume profile or TPO market profile summarizes a whole range or session as a single histogram, so it loses the time axis. TDC computes a profile **for every individual bar** and keeps the bars in time order. You get the trend view of a candlestick chart and the internal structure of a profile together.
</details>

<details>
<summary><strong>Does it work for crypto, forex, futures, or non-US stocks?</strong></summary>

Yes, for any symbol Yahoo Finance serves: `BTC-USD`, `EURUSD=X`, `ES=F`, `VOD.L`, `7203.T`, `SHOP.TO`, `^GSPC`, and so on. The live dashboard detects each exchange's timezone, currency and trading hours. With `intrabar_source: file`, you can use any market's tick or sub-bar data.
</details>

<details>
<summary><strong>Do I need tick data or an API key?</strong></summary>

No. By default TDC uses free Yahoo Finance sub-bars, such as 5-minute bars inside daily candles. Tick data gives the highest-fidelity profiles if you have it. Alpha Vantage (free key) adds multi-month intraday history.
</details>

<details>
<summary><strong>Is the POC a support or resistance level? Can TDC predict price?</strong></summary>

Not in our testing. A pre-registered study found no predictive edge for POC support or resistance, POC drift, value-area breakouts, or profile skew, and showed that the classic "POC magnet" effect is a statistical artifact. See [Research](#research-does-tdc-predict-anything). Use TDC to see market structure and to build features, not as a buy or sell signal.
</details>

<details>
<summary><strong>What is the difference between TWAP and VWAP in the dashboard?</strong></summary>

By default, profiles and the session line are **time-weighted** (TWAP, where every minute counts equally). Pass `--vw` to weight by **volume** instead (VWAP, where every share counts equally). Time-weighting shows where the market *lingered*. Volume-weighting shows where it *transacted*.
</details>

<details>
<summary><strong>Can I use TDC features to train machine-learning models?</strong></summary>

Yes. `tdc` exports one causal, lookahead-free row per bar with density bins, POC/VA, shape metrics, drift and confidence columns. Filter on `confidence_level` and never train on `synthetic` rows as if they were real microstructure.
</details>

<details>
<summary><strong>Is TDC free for commercial use?</strong></summary>

Yes. TDC is licensed under Apache 2.0, which allows commercial use, modification and redistribution, provided you keep the license and notices.
</details>

More answers are in the [full FAQ](https://shahabahreini.github.io/tdc-charts/faq/).

## Documentation

- **[Documentation site](https://shahabahreini.github.io/tdc-charts/)**: guides, concepts, FAQ and glossary
- [User Guide](docs/user_guide.md): install, commands, modes, full configuration reference
- [Developer Guide](docs/developer_guide.md): architecture, module layout, feature pipeline
- [Accuracy and Confidence](docs/accuracy_and_confidence.md): confidence grading rules
- [Technical Project Plan](docs/TDC_project_plan.md): formulas, data structures, roadmap
- [Research](research/README.md): [logic and data audit](research/AUDIT.md) and the [pre-registered predictive study](research/FINDINGS.md)
- [`llms.txt`](llms.txt): a machine-readable project summary for AI assistants

## Contributing

Issues and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for setup and conventions.

```bash
uv sync --dev
uv run ruff check .
uv run pytest
uv run bump patch   # 0.1.0 → 0.1.1 (also: minor, major)
```

If TDC is useful to you, a ⭐ helps others find it.

## Citation

If you use TDC in research, please cite it. GitHub's **"Cite this repository"** button reads [`CITATION.cff`](CITATION.cff).

```bibtex
@software{bahreini_tdc_charts,
  author  = {Bahreini, Shahab},
  title   = {TimeDensityCandle (TDC): time-at-price heatmap candlesticks and intrabar profile features},
  url     = {https://github.com/shahabahreini/tdc-charts},
  license = {Apache-2.0},
  version = {0.1.0},
  year    = {2026}
}
```

## License

Licensed under the [Apache License 2.0](LICENSE.md).

<sub>TDC is research and visualization software, not financial advice. Market data from Yahoo Finance and Alpha Vantage is subject to those providers' terms.</sub>
