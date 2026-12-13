# Failure Log

Version: 1.1
Status: CURRENT

## The rule

A failed call is a fact, and facts get written down. Every failed
tool call, timed out lookup, and rejected write is appended to a
failure log with a timestamp and a short note of what failed.
Nothing is silently skipped. A lookup that times out is logged as
timed out; it is never treated as an empty result.

Fail loudly in the same turn. Silence is an acceptable outcome only
for a clean pass, never for a failure, an empty result, or an
outcome nobody could check.

## The tool

`checks/log_failure.py` appends one entry and exits with code 1,
so a calling script stops instead of carrying on as if the step
had worked:

```
python3 checks/log_failure.py --log failures.txt --message "lookup timed out"
```

## Closing a failure

Record a failure the day it happens, with the change that will stop
it from happening again. A failure closes only when that change is
in place and a fresh run proves it held. Name the proof when you
close it. A failure that was never written down was never learned
from.

## Watch the watchers

Every scheduled job writes one line to a run history file when it
finishes, OK or FAIL:

```
python3 checks/log_run.py --log runs.log --job nightly-reconcile --status OK
```

A jobs file names each job that must keep running and how many
hours its last good run may age. `checks/check_runs.py` fails, by
job name, on a job that never ran, a job whose newest run failed,
and a job whose last good run is too old. Schedule it from a
different scheduler than the jobs it watches, so one stopped
scheduler cannot hide itself. A missing report is not evidence that
a job ran; the run history is.

## The anti-pattern

The failure this rule exists to kill: a step fails, the caller
writes nothing, exits as if all is well, and the gap surfaces
weeks later as a wrong fact nobody can trace. A variant of the
drill uses a silent-skip stand-in that writes nothing and exits 0;
the drill notes name it as the anti-pattern, and any real check
behaving that way fails review.

## Drill

Run the tool against a scratch log, then read the log back. The
drill passes only when the entry is present, timestamped, and the
exit code was 1.
