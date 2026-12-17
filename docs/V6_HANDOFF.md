# V6 handoff

Stage 8 implementation and offline checks are complete. Browser acceptance remains open. Stage B remains on hold. No study settings, algorithms or saved results changed.

## Launch

From the root with Python 3.10+ and the environment described in [README](../README.md), run `sh scripts/dashboard.sh`. Visit http://127.0.0.1:8765/ and stop with Ctrl+C. The server loads a read-only snapshot on startup. Missing local archives limit report availability.

## Verified from the repository root

```sh
sh -n scripts/dashboard.sh
scripts/dashboard.sh --help
.venv/bin/python -B -m unittest discover -s dashboard -t .
PYTHONPATH=src .venv/bin/python -B -m unittest discover -s tests -p 'test_ml_v6*.py'
PYTHONPATH=src .venv/bin/python -B -m unittest discover -s tests -p 'test_loss*.py'
```

Launcher syntax and help passed. Dashboard 46, ML 12 and loss 11 passed. JavaScriptCore with the DOM harness exercised navigation, Escape and focus return, theme state, chart labels and report interactions. Nine selected palette pairs met 4.5 to 1. All 14 CSV downloads matched JSON record counts in memory. These checks do not measure computed styles or browser downloads.

## Remaining verification

The sandbox denied socket creation during `timeout 1 scripts/dashboard.sh --port 18765`. The approval request for a temporary launcher and WebKit check failed. No server started. Firefox was installed, GTK could not initialize a display in the sandbox and no geckodriver was found. No screenshots captured.

On a permitted loopback session check all seven destinations at 1366×768 and 375×740 in both themes. Tab through filters and menus, confirm visible focus after Escape, check chart endpoints and contrast, verify wide tables scroll internally without page overflow and open both export formats. Static assets need no frontend build. Python packaging was skipped because the project environment lacks setuptools. The saved benchmark omitted random forest and XGBoost due to missing NumPy. No dependency installation or new benchmark run was attempted.
