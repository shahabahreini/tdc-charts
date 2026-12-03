---
description: A TimeDensityCandle is a candlestick whose body is a time-at-price heatmap. Learn how TDC computes the density profile, point of control (POC), value area, entropy and indecision flags for every bar.
---

# What is a TimeDensityCandle?

A **TimeDensityCandle (TDC)** is a candlestick whose body is shaded by **how much time, or volume, price spent at each level inside that bar**. It keeps the four OHLC prices of a normal candle and adds the bar's internal price distribution. You can think of it as a small market profile drawn inside every candle.

<figure markdown>
![Anatomy of a single TimeDensityCandle: heatmap body, point of control line and value area box](assets/single-candle.png){ width="520" }
<figcaption>One TimeDensityCandle: the heatmap body, POC (gold) and value area (dotted)</figcaption>
</figure>

## How a TimeDensityCandle is built

```mermaid
flowchart LR
    A["Intrabar prices<br/>1m bars, ticks or synthetic bridge"] --> B["Density profile<br/>time or volume per price bin"]
    B --> C["POC and 68% value area"]
    B --> D["Shape metrics<br/>skew, entropy, HHI, concentration"]
    C --> E["TimeDensityCandle"]
    D --> E
    E --> F["Charts (tdc)"]
    E --> G["Live dashboard (tdc-live)"]
    E --> H["Feature export (CSV / Parquet)"]
```

**1. Collect intrabar prices.** For each parent bar (for example one day), TDC gathers the prices traded inside it. These can be ticks from your own file, sub-bars from Yahoo Finance or Alpha Vantage (for example 5-minute bars inside a daily bar), or, as a labeled fallback, simulated OHLC-constrained paths.

**2. Bin them by price.** The bar's low–high range is split into \(N\) equal bins (`nbins`, default 20):

\[
\text{bins} = \text{linspace}(\text{low}, \text{high}, N+1)
\]

Each intrabar price adds one unit of time, or its volume when volume weighting is on, to its bin. The result is normalized to the busiest bin:

\[
\text{density}_j = \frac{\text{count}_j}{\max_k \text{count}_k}
\]

**3. Find the point of control.** The **POC** is the center of the highest-density bin: the price where the bar spent the most time. When several bins tie, a policy decides between `midpoint`, `first`, `centroid` and `ambiguous`. With `ambiguous`, no POC is reported and the drift line breaks.

**4. Find the value area.** The **value area** is the smallest *contiguous* run of bins that contains at least 68% (`value_area_ratio`) of the density mass. It is the bar's core pricing zone.

**5. Describe the shape.** TDC computes the following for each bar:

- **Skew and kurtosis**, density-weighted: whether time piled up near the high or the low, and how peaked the profile is.
- **Normalized entropy** (0–1): 0 means all time at one price, and 1 means time spread evenly across the range.
- **Herfindahl–Hirschman index (HHI)** and **concentration ratio**: how concentrated the profile is.

**6. Flag indecision.** A combined score rises with high entropy, low concentration, a small body, a centered close and a wide value area. Bars in the top quantile of a **causal, expanding window** are flagged. The window uses only past bars, so there is no lookahead.

## Reading a TDC chart

<figure markdown>
![Multi-bar TimeDensityCandle chart with POC drift line, value area overlays, a session gap divider and indecision flags](assets/series-candles.png)
<figcaption>POC drift, value areas, session gaps and indecision flags across bars</figcaption>
</figure>

- **POC near the close** means the bar accepted its closing price. **POC far from the close** means the close is away from where most trading took place.
- **POC drift** shows value migrating from bar to bar. It breaks at overnight and weekend **session gaps**, so it never implies continuity that didn't happen.
- **A narrow value area** means a tightly accepted price. A **wide or flat profile** means a balanced, two-sided bar, which TDC flags as indecision.

## Time-weighted vs. volume-weighted

| | Time-weighted (TWAP-style) | Volume-weighted (VWAP-style) |
| --- | --- | --- |
| Each unit counts | one sampled moment | one share or contract traded |
| Shows | where the market **lingered** | where the market **transacted** |
| In TDC | default for the live dashboard | `--vw` in `tdc-live`, `enable_volume_weighting` in `tdc` |

## Synthetic mode

When no intrabar data exists, TDC can simulate seedable **Brownian-bridge** paths that are forced to touch the bar's exact high and low and stay clipped to its range. These rows are labeled `synthetic`, given **low confidence**, and are meant only as a visual aid. The project's [audit](https://github.com/shahabahreini/tdc-charts/blob/main/research/AUDIT.md) shows they do not match real intrabar distributions.

See also: [Glossary](glossary.md) · [TDC vs. volume and market profile](comparison.md) · [Accuracy and confidence](accuracy_and_confidence.md)
