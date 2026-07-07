# TDC Predictive-Value Study — Findings

## 1. Pre-registration

*This section was written and committed BEFORE `research/study.py` or
`research/ml_check.py` produced any results (see the git history of this
file). Hypotheses, statistics, inference procedure, and decision rules are
frozen here.*

### 1.1 Question

Do TimeDensityCandle (TDC) profile features of a completed daily bar *i* —
Point of Control (POC), Value Area (VA), profile entropy/concentration,
profile skew, and the causal indecision flag — predict anything about bar
*i+1* beyond what plain OHLC candles already reveal?

### 1.2 Data

- 23 test tickers (SPY excluded from tests, used only as benchmark):
  QQQ, IWM, AAPL, MSFT, NVDA, GOOGL, AMZN, META, TSLA, JPM, XOM, CVX, UNH,
  LLY, JNJ, PG, WMT, CAT, BA, DIS, AMD, COIN, PLTR.
- 60 daily sessions per ticker (Yahoo `period=60d`), profile built from 30m
  regular-session sub-bars (typical price per sub-bar, volume-weighted,
  20 bins). Sensitivity rerun with 5m sub-bars.
- Features computed by `src/tdc` AFTER the causality fixes (expanding-window
  indecision threshold; density-weighted skew/kurtosis).

### 1.3 Causality and outcomes

- Predictors: only bar-*i* columns.
- Outcomes: bar-*i+1* quantities per ticker: `fwd_ret` (close-to-close),
  `fwd_low`, `fwd_high`, `fwd_abs_ret_atr` = |fwd_ret| / (ATR14_i / close_i).
- Primary return outcome is the **SPY-excess** return
  `fwd_xret = fwd_ret − fwd_ret_SPY` (same forward date) and its sign
  `fwd_xup`; raw-return variant reported as robustness.
- Bars with degenerate profiles are excluded; indecision tests use only bars
  where the causal threshold exists (≥ 20 prior bars).

### 1.4 Inference

All 23 tickers share one ~60-session market window, so observations are
cross-sectionally dependent. Every test therefore uses a **cluster bootstrap
by forward date** (entire dates resampled with replacement, B = 10,000):
95% percentile CIs and two-sided p-values (fraction of bootstrap mass on
either side of zero). **Benjamini–Hochberg** FDR correction across the 8
primary hypotheses, α = 0.05.

**Decision rule (frozen):** a hypothesis is *supported* only if BH q < 0.05
AND the 95% CI excludes zero. Everything else is *not supported*.

**Power statement:** ~1,350 pooled bar observations but only ~59 independent
forward dates. At the date-cluster level only large effects (on the order of
≥ 10–15 percentage-point probability differences) are reliably detectable.
Non-rejection is weak evidence of absence, not proof.

### 1.5 Primary hypotheses (family of 8, from docs/TDC_project_plan.md §9)

| ID | Claim | Statistic |
|----|-------|-----------|
| H1a | POC acts as **support**: after `close_i > poc_i`, next-bar low stays above POC more often than above a random level. | P(fwd_low > poc) − E[P(fwd_low > L)], L ~ U[low_i, close_i] (analytic per-bar placebo: clip((fwd_low−low)/(close−low), 0, 1)). |
| H1b | POC acts as **resistance**: after `close_i < poc_i`, next-bar high stays below POC more often than below a random level. | P(fwd_high < poc) − E[P(fwd_high < L)], L ~ U[close_i, high_i]. |
| H2 | **POC drift momentum**: sign of `poc_delta_i` predicts next-bar excess direction. | P(fwd_xup \| poc_delta>0) − P(fwd_xup \| poc_delta<0). |
| H3a | **VA breakout up**: close above value-area high → upward continuation. | mean fwd_xret(close>VAH) − mean fwd_xret(inside VA). |
| H3b | **VA breakout down**: close below value-area low → downward continuation. | mean fwd_xret(close<VAL) − mean fwd_xret(inside VA). |
| H4a | **Indecision → volatility expansion**: flagged bars precede larger moves. | median fwd_abs_ret_atr(flagged) − median(unflagged). |
| H4b | Indecision has a **directional** edge (expected null). | mean fwd_xret(flagged) − mean(unflagged). |
| H5 | **Skew exhaustion**: profile skew correlates with next-bar excess return. | Spearman ρ(skew_i, fwd_xret). |

Secondary (descriptive, no BH): plain price-momentum baseline for H2
(`sign(ret_1)` in place of `sign(poc_delta)`), skew top-vs-bottom tercile
ΔP(up), per-ticker sign consistency for every hypothesis, 5m-sub-bar rerun,
raw-return rerun.

### 1.6 ML sanity check (secondary)

Walk-forward (expanding train window, 5 date-blocked folds, never splitting
within a date) logistic regression and gradient boosting predicting
`fwd_xup`: baseline OHLC features vs TDC features vs combined. Metric:
pooled out-of-sample AUC; TDC-vs-baseline AUC difference with date-cluster
bootstrap CI. Interpreted as a sanity check only.

---

## 2. Results

*To be filled in after the pre-registration commit — see sections below.*
