# Benchmark Results

Version: 1.0
Status: CURRENT

Frozen set: the 14 cases in `benchmark/cases` do not change to
improve scores. A case is added or removed only in a new version
of this file, with the change named and the old score kept.

## Run of 2026-12-11

Runner: `benchmark/run_benchmark.py`, run against this tree.
Score: 11 of 14 cases passed.

Covered and passing (11): private-line leak (2 cases), over-cap
startup (2), keep marker (1), expired NOW item (1), entry point
(2), version stamps (1), scrub leak (1), failure log (1).

Not covered, scored as misses (3):

- Stale-fact detection: no shipped check reads prose facts and
  judges freshness. Miss.
- Contradiction: no shipped check compares claims across two
  memory files. Miss.
- Missing receipt: the receipt gate is a document rule; no
  shipped script verifies a receipt exists for a claim. Miss.

The misses are the roadmap, in the open. Nothing in this file is
rounded up: 11 of 14 is the score.
