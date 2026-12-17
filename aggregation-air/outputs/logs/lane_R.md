# Lane R - T25 reproducibility re-run

OUT = C:\Users\Quinn\Documents\GitHub\Cpt_s 475 data science\aggregation-air\outputs_rerun (rerun mode). Cores: 01=24, 03=24, 04=12, 05=7, 02=5, 06=5, 07=24. RAW = data/raw (no download).
Driver: C:\Users\Quinn\AppData\Local\Temp\claude\s\310585593853\scratchpad\lane_r_driver.py

STATUS: STARTED 2026-12-16T13:12:50-08:00 pid=31784
- 2026-12-16T13:12:50-08:00 launched 01_load_and_clean cores=24 pid=18664
- 2026-12-16T13:13:00-08:00 Gate 0 01_load_and_clean PASS (rerun, OUT outside outputs/)
- 2026-12-16T13:14:00-08:00 finished 01_load_and_clean state=pass rc=0 duration_s=64.1
- 2026-12-16T13:14:00-08:00 launched 03_feature_engineering cores=24 pid=27456
- 2026-12-16T13:14:10-08:00 Gate 0 03_feature_engineering PASS (rerun, OUT outside outputs/)
- 2026-12-16T13:14:10-08:00 finished 03_feature_engineering state=pass rc=0 duration_s=9.8
- 2026-12-16T13:14:10-08:00 launched 04_regression_models cores=12 pid=10628
- 2026-12-16T13:14:10-08:00 launched 05_time_series_models cores=7 pid=30652
- 2026-12-16T13:14:10-08:00 launched 02_eda_and_visualization cores=5 pid=9972
- 2026-12-16T13:14:20-08:00 Gate 0 04_regression_models PASS (rerun, OUT outside outputs/)
- 2026-12-16T13:14:20-08:00 Gate 0 05_time_series_models PASS (rerun, OUT outside outputs/)
- 2026-12-16T13:14:20-08:00 Gate 0 02_eda_and_visualization PASS (rerun, OUT outside outputs/)
- 2026-12-16T13:14:30-08:00 finished 02_eda_and_visualization state=pass rc=0 duration_s=14.6
- 2026-12-16T13:14:30-08:00 launched 06_aqi_classification cores=5 pid=5124
- 2026-12-16T13:14:40-08:00 Gate 0 06_aqi_classification PASS (rerun, OUT outside outputs/)
- 2026-12-16T13:15:20-08:00 finished 05_time_series_models state=pass rc=0 duration_s=60.4
- 2026-12-16T13:16:40-08:00 finished 06_aqi_classification state=pass rc=0 duration_s=129.0
- 2026-12-16T13:22:10-08:00 finished 04_regression_models state=pass rc=0 duration_s=470.4
- 2026-12-16T13:22:10-08:00 launched 07_evaluation_and_figures cores=24 pid=8420
- 2026-12-16T13:22:20-08:00 Gate 0 07_evaluation_and_figures PASS (rerun, OUT outside outputs/)
- 2026-12-16T13:22:50-08:00 finished 07_evaluation_and_figures state=pass rc=0 duration_s=37.6
- 2026-12-16T13:22:50-08:00 all notebooks done, total re-run time 600.2 s
STATUS: GATE 11 FAIL
- Gate 11: 1565 leaves compared; 9 differ. 3 > 1e-3, all wall-clock timings not in NONDETERMINISTIC_KEYS:
  lanes.clf.runtime_seconds 111.5 vs 116.0; lanes.eda.runtime_seconds 4.3 vs 4.6; lanes.ts.fit_wall_seconds 46.2 vs 48.2.
  The other 6 (rf mae/mape/medae leaves) differ by <= 4.4e-16 relative. _meta.cores match, git diff vs metrics-frozen clean, 10/10 rerun flags.
  Not changed: tolerance, exclusion list, notebooks. Main decides.
- Total re-run time 600.2 s (01 64.1, 03 9.8, 04 470.4, 05 60.4, 02 14.6, 06 129.0, 07 37.6).
STATUS: DONE
