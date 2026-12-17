# Stage 6 synthetic results

One exploratory run under [the frozen protocol](V6_ML_PROTOCOL.md).
The selected aggregate is dashboard/data_v6/synthetic.json, schema
tomonet.synthetic.v6.1. Historical evidence remains separate. Stage B remains
on hold. These results describe simulated profiles only.

Each entry gives **correct / decided** out of 200 eligible cases per row
(20 sessions × two draws × five labels). Divide correct by 200 for overall
accuracy, decided by 200 for coverage and correct by decided for selective
accuracy. Cal denotes the fixed development cutoff. The detector retains
its own abstentions.

| Outcomes | Condition | Detector | Centroid | Centroid cal | Logistic | Logistic cal |
|---|---|---|---|---|---|---|
|192|ID|131/189|196/200|191/195|199/200|190/190|
|192|Weak|68/185|46/200|46/200|52/200|42/115|
|192|Burst|135/190|144/200|90/134|145/200|129/155|
|192|Route mix|131/200|187/200|165/177|188/200|169/174|
|1536|ID|200/200|200/200|199/199|200/200|200/200|
|1536|Weak|163/192|40/200|40/183|40/200|40/119|
|1536|Burst|158/187|198/200|111/111|197/200|169/169|
|1536|Route mix|200/200|200/200|185/185|200/200|196/196|

Raw logistic reached 99.5% on short ID but only 26% on short Weak.
More observations did not rescue either learned model on Weak. Both
scored 20% at full budget versus 81.5% for the detector (95% session
interval 76.5–87%). Development calibration failed to maintain coverage
under shift. On full Burst, calibrated centroid was correct on every
decision but covered just 55.5%. Burst dependence also limits interpretation
of detector significance.

The JSON includes per-class metrics, confusion counts and separate
common-decision comparisons against the detector. Accuracy intervals use
ordered replicates 25 and 975 of 1000 whole-session bootstrap samples,
resetting Python Random to 603 for aligned draws across models and budgets
within condition. These describe evaluation variation conditional on the
fit. Constant session scores yield zero width even with limited evidence.
No permutation ranking was attempted given correlated cells and the risk
of constructing implausible profiles.

## Reproduction

From the checkout root with the existing Python 3.12.3 environment
(no NumPy, sklearn, threadpoolctl or xgboost), run

```sh
.venv/bin/python -B -m unittest discover -s tests -p 'test_ml_v6*.py'
.venv/bin/python -B -m scripts.benchmark_v6 --smoke --output /tmp/v6-smoke.json
.venv/bin/python -B -m scripts.benchmark_v6 --output dashboard/data_v6/synthetic.json
```

Smoke trains on 1000–1001, calibrates on 1040 and checks 1041 without
intervals. The full command uses all 40 training, 10 development and
80 reserved evaluation sessions. Random forest and XGBoost were skipped
because imports stopped at missing NumPy. No packages were fetched.

On a fresh checkout without the aggregate the last command computes it.
Retries reuse the first valid matching file in base, .v2.json through
.v1000.json order, checking source and protocol digest, Python version,
mode, payload checksum and result structure. Optional library changes
alone do not invalidate a saved run. Otherwise the first free name is
created exclusively. Keep the original selection for this report.
