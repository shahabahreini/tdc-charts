# Walk-forward ML check (5m-excess)

Panel: 1288 observations; expanding train, 5 date-blocked folds.

## Pooled out-of-sample AUC

| model    | features      |    auc |   accuracy |   n_test |
|:---------|:--------------|-------:|-----------:|---------:|
| logistic | baseline_ohlc | 0.4847 |     0.5017 |      598 |
| logistic | tdc_only      | 0.4621 |     0.4833 |      598 |
| logistic | combined      | 0.4659 |     0.4799 |      598 |
| hist_gbm | baseline_ohlc | 0.4807 |     0.4883 |      598 |
| hist_gbm | tdc_only      | 0.4745 |     0.4883 |      598 |
| hist_gbm | combined      | 0.4791 |     0.4983 |      598 |

## AUC difference vs baseline (date-cluster bootstrap 95% CI)

| model    | comparison               |   auc_diff |   ci_low |   ci_high |
|:---------|:-------------------------|-----------:|---------:|----------:|
| logistic | tdc_only - baseline_ohlc |    -0.0226 |  -0.0814 |    0.0398 |
| logistic | combined - baseline_ohlc |    -0.0188 |  -0.0790 |    0.0421 |
| hist_gbm | tdc_only - baseline_ohlc |    -0.0062 |  -0.0751 |    0.0635 |
| hist_gbm | combined - baseline_ohlc |    -0.0016 |  -0.0483 |    0.0442 |
