#!/usr/bin/env python3
"""Install self-test against a sample memory tree. Prints counts + PASS/FAIL.
Also runs the fixture drills shipped in checks/fixtures for every check
script, each in both directions (a clean case must pass, a broken case must
fail, a missing input must fail loudly), and fails if any drill's exit code
is not the expected one. Drills that need dates run with a fixed date, so the
self-test gives the same answer on any day.
Usage: self_test.py [sample_dir]  (default: ../sample_data next to this script)"""
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

CAP = 2000  # sample MEMORY.md char cap for this miniature tree

def main():
    base = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "sample_data"
    fails = []
    mem = base / "MEMORY.md"; now = base / "NOW.md"
    skill = base / "skills" / "sample-skill"
    sk = skill / "SKILL.md"; imp = skill / "IMPROVEMENTS.md"
    ci = base / "FIRST-CHECK-IN.md"
    for label, p in [("MEMORY.md", mem), ("NOW.md", now), ("skill SKILL.md", sk),
                     ("skill IMPROVEMENTS.md", imp), ("FIRST-CHECK-IN.md", ci)]:
        if not p.is_file(): fails.append(f"missing required file: {label}")
    mem_chars = len(mem.read_text(errors="ignore")) if mem.is_file() else 0
    budget_ok = 0 < mem_chars <= CAP
    if mem.is_file() and not budget_ok: fails.append(f"MEMORY.md budget: {mem_chars} chars vs cap {CAP}")
    now_items = exp_items = 0
    if now.is_file():
        items = [l for l in now.read_text(errors="ignore").splitlines() if l.strip().startswith("- ")]
        now_items = len(items); exp_items = sum(1 for l in items if "exp:" in l)
        if exp_items != now_items: fails.append(f"NOW.md: {now_items - exp_items} item(s) missing exp:")
    gotchas = imp.is_file() and "gotchas" in imp.read_text(errors="ignore").lower()
    if imp.is_file() and not gotchas: fails.append("IMPROVEMENTS.md has no Gotchas section")
    backs = {"check-in location": False, "install file": False, "self-test result": False}
    if ci.is_file():
        t = ci.read_text(errors="ignore").lower()
        backs["check-in location"] = "repeat-back 1" in t and "check-in" in t
        backs["install file"] = "repeat-back 2" in t and "install" in t
        backs["self-test result"] = "repeat-back 3" in t and "self-test" in t
        for k, v in backs.items():
            if not v: fails.append(f"first check-in missing repeat-back: {k}")
    here = Path(__file__).resolve().parent
    cap_chk = here / "check_startup_cap.py"
    fx = here / "fixtures"
    drills = [
        ("within-cap list passes", fx / "startup_ok.txt", fx / "source_memory.md", 0),
        ("over-cap list fails on the cap", fx / "startup_over_cap.txt", fx / "source_memory.md", 1),
        ("dropped keep rule fails", fx / "startup_missing_keep.txt", fx / "source_memory.md", 1),
        ("housekeeping section is not protected", fx / "startup_housekeeping.txt", fx / "source_housekeeping.md", 0),
        ("protected subsection rules all present passes", fx / "startup_protected_ok.txt", fx / "source_protected_subsection.md", 0),
        ("dropped subsection rule fails", fx / "startup_protected_missing_sub.txt", fx / "source_protected_subsection.md", 1),
        ("no source fails loudly", fx / "startup_ok.txt", None, 2),
    ]
    drills_ok = 0
    for label, lst, src, want in drills:
        cmd = [sys.executable, str(cap_chk), str(lst)]
        if src is not None: cmd += ["--source", str(src)]
        got = subprocess.run(cmd, capture_output=True, text=True).returncode
        if got == want: drills_ok += 1
        else: fails.append(f"startup-cap drill '{label}': exit {got}, expected {want}")
    # Drills for the checks added in 1.2.0. Each row: label, argv, expected exit.
    py = sys.executable
    D = "2026-12-13"
    def c(name): return str(here / name)
    def f(name): return str(fx / name)
    more = [
        ("now: clean file passes", [c("check_now.py"), f("now_ok.md"), "--today", D], 0),
        ("now: expired open item fails", [c("check_now.py"), f("now_expired.md"), "--today", D], 1),
        ("now: closed with no outcome fails", [c("check_now.py"), f("now_closed_no_outcome.md"), "--today", D], 1),
        ("now: missing file fails loudly", [c("check_now.py"), f("no_such_now.md")], 2),
        ("provenance: dated, built, tombstoned pass", [c("check_provenance.py"), f("provenance_ok.md"), "--max-age-days", "30", "--today", D], 0),
        ("provenance: bare count fails", [c("check_provenance.py"), f("provenance_bare.md")], 1),
        ("provenance: old stamp fails as stale", [c("check_provenance.py"), f("provenance_stale.md"), "--max-age-days", "30", "--today", D], 1),
        ("provenance: no input fails loudly", [c("check_provenance.py")], 2),
        ("receipts: complete receipt passes", [c("check_receipts.py"), f("receipts_ok.md"), "--require-id"], 0),
        ("receipts: tag with no receipt fails", [c("check_receipts.py"), f("receipts_missing.md")], 1),
        ("receipts: receipt with no hash fails", [c("check_receipts.py"), f("receipts_incomplete.md")], 1),
        ("receipts: receipt for another build fails", [c("check_receipts.py"), f("receipts_wrong_build.md")], 1),
        ("receipts: no input fails loudly", [c("check_receipts.py")], 2),
        ("one home: clean file passes", [c("check_one_home.py"), f("one_home_ok.md")], 0),
        ("one home: copied rule fails", [c("check_one_home.py"), f("one_home_dup.md")], 1),
        ("one home: two live values fail", [c("check_one_home.py"), f("one_home_conflict.md")], 1),
        ("one home: no input fails loudly", [c("check_one_home.py")], 2),
        ("runs: fresh good runs pass", [c("check_runs.py"), "--history", f("runs_history_ok.log"), "--jobs", f("runs_jobs.txt"), "--now", D + "T12:00:00Z"], 0),
        ("runs: missed and failed jobs fail", [c("check_runs.py"), "--history", f("runs_history_missed.log"), "--jobs", f("runs_jobs.txt"), "--now", D + "T12:00:00Z"], 1),
        ("runs: no history fails loudly", [c("check_runs.py"), "--jobs", f("runs_jobs.txt")], 2),
    ]
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        # Receipt output drill: the output file must exist and match its hash.
        out = t / "out.txt"; out.write_text("sample output\n")
        h = hashlib.sha256(out.read_bytes()).hexdigest()
        (t / "good.md").write_text(f"- Built it. DONE [a] build=b1\nRECEIPT[a]: build=b1 cmd=make out=out.txt sha256={h}\n")
        (t / "bad.md").write_text("- Built it. DONE [a] build=b1\nRECEIPT[a]: build=b1 cmd=make out=out.txt sha256=0000\n")
        more.append(("receipts: output exists and hash matches", [c("check_receipts.py"), str(t / "good.md"), "--out-dir", td], 0))
        more.append(("receipts: hash mismatch fails", [c("check_receipts.py"), str(t / "bad.md"), "--out-dir", td], 1))
        # Scrub drills: a denylisted short name must not fire inside an
        # ordinary word, and must fire on the name itself in any case.
        cfg = t / "deny.json"; cfg.write_text(json.dumps({"names": ["Ann"]}))
        clean = t / "clean"; clean.mkdir(); (clean / "a.txt").write_text("Annual planning is on the list.\n")
        leak = t / "leak"; leak.mkdir(); (leak / "a.txt").write_text("Ask ann about it.\n")
        more.append(("scrub: name inside a word is not a hit", [c("scrub_check.py"), str(clean), "--denylist", str(cfg)], 0))
        more.append(("scrub: name in lower case is a hit", [c("scrub_check.py"), str(leak), "--denylist", str(cfg)], 1))
        # Reviewed ordinary words (added in 1.3.0): a name that is also an
        # ordinary word passes only in lower case, a capitalized copy is still
        # a hit, and the reviewed list may hold only names.
        cfg_ow = t / "deny_ow.json"; cfg_ow.write_text(json.dumps({"names": ["Ann", "Tree"], "names_ordinary_words": ["tree"]}))
        cfg_stray = t / "deny_stray.json"; cfg_stray.write_text(json.dumps({"names": ["Ann"], "names_ordinary_words": ["tree"]}))
        ow_lower = t / "ow_lower"; ow_lower.mkdir(); (ow_lower / "a.txt").write_text("A tree is a tree.\n")
        ow_cap = t / "ow_cap"; ow_cap.mkdir(); (ow_cap / "a.txt").write_text("A tree is a tree. Ask Tree about it.\n")
        more.append(("scrub: reviewed ordinary word in lower case passes", [c("scrub_check.py"), str(ow_lower), "--denylist", str(cfg_ow)], 0))
        more.append(("scrub: reviewed ordinary word not in lower case is a hit", [c("scrub_check.py"), str(ow_cap), "--denylist", str(cfg_ow)], 1))
        more.append(("scrub: reviewed word that is not a name fails", [c("scrub_check.py"), str(ow_lower), "--denylist", str(cfg_stray)], 1))
        runlog = t / "runs.log"
        more.append(("log_run: OK line written, exit 0", [c("log_run.py"), "--log", str(runlog), "--job", "drill-job", "--status", "OK"], 0))
        more.append(("log_run: FAIL line written, exit 1", [c("log_run.py"), "--log", str(runlog), "--job", "drill-job", "--status", "FAIL"], 1))
        for label, argv, want in more:
            got = subprocess.run([py] + argv, capture_output=True, text=True).returncode
            if got == want: drills_ok += 1
            else: fails.append(f"drill '{label}': exit {got}, expected {want}")
        # A scrub hit line must never print the denylisted value itself.
        r = subprocess.run([py, c("scrub_check.py"), str(leak), "--denylist", str(cfg)], capture_output=True, text=True)
        printed = (r.stdout + r.stderr).replace(str(leak), "")
        if r.returncode == 1 and not re.search(r"(?<![A-Za-z0-9])ann(?![A-Za-z0-9])", printed, re.IGNORECASE): drills_ok += 1
        else: fails.append("drill 'scrub: a hit line never prints the name': the name was printed or the exit code was wrong")
        extra_total = 1
        # anchor_guard drills (added in 1.3.0). They run in order on one
        # throwaway memory folder: snapshot a stamped topic file, let a
        # "platform job" drop the date, check that a dry run writes nothing,
        # that --apply puts the stamp back so the stamp check passes, and that
        # a rewrite which changed the number is never given an old stamp.
        g_mem = t / "guard_mem"; (g_mem / "topics").mkdir(parents=True)
        topic = g_mem / "topics" / "sample.md"
        topic.write_bytes((fx / "guard_topic_before.md").read_bytes())
        g_cfg = {"memory_dir": str(g_mem), "checks_dir": str(here), "ref_salt": "a sample salt for the self test only",
                 "snap_dir": str(t / "guard_snaps"), "log_dir": str(t / "guard_logs"),
                 "topic_globs": ["topics/*.md"]}
        g_json = t / "guard.json"; g_json.write_text(json.dumps(g_cfg))
        bad_json = t / "guard_example_salt.json"; bad_json.write_text(json.dumps(dict(g_cfg, ref_salt="CHANGE-ME")))
        guard = c("anchor_guard.py")
        steps = [
            ("guard: no config fails loudly", [guard, "snapshot"], 2),
            ("guard: example salt is refused", [guard, "--config", str(bad_json), "snapshot"], 2),
            ("guard: snapshot of a stamped topic file", [guard, "--config", str(g_json), "snapshot"], 0),
        ]
        guard_ok = 0
        for label, argv, want in steps:
            got = subprocess.run([py, "-I"] + argv, capture_output=True, text=True).returncode
            if got == want: guard_ok += 1
            else: fails.append(f"drill '{label}': exit {got}, expected {want}")
        topic.write_bytes((fx / "guard_topic_dropped.md").read_bytes())
        dropped = topic.read_bytes()
        r = subprocess.run([py, "-I", guard, "--config", str(g_json), "carry"], capture_output=True, text=True)
        if r.returncode == 1 and "CARRY=1" in r.stdout and topic.read_bytes() == dropped: guard_ok += 1
        else: fails.append(f"drill 'guard: dry run finds the carry and writes nothing': exit {r.returncode}")
        r = subprocess.run([py, "-I", guard, "--config", str(g_json), "carry", "--apply"], capture_output=True, text=True)
        p = subprocess.run([py, "-I", c("check_provenance.py"), str(topic)], capture_output=True, text=True)
        if r.returncode == 0 and p.returncode == 0 and b"[carried 2026-12-10]" in topic.read_bytes(): guard_ok += 1
        else: fails.append(f"drill 'guard: --apply puts the stamp back': exit {r.returncode}, stamp check exit {p.returncode}")
        topic.write_bytes((fx / "guard_topic_changed.md").read_bytes())
        changed = topic.read_bytes()
        r = subprocess.run([py, "-I", guard, "--config", str(g_json), "carry", "--apply"], capture_output=True, text=True)
        if r.returncode == 1 and "NO MATCH=1" in r.stdout and topic.read_bytes() == changed: guard_ok += 1
        else: fails.append(f"drill 'guard: a changed number gets no old stamp': exit {r.returncode}")
        drills_ok += guard_ok
        guard_total = len(steps) + 3
        logged = runlog.read_text().split() if runlog.is_file() else []
        if logged.count("drill-job") != 2:
            fails.append("log_run drill: expected two drill-job lines in the run log")
    drills_total = len(drills) + len(more) + guard_total + extra_total
    print(f"sample tree: {base}")
    print(f"MEMORY.md chars: {mem_chars} (cap {CAP}, budget {'OK' if budget_ok else 'FAIL'})")
    print(f"NOW.md items: {now_items}; with exp:: {exp_items}")
    print(f"Gotchas section present: {gotchas}")
    print(f"repeat-backs present: {sum(backs.values())}/3")
    print(f"check drills as expected: {drills_ok}/{drills_total}")
    if fails:
        print("FAILURES:")
        for f in fails: print(f"  - {f}")
        print("RESULT: FAIL")
        print("LIMITATIONS: tests the sample tree shape only; cannot prove a real memory tree is correct or complete.")
        return 1
    print("RESULT: PASS")
    print("LIMITATIONS: tests the sample tree shape only; cannot prove a real memory tree is correct or complete.")

    return 0

if __name__ == "__main__":
    sys.exit(main())
