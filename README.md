v1.4.0-beta.2, IN REMEDIATION. Not a proven release. Reference proof streak at cut: 1 of 7 days (2026-12-19).

# Anchor

Version: 1.4.0-beta.2
Status: IN REMEDIATION (closed beta; see Beta status below)

**Memory system for Muse agents.** Anchor gives a Muse agent a persistent, long-term memory built to stay accurate as work piles up: one entry point, capped startup context, protected rules that cannot silently drop, a receipt gate that demands proof before anything counts as done, and checks that fail loud instead of drifting quiet.

If you are installing Anchor, do not start here. Start at `00-START-HERE.md`, the sole entry point, and follow `02-INSTALL.md`. This README is the front page for people finding the project; the system itself begins in the entry doc.

## Beta status

This tree is v1.4.0-beta.2, a closed beta handed to named testers as a tarball with its sha256. It is not tagged and is not on the repository. v1.4.0 is not tagged, and is not called a remediation product, until the reference live tree completes its full 7-day proof streak under the shipped tooling. Until then its status is "in remediation". The newest tagged version is 1.3.0.

Reference proof streak at cut: 1 of 7 days (2026-12-19). The file `STATUS` beside this README lists, plainly, what is not yet shown. If an Anchor check fails for you, write the incident before you retry anything, as `09-FAILURE-LOG.md` says.

## Why it exists

Agent memory fails in predictable ways. Notes pile up until startup context bloats and the important rules fall out. A fact gets corrected in one place and stays wrong in three others. An agent reports work as done that never landed. A document goes stale and keeps getting quoted as current. Anchor is a set of small, mechanical defenses against each of those failures, built and tested as working code, not advice:

- **Single entry point.** One start-here document names every current document. Anything not named there is not part of the system, so an agent never boots from a stray note or an old copy.
- **Startup cap with keep markers.** What loads at startup is capped. Lines marked as protected (rules, standing decisions) must survive every rewrite; the checker fails loud when one drops, including under subheadings.
- **Receipt gate.** A claim counts only with proof attached: a readback, a hash, a listing. "Done" without a receipt is treated as not done. `checks/check_receipts.py` enforces it on claims marked DONE.
- **Standing numbers carry provenance.** A stored count or amount carries the date it was read, a build mark, or a SUPERSEDED tombstone. `checks/check_provenance.py` fails on bare numbers and, if asked, on numbers too old to repeat as current.
- **One home per rule and fact.** `checks/check_one_home.py` fails on a rule copied word for word and on a keyed fact with two live values.
- **Live status that cannot rot quietly.** `checks/check_now.py` fails on a status item past its expiry date or closed without a recorded outcome.
- **Failure log.** Failures are written down the day they happen, in the open, where the next session can learn from them.
- **Watch the watchers.** Every scheduled job logs each run, and `checks/check_runs.py` names any job that missed, failed, or never ran, from run history rather than from the last report.
- **Gotchas and learning loop.** Every trap that bites once gets recorded with its fix, and each pass re-checks against the record before running again.
- **Stamps that survive platform rewrites.** Some memory platforms run their own jobs that rewrite topic files and drop the dates that made standing numbers pass. `checks/anchor_guard.py` snapshots the topic files and puts a dropped stamp back only when the old stamped line clearly matches; anything it cannot match keeps failing. See `11-PLATFORM-JOBS-AND-STAMPS.md`.
- **Release scrub.** Before anything is published, a scrub check scans for private values (names, addresses, ID-shaped tokens, long digit runs, digits grouped like a phone or ID number, home folder paths; a file that is not UTF-8 text is a hit, not a skip) and fails the release on any hit. The private list itself never ships.
- **Remediation with a 7-day proof.** `12-REMEDIATION.md` takes any memory folder, new or messy, through a snapshot, a diagnosis, seven repair passes and a 7-day proof, one track for every folder. `checks/anchor_proof.py` files each proof day with two verdicts it never merges: one on the agent's own lines, which the streak counts, and one on lines the platform renders, listed every day and never excused. A warning day resets the streak. `samples/remediation` holds three synthetic folders to rehearse on.
- **Update check.** `checks/check_updates.py` asks the public repository which release tags exist and says CURRENT, UPDATE AVAILABLE or UNREACHABLE. It installs nothing; you update only when you choose to, by the steps in `02-INSTALL.md`.
- **One status command.** `checks/anchor_status.py` runs the entry point, version stamp, self-test and release scrub checks and prints one pass or fail line for each. With `--memory <your memory folder>` it also runs the status file, provenance, one-home, index budget, rule card, orphan file and status-in-durable-file checks on your own memory. With `--report-only` it prints an inventory and a findings list instead, from the same check runs, and changes nothing. It does not run the startup cap check against your own memory files; run `checks/check_startup_cap.py` for that (see Quick start). In this closed beta it prints the `STATUS` line first, and after the update-check line an `incidents:` line that counts the failure reports not yet filed (`09-FAILURE-LOG.md`).

## Quick start

1. Read `00-START-HERE.md`.
2. Follow `02-INSTALL.md` to install the system into your agent's workspace.
3. Copy `checks/scrub_denylist.example.json` to a private config file outside the tree and replace every EXAMPLE value with your own private values (names, emails, IDs). The scrub check fails on purpose while any EXAMPLE placeholder remains. Never commit the filled file. If a last name on your list is also an ordinary word the tree uses, `SECURITY.md` says how to list it as a reviewed word.
4. Run `python3 checks/anchor_status.py <your-tree> --denylist <your-config> --memory <your-memory-folder>` and confirm every line passes.
5. Run `python3 checks/check_startup_cap.py <your-startup-list> --source <your-memory-file>` against your own memory files and confirm it passes.
6. File your first check-in using `05-FIRST-CHECK-IN-TEMPLATE.md`, locally, in your own workspace.

## What's inside

- `00-START-HERE.md` through `12-REMEDIATION.md`: the system documents, read in order from the entry doc.
- `RETIRED-INDEX.md`: files that no longer govern, kept so old references resolve to a clear "retired" instead of a silent 404.
- `checks/`: the check scripts (entry point, version stamps, startup cap and keep markers, private tag filter, failure log, release scrub, receipts, provenance, one home, live status, run history, index budget, rule cards, orphan files, status in durable files, self-test, the one-command status, and the report-only diagnose behind it), the Stage 0 snapshot (take, verify, restore drill, and the gate later stages run first), the versioned findings store and the one-home check for remediation files, the remediation track (`anchor_track.py`) and the 7-day proof (`anchor_proof.py`), the update check (`check_updates.py`), plus the stamp guard and its example config.
- `templates/`: blank remediation files (record, legacy manifest, provenance config) and the inventory report layout, each fact with exactly one home.
- `benchmark/`: a frozen set of test cases and the real scores the checks earn against them.
- `sample_data/`: a small sample tree so the self-test can prove the shape before real work starts.
- `samples/remediation/`: three synthetic memory folders (clean, mildly-dirty, bloated) to rehearse `12-REMEDIATION.md` on a copy.
- `SECURITY.md`: what each script reads, writes and runs.
- `CHANGELOG.md`: release history.

## Benchmark, stated honestly

As of 2026-12-20 the benchmark holds 22 cases and the 1.4.0-beta.2 checks score **22 of 22**, the same as 1.3.0; the remediation track, the proof, the update check, the failure reports and the render scope add no benchmark case and are drilled by the self-test instead (`python3 benchmark/run_benchmark.py <your-tree>`). The 1.1.2 checks scored 11 of 14 on the earlier set and 11 of 22 on this one. The new cases were written alongside the new checks, so a full score proves the checks work on those shapes, not that they catch every stale fact, contradiction, or missing receipt in real memory; `benchmark/RESULTS.md` names exactly what each covers. The score is published because a memory system that hides its own failures is the exact problem Anchor exists to solve.

## Limitations

Every check script prints its own LIMITATIONS line, and those lines are part of the output on purpose. Anchor verifies shape, stamps, references, caps, and known private-value patterns. It cannot judge whether a well-formed document is true; that judgment stays with the agent and its human. It has not yet been tested over weeks of real use.

## Changelog

See `CHANGELOG.md` for what changed in each release.

## License

MIT. See `LICENSE`.
