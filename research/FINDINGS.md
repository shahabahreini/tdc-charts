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

## 2. Data actually collected

24 tickers × 60 daily sessions (2026-04 → 2026-07 window), zero fetch
failures. Test panel after exclusions (SPY held out as benchmark, degenerate
profiles dropped, last bar per ticker consumed by the forward target):
**1,357 bar observations, 23 tickers, 59 forward dates** — identical for the
30m (13 sub-bars/day) and 5m (78 sub-bars/day) profile resolutions.

One deviation from §1.5 as written: the H1 placebo expectation
E[P(fwd_low > L)], L ~ U[low, close], was computed **analytically per bar**
(clip((fwd_low−low)/(close−low), 0, 1)) rather than by Monte Carlo draws.
Same estimand, zero simulation noise; inference still comes from the
pre-registered date-cluster bootstrap.

## 3. Results — primary hypotheses (30m panel, SPY-excess returns)

| ID | Claim | Estimate | 95% CI | p | BH q | Directional verdict |
|----|-------|---------:|--------|---:|-----:|---------|
| H1a | POC acts as support | **−0.092** | [−0.111, −0.073] | <0.0001 | <0.001 | **Rejected — significant opposite sign** |
| H1b | POC acts as resistance | **−0.085** | [−0.102, −0.066] | <0.0001 | <0.001 | **Rejected — significant opposite sign** |
| H2 | POC drift momentum | +0.007 | [−0.059, +0.072] | 0.82 | 0.94 | Not supported |
| H3a | VA breakout up continues | −0.0012 | [−0.0046, +0.0020] | 0.47 | 0.68 | Not supported |
| H3b | VA breakout down continues | −0.0000 | [−0.0032, +0.0033] | 1.00 | 1.00 | Not supported |
| H4a | Indecision → vol expansion | +0.037 | [−0.058, +0.096] | 0.51 | 0.68 | Not supported |
| H4b | Indecision → direction | −0.0018 | [−0.0058, +0.0026] | 0.40 | 0.68 | Not supported (expected null) |
| H5 | Skew ↔ next-bar return (ρ) | +0.034 | [−0.032, +0.100] | 0.30 | 0.68 | Not supported |

Full tables incl. secondary rows: `figures/study_results_*.md`.

### 3.1 The H1 reversal is a placement artifact, not a "POC magnet"

H1a/H1b came out strongly significant **in the opposite direction**: the
next bar crosses back through the prior POC ~9 pp *more* often than through
a uniform placebo level, consistently (21–23 of 23 tickers, both profile
resolutions, raw and excess returns). Read naively, that is the classic
market-profile "POC magnet / value reversion" story — and it would have been
the headline finding.

A post-hoc location-matched permutation test (`research/posthoc_h1.py`,
explicitly NOT pre-registered) kills that reading. Conditional on
`close > poc`, the POC sits on average at **72–75% of the way from low to
close** — far from uniform. Swapping relative POC positions *between bars*
(keeping every outcome fixed) reproduces the entire effect:

| Test | Observed | Permutation mean | Perm. 95% band | one-sided p |
|------|---------:|-----------------:|----------------|---:|
| H1a 30m | −0.092 | −0.097 | [−0.113, −0.081] | 0.75 |
| H1b 30m | −0.085 | −0.101 | [−0.117, −0.085] | 0.98 |
| H1a 5m | −0.099 | −0.111 | [−0.128, −0.095] | 0.94 |
| H1b 5m | −0.104 | −0.104 | [−0.118, −0.088] | 0.50 |

The observed statistic sits inside (or at the *weak* edge of) the
permutation band every time: **any** level as close to the close as POCs
happen to sit gets crossed just as often. The bar's own POC carries no
special attraction. Methodological lesson worth publishing in its own
right: uniform-placebo tests of "significant levels" are systematically
fooled by where those levels sit inside the bar.

## 4. Robustness

- **5m profiles** (6× denser): identical conclusions; H1 artifact slightly
  stronger, H2–H5 still null (`figures/study_results_5m-excess.md`).
- **Raw instead of SPY-excess returns**: identical conclusions.
- **Plain momentum baseline (H2-base)**: also null (−1.4 pp) — in this
  window nothing directional worked, TDC or not.
- **ML sanity check** (walk-forward, 598 out-of-sample predictions):
  pooled AUC 0.48–0.50 for baseline-OHLC, TDC-only, and combined feature
  sets in both models; all TDC-vs-baseline AUC differences have CIs
  straddling zero (`figures/ml_check_*.md`). TDC features add no measurable
  out-of-sample directional information over plain candles here.

## 5. Honest nulls and power

With 59 independent dates, the pre-registered detectable-effect floor was
~10–15 pp; the observed H2–H5 point estimates are all under 5 pp / ρ < 0.04.
So the correct statement is: *no large effect exists in this window*; small
effects (1–5 pp) remain undetectable by design. The only hypothesis with a
consistently positive (but insignificant) point estimate in both panels is
**H4a — indecision → next-bar volatility expansion** (+0.04 → +0.05 ATR
units, p ≈ 0.18 at 5m). If anything deserves a deeper-history follow-up,
it is that one.

## 6. Publication-readiness assessment

**As a predictive-alpha claim: not publishable.** All eight pre-registered
hypotheses failed directionally; the one significant result is a placebo-
design artifact that the post-hoc permutation test fully explains.

**What is publishable from this work, with more data:**

1. **The methodological finding** (§3.1): support/resistance tests of
   *any* intra-bar reference level (POC, VWAP, pivots) against uniform
   placebos are mechanically biased; location-matched permutation is the
   correct null. This is a clean, reproducible negative-control story.
2. **The representation itself** as a visualization/feature-engineering
   contribution — but that paper needs the §7 gaps closed first.

**Gaps to close before any resubmission of the predictive question:**

- **History**: one shared 60-session window (≈59 effective observations) is
  the binding constraint. Alpha Vantage month-by-month intraday history
  (already supported in `src/tdc/intrabar.py`) can extend to multiple years
  and multiple regimes.
- **Data fidelity**: 13–78 typical prices/day is not a true volume profile;
  tick or 1m data would make POC/VA/entropy materially less noisy.
- **Follow-up hypothesis**: H4a (volatility expansion after indecision)
  pre-registered on deep history, with realized-volatility controls.
- **Calibration**: confidence fields are heuristics; calibrate or drop
  before a paper quotes them.
- **Synthetic mode**: fails distributional validation (AUDIT.md §3) — keep
  it clearly labeled as a demo device, never as data augmentation.
