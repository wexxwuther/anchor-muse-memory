# Changelog

Version: 1.3.0
Status: CURRENT

All notable changes to Anchor are recorded here, newest first. Versions follow the document stamps inside the tree: when a document changes, its Version line moves, and the change is noted here.

## 1.3.0, 2026-12-16

Lessons from a deployment whose memory platform runs its own jobs that rewrite topic files and drop write-time stamps. Nothing from that deployment's own work is included.

- New `checks/anchor_guard.py`: keeps write-time stamps on topic files that platform jobs rewrite. `snapshot` (hourly) copies the topic files with a sha256 manifest and reports platform writes in counts; `carry` (daily, before the stamp check) puts a dropped stamp back only when an old stamped line matches on numbers, dates, words and names, writes only with `--apply`, through a hash compare-and-swap, and logs every carry; `explain` says why one flagged line carries or not, without printing text; `seed` imports a pre-rewrite copy. Optional `merge_different_stamps` keeps every stamp when two or three old lines each match. It never prints a memory line's text or a file path, and refuses the example salt, relative paths, and snapshot folders inside the memory folder.
- New `checks/anchor_guard.example.json`.
- `checks/self_test.py` adds 6 guard drills: the guard puts a dropped stamp back, a dry run writes nothing, a changed number is never given an old stamp, and a missing config or the example salt fails loudly.
- New `11-PLATFORM-JOBS-AND-STAMPS.md` 1.0: two verdicts (the agent's own lines gate; lines a platform renders from stored records are listed every run, never excused), the guard, what to do with lines it cannot carry, keeping topic files small. `00-START-HERE.md` 1.3 names it; `02-INSTALL.md` 1.2 adds the guard as an install step.
- `SECURITY.md` 1.1: the guard is the one script that can change files. It says exactly what the guard reads, writes, deletes and runs, and that it is Unix only.
- `checks/scrub_check.py`: hit lines no longer print the first characters of a denylist value; a hit names its group and the entry's number in your private file. New optional `names_ordinary_words` group for last names you have reviewed as ordinary words: they pass only in all lower case, are counted as REVIEWED on every run, and a capitalized copy is still a hit. `checks/scrub_denylist.example.json` shows the empty group.
- `checks/self_test.py` adds 4 scrub drills, so it runs 43 drills, up from 33: a reviewed word passes in lower case, fails when not all in lower case, a reviewed entry that is not a name fails, and a hit line never prints the name.
- No other check changed behavior. The benchmark is unchanged at 22 of 22.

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
