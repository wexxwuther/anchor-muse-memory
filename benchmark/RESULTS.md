# Benchmark Results

Version: 1.1
Status: CURRENT

Frozen set: the cases in `benchmark/cases` do not change to
improve scores. A case is added or removed only in a new version
of this file, with the change named and the old score kept.

## Changes in version 1.1 of this file

- Cases 12, 13 and 14 keep their categories (stale-fact detection,
  contradiction, missing receipt) and their expected outcome
  (detect). They changed from "uncovered, no setup" to a scripted
  setup, because release 1.2.0 ships a check for each of them.
- Cases 15 to 22 are new. Cases 15, 16, 17 and 20 test the pass
  direction: correct input must not raise an alarm. The others test
  past expiry dates, items closed without an outcome, a missed
  scheduled job, and a copied rule.
- Correction: case 06 is labeled "expired NOW item", but it tests a
  NOW item with no expiry marker at all, not an item whose expiry
  date has passed. The label is kept because the set is frozen;
  case 18 now tests a past expiry date.

## Score history

- Version 1.0 of this file, run of 2026-12-11, release 1.1.2:
  11 of 14. Misses: stale-fact detection, contradiction, missing
  receipt. That score stands as recorded.
- Release 1.1.2 checks against this version's 22 cases, run of
  2026-12-13: 11 of 22. Every new or changed case misses.
- Release 1.2.0 checks against this version's 22 cases, run of
  2026-12-13: 22 of 22.

## What 22 of 22 does and does not mean

The new cases and the new checks were written by the same author
in the same pass. A full score shows that each check does what it
says on the shapes these cases use. It does not show that the
checks catch stale facts, contradictions, or missing receipts in
real memory written in other shapes:

- Stale-fact detection covers numbers next to count words, dollar
  amounts and percents, by their date stamp. A stale fact written
  in words is not seen.
- Contradiction covers keyed facts written as `fact:<key>=<value>`
  and rule lines copied word for word. A contradiction in prose is
  not seen.
- Missing receipt covers lines with the word DONE in capitals. A
  done claim worded any other way is not seen.

Real use over weeks is still untested. Nothing in this file is
rounded up.
