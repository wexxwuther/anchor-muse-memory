# Changelog

Version: 1.1.2
Status: CURRENT

All notable changes to Anchor are recorded here, newest first. Versions follow the document stamps inside the tree: when a document changes, its Version line moves, and the change is noted here.

## 1.1.2, 2026-12-11

- README corrections: the status command section now names the four checks it runs and points to the startup cap check; the quick start adds filling in the private denylist and running the startup cap check; the untested "over weeks" claim is removed and named as a limitation; version stamps corrected.
- No check behavior changed in this release.

## 1.1.1, 2026-12-11

- Added `LICENSE` (MIT).

## 1.1.0, 2026-12-11

- Added this changelog.
- Added `README.md` as the repository front page. The entry doc now names both files, so the entry-point check still passes with exactly one entry document.
- No check behavior changed in this release.

## 1.0.0, 2026-12-11

Initial public release.

- Documents `00-START-HERE.md` through `09-FAILURE-LOG.md` plus `RETIRED-INDEX.md`: memory layout, the one install guide, the receipt gate, the gotchas and learning loop, the first check-in template, findings and rebuilds, private tags, the startup cap and keep markers, and the failure log rule.
- Checks in `checks/`: entry point, version stamps, startup cap with keep-marker enforcement (protected sections hold through deeper subheadings; a dropped protected line fails loud), private tag filter, failure log helper, release scrub with a private denylist that never ships, a self-test with adversarial drills, and `anchor_status.py`, the one-command status for the whole tree.
- Frozen benchmark in `benchmark/`: 14 cases, current score 11 of 14, misses named in `benchmark/RESULTS.md`.
- Sample tree in `sample_data/` for the self-test.
