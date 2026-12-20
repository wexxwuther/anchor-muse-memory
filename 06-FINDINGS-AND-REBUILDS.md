# Findings and Rebuilds

Version: 1.1
Status: CURRENT

A finding is a lesson with evidence. A rebuild is how a set of findings changes the system in one planned version.

## Collect findings

When work exposes a defect, record the finding with the evidence that proves it. Sort each finding into one of two layers:

- Portable: a generic lesson or mechanism that can help any user.
- Local: a fact about one user, one place, or one job. Local facts stay local.

Only the portable lesson may move into a shared tree. The local evidence stays behind.

## Batch the change

Do not drip findings into the live system one note at a time. Collect them, decide the set, and land the change as one version bump. Keep the prior version in the retired index when it no longer governs.

## Do not move files that are read by path

Before moving, renaming, or archiving a file, search for every place that names it by path: memory files, checks, scheduled jobs, receipts. A tidy folder layout can silently break every check that reads the old path. If a move breaks a reader, revert the move first, then plan it again with the readers updated in the same pass.

## Prove before release

A rebuild is not ready because it reads well. Run the checks, test the drills, and prove the new shape in live use. Before a tree is shared, all four checks must pass:

- Entry check: one entry point, and every document reached from it.
- Self-test: the shipped sample tree passes, and every check passes its drills in both directions.
- Stamp check: every document carries a version and a status.
- Scrub check: no private name, address, claim value, local path, or ID-shaped token remains.

The scrub check skips any folder named `.git`, so a working checkout and an exported copy of the same tree scrub the same. That also means it does not read old commits or commit author names; review those by hand before a public push, because history ships with the repository.

If a check fails, the release stops. Fix the tree, not the check, and rerun all checks on the fixed tree.
