# Engineering interruption qualification

The four-build pilot is excluded from confirmation. Keep the original and
each interrupted attempt in distinct directories. Use a dedicated VM and
separate engineering fixture assignments. The 40-build session and the 480
confirmatory builds do not serve as interruption tests.

## Offline regression

Run from the project root with the live opt-in unset.

```sh
env -u PATHLENS_LIVE PYTHONPATH=src .venv/bin/python -B -m unittest \
  tests.test_lab_safeguards tests.test_confirmatory_lab
```

The signal test raises SIGINT, SIGHUP and SIGTERM inside the test process
during setup and inside the guarded topology. Kernel operations are mocked.
The lab fixtures cover interrupted diagnostics, receiver timeouts and
incomplete logs. Live kernel teardown remains unverified.

## Separate VM exercises after authorization

Record kernel and tool versions, controller PID, signal time, original
namespace name/identity inventory and child PID/start times in a new
incident log. Target only the dedicated controller or its verified child.
Stop after each exercise and compare before/after inventories by identity.

| Trigger | Required evidence |
|---|---|
| SIGINT after the second confirmed creation | No further capture. Reverse removal of confirmed identities. If the during inventory is absent, keep cleanup unresolved pending independent reconciliation. |
| SIGTERM during pre-upper with netem installed | Queue clearing readback or recorded failure, child exit, reverse teardown and matching inventory. Cancellation is cooperative and can wait for the window to finish. |
| SIGHUP during a diagnostic batch | Partial logs retained. No further batches, successful result or completion seal. |
| Receiver termination during readiness and separately after the first send | Sender suppressed on readiness failure. Partial logs preserved on mid-window failure. No surviving receiver or incomplete trace accepted. |
| Interrupted queue reset or ambiguous ownership | Stop and preserve the journal. Never delete an unverified name. Exercise destructive or hard-stop cases only on a disposable VM snapshot. |

Check creation.json, owned.json, ownership.json, queue-stats.json, timing.json,
manifest.json, report.json and result.json where written. Record missing files.
A stopped trial with verified cleanup is still a failed measurement. Missing
or contradictory cleanup proof requires independent inspection before any new
collection. Keep failed assignments and avoid retries under their identifiers.
