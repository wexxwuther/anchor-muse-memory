# Failure Log

Version: 1.0
Status: CURRENT

## The rule

A failed call is a fact, and facts get written down. Every failed
tool call, timed out lookup, and rejected write is appended to a
failure log with a timestamp and a short note of what failed.
Nothing is silently skipped. A lookup that times out is logged as
timed out; it is never treated as an empty result.

## The tool

`checks/log_failure.py` appends one entry and exits with code 1,
so a calling script stops instead of carrying on as if the step
had worked:

```
python3 checks/log_failure.py --log failures.txt --message "lookup timed out"
```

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
