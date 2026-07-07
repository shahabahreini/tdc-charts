# Hypothesis test results (30m-excess)

Panel: 1357 observations, 23 tickers, 59 forward dates.

| id      | hypothesis                                  |   estimate |   ci_low |   ci_high |   p_value |   n_obs |   n_dates | tickers_same_sign   |     bh_q | verdict       |
|:--------|:--------------------------------------------|-----------:|---------:|----------:|----------:|--------:|----------:|:--------------------|---------:|:--------------|
| H1a     | POC acts as support (vs placebo level)      |    -0.0922 |  -0.1111 |   -0.0734 |    0.0000 |    1357 |        59 | 21/23               |   0.0000 | supported     |
| H1b     | POC acts as resistance (vs placebo level)   |    -0.0849 |  -0.1024 |   -0.0664 |    0.0000 |    1357 |        59 | 20/21               |   0.0000 | supported     |
| H2      | POC drift sign predicts next-bar direction  |     0.0074 |  -0.0589 |    0.0717 |    0.8216 |    1357 |        59 | 11/22               |   0.9390 | not supported |
| H3a     | Close above VA -> upward continuation       |    -0.0012 |  -0.0046 |    0.0020 |    0.4688 |    1357 |        59 | 2/2                 |   0.6792 | not supported |
| H3b     | Close below VA -> downward continuation     |    -0.0000 |  -0.0032 |    0.0033 |    0.9954 |    1357 |        59 | 0/0                 |   0.9954 | not supported |
| H4a     | Indecision flag -> volatility expansion     |     0.0370 |  -0.0583 |    0.0962 |    0.5094 |    1357 |        59 | 0/0                 |   0.6792 | not supported |
| H4b     | Indecision flag -> directional edge         |    -0.0018 |  -0.0058 |    0.0026 |    0.3960 |    1357 |        59 | 0/0                 |   0.6792 | not supported |
| H5      | Profile skew predicts next-bar return (rho) |     0.0340 |  -0.0315 |    0.1004 |    0.3020 |    1357 |        59 | 14/23               |   0.6792 | not supported |
| H2-base | Plain momentum baseline for H2              |    -0.0138 |  -0.0794 |    0.0518 |    0.6744 |    1357 |        59 | 13/23               | nan      | secondary     |
| H5-terc | Skew top-vs-bottom tercile dP(up)           |     0.0265 |  -0.0497 |    0.0960 |    0.5106 |    1357 |        59 | 0/0                 | nan      | secondary     |
