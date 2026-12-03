---
description: A pre-registered study of whether TimeDensityCandle features (POC, value area, profile entropy, skew) predict next-bar returns. None of 8 hypotheses was supported, and the POC-magnet effect is a placement artifact.
---

# Research: do TimeDensityCandle features predict anything?

**Short answer: no, not in the tested sample.** A pre-registered study tested eight classic market-profile hypotheses on TDC features. None was supported. The one statistically significant result turned out to be a test-design artifact.

## Design

- **Data:** 23 US tickers (index ETFs and large caps across sectors) × 60 daily sessions, with profiles built from 30-minute regular-session sub-bars. A 5-minute rerun checked sensitivity.
- **Causality:** predictors use only bar *i*, and outcomes are bar *i+1*. The primary return is SPY-excess.
- **Inference:** a cluster bootstrap by forward date (B = 10,000) and Benjamini–Hochberg FDR across the 8 hypotheses at α = 0.05. The hypotheses and decision rules were committed **before** any results were produced.

## Results

| Hypothesis | Verdict |
| --- | --- |
| H1a/H1b: POC acts as support or resistance | Significant in the *opposite* direction, explained as a placement artifact (below) |
| H2: POC drift momentum | Not supported |
| H3a/H3b: value-area breakout continues | Not supported |
| H4a: indecision → next-bar volatility expansion | Not supported (positive, non-significant lead) |
| H4b: indecision → direction | Not supported (expected null) |
| H5: profile skew ↔ next-bar return | Not supported |

A walk-forward ML sanity check (598 out-of-sample predictions) gave an AUC of about 0.48–0.50 for plain OHLC features, TDC-only features and combined features alike. TDC features added **no measurable directional information**.

## The "POC magnet" is a placement artifact

The next bar crossed back through the prior POC about 9 percentage points *more* often than through a uniformly placed random level. Read naively, that is the classic "POC magnet" story. But conditional on `close > poc`, POCs sit on average 72–75% of the way from low to close, not uniformly. A **location-matched permutation test** that swaps relative POC positions between bars reproduces the whole effect. Any level placed where POCs usually sit gets crossed just as often.

!!! tip "Methods lesson"
    Testing "significant levels" (POC, VWAP, pivots) against uniformly placed placebos is mechanically biased. Use a location-matched null.

## What would change the conclusion

The study had about 59 independent dates, so only large effects (10–15 pp) were detectable. Deeper multi-year intraday history, tick or 1-minute data, and a pre-registered follow-up on H4a are the open next steps.

**Full report:** [FINDINGS.md](https://github.com/shahabahreini/tdc-charts/blob/main/research/FINDINGS.md) · **Audit:** [AUDIT.md](https://github.com/shahabahreini/tdc-charts/blob/main/research/AUDIT.md) · **Reproduce:** [research/README.md](https://github.com/shahabahreini/tdc-charts/blob/main/research/README.md)
