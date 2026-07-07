# Hypothesis test results (30m-raw)

Panel: 1357 observations, 23 tickers, 59 forward dates.

| id      | hypothesis                                  |   estimate |   ci_low |   ci_high |   p_value |   n_obs |   n_dates | tickers_same_sign   |     bh_q | verdict       |
|:--------|:--------------------------------------------|-----------:|---------:|----------:|----------:|--------:|----------:|:--------------------|---------:|:--------------|
| H1a     | POC acts as support (vs placebo level)      |    -0.0922 |  -0.1111 |   -0.0734 |    0.0000 |    1357 |        59 | 21/23               |   0.0000 | supported     |
| H1b     | POC acts as resistance (vs placebo level)   |    -0.0849 |  -0.1024 |   -0.0664 |    0.0000 |    1357 |        59 | 20/21               |   0.0000 | supported     |
| H2      | POC drift sign predicts next-bar direction  |     0.0068 |  -0.0644 |    0.0750 |    0.8468 |    1357 |        59 | 14/23               |   0.8468 | not supported |
| H3a     | Close above VA -> upward continuation       |    -0.0006 |  -0.0045 |    0.0030 |    0.7312 |    1357 |        59 | 2/2                 |   0.8357 | not supported |
| H3b     | Close below VA -> downward continuation     |     0.0009 |  -0.0029 |    0.0046 |    0.6646 |    1357 |        59 | 0/0                 |   0.8357 | not supported |
| H4a     | Indecision flag -> volatility expansion     |     0.0370 |  -0.0583 |    0.0962 |    0.5094 |    1357 |        59 | 0/0                 |   0.8150 | not supported |
| H4b     | Indecision flag -> directional edge         |    -0.0024 |  -0.0073 |    0.0027 |    0.3596 |    1357 |        59 | 0/0                 |   0.7192 | not supported |
| H5      | Profile skew predicts next-bar return (rho) |     0.0331 |  -0.0301 |    0.0979 |    0.3018 |    1357 |        59 | 14/23               |   0.7192 | not supported |
| H2-base | Plain momentum baseline for H2              |    -0.0079 |  -0.0832 |    0.0659 |    0.8354 |    1357 |        59 | 12/23               | nan      | secondary     |
| H5-terc | Skew top-vs-bottom tercile dP(up)           |     0.0199 |  -0.0574 |    0.0949 |    0.6052 |    1357 |        59 | 0/0                 | nan      | secondary     |
