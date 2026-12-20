# Install

Version: 1.4
Status: CURRENT

This is the one install guide for the current tree. Older install guides do not govern; the retired index names them.

There is one track for every memory folder, new or old. Installing ends by taking your memory folder through `12-REMEDIATION.md`: a snapshot you have proven you can restore (Stage 0) and a diagnosis (Stage 1) first, every time. What Stage 1 finds decides how much the later stages have to do; nothing you say about the folder does. A new, clean folder goes through the same stages, finds nothing to fix, and ends in its 7-day installation proof.

## Steps

1. Put this tree in a local folder that the agent can read and write.
2. Read `00-START-HERE.md` first.
3. Create the local memory files described in `01-MEMORY-SYSTEM.md`: an index, topic files, and a live status file. If you already have a memory folder, keep it as it is; the next steps check it before anything changes.
4. Choose one local check-in place and write that choice in the local setup note. Use role words and local placeholders in shared examples. Do not copy a path, address, or identifier from another setup.
5. Run the self-test from the tree root:

   `python3 checks/self_test.py sample_data`

6. Read the printed verdict. If the verdict is not a pass, stop and fix the setup before any real work.
7. File the first check-in with `05-FIRST-CHECK-IN-TEMPLATE.md`. It stays local.
8. Copy `checks/scrub_denylist.example.json` to a private config file outside the tree and fill it in, as `README.md` and `SECURITY.md` describe.
9. If your memory platform runs jobs that rewrite your topic files, set up the guard as `11-PLATFORM-JOBS-AND-STAMPS.md` describes: an hourly snapshot, and a carry just before the daily stamp check. Set it up before Stage 0, so Stage 0 can record its baseline.
10. Start the remediation record and take your memory folder through Stage 0 (snapshot and restore drill) and Stage 1 (diagnose) in `12-REMEDIATION.md`, then follow it through the stages Stage 1's findings call for, to the 7-day proof in Stage 5. During Stage 5 the daily job is `checks/anchor_proof.py day`, as `12-REMEDIATION.md` describes.
11. Schedule the daily memory checks on your own memory folder:

   `python3 checks/anchor_status.py . --denylist <your private config> --memory <your memory folder>`

   If you keep a startup list (`08-STARTUP-CAP-AND-KEEP.md`), add `--startup <your startup list>` so the same run checks that every protected rule is in it. Keep that list outside the memory folder the checks scan (a `.txt` file beside your private config, say): inside it, the one-home check would read each protected rule twice. A memory check that fails prints its own FAIL lines under its verdict.

12. Make every scheduled job end with `checks/log_run.py`, list the jobs in a jobs file, and schedule `checks/check_runs.py` from a different scheduler, as `09-FAILURE-LOG.md` describes.
13. Set up an off-machine copy and a restore drill as `10-BACKUP-AND-RESTORE.md` describes.
14. Run the entry, stamp, and scrub checks named in `06-FINDINGS-AND-REBUILDS.md` before the tree is shared.
15. When you choose, check whether a newer release is tagged:

   `python3 checks/check_updates.py . --denylist <your private config>`

   It lists the public repository's release tags and nothing else, never installs anything, and can be turned off; `SECURITY.md` says exactly what it does. If it says UPDATE AVAILABLE, follow "Updating an installed tree" below.

## Install rule

A failed check is a stop sign, not a note for later. Fix the cause, rerun the check, and keep the new output with the install record.

## Updating an installed tree

`check_updates.py` only tells you that a newer release is tagged. Nothing is
downloaded or installed until you follow these steps, and your old tree stays
where it is until the new one has passed its checks.

### 0. Before you start: is a remediation open?

If you have a remediation record that has not finished Stage 5, the update
voids its verdicts: every Stage 4 verdict and proof-input row names the tree
it was checked on, and `anchor_track.py` pins the guard by its hash. Choose
one:

- finish the remediation on the tree you have, then update; or
- update now, and start a new remediation record at Stage 1 on the new tree.
  The old record stays as history; nothing in it is carried over.

`check_updates.py` does not look at records, so it cannot remind you of this.

### 1. Set the names

Set these once, in the shell you use for every step below. `OLD` is your
installed tree, `DENY` your private denylist config, `MEM` your memory folder.
`TAG` is the tag the check named.

```sh
REPO=https://github.com/wexxwuther/anchor-muse-memory.git
OLD="$HOME/anchor"
DENY="$HOME/anchor-private/denylist.json"
MEM="$HOME/memory"
TAG=v1.4.0
WORK="$(dirname "$OLD")/anchor-update-$TAG"
NEW="$(dirname "$OLD")/anchor-${TAG#v}"
```

### 2. Check the result again

```sh
python3 "$OLD/checks/check_updates.py" "$OLD" --denylist "$DENY"
```

It must say UPDATE AVAILABLE and name `$TAG`. If it says anything else, stop.

### 3. Fetch the tag and confirm its commit

```sh
git clone --quiet --no-checkout -- "$REPO" "$WORK"
GOT="$(git -C "$WORK" rev-parse "refs/tags/$TAG^{commit}")"
WANT="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["commit"])' "$(dirname "$DENY")/anchor-update-state.json")"
test "$GOT" = "$WANT" || { echo "STOP: $TAG is commit $GOT, but the check reported $WANT"; exit 1; }
```

Coming from 1.3.0, which has no `check_updates.py`: skip step 2, and in
place of the block above run this one. It asks the repository for the tag's
commit a second time, so it catches a tag that moves between the two asks,
but it cannot do better than the repository's word.

```sh
git clone --quiet --no-checkout -- "$REPO" "$WORK"
GOT="$(git -C "$WORK" rev-parse "refs/tags/$TAG^{commit}")"
WANT="$(git ls-remote --tags -- "$REPO" "refs/tags/$TAG^{}" | cut -f1)"
test -n "$WANT" || WANT="$(git ls-remote --tags -- "$REPO" "refs/tags/$TAG" | cut -f1)"
test "$GOT" = "$WANT" || { echo "STOP: $TAG is commit $GOT, but the repository now says $WANT"; exit 1; }
```

If the commits differ, the tag moved after the check ran. Stop, keep your old
tree, and report it: Anchor's tags are not signed, so a moved tag is a reason
to ask, not to install.

### 4. Export it beside the old tree

```sh
test ! -e "$NEW" || { echo "STOP: $NEW already exists"; exit 1; }
mkdir "$NEW"
git -C "$WORK" archive "$GOT" | tar -x -C "$NEW"
```

The export has no `.git` folder. Your old tree is not touched.

### 5. Run the new tree's checks against your own files

```sh
python3 "$NEW/checks/self_test.py" "$NEW/sample_data"
python3 "$NEW/checks/anchor_status.py" "$NEW" --denylist "$DENY" --memory "$MEM"
```

Both must end PASS, as they do on your old tree. `anchor_status.py` will show
`update check: NOT RUN since <date> (the tree's version changed ...)` for the
new tree; that is expected until step 7. If either check fails where your old
tree passed, stop: keep using the old tree and report what failed.

### 6. Swap, keeping the old tree

```sh
mv "$OLD" "$OLD.previous-$(date -u +%Y%m%d)"
mv "$NEW" "$OLD"
rm -rf "$WORK"
```

The old tree stays as `$OLD.previous-<date>` until you remove it yourself.

### 7. Confirm

```sh
python3 "$OLD/checks/check_updates.py" "$OLD" --denylist "$DENY"
```

It must now say CURRENT. Then read the new tree's CHANGELOG for what changed.
