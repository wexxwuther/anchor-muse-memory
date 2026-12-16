# Platform Jobs and Write-Time Stamps

Version: 1.0
Status: CURRENT

Some memory platforms run jobs of their own that rewrite your topic files: a curation job that shortens a file once it grows past a size, an upkeep job that folds new notes in. You may not be able to turn them off. A rewrite can keep a standing number and drop the date or build mark that made the line pass `checks/check_provenance.py`. The stamp check then fails a line the agent never touched. This document says how to keep those stamps, and how to keep the verdict honest while you do.

## Two kinds of line, two verdicts

Keep the lines your agent writes apart from lines a platform builds for display from stored records (for example a people page rendered from a contact store).

- The agent's own lines gate the release and any memory proof. A bare number there is a failure, whoever rewrote the file.
- Rendered lines get a verdict of their own. List them on every run and count them. Never excuse them and never fold them into a pass. Fix them where the record they are rendered from is stored, not on the page.

A line in one of the agent's own topic files stays an agent line even when a platform job rewrote it.

## The guard

`checks/anchor_guard.py` keeps the agent's write-time stamps on topic files that platform jobs rewrite. It works only on the topic files its config names.

- `snapshot`, run hourly, copies the topic files into a dated snapshot folder outside the memory folder, with a sha256 manifest, and says in counts how much changed since the last snapshot. A change the guard did not make is reported as PLATFORM WRITE DETECTED.
- `carry`, run daily just before the stamp check, finds each line the stamp check flags and looks for the stamped line it came from in the snapshots of the window. The old line must be gone, must not be SUPERSEDED, and must match on four rules: every number on the new line is on the old one, every ISO date is on the old one, enough words overlap (`min_overlap`, default 0.6), and every name (capitalized word) is on the old one. The stamp carried is exactly what made the old line pass: its build mark, else its newest date. Without `--apply` nothing is written. With `--apply` the stamp is added as ` [carried <stamp>]`, each file is written only if it did not change while the guard read it, every carry is logged, and the stamp check runs again.
- `explain page:<ref>:<line>` says, for one flagged line, why it carries, merges or does not: each candidate's snapshot, file, stamp kind, word overlap, and whether its numbers match. It never prints text or stamp values.
- `seed` imports a copy of a topic file taken before a known rewrite as a snapshot.

When two or three old lines each match and their stamps differ, the line is AMBIGUOUS and left alone, unless `merge_different_stamps` is true and every candidate's word overlap is at least `merge_overlap` (default 0.75). Then every stamp is kept, oldest first, and the stamp check's age rule reads the newest. Turn merge on only after `explain` shows the candidates are rewrites of one fact.

The guard never invents a stamp, never stamps a line that was already there when the window opened, and never prints a memory line's text or a page path: files appear as keyed refs made from `ref_salt`.

## Setting it up

1. Copy `checks/anchor_guard.example.json` to a private place outside the tree and outside your memory folder. Fill in absolute paths and a long random `ref_salt`. The guard refuses the example salt.
2. Run `python3 checks/anchor_guard.py --config <abs path> snapshot` once by hand, then schedule it hourly.
3. In the daily job, run `carry --apply` just before the stamp check, save its output with the day's other results, and end the job with `checks/log_run.py` as `09-FAILURE-LOG.md` says.
4. The self-test drills the guard on a throwaway folder: a stamp put back, a dry run that writes nothing, a changed number that is never given an old stamp, and a missing config that fails loudly.

## Lines the guard cannot carry

A line with no match keeps failing. That is correct: nobody can show where its number came from. Read the number again from its source and stamp it with a receipt (`03-RECEIPT-GATE.md`), or remove the line. Do not copy a stamp onto it by hand.

## Keep topic files small

A curation job that fires on size will keep rewriting a file that stays big. Keep each topic file well under the size that triggers your platform's job, if you can learn it. One deployment saw rewrites only on files over about 40,000 characters; that limit was inferred from the files it touched, not confirmed by the platform.

## Limits

The guard puts back a stamp only when an old stamped line matches. It cannot tell whether that old stamp is still true, it cannot stop a platform job from rewriting the file again, and it needs a snapshot from before the rewrite. It uses Unix file locking, so it runs on Linux and macOS, not Windows.
