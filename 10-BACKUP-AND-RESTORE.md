# Backup and Restore

Version: 1.0
Status: CURRENT

A backup is real only when a restore from it has been proven and the copy lives off the machine that holds the memory. A copy on the same disk dies with the disk.

## The rule

- Copy the whole memory tree to a place off the machine on a fixed schedule, at least weekly.
- After each copy, verify it: compare its size and a hash with the source, and record both in the run history.
- Drill a restore on a regular schedule, at least quarterly: restore the copy into a scratch place, run the self-test and the memory checks on it, and record the result.
- A copy that fails or cannot be verified is named loudly, by date, in the failure log. It is not counted as a backup.

## Record each copy

One line per copy, in the run history:

```
<UTC timestamp> memory-mirror OK size=<bytes> sha256=<hash> where=<off-machine place>
```

Add the mirror job to the jobs file that `checks/check_runs.py` reads, so a mirror that stops running is caught by name.

## Limits

Anchor ships no copy tool, because the off-machine place differs for every install. This document sets the rule and the record; the copy itself uses whatever storage the install already trusts.
