# Stage 6 synthetic loss evaluation

Live study on hold. Run from the checkout with
`PYTHONPATH=src .venv/bin/python -B -m scripts.loss_evaluation`.
Use the same command with `scripts.security_analysis` for alarm counts.
The historical `scripts.loss_patterns` report remains unchanged.

## Split and decision rule

Sessions 0–39 alone supply six loss-rate means, population scales and centroids
across both budgets. Sessions 60–69 calibrate each budget separately. Each
session keeps its two draws, shared scenarios and nested budgets together.
Session and draw collisions raise errors. No IDs, allocation counts, scenario
labels or budget enter the feature vector. QoS duplicates bulk and is excluded
from classification. The detector keeps its original 36-test correction.

For k detector decisions on development, accept distances to the nearest
standardized centroid through the kth smallest development distance, including
ties. Reject all for k = 0. Both decided 95/100 short and 100/100 full on
development. Freeze before scoring historical sessions 40–59. These previously
reported sessions provide a replay, not fresh validation. Equal development
coverage does not guarantee equal test coverage.

## Short budget replay

| Policy | Decisions | Abstentions | Correct | Errors including abstentions | Wrong among decisions | Correct on common decisions |
|---|---:|---:|---:|---:|---:|---:|
| Forced centroid | 200/200 | 0/200 | 198/200 | 2/200 | 2/200 | 187/189 |
| Detector paired with forced | 189/200 | 11/200 | 132/200 | 68/200 | 57/189 | 132/189 |
| Threshold centroid | 195/200 | 5/200 | 193/200 | 7/200 | 2/195 | 182/184 |
| Detector paired with threshold | 189/200 | 11/200 | 132/200 | 68/200 | 57/189 | 127/184 |

Common decisions condition on both methods answering the same case. This
selected subset cannot demonstrate equal coverage across eligible cases.
Full-budget forced and detector scores were 200/200 each. Thresholding
abstained on 3/200 and both were correct on 197/197 common decisions.
JSON includes per-label recall and descriptive paired percentile intervals
for all-case accuracy differences using 1,000 whole-session resamples.
Empty denominators yield null. Small groups, overlapping budgets and shared
draws limit interpretation. The trained method has access to labeled fixtures.

## Separate stress sessions 70–77

Each scenario has 16 cases across eight sessions, using the short cutoff.
At 32 observations per cell, weakening bulk loss to 6% gave 1/16 threshold
centroid and 0/16 detector correct. Raising the common baseline from 2% to
5.5% by session gave 16/16 and 10/16 against the baseline label while the
detector still assumed 0.5%. Reversing route allocation with 16/48 observations
per cell and lower-only impairment gave 13/16 and 16/16. Four-observation
blocks sharing one clean draw gave 0/16 alarms of each type. This small
fixture cannot establish false-alarm control under dependence.

Unknown upper-only, dual-gap and mixed lower-plus-bulk fixtures have no
known target. Count known calls separately from closed-set errors. Forced
classification called 16/16 in each, threshold classification called 0/16,
3/16 and 8/16, and the detector called 0/16, 16/16 and 16/16 respectively.
Abstention can occur for several reasons and does not identify novelty.

## Alarm interpretation

Across 100 original trials, route mix produced upper 0/100 and lower 100/100
general excess alarms from genuine lower impairment. Neither path had bulk
or application gap alarms (0/100 each). Benign QoS produced 100/100 general,
100/100 bulk and 0/100 application alarms on each path. Identical observations
under class-dependent loss cannot identify intent. These are synthetic
sensitivity checks only and establish no live performance.
