---
description: How TimeDensityCandle (TDC) compares with standard candlesticks, volume profile, market profile (TPO) and footprint charts, and when to use each.
---

# TDC vs. candlesticks, volume profile and market profile

**TimeDensityCandle puts a market profile inside every candlestick.** Volume profiles and TPO market profiles describe the distribution of a whole session or range. Candlesticks keep time order but hide what happened inside each bar. TDC does both: one time-at-price (or volume-at-price) profile per bar, with the bars kept in sequence.

| | Candlestick | Volume profile | Market profile (TPO) | Footprint chart | **TimeDensityCandle** |
| --- | :---: | :---: | :---: | :---: | :---: |
| Open / high / low / close | ✅ | ❌ | partial | ✅ | ✅ |
| Distribution inside each bar | ❌ | one range | one session | ✅ | ✅ |
| Keeps the time axis | ✅ | ❌ | partial | ✅ | ✅ |
| POC and value area per bar | ❌ | per range | per session | sometimes | ✅ |
| Weighting | none | volume | time | volume (bid/ask) | time **or** volume |
| Data needed | OHLC | volume at price | 30-min TPO letters | tick bid/ask prints | ticks, sub-bars, or none (synthetic) |
| Readable at a glance on long histories | ✅ | ✅ | ❌ | ❌ | ✅ |
| Exports ML features | ❌ | rarely | rarely | rarely | ✅ |
| Free and open source | — | varies | varies | mostly paid | ✅ Apache-2.0 |

## When to use which

- **Candlesticks**: fast trend reading when the internal structure of a bar doesn't matter.
- **Volume profile**: finding high-volume nodes across a chosen range.
- **Market profile (TPO)**: session-level auction analysis (initial balance, single prints).
- **Footprint charts**: order-flow analysis that needs bid/ask tick data.
- **TimeDensityCandle**: seeing *how* each bar traded (accepted, rejected, balanced) across many bars, and turning that structure into features, without needing order-book data.

!!! info "Evidence check"
    Classic profile-based trading rules (POC as support or resistance, value-area breakouts) were tested on TDC features in a [pre-registered study](research.md) and were not supported. TDC improves what you can *see*. It does not provide a trading edge by itself.
