---
description: Definitions of TimeDensityCandle terms, including time at price, point of control (POC), value area, POC drift, profile entropy, HHI, TWAP, VWAP, TWAP slope, intrabar data and synthetic bridge.
---

# Glossary

TimeDensityCandle (TDC)
:   A candlestick whose body is a heatmap of time (or volume) at each price inside the bar. It combines a candlestick and a market profile in one per-bar glyph.

Time at price
:   How long the market traded at a given price level within a period. TDC's density profile measures it per bar.

Density profile
:   The normalized histogram of intrabar prices across a bar's low–high range, split into `nbins` bins.

Point of control (POC)
:   The price of the highest-density bin in a profile: where the bar spent the most time or volume.

POC drift
:   The line linking consecutive bars' POCs. It shows where accepted value is migrating, and breaks at session gaps and ambiguous POCs.

Value area (VA)
:   The narrowest contiguous price band containing a set share (default 68%) of a bar's density mass.

Profile entropy
:   Normalized Shannon entropy of the density profile, from 0 (all time at one price) to 1 (perfectly flat).

Herfindahl–Hirschman index (HHI)
:   The sum of squared bin probabilities. Higher values mean a more concentrated profile.

Concentration ratio
:   Maximum bin density divided by mean bin density.

Indecision flag
:   A marker on bars whose combined flatness score (entropy, concentration, body size, close location, value-area width) is in the top quantile of a causal, past-only window.

Session gap
:   A break in time between bars (overnight, weekend, holiday) detected from timestamp spacing.

TWAP
:   Time-weighted average price: the average price with every moment weighted equally.

VWAP
:   Volume-weighted average price: the average price with every traded share weighted equally.

TWAP slope
:   The instant rate of change of the running session TWAP (or VWAP) in basis points per minute: $(\text{TWAP}_t - \text{TWAP}_{t-1}) / \text{TWAP}_{t-1} \cdot 10^4 / \Delta\text{minutes}$. `tdc-live` colours it rising, flat or falling.

Slope deadband
:   The band around zero inside which the TWAP slope counts as flat. Default ±0.1 bps/min, set with `--slope-deadband` or the dashboard's Settings.

Intrabar data
:   Prices from inside a parent bar, such as ticks or smaller sub-bars (5-minute bars inside a daily bar).

Synthetic OHLC bridge
:   TDC's fallback generator. It produces random Brownian-bridge paths forced through a bar's exact open, high, low and close. Output is labeled `synthetic` with low confidence.

Profile confidence
:   TDC's per-row grade (`high`, `medium`, `low`) based on where the intrabar data came from. See [Accuracy and confidence](accuracy_and_confidence.md).
