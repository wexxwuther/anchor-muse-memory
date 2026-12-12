#!/usr/bin/env python3
"""Install self-test against a sample memory tree. Prints counts + PASS/FAIL.
Also runs the startup-cap fixture drills shipped in checks/fixtures
(including the protected-subsection negative drill) and fails if any
drill's exit code is not the expected one.
Usage: self_test.py [sample_dir]  (default: ../sample_data next to this script)"""
import subprocess
import sys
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
    print(f"sample tree: {base}")
    print(f"MEMORY.md chars: {mem_chars} (cap {CAP}, budget {'OK' if budget_ok else 'FAIL'})")
    print(f"NOW.md items: {now_items}; with exp:: {exp_items}")
    print(f"Gotchas section present: {gotchas}")
    print(f"repeat-backs present: {sum(backs.values())}/3")
    print(f"startup-cap drills as expected: {drills_ok}/{len(drills)}")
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
