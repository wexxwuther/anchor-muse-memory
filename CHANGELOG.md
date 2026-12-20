# Changelog

Version: 1.4.0
Status: CURRENT

All notable changes to Anchor are recorded here, newest first. Versions follow the document stamps inside the tree: when a document changes, its Version line moves, and the change is noted here.

## 1.4.0-beta.2, closed beta, 2026-12-20

v1.4.0-beta.2, IN REMEDIATION. Not a proven release. Reference proof streak at cut: 1 of 7 days (2026-12-19).

The streak figure is the last one this build could check (2026-12-17); a later proof day reported by the reference tree's operator is not in it. v1.4.0 is not tagged, and is not called a remediation product, until the reference live tree completes its full 7-day proof streak under the shipped tooling. Every change below that is not a document changes that tooling.

Everything in 1.4.0-beta.1, plus fixes for what its first testers and a red-team pass found:

- Platform-built files no longer wall Stage 4. New `anchor_track.py render --config FILE|none --approved-by NAME` (Stage 3 or 4, once) declares, in the render-config/1 format the proof setup already takes, the files a platform builds itself (people pages, dated notes). From then on a finding is set aside only when both hold: its class is `prov_unstamped`, `prov_stale`, `orphan_file` or `status_in_durable`, and its file is a rendered file. Nothing else is ever set aside: not the index, NOW.md, topics/ or guard-kept files, and never an over-cap index, an expired or unclosed item, a duplicate, a contradiction or a rule card. The triage decision plays no part, so no decision can excuse a finding, and `decide --action flag` is refused for every other class. Every pass gate prints a split verdict, as each proof day does: `ANCHOR`, which gates the pass, and `PLATFORM RENDER`, which lists what was set aside by class and never gates; then what it set aside by class with any decision recorded for it, the render config's patterns and rendered files, and `agent files exempted: 0`. Stage 1 runs before any declaration and lists every finding. `anchor_proof.py` uses the same rule (its PLATFORM RENDER verdict now also holds orphans and status words on rendered files), and `setup` must name the render config the record declared. `check_disjoint.py` checks the declaration's sha256 like any other reference.
- How Stage 4 ends is said in set words: `STAGE 4 COMPLETE (IN REMEDIATION, PROOF STILL REQUIRED)`, or, with findings on rendered files still open, `STAGE 4 COMPLETE WITH FLAGGED CLASSES OUTSTANDING (NOT A CLEAN PASS; IN REMEDIATION, PROOF STILL REQUIRED)` with each class, its count and the render scope. The record still reads "in remediation".
- `check_disjoint.py`: any line that speaks of the cutoff with a date fails, as before; the cutoff date itself now passes in metadata (a reference line such as a snapshot folder named for the day, a table row, a header field), so a record made on cutoff day no longer fails its own check.
- `12-REMEDIATION.md` 1.1 and `00-START-HERE.md` 1.6: decisions lock when triage completes, and a correction means a new record on the same Stage 0 snapshot (the refusal now says so); rendered files and the Stage 4 exit words; how to check what you received (the manifest ships beside the tarball, not inside it).
- `checks/anchor_guard.py` v1.2: a rewrite that brings in a new word of four or more letters is a new statement and gets no old stamp; `carry` prints `CARRIED, unreviewed: N` on its own line. `anchor_track.py` pins v1.2.
- `checks/check_provenance.py`: a line whose only date is after today has no provenance; SUPERSEDED is a tombstone only at the start of a line or as "SUPERSEDED by <where>"; a build mark needs a digit; frontmatter, KEEP sections and [KEEP] lines are not read as standing numbers.
- `checks/check_now.py` counts items written with `* `, `+ ` or a number; an outcome that says nothing (`outcome=n/a` and the like) is no outcome.
- `checks/check_one_home.py` compares fact keys without regard to case.
- `checks/check_startup_cap.py`: the entry document must be named by an entry, not a comment (`--entry NAME` for another name); 0 protected lines is said in a WARNING line; a missing list exits 2.
- `checks/anchor_status.py` prints a failing memory check's own FAIL lines under its verdict, and runs the keep check as `memory_startup` when given `--startup <list>` (NOT RUN otherwise).
- `checks/scrub_check.py`: the build-id rule takes at most three digits per version number, so a BUILD file cannot set aside a long digit run.
- `checks/self_test.py` runs 297 drills, up from 239.

## 1.4.0-beta.1, closed beta, 2026-12-17

v1.4.0-beta.1, IN REMEDIATION. Not a proven release. Reference proof streak at cut: 0 of 7 days (2026-12-17).

v1.4.0 is not tagged, and is not called a remediation product, until the reference live tree completes its full 7-day proof streak under the shipped tooling. Until then its status is "in remediation". What is not yet shown is listed in `STATUS`.

Everything in the 1.4.0 build below, plus a way to report a failing check without leaking memory:

- New `checks/anchor_incident.py`: when a check fails, crashes or refuses, it writes a structured incident at that moment, before any retry, into a local queue beside your denylist config. A mechanical scrub that fails closed decides whether the report may leave the machine; one that passes can be filed as a public GitHub issue after your user's one yes, by a command it prints and never runs. `09-FAILURE-LOG.md` 1.2 says how.
- New `.github/ISSUE_TEMPLATE/anchor-incident.md`: the issue form every filed incident is built from and checked against, field for field.
- `checks/anchor_status.py` prints the `STATUS` line first and an `incidents:` line after the update check; `checks/check_updates.py` prints the same `incidents:` line after its verdict. Neither ever changes an exit code because of it.
- `checks/check_updates.py` and `checks/anchor_status.py` read a `Version: X.Y.Z-beta.N` stamp; a beta ranks below its own version and above the one before.
- New `STATUS` and `BUILD` files: the beta's status line and what is not yet shown, and the build id an incident carries.
- `SECURITY.md` 1.4 names what `anchor_incident.py` reads and writes, and the `.github` folder.
- `checks/scrub_check.py` closes gaps a red-team pass found: a denylisted e-mail or ID in capitals, a name joined to another word at a capital letter, digits grouped like a phone or ID number, and a home folder path are now hits, and a file that is not UTF-8 text is a hit instead of being skipped without a word. The incident scrub in `anchor_incident.py` also fails closed on grouped digits, on text that was not UTF-8, and on words in any alphabet that Anchor never uses.
- `checks/self_test.py` runs 239 drills, up from 207 in the 1.4.0 build: 2 for the beta's place in the version order, 10 for the scrub gaps above, 2 for the build id (below), and 18 that take a planted failure through `anchor_incident.py` (every field written, the queue outside the tree, outside paths and quoted text hashed, a seeded name or memory sentence kept local only, a body edited after it passed refused at offer, a body that strays from the template failing, a declined incident counted on both status lines, only a real issue address on the repository accepted, and a joined name, grouped digits or text that is not UTF-8 kept local only).
- Re-cut on 2026-12-19: a scrub with a real denylist found four words in the tree that are also names on that list. The sample person page and its walkthrough block, two check scripts and some self-test drill strings now use other words; the scrub's name rules are unchanged. `anchor_proof.py check` now says `NOT A PROOF RUN` for a look by hand.
- `checks/scrub_check.py` sets the tree's own build id, as written in `BUILD` at the cut, aside from its pattern rules: the id is hex and can hold 8 digits in a row. The same digits anywhere else are still a hit, and the denylist still reads the id.

## 1.4.0 build, not tagged

Status: in remediation. v1.4.0 is not tagged, and is not called a remediation product, until the reference live tree completes its full 7-day proof streak under the shipped tooling. Until then its status is "in remediation".

One track that takes any memory folder, new or old, from as it is to a 7-day proof, and a way for an installed tree to learn that a newer release is tagged. Every number and verdict in the track is filed by reference, so the record cannot drift from the checks it cites.

- New `12-REMEDIATION.md` 1.0: the remediation track, step by step, for every folder. The build runs its every step on three sample folders and diffs its steps against that scripted run; any difference fails. `02-INSTALL.md` 1.3 routes every install into it (Stage 0 and Stage 1 first, every time), with no separate path for a clean folder, and adds the update steps. `00-START-HERE.md` names it.
- New `samples/remediation/` (clean, mildly-dirty, bloated): three synthetic memory folders to rehearse the track on a copy before you run it on your own memory.
- New `checks/anchor_snapshot.py` (Stage 0): a full off-tree copy of the memory folder with a sha256 manifest, and a restore drill that must pass. Every later stage refuses without it.
- New `checks/anchor_diagnose.py` and `checks/anchor_findings.py` (Stage 1): one immutable, versioned findings list per run, each finding with its id, checker version, tree and memory hashes, location, class and provenance state; `anchor_status.py --report-only` prints an inventory from that one list and writes nothing.
- New `checks/anchor_track.py` (Stages 2 to 5): the mode you choose (Automated or Gated), triage decisions and the cutoff written once, then seven passes in a fixed order, each gated by exactly one check against a stated tree and memory hash: index budget, orphan files, the status file, status in durable files, one home, rule cards, provenance. It never writes into the memory folder; the repairs are yours. Legacy lines are labeled, never excused. `prep` runs the fixed sequence before every proof day: guard carry, re-hash, check.
- New `checks/anchor_proof.py` (Stage 5): the daily proof. Each day files two verdicts that are never merged: ANCHOR, on the agent's own lines, which the streak counts, and PLATFORM RENDER, on the rendered files named at setup, listed every day and never excused. A warning day (the index at 90% or more of its cap) is a failed day. The streak shows in the output and the record; guard carry events are listed as attributed inputs, so a reset caused by a platform writer reads as that. Only `day`, run by the daily job, files a proof day; a day under the fixture clock is marked as a test and never counts. One logic for every folder: the record reads "installation proof" when Stage 1 found nothing and "in remediation" otherwise, and nothing else differs.
- New memory checks, each a pass gate: `checks/check_index_budget.py`, `checks/check_orphans.py`, `checks/check_rule_cards.py`, `checks/check_status_in_durable.py`. `anchor_status.py --memory` runs them too.
- New `checks/check_disjoint.py`: proves each fact in the remediation files has one home, and that every reference line's file still has the hash it names.
- New `templates/`: the remediation record, legacy manifest, provenance config and inventory report.
- New `checks/check_updates.py`: when you run it, lists the release tags of the one public repository named in the script and says CURRENT, UPDATE AVAILABLE or UNREACHABLE. It installs nothing, downloads no file, and can be turned off; `anchor_status.py` only reads its last result and never opens a connection. `SECURITY.md` 1.3 says exactly what it does.
- `checks/scrub_check.py` skips any folder named `.git`, so a working checkout and an exported copy scrub the same; `06-FINDINGS-AND-REBUILDS.md` says so.
- `checks/self_test.py` runs 207 drills, up from 43 in 1.3.0: two for the `.git` skip and the rest for the new scripts, among them 11 that take a small memory folder through three proof days under the fixture clock (the split verdict, the warning-day reset, read-only `check` and `status`, and only the setup's daily job filing a day).
- `SECURITY.md` 1.3 names what every new script reads, writes and runs.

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
