# TDC Logic & Data Audit

Audit of the TimeDensityCandle computation pipeline (`src/tdc/`) and of the
synthetic ("generated") data, performed 2026-07-06 ahead of the predictive-value
study in [FINDINGS.md](FINDINGS.md).

## 1. Defects found and fixed

### 1.1 Lookahead leak in `indecision_flag` (critical) — FIXED

**Before:** `_add_indecision_features` (`src/tdc/features.py`) computed the
flag threshold as a single quantile over the **entire** feature frame, so a
bar's flag depended on bars that hadn't happened yet. Any backtest or model
consuming `indecision_flag` would silently leak future information.

**After:** the threshold is an expanding-window quantile — the threshold at
bar *i* uses only scores from bars 0..*i*, and is NaN (flag = False) until
`indecision_min_samples` bars exist. Regression test:
`tests/test_features.py::test_indecision_flag_is_causal` rebuilds features on
a truncated prefix and asserts identical flags.

**Impact:** exported `indecision_threshold` is now per-row instead of a
broadcast scalar; flags near the start of a series are always False.

### 1.2 Profile moments ignored volume weighting (correctness) — FIXED

**Before:** `compute_profile_stats` (`src/tdc/density.py`) computed `skew`
and `kurtosis` with `scipy.stats.skew/kurtosis` on the raw typical-price
ticks, unweighted — while the density profile itself is volume-weighted.
Two internally inconsistent definitions of "the profile's shape", and with
only ~13 ticks per daily bar the sample moments were mostly noise.

**After:** moments are computed from the density profile itself (bin
midpoints weighted by normalized density; excess kurtosis), matching the
definition in docs/TDC_project_plan.md §9.6. Tests:
`test_skew_uses_volume_weighted_density`, `test_profile_stats_are_scale_invariant`.

**Impact:** exported `skew`/`kurtosis` values change. Under the old code a
bar whose volume was piled at the top of a symmetric price path had skew 0;
now it is negative (left tail), as intended.

### 1.3 README documentation drift — FIXED

`rendering.full_heatmap` was documented as defaulting to `true`; the actual
pydantic default is `false` (`src/tdc/config.py`).

## 2. Misdiagnosis corrected (no code change)

An earlier review pass flagged `poc_mass_share` and `concentration_ratio` as
broken by max-normalization. That was wrong: both are **scale-invariant**
(`max/sum` and `max/mean` of the density are identical whether or not the
density is divided by its max), verified by the new scale-invariance test.

Genuine caveats that remain:

- `density_mass` (= `sum/max` of counts) is a normalization artifact, not a
  volume mass. Keep for backward compatibility; **do not use as a feature**.
- With 30m sub-bars a daily profile has only **13 samples spread over 20
  bins**: unweighted densities are quantized to multiples of 1/13, at most
  13 of 20 bins can be non-empty, and "flatness" metrics conflate low sample
  count with low conviction. Volume weighting softens but does not remove
  this. The 5m dataset (78 sub-bars/day) exists as a sensitivity check; the
  study's conclusions were identical at both resolutions (see FINDINGS §4).

## 3. Synthetic ("generated") data audit — NOT fit for research use

`algorithm.mode="synthetic"` builds ticks from a sine-tapered Brownian
bridge forced through O→H/L→C (`src/tdc/simulate.py`). Docs §9.7 requires
validating it against real data before predictive use.
`research/audit_synthetic.py` compared, for the same 300 daily bars (AAPL,
SPY, TSLA, XOM, JPM), profiles built from real 30m sub-bars vs synthetic
ticks:

| metric | real mean | synthetic mean | KS stat | p |
|---|---|---|---|---|
| profile_entropy | 0.637 | 0.873 | 0.83 | ~1e-104 |
| poc_location (0..1 in range) | 0.531 | 0.531 | 0.19 | 4e-05 |
| value_area_width_pct | 0.365 | 0.534 | 0.53 | 2e-38 |
| skew | −0.094 | −0.058 | 0.11 | 0.053 |

Paired per-bar agreement is nearly absent: Spearman ρ = 0.17 for POC
location, ρ = 0.09 (n.s.) for VA width.

**Verdict:** the bridge generates far more uniform, wider profiles than real
markets and does not recover where the real POC sits on a given bar. It is
acceptable as a rendering fallback/demo, but synthetic profiles must never
be used for training, backtesting, or any §9 predictive claim. (The study in
FINDINGS.md used real intraday data only.)

Histograms: `research/figures/synthetic_vs_real_*.png`;
tables: `research/figures/synthetic_audit_results.md`.

## 4. Documented-only items (deliberate, no change)

- `atr_14` includes the current bar (`features.py`, rolling `min_periods=1`).
  Fine when features of bar *i* predict bar *i+1* — the study does this —
  but anyone predicting bar *i* itself must shift it.
- `poc_slope_3` divides by bar count, not calendar time; weekend/holiday
  gaps distort it. Acceptable for trading-time momentum; be explicit in any
  paper.
- The render-side indecision fallback (`render.py`) still uses an in-sample
  quantile when no flags were exported. Cosmetic (chart markers only), never
  feeds features.
- `_period_to_days` uses 366 days/year (`intrabar.py`) vs 365 in
  `data.py`; harmless bound-check slack.
- Sub-bars are reduced to one typical price `(H+L+C)/3` each
  (`intrabar.py`), so "time-at-price" is an approximation of where price
  closed each interval, not true time-at-price from ticks. The exported
  `profile_warning=subbar_ohlcv_not_tick_data` already discloses this.
- Yahoo prices are split/dividend-adjusted; fine for this study, but mixing
  with unadjusted intrabar sources would misalign profiles.

## 5. Remaining limitations for any publication

1. **One 60-session window.** All tickers share the same market regime;
   the effective sample is ~59 dates, not ~1,400 bars. Multi-year data
   (e.g., Alpha Vantage month-by-month intraday history) is the single
   biggest upgrade.
2. **No true tick data.** 13 (30m) or 78 (5m) typical prices per day is a
   coarse proxy for a volume profile.
3. **No transaction-cost or tradability framing** — the study measures
   statistical association only.
4. Confidence fields (`poc_confidence`, `profile_confidence`) are heuristic
   scores with hardcoded weights, not calibrated probabilities; don't
   present them as such.
