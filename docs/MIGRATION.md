# PathLens migration

PathLens — Probabilistic Network Tomography and Adaptive Fault Localization

Endpoint-based network fault localization using Bayesian inference, adaptive probing and machine learning over Linux network namespaces and ECMP routing.

The distribution, Python package and main command are `pathlens`. The intended
GitHub repository name is `PathLens`. The checkout directory and Git metadata
stay in place. No live collection is authorized by this migration.

## Installation and reproduction

For an offline build on the Mint VM, run from the checkout with system pip,
setuptools and wheel installed. The wheel installs into the project virtual
environment even if that environment lacks its own pip.

```bash
test -x .venv/bin/python || python3 -m venv --without-pip .venv
wheel_dir=$(mktemp -d)
python3 -m pip wheel --no-index --no-deps --no-build-isolation --wheel-dir "$wheel_dir" .
python3 -m pip --python .venv install --no-index --no-deps --force-reinstall "$wheel_dir"/pathlens-*.whl
.venv/bin/pathlens --help
.venv/bin/pathlens plan --count 400
.venv/bin/pathlens-bench --help
.venv/bin/pathlens-replay runs/study/dev
sh scripts/dashboard.sh
```

The dashboard reads local reports on startup. Stop it with Ctrl+C. Fresh
checkouts may lack the ignored run archives. The complete research tests
use the optional research dependencies. Use a fresh terminal at the root
for offline verification.

```bash
unset PATHLENS_LIVE
export PYTHONPATH="$PWD/src"
.venv/bin/python -B -m unittest discover -s tests
.venv/bin/python -B -m unittest discover -s dashboard -t .
.venv/bin/python -B -m pathlens.measured_verify runs/controlled-nWR69gsh/study
sha256sum --quiet -c docs/results/stage-a/evidence.sha256 docs/results/pilot-original.sha256
.venv/bin/python -B -m scripts.stage_b_prepare hashes
```

## Names and historical compatibility

- Replace `src/tomonet` and Python imports of `tomonet` with `src/pathlens`
  and `pathlens`. The old commands and imports have no runtime aliases.
  Use `PATHLENS_LIVE` for the opt-in Linux test. The old environment variable
  cannot enable it.
- New namespaces use `pathlens-`. M1 uses `/run/pathlens-m1` and
  `/run/pathlens-m1.lock`. Historical `tnx-` identities are accepted only
  during evidence verification. New live commands cannot take ownership
  of older namespaces.
- The installed package includes `pathlens.loss_patterns` and
  `pathlens.security_analysis`. The corresponding scripts remain compatible
  launchers. The first automation runner moved to
  `scripts/legacy_loops/pathlens_loop.py`.
- The identifiers `tomonet.synthetic.v6.1` and `tomonet.synthetic.ml_robust.v1`
  describe existing data formats. Both readers and producers retain them.
  The dashboard reads `tomonet-theme` only as a fallback for an existing
  browser preference. New writes use `pathlens-theme`.
- Archived results, the local history bundle, old review logs, figures,
  release packages and their filenames retain TomoNet-X provenance.
  `dashboard/data_v6/legacy-ml-sources.zip` preserves the original byte
  sequences used by the V6 full and robustness V1 source digests. The
  dashboard hashes archived inputs without extracting or executing them.
  It pins the original robustness payload. Regenerated benchmarks have
  new source hashes and need their own reviewed dataset versions.
- Offline engineering audit accepts the exact original four-build pilot
  header by its SHA-256. It still checks the seeded schedule, all capture
  records, predictions, queues, mapping and ownership. This exception
  does not apply to confirmatory preflight.

## Stage B remains on hold

Candidate 01 is historical evidence only. Its source digest begins
`f8bbc21e5185` and analysis digest begins `32ae9ad604df`. After migration
the corresponding digests begin `1061e3b02484` and `141336cadfae`.
Run the hashes command above for the complete current values. Paths, import
statements, project metadata and protocol references changed. The original
seed commitments still describe the original seeds. They cannot authorize
the new source. Preserve the original plan, ledger, registry and pilot.
After deployment choices are approved, create a fresh candidate with fresh
seeds, new commitments, independent registry and a new external freeze.
Never edit old hashes to make preflight pass. Interruption qualification,
session reliability and the statistical decisions remain open.

## Verified migration results

The offline repository suite ran 168 tests with 167 passes and one opt-in
live skip. All 55 dashboard tests passed. The installed wheel loaded 33
submodules from outside the checkout. Replay verified 15 development,
300 validation, 90 stress and 900 control runs, the three-trial measured
study and the four-build engineering audit. The latter reproduced the
saved report including all 438 file hashes. Stage A and controlled pilot
checksum manifests passed. The readable copy supplied the engineering
evidence. Four private originals under runs were inaccessible to this user.
