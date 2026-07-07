# TDC Research: Audit & Predictive-Value Study

Reproducible pipeline behind [AUDIT.md](AUDIT.md) (logic + generated-data
audit) and [FINDINGS.md](FINDINGS.md) (pre-registered hypothesis study).

## Reproduce

```bash
uv sync --dev --group research

# 1. Collect 24 tickers × 60 sessions (cached under research/data/, gitignored)
uv run python research/collect.py                 # 30m sub-bars (primary)
uv run python research/collect.py --interval 5m   # 5m sensitivity set

# 2. Synthetic-generator audit (feeds AUDIT.md §3)
uv run --group research python research/audit_synthetic.py

# 3. Pre-registered hypothesis tests (H1-H5; FINDINGS.md was committed first)
uv run --group research python research/study.py
uv run --group research python research/study.py --interval 5m
uv run --group research python research/study.py --raw

# 4. Post-hoc H1 diagnostic (location-matched permutation)
uv run --group research python research/posthoc_h1.py
uv run --group research python research/posthoc_h1.py --interval 5m

# 5. Walk-forward ML sanity check
uv run --group research python research/ml_check.py
uv run --group research python research/ml_check.py --interval 5m
```

Result tables land in `research/figures/`. Note: rerunning `collect.py` on a
different date fetches a different 60-session window, so exact numbers will
shift; the pre-registered procedure is what is frozen, not the sample.

## Files

| File | Purpose |
|---|---|
| `collect.py` | Fetch + cache per-ticker TDC feature frames (reuses `src/tdc` pipeline) |
| `common.py` | Panel build, forward targets, date-cluster bootstrap, Benjamini-Hochberg |
| `study.py` | Pre-registered H1–H5 tests |
| `posthoc_h1.py` | Post-hoc location-matched permutation for the H1 reversal |
| `ml_check.py` | Walk-forward AUC: TDC features vs plain-candle baseline |
| `audit_synthetic.py` | KS/Spearman comparison of synthetic vs real profiles |
| `AUDIT.md` | Logic & data audit report |
| `FINDINGS.md` | Pre-registration + results + publication-readiness verdict |
