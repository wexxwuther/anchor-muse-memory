# Changelog

Version: 1.2.0
Status: CURRENT

All notable changes to Anchor are recorded here, newest first. Versions follow the document stamps inside the tree: when a document changes, its Version line moves, and the change is noted here.

## 1.2.0, 2026-12-13

Lessons from a real deployment's memory rebuild, folded in as generic rules and checks. Nothing from that deployment's own work is included.

- New checks, each drilled in both directions by the self-test (a clean case passes, a broken case fails, a missing input fails loudly):
  - `checks/check_now.py`: fails on a status item with no expiry, an open item past its expiry date, or a closed item with no `outcome=` pointer.
  - `checks/check_provenance.py`: fails on a stored count or amount with no date, build mark, or SUPERSEDED tombstone on its line; with `--max-age-days` also fails on stale dated numbers.
  - `checks/check_receipts.py`: the receipt gate as a script. Fails on a DONE claim with no complete matching receipt; can open and hash the output files and require an `id=` for the record checked.
  - `checks/check_one_home.py`: fails on a rule copied word for word and on a keyed fact (`fact:<key>=<value>`) with two live values.
  - `checks/check_runs.py` and `checks/log_run.py`: run history for scheduled jobs; names any job that never ran, failed last, or missed its window.
- Fixed: `checks/scrub_check.py` matched denylisted names as raw substrings, so a short name raised a false alarm inside ordinary words and missed the same name in lower case. Names now match as whole words in any case. IDs and emails still match as plain substrings.
- `checks/anchor_status.py` takes `--memory <folder>` to run the live memory checks; without it those lines print NOT RUN and the verdict says so.
- `checks/self_test.py` runs 33 drills, up from 7.
- New `SECURITY.md` 1.0: what each script reads, writes and runs, and what nothing in the tree does (no install hooks, no network, no deletes). `00-START-HERE.md` names it.
- Documents: `01-MEMORY-SYSTEM.md` 1.1 (one home, standing numbers, closing status items on outcomes, what counts as current, durable state in files, load the gate first); `02-INSTALL.md` 1.1 (schedule the memory checks, run history, backups); `03-RECEIPT-GATE.md` 1.1 (check the right record, the script); `04-GOTCHAS-AND-LEARNING-LOOP.md` 1.1 (owners, drills in both directions, checks that cannot pass, rescoping dead rules); `06-FINDINGS-AND-REBUILDS.md` 1.1 (do not move files read by path, scrub an exported copy, review history by hand); `09-FAILURE-LOG.md` 1.1 (fail loudly, closing failures on proof, watch the watchers); new `10-BACKUP-AND-RESTORE.md` 1.0; `00-START-HERE.md` 1.2 names it.
- Benchmark: `benchmark/RESULTS.md` 1.1. Cases 12 to 14 are now scripted and cases 15 to 22 are new; the old 11 of 14 stays on record. The 1.2.0 checks score 22 of 22 and the 1.1.2 checks score 11 of 22 on the new set. Case 06's label is corrected in the results file.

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
