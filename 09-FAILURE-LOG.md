# Failure Log

Version: 1.2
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

## Beta failure reports (incidents)

This section is for the v1.4.0 closed beta. When an Anchor check,
track step or proof day fails, crashes or refuses, write the incident
first, before any retry or repair, so the report holds what actually
happened and not what the second try saw:

```
python3 checks/your_check.py ... > failing-output.txt
python3 checks/anchor_incident.py new <tree> --denylist <config.json> \
    --stage <the check or step that failed> --output failing-output.txt
```

Add `--memory <folder> --artifact <file>` for each file the failure is
about; the report keeps only that file's size, line count and sha256,
never its contents. The report records the Anchor version and build,
the stage, the failing output exactly as printed, the verdict lines,
those counts and hashes, the operating system, the Python version and
the UTC time. It is written to the queue folder `incidents/` beside
your denylist config, never inside the tree.

Then the scrub decides whether the report can leave this machine. It
is mechanical and fails closed. In the body that could be filed, every
file path outside the shipped tree, fact key, quoted string, memory
line a check quotes, and fact value becomes a hashed ref (12 hex
digits, keyed with a secret salt kept in the queue folder, so nobody
can test a guess against it). The body passes only if no denylist
entry appears in any case, it holds no e-mail address, absolute path,
long digit run, digits grouped like a phone or ID number, character
that was not UTF-8 text or long token that is not a hash, and every
word in it (any letters, not only a to z) is one
Anchor's own scripts or the issue template use. A body that fails is
kept local only: `new` exits 3 and the incident can never be filed.
That is the design, not a fault.

Filing is a public GitHub issue on the project repository, posted
under your user's own account, so it waits for their one yes:

1. `anchor_incident.py offer <tree> --denylist <config.json> --id <id>`
   checks the body again (scrub and template, field for field), then
   prints the title, the body and the exact `gh issue create` command.
2. Show your user that title and body, unchanged, and ask once.
3. On a yes, run the printed command, then record the address it
   printed with `anchor_incident.py filed ... --id <id> --issue-url <address>`.
4. On a no or no answer, run `anchor_incident.py decline ... --id <id>`.
   The incident stays in the queue.

The script never files anything and never opens a connection. Unfiled
incidents show on one `incidents:` line in `anchor_status.py` and after
every `check_updates.py` verdict, as a count of how many can be filed
and how many are kept local only; `anchor_incident.py list` names
them. That line reads the queue only and never changes an exit code.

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
