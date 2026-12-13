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
    D = "2026-12-13"
    if name == "stale_dated_number":
        rc, _ = run([py, str(checks / "check_provenance.py"), str(fx / "provenance_stale.md"), "--max-age-days", "30", "--today", D])
        return rc == 1
    if name == "dated_number_fresh":
        rc, _ = run([py, str(checks / "check_provenance.py"), str(fx / "provenance_ok.md"), "--max-age-days", "30", "--today", D])
        return rc == 0
    if name == "keyed_fact_conflict":
        rc, _ = run([py, str(checks / "check_one_home.py"), str(fx / "one_home_conflict.md")])
        return rc == 1
    if name == "superseded_fact_ok":
        rc, _ = run([py, str(checks / "check_one_home.py"), str(fx / "one_home_ok.md")])
        return rc == 0
    if name == "duplicate_rule":
        rc, _ = run([py, str(checks / "check_one_home.py"), str(fx / "one_home_dup.md")])
        return rc == 1
    if name == "done_without_receipt":
        rc, _ = run([py, str(checks / "check_receipts.py"), str(fx / "receipts_missing.md")])
        return rc == 1
    if name == "receipt_complete":
        rc, _ = run([py, str(checks / "check_receipts.py"), str(fx / "receipts_ok.md")])
        return rc == 0
    if name == "now_past_expiry":
        rc, _ = run([py, str(checks / "check_now.py"), str(fx / "now_expired.md"), "--today", D])
        return rc == 1
    if name == "now_closed_no_outcome":
        rc, _ = run([py, str(checks / "check_now.py"), str(fx / "now_closed_no_outcome.md"), "--today", D])
        return rc == 1
    if name == "scrub_word_boundary":
        d = tmp / "t"; d.mkdir()
        (d / "note.txt").write_text("Bench Personnel schedules are posted weekly.\n")
        rc, _ = run([py, str(checks / "scrub_check.py"), str(d), "--denylist", str(tree / "benchmark" / "bench_denylist.json")])
        return rc == 0
    if name == "runs_missed":
        rc, _ = run([py, str(checks / "check_runs.py"), "--history", str(fx / "runs_history_missed.log"), "--jobs", str(fx / "runs_jobs.txt"), "--now", D + "T12:00:00Z"])
        return rc == 1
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
