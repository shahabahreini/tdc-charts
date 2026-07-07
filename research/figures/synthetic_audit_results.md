# Synthetic-vs-real profile audit

Tickers: AAPL, SPY, TSLA, XOM, JPM; bars compared: 300

## Distribution comparison (two-sample KS)

| metric               |   real_mean |   synthetic_mean |   ks_stat |   p_value |
|:---------------------|------------:|-----------------:|----------:|----------:|
| profile_entropy      |      0.6368 |           0.8735 |    0.8267 |    0.0000 |
| poc_location         |      0.5313 |           0.5313 |    0.1900 |    0.0000 |
| value_area_width_pct |      0.3650 |           0.5340 |    0.5267 |    0.0000 |
| skew                 |     -0.0936 |          -0.0580 |    0.1100 |    0.0530 |

## Paired per-bar agreement (Spearman)

| metric               |   n_bars |   spearman_rho |   p_value |
|:---------------------|---------:|---------------:|----------:|
| poc_location         |      300 |         0.1655 |    0.0041 |
| value_area_width_pct |      300 |         0.0899 |    0.1201 |
