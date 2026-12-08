# SOXL.NE: bar-POC / session-TWAP signals

Status: **section 1 is the pre-registration**, committed before any outcome was computed.
Section 2 (results) is added afterwards and must not change section 1.

## 1. Pre-registration (frozen 2026-12-08)

### 1.1 Question

A discretionary reading of the `tdc-live` chart for SOXL.NE suggests:

- an upward cross of the bar POC through the session TWAP continues only when the TWAP
  slope is not negligible and the POC jump is sharp; otherwise it comes back;
- the bar POC tends to return to the session TWAP;
- when the TWAP is flat, crosses are whipsaws and there is no safe entry;
- a downward cross is a reason to exit or stay out.

### 1.2 Data

| Tag | Symbol | Sub-bar | Sessions | Role |
|---|---|---|---|---|
| `ne_5m`, `us_5m` before 2026-11-09 | SOXL.NE, US SOXL | 5m | ~38 each | **Discovery** (threshold choice) |
| `ne_1m` | SOXL.NE | 1m | ~22 | **Primary test** (matches the dashboard) |
| `us_1m` | US SOXL | 1m | ~21 | Secondary test |
| `ne_5m`, `us_5m` from 2026-11-09 | both | 5m | ~22 each | Consistency check only (same dates as the 1m sets) |

Source: Yahoo Finance. The planned 6-month Alpha Vantage layer is **not available**: the
free key is refused for intraday data. The sample is therefore about 60 sessions, of which
about 22 are untouched by threshold selection. US SOXL is a different fund (Direxion, USD)
on the same theme, on the same dates; it is not independent evidence.

### 1.3 Definitions (all from `tdc.signals.bar_table`, known at bar close)

- Bar: 15 minutes (primary). 5 and 30 minutes are reported as sensitivity.
- `gap` = (bar POC − session TWAP) / TWAP. `cross_up`: gap goes from ≤ 0 to > 0.
- `slope`: change of the session TWAP over the bar, bps per minute.
- `sharp`: bar-to-bar POC change divided by the session's mean bar range so far (ATR).
- Entry: open of the first sub-bar at or after the bar close. Exit: close 30 minutes later
  (primary), 15 and 60 minutes as sensitivity. Events too close to the session end are dropped.
- Abnormal return: forward return minus the mean forward return of all bars in the same
  time-of-day slot of the same dataset.
- Costs: SOXL.NE 12 bps per round trip (one 0.01 CAD spread at ~8 CAD), also shown at 24 bps;
  US SOXL 3 bps.

### 1.4 Threshold selection (discovery data only)

Grid: `slope_min` ∈ {0.25, 0.5, 1.0, 2.0} bps/min × `sharp_min` ∈ {0.25, 0.5, 1.0} ATR.
Choose the cell with the highest mean 30-minute abnormal return among up-crosses with at
least 30 events; ties go to the looser cell. `flat_slope` = 0.1 bps/min (the dashboard
deadband) and `stretch_atr` = 2.0 are fixed in advance. The chosen cell is frozen before the
test sets are scored.

### 1.5 Hypotheses (primary family of four, Benjamini–Hochberg across them)

| ID | Statistic on the primary test set (15m bars, 30m horizon) | Supported if |
|---|---|---|
| S1 | mean abnormal return of strong up-crosses minus that of the other up-crosses | > 0 |
| S2 | P(bar POC is back at or through the TWAP within 4 bars after a stretch) minus the same probability under the sign-flip null | > 0 |
| S3 | share of crosses (either direction) that reverse within 2 bars, flat regime minus sloped regime | > 0 |
| S4 | mean abnormal return after a down-cross | < 0 |

Tradability (reported next to each, not part of the family): mean net return of the long
rule that the hypothesis implies (S1: buy strong up-crosses; S2: buy `stretch_low` when the
regime is not `down`).

### 1.6 Inference

- Date-cluster bootstrap (whole sessions resampled, B = 5000, seed 42), 95% percentile CI,
  two-sided p.
- Nulls, 300 simulated copies of each test session:
  - **sign-flip**: every sub-bar's move is kept in size and given a random sign (a driftless
    random walk with the day's volatility pattern). This is the mechanical baseline: a
    running mean is pulled toward price even in a random walk.
  - **block shuffle**: 5-sub-bar blocks are permuted within the day (keeps the day's net
    move and local structure, destroys the order of events).
- Decision rule: a hypothesis is **supported** only if BH q < 0.05, the CI excludes 0, and
  the statistic lies outside the central 95% of the relevant null. A rule is **tradable**
  only if, in addition, its net mean return is positive with a CI excluding 0 on SOXL.NE and
  has the same sign on US SOXL.

### 1.7 Power

About 22 test sessions give roughly 60–120 up-crosses at 15 minutes. Only large effects
(tens of bps per trade) can clear this bar. A null result here means "not shown", not
"shown to be absent".

### 1.8 Exploratory (labelled as such in the report)

Slope × sharpness heatmap on all data, time of day, first cross of the day, 5m and 30m bars,
15m and 60m horizons, slope-sign flips as exits.

## 2. Results (2026-12-08)

Frozen thresholds from discovery: `slope_min` = 0.5 bps/min, `sharp_min` = 0.5 ATR
(30 discovery up-crosses in that cell, +22 bps abnormal).

Primary test set: SOXL.NE, 22 sessions of 1m bars, 15m bars, 30m horizon.

| ID | Estimate | 95% CI | p | BH q | Null 95% range | Verdict |
|---|---|---|---|---|---|---|
| S1 strong − weak up-cross | +14 bps | −164 to +187 | 0.89 | 0.89 | block −148 to +162 | not supported |
| S2 return-to-TWAP after 2 ATR stretch, minus sign-flip null | −1.5 pp (0 of 11 returned) | degenerate | – | – | flip −1.5 to +12.5 | not supported |
| S3 flat − sloped reversal rate | +5 pp | −21 to +35 | 0.75 | 0.89 | block −16 to +49 | not supported |
| S4 abnormal return after down-cross | +47 bps | −29 to +112 | 0.19 | 0.37 | block −76 to +71 | not supported (wrong sign) |

- No hypothesis meets the decision rule; no rule is tradable. Buying the 10 strong
  up-crosses returned −17 bps gross (−187 to +149), −29 bps after a 12 bps cost.
- US SOXL (21 sessions): S1 +9 bps (−157 to +205); S3 +47 pp (q = 0.002) but inside both
  null ranges (flip −19 to +56, block −16 to +49), i.e. a property of the running mean.
- S2 note: the bootstrap p reported by `study.py` for S2 is meaningless (the observed rate
  is exactly 0 in every resample); the row above is read directly from the counts.
- Exploratory: the POC returns to the TWAP within 4 bars about 68% of the time when it is
  within 0.25 ATR, the same as a random walk (68%). Beyond 1.5 ATR it returns *less* often
  than either null (5m bars: 1% vs 5% flip / 14% block at 1.5–2 ATR; 0% of 326 bars beyond
  2 ATR). Distance from the TWAP persisted on these days; it did not mean-revert.
- Exploratory: the 0.5 bps/min slope requirement is met on ~90% of days before noon and
  ~40% by mid-afternoon, because slope = (price − TWAP) / minutes elapsed.
- Power: with 10 strong events the CI half-width is about 170 bps. The planned 6-month
  sample was not obtainable; these results cannot rule out an edge smaller than ~100 bps
  per trade.

Report: `uv run --group research python research/soxl/report.py` builds
`research/soxl/report.html`.
