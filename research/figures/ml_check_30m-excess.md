# Walk-forward ML check (30m-excess)

Panel: 1288 observations; expanding train, 5 date-blocked folds.

## Pooled out-of-sample AUC

| model    | features      |    auc |   accuracy |   n_test |
|:---------|:--------------|-------:|-----------:|---------:|
| logistic | baseline_ohlc | 0.4847 |     0.5017 |      598 |
| logistic | tdc_only      | 0.4885 |     0.4950 |      598 |
| logistic | combined      | 0.4811 |     0.5000 |      598 |
| hist_gbm | baseline_ohlc | 0.4807 |     0.4883 |      598 |
| hist_gbm | tdc_only      | 0.4960 |     0.4983 |      598 |
| hist_gbm | combined      | 0.4832 |     0.4766 |      598 |

## AUC difference vs baseline (date-cluster bootstrap 95% CI)

| model    | comparison               |   auc_diff |   ci_low |   ci_high |
|:---------|:-------------------------|-----------:|---------:|----------:|
| logistic | tdc_only - baseline_ohlc |     0.0038 |  -0.0495 |    0.0612 |
| logistic | combined - baseline_ohlc |    -0.0036 |  -0.0504 |    0.0490 |
| hist_gbm | tdc_only - baseline_ohlc |     0.0153 |  -0.0684 |    0.0941 |
| hist_gbm | combined - baseline_ohlc |     0.0025 |  -0.0590 |    0.0648 |
