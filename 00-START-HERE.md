# Start Here

Version: 1.1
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
9. `09-FAILURE-LOG.md` defines the failure log rule.
10. `RETIRED-INDEX.md` names files that no longer govern.
11. `README.md` is the repository front page. It points here and is not an entry point.
12. `CHANGELOG.md` records what changed in each release.

## Start rule

Do not start from an old copy, a stray note, or a file that is not named here. If a document is not named here, it is not part of the current tree.

After install, run the self-test, then file the first check-in in the local place named by the install guide. The check scripts live in the `checks` folder. The small sample tree lives in the `sample_data` folder and is there so the self-test can prove the shape before real work starts. The `benchmark` folder holds a frozen set of test cases and the real scores the checks earn against them. One command, `checks/anchor_status.py`, runs every check and prints a pass or fail line for each.
