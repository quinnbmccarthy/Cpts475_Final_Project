STATUS: STARTED 2026-12-16T12:42:33-08:00 pid=28244
STATUS: GATE 5 PASS
STATUS: DONE

# Lane A: notebook 04_regression_models (T12–T14)

## Run started 2026-12-16T12:42:33-08:00 (cores=12, run_mode=normal)
- rows: {'train': 214897, 'val': 87346, 'test': 43574}, features: 61
- tune baseline {"fallback": "region_month_mean"}: val RMSE 5.4753, MAE 3.5725, R² 0.0532  [fit 0.0s]
- tune linear {"standardize": true}: val RMSE 4.1115, MAE 2.4926, R² 0.4661  [fit 0.5s]
- tune ridge {"alpha": 0.1}: val RMSE 4.1115, MAE 2.4926, R² 0.4661  [fit 0.2s]
- tune ridge {"alpha": 1}: val RMSE 4.1115, MAE 2.4926, R² 0.4661  [fit 0.2s]
- tune ridge {"alpha": 10}: val RMSE 4.1114, MAE 2.4926, R² 0.4662  [fit 0.2s]
- tune ridge {"alpha": 100}: val RMSE 4.1112, MAE 2.4923, R² 0.4662  [fit 0.2s]
- tune rf {"max_depth": 12, "min_samples_leaf": 1, "n_estimators": 200}: val RMSE 4.2067, MAE 2.5133, R² 0.4411  [fit 41.0s]
- tune rf {"max_depth": 12, "min_samples_leaf": 5, "n_estimators": 200}: val RMSE 4.1473, MAE 2.4946, R² 0.4568  [fit 42.0s]
- tune rf {"max_depth": 20, "min_samples_leaf": 1, "n_estimators": 200}: val RMSE 4.2264, MAE 2.5278, R² 0.4359  [fit 61.4s]
- tune rf {"max_depth": 20, "min_samples_leaf": 5, "n_estimators": 200}: val RMSE 4.1380, MAE 2.4900, R² 0.4592  [fit 56.3s]
- tune rf {"max_depth": null, "min_samples_leaf": 1, "n_estimators": 200}: val RMSE 4.2297, MAE 2.5469, R² 0.4350  [fit 86.2s]
- tune rf {"max_depth": null, "min_samples_leaf": 5, "n_estimators": 200}: val RMSE 4.1403, MAE 2.4953, R² 0.4586  [fit 65.3s]
- tune histgb {"learning_rate": 0.05, "max_iter": 300, "max_leaf_nodes": 31}: val RMSE 4.0950, MAE 2.4582, R² 0.4704  [fit 1.7s]
- tune histgb {"learning_rate": 0.05, "max_iter": 600, "max_leaf_nodes": 31}: val RMSE 4.0948, MAE 2.4628, R² 0.4705  [fit 2.8s]
- tune histgb {"learning_rate": 0.05, "max_iter": 300, "max_leaf_nodes": 63}: val RMSE 4.1367, MAE 2.4762, R² 0.4596  [fit 2.2s]
- tune histgb {"learning_rate": 0.05, "max_iter": 600, "max_leaf_nodes": 63}: val RMSE 4.1631, MAE 2.4901, R² 0.4527  [fit 3.7s]
- tune histgb {"learning_rate": 0.1, "max_iter": 300, "max_leaf_nodes": 31}: val RMSE 4.1470, MAE 2.4757, R² 0.4569  [fit 1.3s]
- tune histgb {"learning_rate": 0.1, "max_iter": 600, "max_leaf_nodes": 31}: val RMSE 4.1824, MAE 2.4999, R² 0.4476  [fit 2.4s]
- tune histgb {"learning_rate": 0.1, "max_iter": 300, "max_leaf_nodes": 63}: val RMSE 4.1737, MAE 2.4984, R² 0.4499  [fit 1.9s]
- tune histgb {"learning_rate": 0.1, "max_iter": 600, "max_leaf_nodes": 63}: val RMSE 4.2181, MAE 2.5327, R² 0.4381  [fit 3.4s]
- tune xgb {"learning_rate": 0.05, "max_depth": 6, "n_estimators": 1000, "subsample": 0.8}: val RMSE 4.0857, MAE 2.4572, R² 0.4728  [fit 1.4s, best_iteration 129]
- tune xgb {"learning_rate": 0.1, "max_depth": 6, "n_estimators": 1000, "subsample": 0.8}: val RMSE 4.1178, MAE 2.4744, R² 0.4645  [fit 0.7s, best_iteration 40]
- tune xgb {"learning_rate": 0.05, "max_depth": 8, "n_estimators": 1000, "subsample": 0.8}: val RMSE 4.0872, MAE 2.4584, R² 0.4724  [fit 1.4s, best_iteration 82]
- tune xgb {"learning_rate": 0.1, "max_depth": 8, "n_estimators": 1000, "subsample": 0.8}: val RMSE 4.1289, MAE 2.4733, R² 0.4616  [fit 1.0s, best_iteration 43]
- tuning finished: 24 configurations
- chosen baseline: {"fallback": "region_month_mean"} (val RMSE 5.4753)
- chosen linear: {"standardize": true} (val RMSE 4.1115)
- chosen ridge: {"alpha": 100} (val RMSE 4.1112)
- chosen rf: {"max_depth": 20, "min_samples_leaf": 5, "n_estimators": 200} (val RMSE 4.1380)
- chosen histgb: {"learning_rate": 0.05, "max_iter": 600, "max_leaf_nodes": 31} (val RMSE 4.0948)
- chosen xgb: {"learning_rate": 0.05, "max_depth": 6, "n_estimators": 130, "subsample": 0.8, "tuned_n_estimators_cap": 1000} (val RMSE 4.0857)
- final baseline: fit 0.0s; test RMSE 6.7841, MAE 3.6036, R² 0.0190
- final linear: fit 0.5s; test RMSE 5.0217, MAE 2.4871, R² 0.4625
- final ridge: fit 0.3s; test RMSE 5.0213, MAE 2.4866, R² 0.4626
- final rf: fit 78.8s; test RMSE 5.3234, MAE 2.4412, R² 0.3959
- final histgb: fit 3.3s; test RMSE 5.5346, MAE 2.4495, R² 0.3471
- final xgb: fit 1.1s; test RMSE 5.4989, MAE 2.4293, R² 0.3555
- champion candidate (lowest validation RMSE): xgb; lowest test RMSE: ridge

|                      |   val_rmse |   val_mae |   val_r2 |   test_rmse |   test_mae |   test_r2 |   final_fit_s |
|:---------------------|-----------:|----------:|---------:|------------:|-----------:|----------:|--------------:|
| Seasonal baseline    |     5.4753 |    3.5725 |   0.0532 |      6.7841 |     3.6036 |    0.019  |         0.033 |
| Linear regression    |     4.1115 |    2.4926 |   0.4661 |      5.0217 |     2.4871 |    0.4625 |         0.545 |
| Ridge                |     4.1112 |    2.4923 |   0.4662 |      5.0213 |     2.4866 |    0.4626 |         0.25  |
| Random forest        |     4.138  |    2.49   |   0.4592 |      5.3234 |     2.4412 |    0.3959 |        78.756 |
| HistGradientBoosting |     4.0948 |    2.4628 |   0.4705 |      5.5346 |     2.4495 |    0.3471 |         3.327 |
| XGBoost              |     4.0857 |    2.4572 |   0.4728 |      5.4989 |     2.4293 |    0.3555 |         1.051 |
- runtime before gate: 467.9s
- done 2026-12-16T12:50:21-08:00, total runtime 468.0s
