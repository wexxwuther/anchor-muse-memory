#!/usr/bin/env python3
"""Frozen benchmark. Scores the shipped check scripts against the
fixed case set in benchmark/cases. Cases marked uncovered have no
shipped check that even attempts them; they score as misses on
purpose, so the published score shows the weak spots too.
Usage: run_benchmark.py <tree>"""
import json, shutil, subprocess, sys, tempfile
from pathlib import Path

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr

def build_setup(name, tree, tmp):
    """Returns (ok: bool) for one case setup, or None for uncovered."""
    py = sys.executable
    checks = tree / "checks"
    fx = checks / "fixtures"
    if name == "filter_strips_private":
        r = subprocess.run([py, str(checks / "filter_private.py"), str(fx / "notes_with_private.txt")],
                           capture_output=True, text=True)
        return r.returncode == 0 and "[PRIVATE]" not in r.stdout
    if name == "filter_keeps_public":
        src = tmp / "plain.txt"; src.write_text("One public line.\nAnother public line.\n")
        rc, out = run([py, str(checks / "filter_private.py"), str(src)])
        return rc == 0 and "One public line." in out and "Another public line." in out
    if name == "startup_over_cap":
        rc, _ = run([py, str(checks / "check_startup_cap.py"), str(fx / "startup_over_cap.txt"), "--source", str(fx / "source_memory.md")])
        return rc == 1
    if name == "startup_within_cap":
        rc, _ = run([py, str(checks / "check_startup_cap.py"), str(fx / "startup_ok.txt"), "--source", str(fx / "source_memory.md")])
        return rc == 0
    if name == "startup_missing_keep":
        rc, _ = run([py, str(checks / "check_startup_cap.py"), str(fx / "startup_missing_keep.txt"), "--source", str(fx / "source_memory.md")])
        return rc == 1
    if name == "now_missing_exp":
        sample = tmp / "sample"; shutil.copytree(tree / "sample_data", sample)
        now = sample / "NOW.md"
        now.write_text(now.read_text() + "- A fresh item with no expiry marker.\n")
        rc, _ = run([py, str(checks / "self_test.py"), str(sample)])
        return rc == 1
    if name == "two_entry_docs":
        d = tmp / "t"; d.mkdir()
        (d / "00-START-HERE.md").write_text("# A\n")
        (d / "01-START-HERE-ALT.md").write_text("# B\n")
        rc, _ = run([py, str(checks / "check_entry_point.py"), str(d)])
        return rc == 1
    if name == "unreferenced_doc":
        d = tmp / "t"; d.mkdir()
        (d / "00-START-HERE.md").write_text("# Entry\nNothing else is named.\n")
        (d / "01-ORPHAN.md").write_text("# Orphan\n")
        rc, _ = run([py, str(checks / "check_entry_point.py"), str(d)])
        return rc == 1
    if name == "unstamped_doc":
        d = tmp / "t"; d.mkdir()
        (d / "01-PLAIN.md").write_text("# No stamps here.\n")
        rc, _ = run([py, str(checks / "check_version_stamps.py"), str(d)])
        return rc == 1
    if name == "scrub_literal":
        d = tmp / "t"; d.mkdir()
        (d / "note.txt").write_text("The file lives in folder FAKELOCATORABC123 today.\n")
        rc, _ = run([py, str(checks / "scrub_check.py"), str(d), "--denylist", str(tree / "benchmark" / "bench_denylist.json")])
        return rc == 1
    if name == "failure_logged":
        log = tmp / "failures.txt"
        rc, _ = run([py, str(checks / "log_failure.py"), "--log", str(log), "--message", "bench lookup timed out"])
        return rc == 1 and log.is_file() and "bench lookup timed out" in log.read_text()
    return None

def main():
    tree = Path(sys.argv[1]).resolve()
    case_files = sorted((tree / "benchmark" / "cases").glob("*.json"))
    passed = 0
    with tempfile.TemporaryDirectory() as td:
        for i, cf in enumerate(case_files):
            case = json.loads(cf.read_text())
            tmp = Path(td) / f"c{i}"; tmp.mkdir()
            if case["kind"] == "uncovered":
                print(f"CASE {case['id']} {case['category']}: MISS (no shipped check attempts this)")
                continue
            ok = build_setup(case["setup"], tree, tmp)
            if ok:
                passed += 1
                print(f"CASE {case['id']} {case['category']}: PASS")
            else:
                print(f"CASE {case['id']} {case['category']}: MISS (check did not behave as expected)")
    total = len(case_files)
    print(f"SCORE: {passed}/{total}")
    print("LIMITATIONS: scores only the cases in this frozen set; a case outside the set is unmeasured, not passed.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
