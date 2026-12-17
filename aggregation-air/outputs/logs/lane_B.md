STATUS: STARTED 2026-12-16T12:43:35-08:00 pid=22192
STATUS: GATE 6 PASS
STATUS: DONE

## Run 2026-12-16T12:43:35-08:00 (notebook 05_time_series_models, AA_CORES=7, run_mode=normal)
- resume: 0 sites already done, 18 to fit; workers = 7 (loky, inner_max_num_threads=1)
- 300630024: ok order=(2, 0, 2)x(1, 0, 1, 7) aic=7429.5 fit=10.0s conv_warnings=0
- 530530024: ok order=(2, 0, 2)x(1, 0, 1, 7) aic=7468.2 fit=10.1s conv_warnings=0
- 410350004: ok order=(2, 0, 2)x(1, 0, 1, 7) aic=8487.8 fit=12.5s conv_warnings=0
- 420110011: ok order=(1, 0, 2)x(1, 0, 1, 7) aic=8282.0 fit=13.2s conv_warnings=0
- 300490026: ok order=(2, 0, 2)x(1, 0, 1, 7) aic=7789.4 fit=13.6s conv_warnings=0
- 420710007: ok order=(0, 0, 2)x(1, 0, 1, 7) aic=7875.2 fit=13.6s conv_warnings=0
- 171132003: ok order=(2, 0, 2)x(1, 0, 1, 7) aic=8318.6 fit=16.5s conv_warnings=1
- 295100085: ok order=(1, 0, 2)x(1, 0, 1, 7) aic=7131.0 fit=12.4s conv_warnings=0
- 516500008: ok order=(1, 0, 2)x(1, 0, 1, 7) aic=6906.3 fit=11.1s conv_warnings=0
- 051190007: ok order=(1, 0, 2)x(1, 0, 1, 7) aic=6727.6 fit=15.0s conv_warnings=0
- 490050007: ok order=(1, 0, 2)x(1, 0, 1, 7) aic=7455.3 fit=13.9s conv_warnings=0
- 280350004: ok order=(2, 0, 2)x(1, 0, 1, 7) aic=6823.6 fit=18.6s conv_warnings=0
- 490353006: ok order=(1, 0, 2)x(1, 0, 1, 7) aic=7171.9 fit=13.2s conv_warnings=0
- 120090007: ok order=(2, 0, 2)x(1, 0, 1, 7) aic=5899.5 fit=17.4s conv_warnings=0
- 191630015: ok order=(1, 0, 2)x(1, 0, 1, 7) aic=7391.9 fit=11.2s conv_warnings=0
- 191530030: ok order=(2, 0, 2)x(1, 0, 1, 7) aic=7143.7 fit=14.3s conv_warnings=0
- 060371103: ok order=(1, 0, 2)x(1, 0, 1, 7) aic=7194.7 fit=14.7s conv_warnings=0
- 320030073: ok order=(1, 0, 2)x(1, 0, 1, 7) aic=6656.5 fit=15.4s conv_warnings=0
- rows: 3,284 test rows over 18 sites; excluded: none; fallback_101: none
- SARIMA test RMSE 4.330 MAE 2.738; Prophet test RMSE 4.482 MAE 2.892 (persistence reference RMSE 4.725)
- orders chosen: {'(1, 0, 2)': 9, '(2, 0, 2)': 8, '(0, 0, 2)': 1}; convergence warnings on chosen fits: 1
- one-step check at 420710007: max |diff| sarima 0.00e+00, prophet 8.88e-16
- note: SARIMA includes a constant (trend='c') because d=0; the spec doesn't name a trend term.
- note: Lane B writes no test-once flags (none in the lane contract or the ownership row); the order is picked by AIC on train+val before any test prediction is made.
- timings: fitting wall 46.2s, notebook 48.2s
- Gate 6 PASS at 2026-12-16T12:44:24-08:00; total runtime 48.3s
