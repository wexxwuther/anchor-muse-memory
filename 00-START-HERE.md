# Start Here

Version: 1.6
Status: CURRENT

This is the sole entry point for the memory system. Read this file first. Every current document in this tree is named below, and each one is reached from here.

## Read in order

1. `01-MEMORY-SYSTEM.md` explains the memory layout.
2. `02-INSTALL.md` is the one install guide.
3. `03-RECEIPT-GATE.md` defines proof for a claim.
4. `04-GOTCHAS-AND-LEARNING-LOOP.md` defines the learning loop.
5. `05-FIRST-CHECK-IN-TEMPLATE.md` is the local first check-in.
6. `06-FINDINGS-AND-REBUILDS.md` defines findings and rebuilds.
7. `07-PRIVATE-TAGS.md` defines the private tag rule and its filter.
8. `08-STARTUP-CAP-AND-KEEP.md` defines the startup cap and keep markers.
9. `09-FAILURE-LOG.md` defines the failure log rule, failure reports for the closed beta, closing failures, and the run history check.
10. `10-BACKUP-AND-RESTORE.md` defines when a backup counts.
11. `11-PLATFORM-JOBS-AND-STAMPS.md` defines how to keep stamps when platform jobs rewrite topic files, and the guard that does it.
12. `12-REMEDIATION.md` takes any memory folder, new or messy, from as it is to a 7-day proof: snapshot, diagnosis, seven passes, then the proof days.
13. `RETIRED-INDEX.md` names files that no longer govern.
14. `README.md` is the repository front page. It points here and is not an entry point.
15. `CHANGELOG.md` records what changed in each release.
16. `SECURITY.md` says what each script reads, writes and runs.

## Check what you received

This closed beta reaches you as three files side by side: the tarball, `anchor-v1.4.0-beta.N.MANIFEST.sha256` and `BETA-SHA256.txt`. The manifest is not inside the tarball, because a file cannot list its own sha256. In the folder that holds all three, before you unpack:

```text
sha256sum -c BETA-SHA256.txt
```

Both files must say OK (it also warns that one line is improperly formatted: that is the build line, and it is expected). Then unpack and check every file of the tree:

```text
tar xzf anchor-v1.4.0-beta.N.tar.gz
sha256sum --strict -c anchor-v1.4.0-beta.N.MANIFEST.sha256
```

Every line must end in OK, and the tree's `BUILD` file must name the build in `BETA-SHA256.txt`. A beta is never a git tag: whatever tags the public repository holds, they are not this beta.

Once you start a remediation, the Stage 0 snapshot (`12-REMEDIATION.md`) is your other check: its manifest and restore drill prove your memory folder can be put back as it was.

## Start rule

This tree is the closed beta v1.4.0-beta.2. The file `STATUS` beside this one says, plainly, what is not yet shown; read it before you rely on the tree. If any Anchor check fails, crashes or refuses while you install, remediate or run the proof, write the incident first, before any retry or repair, with `checks/anchor_incident.py`, as `09-FAILURE-LOG.md` says; filing it is a separate step that needs your user's yes.

Triage decisions lock when triage completes; to correct one, start a new record on the same Stage 0 snapshot (`12-REMEDIATION.md`, Stage 2). Do not start from an old copy, a stray note, or a file that is not named here. If a document is not named here, it is not part of the current tree.

After install, run the self-test, then file the first check-in in the local place named by the install guide. The check scripts live in the `checks` folder. The small sample tree lives in the `sample_data` folder and is there so the self-test can prove the shape before real work starts. The `benchmark` folder holds a frozen set of test cases and the real scores the checks earn against them. One command, `checks/anchor_status.py`, runs every release check and prints a pass or fail line for each. Give it `--memory <your memory folder>` and it also runs the live memory checks (status file, standing numbers, one home) on your own memory; without that option those lines say NOT RUN. The run history check, `checks/check_runs.py`, runs on its own schedule, as `09-FAILURE-LOG.md` describes. If a platform job rewrites your topic files, the guard, `checks/anchor_guard.py`, runs on its own schedule too, as `11-PLATFORM-JOBS-AND-STAMPS.md` describes. The install guide routes every memory folder into `12-REMEDIATION.md`, whose last stage is a daily job, `checks/anchor_proof.py day`, that files one proof day at a time; the `samples/remediation` folder holds three synthetic memory folders to rehearse it on, on a copy. `checks/check_updates.py` says whether a newer release is tagged, when you run it; it never installs anything.
