# Hypothesis test results (5m-excess)

Panel: 1357 observations, 23 tickers, 59 forward dates.

| id      | hypothesis                                  |   estimate |   ci_low |   ci_high |   p_value |   n_obs |   n_dates | tickers_same_sign   |     bh_q | verdict       |
|:--------|:--------------------------------------------|-----------:|---------:|----------:|----------:|--------:|----------:|:--------------------|---------:|:--------------|
| H1a     | POC acts as support (vs placebo level)      |    -0.0988 |  -0.1192 |   -0.0793 |    0.0000 |    1357 |        59 | 23/23               |   0.0000 | supported     |
| H1b     | POC acts as resistance (vs placebo level)   |    -0.1043 |  -0.1249 |   -0.0830 |    0.0000 |    1357 |        59 | 23/23               |   0.0000 | supported     |
| H2      | POC drift sign predicts next-bar direction  |    -0.0053 |  -0.0667 |    0.0536 |    0.8664 |    1357 |        59 | 11/20               |   0.8664 | not supported |
| H3a     | Close above VA -> upward continuation       |    -0.0009 |  -0.0051 |    0.0029 |    0.6484 |    1357 |        59 | 0/0                 |   0.7410 | not supported |
| H3b     | Close below VA -> downward continuation     |    -0.0021 |  -0.0057 |    0.0013 |    0.2444 |    1357 |        59 | 0/0                 |   0.3910 | not supported |
| H4a     | Indecision flag -> volatility expansion     |     0.0535 |  -0.0271 |    0.1148 |    0.1782 |    1357 |        59 | 0/0                 |   0.3564 | not supported |
| H4b     | Indecision flag -> directional edge         |    -0.0029 |  -0.0068 |    0.0009 |    0.1398 |    1357 |        59 | 0/0                 |   0.3564 | not supported |
| H5      | Profile skew predicts next-bar return (rho) |     0.0251 |  -0.0439 |    0.0957 |    0.4736 |    1357 |        59 | 15/23               |   0.6315 | not supported |
| H2-base | Plain momentum baseline for H2              |    -0.0138 |  -0.0794 |    0.0518 |    0.6744 |    1357 |        59 | 13/23               | nan      | secondary     |
| H5-terc | Skew top-vs-bottom tercile dP(up)           |     0.0243 |  -0.0596 |    0.0971 |    0.6628 |    1357 |        59 | 0/0                 | nan      | secondary     |
