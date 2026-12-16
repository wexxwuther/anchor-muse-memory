# Install

Version: 1.2
Status: CURRENT

This is the one install guide for the current tree. Older install guides do not govern; the retired index names them.

## Steps

1. Put this tree in a local folder that the agent can read and write.
2. Read `00-START-HERE.md` first.
3. Create the local memory files described in `01-MEMORY-SYSTEM.md`: an index, topic files, and a live status file.
4. Choose one local check-in place and write that choice in the local setup note. Use role words and local placeholders in shared examples. Do not copy a path, address, or identifier from another setup.
5. Run the self-test from the tree root:

   `python3 checks/self_test.py sample_data`

6. Read the printed verdict. If the verdict is not a pass, stop and fix the setup before any real work.
7. File the first check-in with `05-FIRST-CHECK-IN-TEMPLATE.md`. It stays local.
8. Schedule the daily memory checks on your own memory folder:

   `python3 checks/anchor_status.py . --denylist <your private config> --memory <your memory folder>`

9. Make every scheduled job end with `checks/log_run.py`, list the jobs in a jobs file, and schedule `checks/check_runs.py` from a different scheduler, as `09-FAILURE-LOG.md` describes.
10. Set up an off-machine copy and a restore drill as `10-BACKUP-AND-RESTORE.md` describes.
11. If your memory platform runs jobs that rewrite your topic files, set up the guard as `11-PLATFORM-JOBS-AND-STAMPS.md` describes: an hourly snapshot, and a carry just before the daily stamp check.
12. Run the entry, stamp, and scrub checks named in `06-FINDINGS-AND-REBUILDS.md` before the tree is shared.

## Install rule

A failed check is a stop sign, not a note for later. Fix the cause, rerun the check, and keep the new output with the install record.
