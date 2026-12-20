#!/usr/bin/env python3
"""One status command for the whole tree. Runs every check and
prints one PASS or FAIL line per check, then an aggregate verdict.
With --memory <dir>, it also runs the live memory checks on your own memory
folder: check_now.py on <dir>/NOW.md, check_provenance.py and
check_one_home.py on every .md file under <dir>, check_index_budget.py on
<dir>/MEMORY.md, and check_rule_cards.py, check_orphans.py and
check_status_in_durable.py on <dir>. Without --memory those lines print
NOT RUN, and the verdict says so. --today YYYY-MM-DD is passed to
check_now.py only. Under each memory check that fails it prints that check's
own FAIL lines (the first 10, then how many more), so a scheduled run shows
which line failed. With --startup <startup list> (and --memory) it also runs
check_startup_cap.py on that list against <dir>/MEMORY.md as
"memory_startup"; without it that line prints NOT RUN and changes nothing.
With --report-only it prints, instead, an inventory and the findings list
(JSON) that anchor_diagnose.diagnose() built from the same check runs. The
flag changes only what is printed: the same checks run with the same
arguments, nothing is written, and the exit code is the same as without it.
--guard-config ABS_PATH (report-only) adds anchor_guard's dry-run verdicts:
an AMBIGUOUS line is reported as ambiguous with every candidate it names.
Every run without --report-only also prints one "update check:" line, read
from the update check's state file beside your denylist config
(anchor-update-state.json, written only by check_updates.py). It never runs
the update check, never runs git and never opens a connection, and the line
never changes the exit code. Missing or more than a day old: NOT RUN, with
the date it last ran. Turned off in anchor-update.json: OFF (your setting).
Only UPDATE AVAILABLE on a fresh result prints the offer. --today also sets
the day the result's age is measured against (default: today, UTC).
A tree that carries a STATUS file (a closed beta) also prints that file's
first line first, as "version: ...". Right after the update line comes one
"incidents:" line, read from the local incident queue beside your denylist
config (incidents/, written only by anchor_incident.py): how many failure
reports are not yet filed, how many of those can be filed and how many are
kept local only. It reads only, files nothing, and never changes the exit
code (09-FAILURE-LOG.md).
Usage: anchor_status.py <tree> --denylist <config.json> [--memory <dir>]
                        [--startup <startup list>] [--today YYYY-MM-DD]
                        [--report-only [--guard-config ABS_PATH]]"""
import json, re, sys
sys.dont_write_bytecode = True
from datetime import date, datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anchor_diagnose import diagnose, inventory, run_check

UPDATE_STATE = "anchor-update-state.json"
UPDATE_SETTING = "anchor-update.json"


def update_line(tree, denylist, today):
    """The one update-check line. Reads two small files beside the denylist config and the tree's README;
    runs nothing and contacts nothing."""
    if denylist is None:
        return "update check: NOT RUN (no --denylist given; the update check's state lives beside it)"
    folder = Path(denylist).resolve().parent
    setting = folder / UPDATE_SETTING
    if setting.exists():
        try:
            cfg = json.loads(setting.read_text())
        except (OSError, ValueError):
            cfg = None
        if cfg == {"update_check": "off"}:
            return "update check: OFF (your setting)"
        if cfg != {"update_check": "on"}:
            return f"update check: NOT RUN ({UPDATE_SETTING} is not a valid setting; run check_updates.py to see why)"
    try:
        st = json.loads((folder / UPDATE_STATE).read_text())
    except FileNotFoundError:
        return "update check: NOT RUN (never run; run check_updates.py)"
    except (OSError, ValueError):
        st = None
    try:
        when = date.fromisoformat(st["date"])
        v = st["verdict"]
        detail = st.get("detail", "")
    except (TypeError, KeyError, ValueError):
        return f"update check: NOT RUN ({UPDATE_STATE} is unreadable; run check_updates.py)"
    if (today - when).days > 1 or (today - when).days < 0:
        return f"update check: NOT RUN since {when.isoformat()} (last result: {v}; run check_updates.py)"
    readme = Path(tree) / "README.md"
    m = re.search(r"^Version:\s*(\d+\.\d+\.\d+(?:-beta\.[1-9]\d*)?)\s*$", readme.read_text(errors="ignore"), re.M) if readme.is_file() else None
    if st.get("installed") and (m is None or m.group(1) != st.get("installed")):
        return (f"update check: NOT RUN since {when.isoformat()} (the tree's version changed since that check; "
                f"run check_updates.py)")
    if v == "UPDATE AVAILABLE":
        return (f"update check: UPDATE AVAILABLE ({detail}; checked {when.isoformat()}). Offered, not installed: "
                f"update only when you choose to.")
    if v in ("CURRENT", "UNREACHABLE", "FAIL"):
        return f"update check: {v} ({detail}; checked {when.isoformat()})"
    return f"update check: NOT RUN ({UPDATE_STATE} holds no known verdict; run check_updates.py)"


def incidents_line(denylist):
    """Unfiled incidents from the local queue beside the denylist config (09-FAILURE-LOG.md). Reads only;
    never files, never opens a connection, never changes the exit code."""
    try:
        from anchor_incident import status_line
    except Exception as e:
        return f"incidents: NOT RUN (anchor_incident.py could not be loaded: {e.__class__.__name__})"
    return status_line(denylist)


def main():
    args = sys.argv[1:]
    tree = Path(args[0])
    denylist = None
    if "--denylist" in args:
        denylist = args[args.index("--denylist") + 1]
    memory = None
    if "--memory" in args:
        memory = Path(args[args.index("--memory") + 1])
    today = args[args.index("--today") + 1] if "--today" in args else None
    report_only = "--report-only" in args
    guard = args[args.index("--guard-config") + 1] if "--guard-config" in args else None
    if guard is not None and not report_only:
        print("anchor_status: FAIL (--guard-config is for --report-only)")
        return 2
    outputs = {}
    doc, order = diagnose(tree, denylist, memory, guard, today, outputs)
    startup = args[args.index("--startup") + 1] if "--startup" in args and args.index("--startup") + 1 < len(args) \
        else None
    if startup is not None and memory is not None and not report_only:
        # run the same way diagnose() runs every other check, through anchor_diagnose.run_check: this file
        # imports no process module itself (V140-U1 R1)
        rc_s, out_s = run_check([sys.executable, "-B", str(Path(tree) / "checks" / "check_startup_cap.py"),
                                 startup, "--source", str(memory / "MEMORY.md")])
        order = list(order) + [("memory_startup", rc_s == 0)]
        outputs["memory_startup"] = out_s
    ok_all = all(ok for _label, ok in order)
    if report_only:
        print(inventory(doc))
        if memory is None:
            print("memory checks: NOT RUN (give --memory <your memory folder>)")
        print("FINDINGS LIST:")
        print(json.dumps(doc, indent=1, sort_keys=True))
        print("anchor_status: " + ("PASS" if ok_all else "FAIL") + " (report only)")
        return 0 if ok_all else 1
    status_file = tree / "STATUS"
    if status_file.is_file():
        first = status_file.read_text(errors="replace").split("\n", 1)[0].strip()
        print(f"version: {first}")
    if memory is None:
        for label in ("memory_now", "memory_provenance", "memory_one_home", "memory_index_budget",
                      "memory_rule_cards", "memory_orphans", "memory_status_in_durable"):
            print(f"{label}: NOT RUN (give --memory <your memory folder>)")
    for label, ok in order:
        print(f"{label}: {'PASS' if ok else 'FAIL'}")
        if not ok and label.startswith("memory_"):
            bad = [l.rstrip() for l in outputs.get(label, "").splitlines()
                   if l.startswith(("  FAIL ", "  - ", "COULD NOT RUN", "ERROR"))]
            for l in bad[:10]:
                print(f"  {l.strip()}")
            if len(bad) > 10:
                print(f"  ... and {len(bad) - 10} more")
    if memory is not None and startup is None:
        print("memory_startup: NOT RUN (give --startup <your startup list>)")
    verdict = "PASS" if ok_all else "FAIL"
    if memory is None:
        verdict += " (release checks only; memory checks NOT RUN)"
    day = date.fromisoformat(today) if today else datetime.now(timezone.utc).date()
    print(update_line(tree, denylist, day))
    print(incidents_line(denylist))
    print("anchor_status: " + verdict)
    print("LIMITATIONS: aggregates the other checks and inherits every limitation they name; it adds no detection of its own.")
    return 0 if ok_all else 1

if __name__ == "__main__":
    sys.exit(main())
