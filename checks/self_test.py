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
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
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
        # Git bookkeeping is not release content: a checkout must scrub the
        # same as an export of the same tree, so leaks that live only inside
        # a .git folder are skipped, while a leak outside it still fails.
        gitl = t / "gitl"; (gitl / ".git").mkdir(parents=True); (gitl / ".git" / "packed-refs").write_text("Ask ann about it.\n"); (gitl / "a.txt").write_text("Annual planning is on the list.\n")
        gitl2 = t / "gitl2"; (gitl2 / ".git").mkdir(parents=True); (gitl2 / ".git" / "packed-refs").write_text("Ask ann about it.\n"); (gitl2 / "a.txt").write_text("Ask ann about it.\n")
        more.append(("scrub: git bookkeeping is skipped", [c("scrub_check.py"), str(gitl), "--denylist", str(cfg)], 0))
        more.append(("scrub: leak outside git bookkeeping still fails", [c("scrub_check.py"), str(gitl2), "--denylist", str(cfg)], 1))
        # Shapes a red-team pass found missed (added in 1.4.0-beta.1). The values are built here, so this file
        # holds none of them and the release scrub of this tree stays clean.
        cfg_m = t / "deny_m.json"; cfg_m.write_text(json.dumps({"names": ["Ann"], "emails": ["qzx.vlor" + "@" + "example.invalid"]}))
        shapes = [("scrub: a name joined to another word in title case is a hit", "Ask AnnZyxwv about it.\n", 1),
                  ("scrub: a name joined to another word in capitals is a hit", "ASK ANNZYXWV ABOUT IT.\n", 1),
                  ("scrub: a name only inside a joined ordinary word is not a hit", "PlanAnnual review.\n", 0),
                  ("scrub: a denylisted e-mail in capitals is a hit", "Mail " + "QZX.VLOR" + "@" + "EXAMPLE.INVALID" + ".\n", 1),
                  ("scrub: a home folder path is a hit", "Saved to " + "/".join(["", "home", "qzv", "a.md"]) + ".\n", 1),
                  ("scrub: a Windows profile path is a hit", "Saved to " + "\\".join(["C:", "Users", "qzv", "a.md"]) + ".\n", 1),
                  ("scrub: digits grouped like a phone number are a hit", "Call " + "-".join(["555", "123", "4567"]) + ".\n", 1),
                  ("scrub: digits grouped like an ID number are a hit", "Number " + "-".join(["123", "45", "6789"]) + ".\n", 1),
                  ("scrub: dates, versions and ports are not a hit", "On 2026-12-17, version 1.4.0, port 8080.\n", 0)]
        for k, (label, text, want) in enumerate(shapes):
            dd = t / f"shape{k}"; dd.mkdir(); (dd / "a.txt").write_text(text)
            more.append((label, [c("scrub_check.py"), str(dd), "--denylist", str(cfg_m)], want))
        # The tree's own build id can hold 8 or more digits in a row; it is set aside, the same digits elsewhere
        # are not (added at the beta.1 re-cut). The digits are built here, so this file holds no such run.
        bid = "1.4.0-beta.1+" + "1234" + "5678" + "abcd"
        bd1 = t / "build_own"; bd1.mkdir(); (bd1 / "BUILD").write_text(bid + "\n"); (bd1 / "a.txt").write_text("Built as " + bid + ".\n")
        bd2 = t / "build_else"; bd2.mkdir(); (bd2 / "BUILD").write_text(bid + "\n"); (bd2 / "a.txt").write_text("Number " + "1234" + "5678" + ".\n")
        more.append(("scrub: the tree's own build id is not a hit", [c("scrub_check.py"), str(bd1), "--denylist", str(cfg_m)], 0))
        more.append(("scrub: the same digit run outside the build id is still a hit", [c("scrub_check.py"), str(bd2), "--denylist", str(cfg_m)], 1))
        bd3 = t / "build_poison"; bd3.mkdir()
        pid = "5551" + "2345" + "678.0.0+" + "abcdef" + "012345"
        (bd3 / "BUILD").write_text(pid + "\n"); (bd3 / "a.txt").write_text("Call " + pid + ".\n")
        more.append(("scrub: a BUILD whose version holds a long digit run sets nothing aside", [c("scrub_check.py"), str(bd3), "--denylist", str(cfg_m)], 1))
        nu = t / "nonutf8"; nu.mkdir(); (nu / "a.txt").write_bytes("Ask Gr\xe9goire about it.\n".encode("latin-1"))
        more.append(("scrub: a file that is not UTF-8 text is a hit, not a skip", [c("scrub_check.py"), str(nu), "--denylist", str(cfg_m)], 1))
        # Drills for the memory checks added in 1.4.0: index budget, rule
        # cards, orphan files, status in durable files. Each builds a tiny
        # memory folder in the temporary folder.
        def mem(name, files):
            d = t / name
            for rel, text in files.items():
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                (d / rel).write_text(text)
            return str(d)
        idx = "# Index\n- Boat: topics/boat.md\n- Live status: NOW.md\n"
        now = "# NOW\n- [ ] Wait for the yard to call back. exp:2099-01-01\n"
        boat_ok = "# Boat\n- Check the bilge pump before every night aboard, and log it.\n"
        m_ok = mem("m_ok", {"MEMORY.md": idx + "- Bilge rule: check the bilge pump before every night aboard.\n",
                            "NOW.md": now, "topics/boat.md": boat_ok, "people/TEMPLATE.md": "# Name\n"})
        m_drift = mem("m_drift", {"MEMORY.md": idx + "- Bilge rule: check the pump before any night aboard.\n",
                                  "NOW.md": now, "topics/boat.md": boat_ok})
        m_owner = mem("m_owner", {"MEMORY.md": idx + "- Home: topics/home.md\n- Bilge rule (topics/home.md): check the bilge pump before every night aboard.\n",
                                  "NOW.md": now, "topics/boat.md": boat_ok, "topics/home.md": "# Home\n- The gate sticks in winter.\n"})
        m_orphan = mem("m_orphan", {"MEMORY.md": idx, "NOW.md": now, "topics/boat.md": boat_ok,
                                    "topics/old.md": "# Old\n- Notes from the paper notebook.\n"})
        m_island = mem("m_island", {"MEMORY.md": idx, "NOW.md": now, "topics/boat.md": boat_ok,
                                    "topics/a.md": "# A\n- See b.md.\n", "topics/b.md": "# B\n- See a.md.\n"})
        m_durable = mem("m_durable", {"MEMORY.md": idx, "NOW.md": now,
                                      "topics/boat.md": boat_ok + "- The yard office opens on Mondays at eight (noted 2026-11-02).\n"
                                      "- The yard said it was waiting on parts. SUPERSEDED 2026-11-20\n"
                                      "```\n- [ ] an example inside a code fence\n```\n"})
        m_wait = mem("m_wait", {"MEMORY.md": idx, "NOW.md": now,
                                "topics/boat.md": boat_ok + "- Still waiting on the yard to confirm the launch slot.\n"})
        m_box = mem("m_box", {"MEMORY.md": idx, "NOW.md": now,
                              "topics/boat.md": boat_ok + "- [ ] Order a new jib sheet.\n"})
        big = t / "big_index.md"; big.write_text("x" * 101)
        more += [
            ("index budget: under the cap passes", [c("check_index_budget.py"), m_ok + "/MEMORY.md"], 0),
            ("index budget: over the cap fails", [c("check_index_budget.py"), str(big), "--cap", "100"], 1),
            ("index budget: missing file fails loudly", [c("check_index_budget.py"), str(t / "no_index.md")], 2),
            ("rule cards: card word for word in its rule passes", [c("check_rule_cards.py"), m_ok], 0),
            ("rule cards: drifted card fails", [c("check_rule_cards.py"), m_drift], 1),
            ("rule cards: card not in the file it names fails", [c("check_rule_cards.py"), m_owner], 1),
            ("rule cards: --strict fails on first letter case", [c("check_rule_cards.py"), m_ok, "--strict"], 1),
            ("rule cards: no MEMORY.md fails loudly", [c("check_rule_cards.py"), str(t / "no_such_mem")], 2),
            ("orphans: every file reached passes", [c("check_orphans.py"), m_ok], 0),
            ("orphans: unreached file fails", [c("check_orphans.py"), m_orphan], 1),
            ("orphans: two files that only point at each other fail", [c("check_orphans.py"), m_island], 1),
            ("orphans: no MEMORY.md fails loudly", [c("check_orphans.py"), str(t / "no_such_mem")], 2),
            ("status in durable: lasting facts, habits and tombstones pass", [c("check_status_in_durable.py"), m_durable], 0),
            ("status in durable: a wait in a topic file fails", [c("check_status_in_durable.py"), m_wait], 1),
            ("status in durable: an open checkbox in a topic file fails", [c("check_status_in_durable.py"), m_box], 1),
            ("status in durable: no folder fails loudly", [c("check_status_in_durable.py"), str(t / "no_such_mem")], 2),
        ]
        runlog = t / "runs.log"
        more.append(("log_run: OK line written, exit 0", [c("log_run.py"), "--log", str(runlog), "--job", "drill-job", "--status", "OK"], 0))
        more.append(("log_run: FAIL line written, exit 1", [c("log_run.py"), "--log", str(runlog), "--job", "drill-job", "--status", "FAIL"], 1))
        # Notes-test fixes (1.4.0-beta.2), synthetic data only.
        nt = t / "notes_test"; nt.mkdir()

        def nfile(name, text):
            d = nt / name
            d.mkdir()
            (d / "notes.md").write_text(text)
            return str(d)
        prov = c("check_provenance.py")
        for label, text, want in (
                ("provenance: a count whose only date is after today has none", "- 48 files read 2099-12-31.\n", 1),
                ("provenance: a due date after today beside a past reading date passes",
                 "- 48 files read 2026-12-01, renewal due 2027-03-01.\n", 0),
                ("provenance: SUPERSEDED in passing is not a tombstone", "- 48 files; not SUPERSEDED yet.\n", 1),
                ("provenance: a leading SUPERSEDED tombstone passes", "- SUPERSEDED 48 files in the old export.\n", 0),
                ("provenance: SUPERSEDED by a pointer passes", "- 48 files, SUPERSEDED by topics/export.md\n", 0),
                ("provenance: a build mark with no digit is no build", "- 12 files left, build=abcd\n", 1),
                ("provenance: a build mark with a digit passes", "- 12 files left, build=sample-1.0\n", 0),
                ("provenance: frontmatter is metadata, not a standing number",
                 "---\ndescription: holds 20 records\n---\n- A plain line.\n", 0),
                ("provenance: a rule in a KEEP section is not a standing number",
                 "## Rules (KEEP)\n- Never load more than 10 files at startup.\n", 0),
                ("provenance: a rule marked [KEEP] is not a standing number",
                 "- Never load more than 10 files at startup. [KEEP]\n", 0),
                ("provenance: a rule outside a KEEP section is still read", "- Never load more than 10 files at startup.\n", 1)):
            more.append((label, [prov, nfile(re.sub(r"\W+", "-", label)[:60], text), "--today", "2026-12-20"], want))
        nowc = c("check_now.py")
        for label, text, want in (
                ("now: a starred item with no expiry fails", "* [ ] Wax the sample hull.\n", 1),
                ("now: a numbered item with no expiry fails", "1. Wax the sample hull.\n", 1),
                ("now: outcome=n/a is no outcome", "- [x] Waxed the sample hull. exp:2027-01-01 outcome=n/a\n", 1),
                ("now: an empty status file passes (nothing open)", "", 0)):
            d = Path(nfile(re.sub(r"\W+", "-", label)[:60], ""))
            (d / "NOW.md").write_text(text)
            more.append((label, [nowc, str(d / "NOW.md"), "--today", "2026-12-20"], want))
        more.append(("one home: a key in another case is the same key",
                     [c("check_one_home.py"), nfile("case", "- fact:Repo.Issues=on\n- fact:repo.issues=off\n")], 1))
        sc = c("check_startup_cap.py")
        src = Path(nfile("startup", "# Memory\n## Rules (KEEP)\n- Never paste memory text into an issue.\n"))
        (src / "list-comment.txt").write_text("# this list does not use 00-START-HERE\n"
                                               "- Never paste memory text into an issue.\n")
        (src / "list-entry.txt").write_text("- 00-START-HERE.md\n- Never paste memory text into an issue.\n")
        (src / "list-other.txt").write_text("- ENTRY-ELSEWHERE.md\n- Never paste memory text into an issue.\n")
        more.append(("startup: a comment naming the entry document is not an entry",
                     [sc, str(src / "list-comment.txt"), "--source", str(src / "notes.md")], 1))
        more.append(("startup: an entry naming the entry document passes",
                     [sc, str(src / "list-entry.txt"), "--source", str(src / "notes.md")], 0))
        more.append(("startup: --entry names another entry document",
                     [sc, str(src / "list-other.txt"), "--source", str(src / "notes.md"), "--entry", "ENTRY-ELSEWHERE"], 0))
        more.append(("startup: a missing list file could not run (exit 2, no traceback)",
                     [sc, str(src / "no-such-list.txt"), "--source", str(src / "notes.md")], 2))
        r0 = subprocess.run([py, sc, str(src / "list-entry.txt"), "--source", nfile("nokeep", "- A plain fact.\n") + "/notes.md"],
                            capture_output=True, text=True)
        if "WARNING: 0 protected lines" in r0.stdout and "Traceback" not in r0.stdout + r0.stderr: drills_ok += 1
        else: fails.append("drill 'startup: 0 protected lines is said in a WARNING line'")
        extra_nt = 1
        for label, argv, want in more:
            got = subprocess.run([py] + argv, capture_output=True, text=True).returncode
            if got == want: drills_ok += 1
            else: fails.append(f"drill '{label}': exit {got}, expected {want}")
        # A scrub hit line must never print the denylisted value itself.
        r = subprocess.run([py, c("scrub_check.py"), str(leak), "--denylist", str(cfg)], capture_output=True, text=True)
        printed = (r.stdout + r.stderr).replace(str(leak), "")
        if r.returncode == 1 and not re.search(r"(?<![A-Za-z0-9])ann(?![A-Za-z0-9])", printed, re.IGNORECASE): drills_ok += 1
        else: fails.append("drill 'scrub: a hit line never prints the name': the name was printed or the exit code was wrong")
        extra_total = 1 + extra_nt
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
        # anchor_guard v1.2 (1.4.0-beta.2): a rewrite that keeps every number but brings in a new word of four
        # or more letters is a new statement; the old stamp never saw it.
        topic.write_text("# Guard fixture: a rewrite that changed the meaning\n"
                         "- The sample import lost 120 rows across 4 files.\n- A plain note with no numbers.\n")
        flipped = topic.read_bytes()
        r = subprocess.run([py, "-I", guard, "--config", str(g_json), "carry", "--apply"], capture_output=True, text=True)
        if r.returncode == 1 and "NO MATCH=1" in r.stdout and topic.read_bytes() == flipped: guard_ok += 1
        else: fails.append(f"drill 'guard: a rewrite with a new word gets no old stamp': exit {r.returncode}")
        if "CARRIED, unreviewed: 0" in r.stdout: guard_ok += 1
        else: fails.append("drill 'guard: carry prints its unreviewed count on its own line'")
        drills_ok += guard_ok
        guard_total = len(steps) + 5
        logged = runlog.read_text().split() if runlog.is_file() else []
        if logged.count("drill-job") != 2:
            fails.append("log_run drill: expected two drill-job lines in the run log")
    # Drills for Increment 2 (added in 1.4.0): the findings store and the
    # one-home check on the remediation files. Built in a temporary folder;
    # nothing here runs diagnose, so the self-test does not call itself.
    i2_ok, i2_total = remediation_drills(here, fails)
    drills_ok += i2_ok
    # Drills for Increment 3 (added in 1.4.0): the Stage 0 snapshot, its
    # restore drill, and the gate every later stage runs first.
    i3_ok, i3_total = snapshot_drills(here, fails)
    drills_ok += i3_ok
    # Drills for Increment 4 (added in 1.4.0): the triage, cutoff and mode
    # state machine (anchor_track.py) on a synthetic folder and store.
    # A drill that crashes is reported as a FAIL here, never as a traceback.
    try:
        i4_ok, i4_total = track_drills(here, fails)
    except Exception as e:
        print(f"FAIL track drills stopped before the end ({type(e).__name__}); the state machine broke a later step")
        fails.append(f"track drills stopped before the end ({type(e).__name__})")
        i4_ok, i4_total = 0, 1
    drills_ok += i4_ok
    # Drills for Increment 5 (added in 1.4.0): the seven passes, each gated by
    # one check, on a stand-in copy of this tree whose self-test is a stub,
    # so the diagnose behind emit cannot run the self-test again.
    try:
        i5_ok, i5_total = pass_drills(here, fails)
    except Exception as e:
        print(f"FAIL pass drills stopped before the end ({type(e).__name__}); a pass broke a later step")
        fails.append(f"pass drills stopped before the end ({type(e).__name__})")
        i5_ok, i5_total = 0, 1
    drills_ok += i5_ok
    # Drills for Increment 6 (added in 1.4.0): prep, the fixed guard carry,
    # re-hash, check before every proof run, with the guard absent and present.
    try:
        i6_ok, i6_total = prep_drills(here, fails)
    except Exception as e:
        print(f"FAIL prep drills stopped before the end ({type(e).__name__}); a prep step broke a later step")
        fails.append(f"prep drills stopped before the end ({type(e).__name__})")
        i6_ok, i6_total = 0, 1
    drills_ok += i6_ok
    # Drills for Increment 7 (added in 1.4.0): check names the findings first
    # filed after triage, by the decision their class got at triage.
    try:
        i7_ok, i7_total = late_drills(here, fails)
    except Exception as e:
        print(f"FAIL late-finding drills stopped before the end ({type(e).__name__})")
        fails.append(f"late-finding drills stopped before the end ({type(e).__name__})")
        i7_ok, i7_total = 0, 1
    drills_ok += i7_ok
    # Drills for the update check (plan amendment 4, added in 1.4.0): check_updates
    # against a stand-in git, anchor_status reading the stored result only.
    try:
        u1_ok, u1_total = update_drills(here, fails)
    except Exception as e:
        print(f"FAIL update-check drills stopped before the end ({type(e).__name__})")
        fails.append(f"update-check drills stopped before the end ({type(e).__name__})")
        u1_ok, u1_total = 0, 1
    drills_ok += u1_ok
    # Drills for Increment 8 (added in 1.4.0): anchor_proof, Stage 5, under the
    # fixture clock: the split verdict, the warning-day reset, read-only check
    # and status, and only the setup's daily job filing a day.
    try:
        i8_ok, i8_total = proof_drills(here, fails)
    except Exception as e:
        print(f"FAIL proof drills stopped before the end ({type(e).__name__})")
        fails.append(f"proof drills stopped before the end ({type(e).__name__})")
        i8_ok, i8_total = 0, 1
    drills_ok += i8_ok
    # Drills for failure reports in the closed beta (plan amendment 8, added in
    # 1.4.0-beta.1): anchor_incident, its queue, scrub, template check and lines.
    try:
        inc_ok, inc_total = incident_drills(here, fails)
    except Exception as e:
        print(f"FAIL incident drills stopped before the end ({type(e).__name__})")
        fails.append(f"incident drills stopped before the end ({type(e).__name__})")
        inc_ok, inc_total = 0, 1
    drills_ok += inc_ok
    # Drills for the render scope (plan amendment 9, added in 1.4.0-beta.2): one rule for Stage 4 and
    # Stage 5, an allow-listed class on a declared rendered file and nothing else; the exit-state words.
    try:
        rs_ok, rs_total = render_scope_drills(here, fails)
    except Exception as e:
        print(f"FAIL render-scope drills stopped before the end ({type(e).__name__})")
        fails.append(f"render-scope drills stopped before the end ({type(e).__name__})")
        rs_ok, rs_total = 0, 1
    drills_ok += rs_ok
    drills_total = (len(drills) + len(more) + guard_total + extra_total + i2_total + i3_total + i4_total + i5_total
                    + i6_total + i7_total + u1_total + i8_total + inc_total + rs_total)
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


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


REF_LINE = re.compile(r"^(- \w+: )(\S+)( sha256:)([0-9a-f]{64})$")


def restamp(folder):
    """Recompute every filled reference in the manifest, then the record (that order: the record cites the manifest)."""
    for name in ("LEGACY-MANIFEST.md", "REMEDIATION-RECORD.md"):
        p = folder / name
        out = []
        for line in p.read_text().split("\n"):
            m = REF_LINE.match(line)
            if m and (folder / m.group(2)).is_file():
                line = m.group(1) + m.group(2) + m.group(3) + _sha(folder / m.group(2))
            out.append(line)
        p.write_text("\n".join(out))


def remediation_example(folder):
    """Write a filled, synthetic, clean example of the three remediation files and a two-version findings store.
    Every name and hash in it is made up. It is built here, not shipped, so the tree holds no hash-shaped tokens."""
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import anchor_findings as af
    folder = Path(folder)
    store = folder / "store"
    store.mkdir(parents=True)
    th, mh1, mh2 = (hashlib.sha256(x.encode()).hexdigest() for x in ("synthetic tree", "synthetic memory 1", "synthetic memory 2"))

    def mk(loc, cls, check, ps=None):
        span = hashlib.sha256(("synthetic " + loc).encode()).hexdigest()
        return {"finding_id": af.h(f"{check}\0{loc}\0{span}")[:16], "check_id": check, "checker_version": af.CHECKER_VERSION,
                "tree_hash": th, "layer": "memory", "location": loc, "class": cls,
                "evidence": {"reason": cls, "span_sha256": span}, "provenance_state": ps, "candidates": []}
    runs = [{"check_id": "memory_provenance", "layer": "memory", "exit_code": 1, "verdict": "FAIL"},
            {"check_id": "memory_orphans", "layer": "memory", "exit_code": 1, "verdict": "FAIL"}]
    p1 = mk("topics/boat.md:4", "prov_unstamped", "memory_provenance", "unstamped")
    o1 = mk("topics/old-notes.md:1", "orphan_file", "memory_orphans")
    base = {"diagnose_version": "synthetic example", "tree_hash": th}
    codes = [af.file_run(store, dict(base, memory_hash=mh1, runs=runs, findings=[p1, o1]), "path")[0]]
    runs2 = [runs[0], {"check_id": "memory_orphans", "layer": "memory", "exit_code": 0, "verdict": "PASS"}]
    codes.append(af.file_run(store, dict(base, memory_hash=mh2, runs=runs2, findings=[p1]), "path")[0])
    import anchor_snapshot as asn
    mem = folder / "memory"
    (mem / "topics").mkdir(parents=True)
    for name, text in (("MEMORY.md", "# Memory\n- [boat](topics/boat.md)\n"), ("NOW.md", "# Now\n"),
                       ("topics/boat.md", "The sample boat is blue.\n"), ("topics/old-notes.md", "Old sample notes.\n")):
        (mem / name).write_text(text)
    codes.append(asn.take(mem, folder / "snapshot")[0])
    codes.append(asn.restore(folder / "snapshot", folder / "scratch", True)[0])
    (folder / "guard-baseline.json").write_text(json.dumps({"schema": "synthetic guard baseline", "files": 1}, indent=1) + "\n")
    (folder / "provenance-config.json").write_text(json.dumps({"cutoff_date": "2026-11-30", "legacy_manifest": "LEGACY-MANIFEST.md",
                                                               "schema": "provenance-config/1"}, indent=1, sort_keys=True) + "\n")
    z = "0" * 64
    (folder / "LEGACY-MANIFEST.md").write_text(f"""# Legacy Manifest

Version: 1.0
Status: EXAMPLE (synthetic)

## References

- provenance_config: provenance-config.json sha256:{z}
- findings: findings-v0001.json sha256:{_sha(store / 'findings-v0001.json')}

## Entries

| file | lines | decision |
|---|---|---|
| topics/boat.md | 1-12 | D-0001 |
| topics/old-notes.md | all | D-0002 |
""")
    out_sha = hashlib.sha256(b"synthetic gate output\n").hexdigest()
    (folder / "REMEDIATION-RECORD.md").write_text(f"""# Remediation Record

Version: 1.0
Status: EXAMPLE (synthetic)

Agent: sample agent
Memory folder: the sample memory folder

## Status

- status: in remediation (Stage 4, pass 1)

## Stage 0: Snapshot

- snapshot_manifest: snapshot/SNAPSHOT-MANIFEST.json sha256:{z}
- restore_drill: PASS
- drill_receipt: snapshot/DRILL-RECEIPT.json sha256:{z}
- guard_baseline: guard-baseline.json sha256:{z}

## Stage 1: Diagnose

- findings: findings-v0001.json sha256:{_sha(store / 'findings-v0001.json')}
- report_seen: yes

## Mode

| boundary | mode | approved_by |
|---|---|---|
| after Stage 1 | Gated | the owner |

## Stage 2: Triage

| decision | class | action | approved_by |
|---|---|---|---|
| D-0001 | prov_unstamped | flag | the owner |
| D-0002 | orphan_file | archive | the owner |

## Stage 3: Cutoff

- provenance_config: provenance-config.json sha256:{z}
- legacy_manifest: LEGACY-MANIFEST.md sha256:{z}

## Stage 4: Passes

| pass | gate | findings | output | tree_hash | memory_hash | verdict |
|---|---|---|---|---|---|---|
| 1 | memory_index_budget | findings-v0002.json sha256:{_sha(store / 'findings-v0002.json')} | {out_sha} | {th} | {mh2} | PASS |

## Proof setup

| setup | reference | approved_by |
|---|---|---|

## Stage 5: Proof

| day | findings | output | anchor_verdict | render_verdict | warnings | outcome | streak | day_record |
|---|---|---|---|---|---|---|---|---|
""")
    restamp(folder)
    return codes == [0, 0, 0, 0]


def remediation_drills(here, fails):
    """Returns (drills as expected, drills run)."""
    import shutil
    py = sys.executable
    cd, af_path = str(here / "check_disjoint.py"), str(here / "anchor_findings.py")
    ok = total = 0

    def run(argv):
        r = subprocess.run([py, "-I"] + [str(a) for a in argv], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def expect(label, good):
        nonlocal ok, total
        total += 1
        if good:
            ok += 1
        else:
            fails.append(f"drill '{label}'")

    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        ex = t / "example"
        expect("remediation: the synthetic example builds", remediation_example(ex))
        R, M, C = "REMEDIATION-RECORD.md", "LEGACY-MANIFEST.md", "provenance-config.json"

        def disjoint(folder):
            return run([cd, folder / R, folder / M, folder / C, "--store", folder / "store"])
        rc, _ = disjoint(ex)
        expect("one home: the filled example passes", rc == 0)
        rc, _ = run([af_path, "validate", "--store", ex / "store"])
        expect("findings store: the example's two versions validate", rc == 0)
        blank = t / "blank"
        blank.mkdir()
        tpl = here.parent / "templates"
        for src, dst in (("REMEDIATION-RECORD.template.md", R), ("LEGACY-MANIFEST.template.md", M),
                         ("PROVENANCE-CONFIG.template.json", C)):
            shutil.copy(tpl / src, blank / dst)
        rc, out = run([cd, blank / R, blank / M, blank / C])
        expect("one home: blank templates pass, every field counted unfilled", rc == 0 and "unfilled: 10" in out)
        rc, _ = run([cd, ex / R, ex / "no_such_manifest.md", ex / C])
        expect("one home: a missing file fails loudly", rc == 2)

        def seeded(label, fn, a, b, code="DUPLICATE FACT"):
            d = t / re.sub(r"\W+", "-", label)
            shutil.copytree(ex, d)
            fn(d)
            restamp(d)
            rc, out = disjoint(d)
            named = [line for line in out.splitlines()
                     if line.startswith("  FAIL ") and code in line and re.search(re.escape(a) + r":\d+", line)
                     and re.search(re.escape(b) + r":\d+", line)]
            expect(f"one home: {label} fails naming both places", rc == 1 and bool(named))

        def add(d, name, after, text):
            p = d / name
            p.write_text(p.read_text().replace(after, after + text, 1))

        def cfg(d, key, value):
            data = json.loads((d / C).read_text())
            data[key] = value
            (d / C).write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
        # Seed each fact into a second store; the check must name both places.
        seeded("cutoff date also in the record", lambda d: add(d, R, "- report_seen: yes\n", "- noted: legacy means before 2026-11-30\n"), R, C)
        seeded("cutoff date also in the manifest", lambda d: add(d, M, "## Entries\n", "\nFiles written before 2026-11-30.\n"), M, C)
        # Plan amendment 9: the cutoff date as metadata (a header field, a table row) is a different fact and
        # passes; any line that speaks of the cutoff with a date still fails, whatever the date.
        for label, fn in (
                ("the cutoff date in a header field", lambda d: (d / R).write_text((d / R).read_text().replace(
                    "Memory folder: the sample memory folder", "Memory folder: sample memory, copied 2026-11-30", 1))),
                ("the cutoff date in a table row", lambda d: (d / R).write_text((d / R).read_text().replace(
                    "| after Stage 1 | Gated | the owner |", "| after Stage 1 | Gated | the owner, 2026-11-30 |", 1)))):
            d = t / re.sub(r"\W+", "-", label)
            shutil.copytree(ex, d)
            fn(d)
            restamp(d)
            rc, out = disjoint(d)
            expect(f"one home: {label} is metadata and passes", rc == 0)
        seeded("a cut-off date in other words", lambda d: add(d, R, "- report_seen: yes\n",
                                                            "- noted: the cut-off was 2026-10-01\n"), R, C)
        # Eve's grade of the plan: the hyphenated "cut-off: <date>" form is a cutoff statement and FAILs, as does
        # "cutoff: <date>" written in the manifest.
        seeded("'cut-off: <date>' in the record", lambda d: add(d, R, "- report_seen: yes\n",
                                                               "- cut-off: 2026-10-01\n"), R, C)
        seeded("'cutoff: <date>' in the manifest", lambda d: add(d, M, "## Entries\n", "\ncutoff: 2026-11-30\n"), M, C)
        seeded("a decision also in the manifest", lambda d: add(d, M, "## Entries\n", "\nD-0002 means archive these.\n"), M, R)
        seeded("a decision also in the config", lambda d: cfg(d, "decisions", {"D-0002": "archive"}), C, R)
        seeded("a legacy file also in the record", lambda d: add(d, R, "- report_seen: yes\n", "- noted: topics/old-notes.md is legacy\n"), R, M)
        seeded("a legacy file also in the config", lambda d: cfg(d, "legacy_files", ["topics/old-notes.md"]), C, M)
        # Other ways a record goes wrong.

        def failing(label, fn, code, restamp_after=True):
            d = t / re.sub(r"\W+", "-", label)
            shutil.copytree(ex, d)
            fn(d)
            if restamp_after:
                restamp(d)
            rc, out = disjoint(d)
            expect(f"one home: {label} fails as {code}", rc == 1 and f" {code}" in out)
        failing("config changed after it was cited", lambda d: cfg(d, "cutoff_date", "2026-11-29"), "REFERENCE DRIFT", False)
        failing("both baselines cite one file", lambda d: (d / R).write_text((d / R).read_text().replace(
            "guard_baseline: guard-baseline.json", "guard_baseline: snapshot/SNAPSHOT-MANIFEST.json")), "BASELINES MERGED")
        failing("check output pasted into the record", lambda d: add(d, R, "- report_seen: yes\n", "RESULT: PASS\n"), "CHECK OUTPUT COPIED")
        failing("a pass row cites output in words", lambda d: (d / R).write_text(re.sub(
            r"\| [0-9a-f]{64} \| PASS \|", "| it passed | PASS |", (d / R).read_text())), "NOT A REFERENCE")
        failing("a manifest row cites a decision the record lacks", lambda d: add(d, M, "| topics/old-notes.md | all | D-0002 |\n",
                                                                                   "| topics/spare.md | all | D-0009 |\n"), "DECISION NOT IN RECORD")
        failing("a findings reference not in the store", lambda d: (d / "store" / "diff-v0001-v0002.json").unlink() or
                (d / "store" / "findings-v0002.json").unlink(), "REFERENCE BROKEN")
        # Findings store rules, without running diagnose.
        sys.path.insert(0, str(here))
        import anchor_findings as af
        tam = t / "tampered"
        shutil.copytree(ex / "store", tam)
        p = tam / "findings-v0002.json"
        doc = json.loads(p.read_text())
        next(f for f in doc["findings"] if f["status"] == "open")["status"] = "resolved"
        p.write_bytes(af.dump(doc))
        rc, _ = run([af_path, "validate", "--store", tam])
        expect("findings store: a status edited by hand fails validate", rc == 1)
        st = t / "store2"
        shutil.copytree(ex / "store", st)
        last = json.loads((st / "findings-v0002.json").read_text())
        run_same = {"diagnose_version": "synthetic", "tree_hash": last["tree_hash"], "memory_hash": last["memory_hash"],
                    "runs": last["runs"], "findings": []}
        (st / "diff-v0002-v0003.json").write_text("{}\n")
        code, _, _ = af.file_run(st, run_same, "path")
        expect("findings store: refuses to overwrite, writes nothing", code == 2 and not (st / "findings-v0003.json").exists())
        (st / "diff-v0002-v0003.json").unlink()
        code, _, _ = af.file_run(st, run_same, "guard")
        expect("findings store: refuses a change of location scope", code == 2 and not (st / "findings-v0003.json").exists())
        cnr = dict(run_same, runs=[dict(r, verdict="COULD NOT RUN", exit_code=2) for r in last["runs"]])
        code, _, diff = af.file_run(st, cnr, "path")
        expect("findings store: a check that could not run resolves nothing",
               code == 0 and diff["resolved"] == [] and len(diff["not_proven"]) == 1)
        all_pass = dict(run_same, runs=[dict(r, verdict="PASS", exit_code=0) for r in last["runs"]])
        code, _, diff = af.file_run(st, all_pass, "path")
        expect("findings store: the next readable run resolves it, and the store still validates",
               code == 0 and len(diff["resolved"]) == 1 and run([af_path, "validate", "--store", st])[0] == 0)
        rc, out = run([af_path, "report", st / "findings-v0004.json"])
        expect("findings store: the report on a list with nothing open says so in plain words",
               rc == 0 and "No problems found." in out)
    return ok, total


def snapshot_drills(here, fails):
    """Returns (drills as expected, drills run). Synthetic folders only, in a temporary folder."""
    import shutil
    py = sys.executable
    sn, af_path = str(here / "anchor_snapshot.py"), str(here / "anchor_findings.py")
    ok = total = 0

    def run(argv):
        r = subprocess.run([py, "-I"] + [str(a) for a in argv], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def expect(label, good):
        nonlocal ok, total
        total += 1
        if good:
            ok += 1
        else:
            fails.append(f"drill '{label}'")

    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        mem = t / "memory"
        for d in ("topics", "empty", ".git"):
            (mem / d).mkdir(parents=True)
        (mem / "MEMORY.md").write_text("# Memory\n- [boat](topics/boat.md)\n")
        (mem / "topics" / "boat.md").write_text("The sample boat is blue.\n")
        (mem / ".hidden-note").write_text("sample\n")
        (mem / ".git" / "HEAD").write_text("sample\n")
        (mem / "topics" / "run.sh").write_text("echo sample\n")
        os.chmod(mem / "topics" / "run.sh", 0o755)
        has_links = True
        try:
            os.symlink("topics/boat.md", mem / "boat-link.md")
        except (OSError, RuntimeError):
            has_links = False  # said in the drill label below
        snap = t / "snap"
        rc, out = run([sn, "take", mem, "--dest", snap])
        expect("snapshot: take copies the folder and writes a manifest",
               rc == 0 and (snap / "SNAPSHOT-MANIFEST.json").is_file())
        rc, _ = run([sn, "verify", snap])
        expect("snapshot: a fresh snapshot verifies", rc == 0)
        # A folder that changes while the copy runs: run take in this process and write to the source
        # between the copy and the second hash. It must fail and leave no manifest.
        sys.path.insert(0, str(here))
        import anchor_snapshot as snapmod
        busy = t / "busy"
        shutil.copytree(mem, busy, symlinks=True)
        real = snapmod.dir_hash

        def late_write(root):
            (busy / "topics" / "boat.md").write_text("The sample boat is red.\n")
            return real(root)
        snapmod.dir_hash = late_write
        try:
            code, lines = snapmod.take(busy, t / "snap-busy")
        finally:
            snapmod.dir_hash = real
        expect("snapshot: a file written while the copy runs fails the take, no manifest written",
               code == 1 and "SOURCE CHANGED" in lines[0] and not (t / "snap-busy" / "SNAPSHOT-MANIFEST.json").exists())
        rc, out = run([sn, "take", mem, "--dest", t / "snap-again"])
        expect("snapshot: two snapshots of an unchanged folder are byte-identical", rc == 0 and
               (snap / "SNAPSHOT-MANIFEST.json").read_bytes() == (t / "snap-again" / "SNAPSHOT-MANIFEST.json").read_bytes())
        rc, out = run([sn, "drill", snap, "--scratch", t / "scratch"])
        expect("snapshot: the restore drill passes and writes its receipt",
               rc == 0 and (snap / "DRILL-RECEIPT.json").is_file() and "- drill_receipt: " in out)
        got = {p.relative_to(t / "scratch").as_posix(): (p.is_symlink(), os.readlink(p) if p.is_symlink() else
                                                         p.read_bytes() if p.is_file() else None)
               for p in (t / "scratch").rglob("*")}
        want = {p.relative_to(mem).as_posix(): (p.is_symlink(), os.readlink(p) if p.is_symlink() else
                                                p.read_bytes() if p.is_file() else None) for p in mem.rglob("*")}
        expect("snapshot: the restored folder equals the memory folder" +
               ("" if has_links else " (no symbolic links on this system: link case not run)"),
               got == want and os.stat(t / "scratch" / "topics" / "run.sh").st_mode & 0o777 == 0o755)
        rc, _ = run([sn, "drill", snap, "--scratch", t / "scratch-2"])
        expect("snapshot: a second drill is refused; the receipt is never overwritten",
               rc == 2 and not (t / "scratch-2").exists())
        for label, dest in (("inside the memory folder", mem / "snap"), ("inside the Anchor tree", here / "snap-x"),
                            ("a folder that is not empty", t / "scratch")):
            rc, _ = run([sn, "take", mem, "--dest", dest])
            expect(f"snapshot: a snapshot {label} is refused", rc == 2 and not (dest / "SNAPSHOT-MANIFEST.json").exists())
        if hasattr(os, "mkfifo"):
            odd = t / "odd"
            shutil.copytree(mem, odd, symlinks=True)
            os.mkfifo(odd / "pipe")
            rc, _ = run([sn, "take", odd, "--dest", t / "snap-odd"])
            expect("snapshot: a folder with a pipe in it cannot be snapshot, nothing written",
                   rc == 2 and not (t / "snap-odd").exists())
        else:
            expect("snapshot: pipe case NOT RUN on this system (no mkfifo); counted as a failure so it is seen", False)
        for label, fn, code in (
                ("a changed file", lambda s: (s / "files" / "topics" / "boat.md").write_text("The sample boat is red.\n"),
                 "CHANGED"),
                ("a missing file", lambda s: (s / "files" / "MEMORY.md").unlink(), "MISSING"),
                ("an extra file", lambda s: (s / "files" / "extra.md").write_text("x\n"), "EXTRA"),
                ("a lost empty folder", lambda s: (s / "files" / "empty").rmdir(), "MISSING FOLDER"),
                ("a changed mode", lambda s: os.chmod(s / "files" / "topics" / "run.sh", 0o644), "MODE CHANGED")):
            d = t / ("bad-" + code.replace(" ", "-").lower())
            shutil.copytree(snap, d, symlinks=True)
            os.remove(d / "DRILL-RECEIPT.json")
            fn(d)
            rc, out = run([sn, "verify", d])
            rc2, _ = run([sn, "drill", d, "--scratch", t / ("s-" + d.name)])
            expect(f"snapshot: {label} fails verify as {code} and the drill restores nothing",
                   rc == 1 and f"FAIL {code}" in out and rc2 == 1 and not (d / "DRILL-RECEIPT.json").exists()
                   and not (t / ("s-" + d.name)).exists())
        # The gate.
        rec = t / "REMEDIATION-RECORD.md"
        _rc, stamp = run([sn, "stamp", snap])
        lines = [l for l in stamp.splitlines() if l.startswith("- ")]
        rec.write_text("# Remediation Record\n\n## Stage 0: Snapshot\n\n" + "\n".join(lines) + "\n\n## Stage 1: Diagnose\n")
        rc, out = run([sn, "gate", "--record", rec, "--memory", mem])
        expect("gate: a record citing the drilled snapshot passes, memory unchanged",
               rc == 0 and "unchanged since the snapshot" in out)

        def gate_fails(label, text, memory=mem):
            r2 = t / ("rec-" + re.sub(r"\W+", "-", label) + ".md")
            r2.write_text(text)
            rc, out = run([sn, "gate", "--record", r2, "--memory", memory])
            expect(f"gate: {label} fails", rc == 1 and "  FAIL " in out)
        full = rec.read_text()
        gate_fails("a record with no Stage 0 lines", "# Remediation Record\n\n## Stage 0: Snapshot\n\n## Stage 1: Diagnose\n")
        gate_fails("a drill not marked PASS", full.replace("- restore_drill: PASS", "- restore_drill: NOT RUN"))
        gate_fails("Stage 0 lines under another heading", full.replace("## Stage 0: Snapshot", "## Notes"))
        gate_fails("a manifest reference whose sha256 is wrong", re.sub(
            r"(snapshot_manifest: \S+ sha256:)[0-9a-f]{64}", lambda m: m.group(1) + "0" * 64, full))
        other = t / "snap-other"
        run([sn, "take", mem, "--dest", other])
        gate_fails("a receipt from another snapshot's drill", full.replace(str(snap / "SNAPSHOT-MANIFEST.json"),
                   str(other / "SNAPSHOT-MANIFEST.json")).replace(
                   re.search(r"snapshot_manifest: \S+ sha256:([0-9a-f]{64})", full).group(1),
                   hashlib.sha256((other / "SNAPSHOT-MANIFEST.json").read_bytes()).hexdigest()))
        mem2 = t / "memory-2"
        shutil.copytree(mem, mem2, symlinks=True)
        (mem2 / "topics" / "boat.md").write_text("A different sample boat.\n")
        gate_fails("a snapshot of another memory folder", full, mem2)
        bad = t / "snap-bad"
        shutil.copytree(snap, bad, symlinks=True)
        (bad / "files" / "MEMORY.md").write_text("changed\n")
        gate_fails("a snapshot that no longer verifies", full.replace(str(snap), str(bad)))
        (mem / "topics" / "boat.md").write_text("The sample boat is green now.\n")
        rc, out = run([sn, "gate", "--record", rec, "--memory", mem])
        expect("gate: a memory folder changed since the snapshot still passes and says how many files differ",
               rc == 0 and "CHANGED SINCE SNAPSHOT: 1 files" in out)
        # Stage 1 refuses without Stage 0. These two runs point emit at an empty stand-in tree, never this
        # one: if the gate ever broke, emit would go on to diagnose, and diagnosing this tree runs this
        # self-test again, without end. With the stand-in it fails fast instead.
        stub = t / "stand-in-tree"
        stub.mkdir()
        store = t / "store"
        deny = t / "deny.json"
        deny.write_text(json.dumps({"names": ["Synthetic Nobody"]}) + "\n")
        rc, out = run([af_path, "emit", stub, "--denylist", deny, "--store", store, "--memory", mem])
        expect("Stage 1: emit with a memory folder and no record is refused, nothing written",
               rc == 2 and "Stage 1 needs Stage 0" in out and not store.exists())
        r3 = t / "rec-no-drill.md"
        r3.write_text(full.replace("- restore_drill: PASS", "- restore_drill: FAIL"))
        rc, out = run([af_path, "emit", stub, "--denylist", deny, "--store", store, "--memory", mem, "--record", r3])
        expect("Stage 1: emit with a record whose drill did not pass is refused, nothing written",
               rc == 2 and "Stage 0 gate failed" in out and not store.exists())
    return ok, total


def track_drills(here, fails):
    """Returns (drills as expected, drills run). Increment 4: anchor_track.py on a synthetic memory folder, its
    snapshot, and a findings store filed from a made-up run (no diagnose here, so the self-test never calls
    itself). Everything lives in a temporary folder."""
    import shutil
    py = sys.executable
    sn, tk = str(here / "anchor_snapshot.py"), str(here / "anchor_track.py")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(here))
    import anchor_findings as af
    from anchor_diagnose import dir_hash
    ok = total = 0
    today = "2026-12-16"

    def run(argv):
        r = subprocess.run([py, "-I"] + [str(a) for a in argv], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def expect(label, good):
        nonlocal ok, total
        total += 1
        if good:
            ok += 1
        else:
            fails.append(f"drill '{label}'")

    def setup(t, name, findings_spec):
        """A memory folder, its drilled snapshot, a record from the template, and a store with version 1."""
        b = t / name
        mem = b / "memory"
        (mem / "topics").mkdir(parents=True)
        (mem / "MEMORY.md").write_text("# Memory\n- [boat](topics/boat.md)\n")
        (mem / "topics" / "boat.md").write_text("# Boat\nThe sample boat has 3 items aboard.\n"
                                                 "The sample shed has 4 items (2026-11-01).\n")
        (mem / "topics" / "old.md").write_text("Old sample notes.\n")
        run([sn, "take", mem, "--dest", b / "snap"])
        rc, out = run([sn, "drill", b / "snap", "--scratch", b / "scratch"])
        tpl = (here.parent / "templates" / "REMEDIATION-RECORD.template.md").read_text()
        for line in out.splitlines():
            m = re.match(r"^- (\w+): ", line)
            if m:
                tpl = re.sub(rf"^- {m.group(1)}: .*$", lambda _m: line, tpl, flags=re.M)
        tpl = re.sub(r"^- guard_baseline: .*$", "- guard_baseline: none sha256:none", tpl, flags=re.M)
        rec = b / "REMEDIATION-RECORD.md"
        rec.write_text(tpl)
        th = hashlib.sha256(b"synthetic tree").hexdigest()
        found = []
        for loc, cls, check, ps in findings_spec:
            span = hashlib.sha256(("synthetic " + loc).encode()).hexdigest()
            found.append({"finding_id": af.h(f"{check}\0{loc}\0{span}")[:16], "check_id": check,
                          "checker_version": af.CHECKER_VERSION, "tree_hash": th, "layer": "memory",
                          "location": loc, "class": cls, "evidence": {"reason": cls, "span_sha256": span},
                          "provenance_state": ps, "candidates": []})
        runs = [{"check_id": c, "layer": "memory", "exit_code": 1 if found else 0, "verdict": "FAIL" if found else "PASS"}
                for c in ("memory_orphans", "memory_provenance")]
        (b / "store").mkdir()
        code = af.file_run(b / "store", {"diagnose_version": "synthetic", "tree_hash": th, "memory_hash": dir_hash(mem),
                                          "runs": runs, "findings": found}, "path")[0]
        return b, mem, rec, code == 0 and rc == 0

    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        spec = [("topics/boat.md:2", "prov_unstamped", "memory_provenance", "unstamped"),
                ("topics/old.md:1", "orphan_file", "memory_orphans", None)]
        b, mem, rec, made = setup(t, "dirty", spec)
        expect("track: synthetic folder, drilled snapshot and store made", made)

        def tr(*argv):
            return run([tk] + list(argv) + ["--record", rec, "--memory", mem, "--store", b / "store"])

        def same(fn):
            before = rec.read_bytes()
            rc, out = fn()
            return rc, out, rec.read_bytes() == before

        rc, out, kept = same(lambda: tr("pass", "1"))
        expect("track: a pass with no cutoff in the record is refused, exit 2, nothing written",
               rc == 2 and "no cutoff in the record" in out and kept)
        expect("track: findings files Stage 1", tr("findings")[0] == 0)
        rc, out, kept = same(lambda: tr("triage"))
        expect("track: a dirty list blocks triage until a mode is chosen, exit 3, nothing written",
               rc == 3 and "choose a mode" in out and kept)
        rc, out = tr("mode", "--set", "gated", "--approved-by", "owner")
        expect("track: the mode is refused before the report is marked seen", rc == 3)
        tr("seen")
        expect("track: gated mode recorded at the boundary before Stage 2",
               tr("mode", "--set", "gated", "--approved-by", "owner")[0] == 0 and "| M-0001 | before Stage 2 | gated | owner |" in rec.read_text())
        rc, out, kept = same(lambda: tr("triage"))
        expect("track: Gated triage blocks on both undecided classes, exit 3, nothing written",
               rc == 3 and "2 of 2 classes" in out and kept)
        tr("decide", "--class", "orphan_file", "--action", "archive", "--approved-by", "owner")
        rc, out, kept = same(lambda: tr("triage"))
        expect("track: one class decided, the other still blocks", rc == 3 and "1 of 2 classes" in out and kept)
        rc, out, kept = same(lambda: tr("mode", "--set", "automated", "--approved-by", "owner"))
        expect("track: a mode switch in the middle of a stage is refused and names the next boundary",
               rc == 2 and "before Stage 3" in out and kept)
        rc, out = tr("decide", "--class", "orphan_file", "--action", "keep", "--approved-by", "owner")
        expect("track: a recorded decision is not changed", rc == 2)
        tr("decide", "--class", "prov_unstamped", "--action", "flag", "--approved-by", "owner")
        rc, out = tr("triage")
        v1 = json.loads((b / "store" / "findings-v0001.json").read_text())
        v2p = b / "store" / "findings-v0002.json"
        v2 = json.loads(v2p.read_text()) if v2p.exists() else {"findings": []}
        expect("track: triage files version 2 with each finding's decision id; version 1 keeps null",
               rc == 0 and all(f["decision_id"] is None for f in v1["findings"]) and
               sorted(str(f["decision_id"]) for f in v2["findings"]) == ["D-0001", "D-0002"] and
               all(f["transitions"] == g["transitions"] for f, g in zip(v1["findings"], v2["findings"])))
        expect("track: the store still validates after triage", af.validate_store(b / "store") == [])
        rc, out, kept = same(lambda: tr("cutoff", "--today", today))
        expect("track: Gated cutoff blocks on the user's approval, exit 3, nothing written",
               rc == 3 and kept and not (b / "PROVENANCE-CONFIG.json").exists())
        rc, out, kept = same(lambda: tr("cutoff", "--approved-by", "owner", "--date", "2026-12-17", "--today", today))
        expect("track: a cutoff in the future is refused", rc == 2 and kept)
        stale = b / "PROVENANCE-CONFIG.json"
        stale.write_text("{}\n")
        rc, out, kept = same(lambda: tr("cutoff", "--approved-by", "owner", "--today", today))
        expect("track: a config left next to the record (not cited by it) refuses the cutoff, untouched",
               rc == 2 and "already exists" in out and kept and stale.read_text() == "{}\n" and
               not (b / "LEGACY-MANIFEST.md").exists())
        stale.unlink()
        rc, out = tr("cutoff", "--approved-by", "owner", "--today", today)
        man = (b / "LEGACY-MANIFEST.md").read_text() if (b / "LEGACY-MANIFEST.md").exists() else ""
        expect("track: the cutoff writes config and manifest once; the manifest cites the decision id",
               rc == 0 and "| topics/boat.md | 2 | D-0002 |" in man and "orphan" not in man)
        expect("track: the cutoff date sits only in the config",
               (b / "PROVENANCE-CONFIG.json").exists() and today in (b / "PROVENANCE-CONFIG.json").read_text() and
               today not in rec.read_text() and today not in man)
        rc, out, kept = same(lambda: tr("cutoff", "--approved-by", "owner", "--today", today))
        expect("track: a second cutoff is refused", rc == 2 and "once" in out and kept)
        rc, out, kept = same(lambda: tr("pass", "1"))
        expect("track: Gated pass 1 blocks on its approval", rc == 3 and kept)
        expect("track: a switch to Automated at the boundary before Stage 4 is recorded",
               tr("mode", "--set", "automated", "--approved-by", "owner")[0] == 0)
        rc, out = tr("pass", "1")
        expect("track: Automated pass 1 blocks until the up-front approval", rc == 3 and "up-front" in out)
        tr("approve", "--scope", "upfront", "--approved-by", "owner")
        rc, out, kept = same(lambda: tr("pass", "1"))
        expect("track: pass 1 passes its entry rules, then refuses a findings list made for another tree, "
               "exit 2, nothing filed, the marker unchanged",
               rc == 2 and "file a new version first" in out and kept)
        expect("track: pass 2 before pass 1 is refused", tr("pass", "2")[0] == 2)
        expect("track: a stamp dated before the cutoff is refused, one on it allowed",
               tr("stamp-date", "--date", "2026-12-15", "--today", today)[0] == 2 and
               tr("stamp-date", "--date", today, "--today", today)[0] == 0)
        boat = mem / "topics" / "boat.md"
        orig = boat.read_text()
        boat.write_text(orig.replace("3 items aboard.", "3 items aboard (2026-12-01)."))
        rc1, out1 = tr("retro-check")
        rc2, out2 = tr("pass", "1")
        expect("track: a retro-stamp is caught by retro-check (exit 1) and refuses the pass (exit 2)",
               rc1 == 1 and "RETRO-STAMP topics/boat.md:2" in out1 and rc2 == 2 and "retro-stamp" in out2)
        boat.write_text(orig)
        (mem / "topics" / "shed.md").write_text("The sample shed has 4 items (2026-11-01).\n")
        expect("track: a stamped line moved as it was is not a retro-stamp", tr("retro-check")[0] == 0)
        (mem / "topics" / "shed.md").unlink()
        cfg = b / "PROVENANCE-CONFIG.json"
        good_cfg = cfg.read_bytes()
        cfg.write_bytes(good_cfg.replace(today.encode(), b"2026-12-01"))
        rc1, out1 = tr("pass", "1")
        rc2, out2 = tr("check")
        expect("track: a config changed after the cutoff refuses the pass and fails check, naming the sha",
               rc1 == 2 and "does not match the record" in out1 and rc2 == 1 and "does not match the record" in out2)
        cfg.write_bytes(good_cfg)
        rc, out = tr("check")
        expect("track: check PASS on the finished record", rc == 0 and "RESULT: PASS" in out)
        text = rec.read_text()
        rec.write_text(text.replace("in remediation (Stage 4, pass 1)", "in remediation (Stage 2)"))
        expect("track: check fails a status line that does not match the record", tr("check")[0] == 1)
        rec.write_text(text)

        b, mem, rec, made = setup(t, "zero", [])
        rc, out = tr("findings")
        rc2, out2 = tr("run", "--today", today)
        text = rec.read_text()
        mode_rows = [l for l in text.splitlines() if l.startswith("| M-")]
        expect("track: zero findings: triage and cutoff auto-recorded, no decision or mode asked, then a pass "
               "waits for a mode",
               made and rc == 0 and rc2 == 3 and "no classes to triage (auto-recorded, zero findings)" in text and
               "- cutoff_by: auto (zero findings)" in text and not mode_rows and "choose a mode" in out2 and
               "Stage 4, pass 1" in text)
        tpl = (here.parent / "templates" / "REMEDIATION-RECORD.template.md").read_text()
        expect("track: the template pre-selects no mode", not any(l.startswith("| M-") for l in tpl.splitlines()))
    return ok, total


def pass_drills(here, fails):
    """Returns (drills as expected, drills run). Increment 5: anchor_track.py pass N on a synthetic memory folder.
    The tree is a stand-in: a copy of this tree whose self_test.py is a two-line stub, so the diagnose behind
    emit runs the seven memory checks for real and cannot call the self-test again. Everything
    lives in a temporary folder; this tree is never written."""
    import shutil
    py = sys.executable
    ok = total = 0
    today = "2026-12-16"

    def run(argv):
        r = subprocess.run([py, "-I", "-B"] + [str(a) for a in argv], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def expect(label, good):
        nonlocal ok, total
        total += 1
        if good:
            ok += 1
        else:
            fails.append(f"drill '{label}'")

    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        st_tree = t / "tree"
        shutil.copytree(here.parent, st_tree, ignore=shutil.ignore_patterns("__pycache__"))
        (st_tree / "checks" / "self_test.py").write_text(
            'print("stand-in self-test for the pass drills: it runs nothing")\nprint("RESULT: PASS")\n')
        C = st_tree / "checks"
        b = t / "work"
        mem = b / "memory"
        (mem / "topics").mkdir(parents=True)
        (mem / "MEMORY.md").write_text("# Memory\n- The sample boat: topics/boat.md\n- Live status: NOW.md\n")
        (mem / "NOW.md").write_text("# Now\n- [ ] Wax the sample hull. exp:2027-01-20\n")
        (mem / "topics" / "boat.md").write_text("# Boat\n- The sample boat is blue.\n")
        run([C / "anchor_snapshot.py", "take", mem, "--dest", b / "snap"])
        rc, out = run([C / "anchor_snapshot.py", "drill", b / "snap", "--scratch", b / "scratch"])
        tpl = (st_tree / "templates" / "REMEDIATION-RECORD.template.md").read_text()
        for line in out.splitlines():
            m = re.match(r"^- (\w+): ", line)
            if m:
                tpl = re.sub(rf"^- {m.group(1)}: .*$", lambda _m: line, tpl, flags=re.M)
        tpl = re.sub(r"^- guard_baseline: .*$", "- guard_baseline: none sha256:none", tpl, flags=re.M)
        rec = b / "REMEDIATION-RECORD.md"
        rec.write_text(tpl)
        deny = t / "deny.json"
        deny.write_text('{"names": ["Qzxvlorpwyk"]}\n')

        def emit(day=None):
            return run([C / "anchor_findings.py", "emit", st_tree, "--denylist", deny, "--store", b / "store",
                        "--memory", mem, "--record", rec, "--today", day or today])

        def tr(*argv):
            return run([C / "anchor_track.py"] + list(argv) + ["--record", rec, "--memory", mem, "--store", b / "store"])

        def rows():
            return [[c.strip() for c in l.strip().strip("|").split("|")] for l in rec.read_text().splitlines()
                    if re.match(r"^\| [1-7] \| memory_", l)]

        def marker():
            m = re.search(r"^- status: (.*)$", rec.read_text(), re.M)
            return m.group(1) if m else ""

        rc, out = emit()
        tr("findings")
        rc2, out2 = tr("run", "--today", today)
        tr("seen")
        rc3, _o = tr("mode", "--set", "automated", "--approved-by", "owner")
        rc4, _o = tr("approve", "--scope", "upfront", "--approved-by", "owner")
        expect("pass: synthetic folder made, emitted through the gate, cutoff recorded, Automated approved",
               rc == 0 and rc2 == 3 and rc3 == 0 and rc4 == 0 and "Stage 4, pass 1" in marker())
        before = rec.read_bytes()
        rc, out = tr("pass", "2", "--today", today)
        expect("pass: pass 2 before pass 1 is refused, exit 2, nothing written", rc == 2 and rec.read_bytes() == before)
        rc, out = tr("pass", "1", "--today", today)
        r = rows()
        gp = b / "gate-outputs" / (r[0][3] + ".txt") if r else b / "none"
        expect("pass: pass 1 runs its one gate on a clean folder: PASS, one 7-cell row, marker to pass 2",
               rc == 0 and len(r) == 1 and len(r[0]) == 7 and r[0][1] == "memory_index_budget" and r[0][6] == "PASS"
               and "Stage 4, pass 2" in marker())
        expect("pass: the gate output is filed by its sha256 next to the record",
               gp.is_file() and hashlib.sha256(gp.read_bytes()).hexdigest() == (r[0][3] if r else ""))
        sys.path.insert(0, str(here))
        from anchor_diagnose import dir_hash
        expect("pass: the row names the tree and memory folder hashes it is valid for",
               bool(r) and r[0][4] == dir_hash(st_tree) and r[0][5] == dir_hash(mem))
        now = mem / "NOW.md"
        good_now = now.read_text()
        now.write_text(good_now + "- [ ] Check the sample trailer lights.\n")
        before = rec.read_bytes()
        rc, out = tr("pass", "2", "--today", today)
        expect("pass: a memory change after the list was filed refuses the pass until a new list, exit 2",
               rc == 2 and "file a new version first" in out and rec.read_bytes() == before)
        emit()
        rc, out = tr("pass", "2", "--today", today)
        expect("pass: pass 2 passes on the new list (orphans untouched by the NOW.md defect)",
               rc == 0 and "Stage 4, pass 3" in marker())
        emit("2027-06-01")
        before = rec.read_bytes()
        rc, out = tr("pass", "3", "--today", today)
        expect("pass: a list whose findings differ from what the gate finds now (filed with another --today) is "
               "refused, exit 2, nothing written", rc == 2 and "must match by ids" in out and rec.read_bytes() == before)
        emit()
        rc, out = tr("pass", "3", "--today", today)
        r = rows()
        expect("pass: pass 3 FAILs on an item with no expiry: exit 1, a FAIL row filed, the marker does not move",
               rc == 1 and r[-1][0] == "3" and r[-1][6] == "FAIL" and "Stage 4, pass 3" in marker())
        before = rec.read_bytes()
        rc, out = tr("pass", "4", "--today", today)
        expect("pass: pass 4 after pass 3 FAILed is refused, nothing written", rc == 2 and rec.read_bytes() == before)
        now.write_text(good_now)
        emit("2027-06-01")
        before = rec.read_bytes()
        rc, out = tr("pass", "3", "--today", today)
        expect("pass: a list whose verdict differs from the gate's (filed with another --today) is refused naming "
               "--today, exit 2, nothing written", rc == 2 and "--today" in out and rec.read_bytes() == before)
        emit()
        rc, out = tr("pass", "3", "--today", today)
        expect("pass: repaired, refiled, pass 3 PASSes and the marker moves to pass 4",
               rc == 0 and "Stage 4, pass 4" in marker() and [x[6] for x in rows()] == ["PASS", "PASS", "FAIL", "PASS"])
        rc, out = tr("check")
        expect("pass: check PASS with a FAIL row kept as history", rc == 0 and "3 of 7 passes PASS" in out)
        r = rows()
        gp = b / "gate-outputs" / (r[-1][3] + ".txt")
        keep = gp.read_bytes()
        gp.write_bytes(keep + b"tampered\n")
        rc, out = tr("check")
        expect("pass: check FAILs a gate output whose bytes no longer match its row", rc == 1)
        gp.write_bytes(keep)
        text = rec.read_text()
        rec.write_text(text.replace(f"| 1 | memory_index_budget |", f"| 1 | memory_orphans |", 1))
        rc, out = tr("check")
        expect("pass: check FAILs a row whose gate is not that pass's one check", rc == 1)
        rec.write_text(text)
        (mem / "MEMORY.md").write_text((mem / "MEMORY.md").read_text() + "- padding " + "a" * 18100 + "\n")
        emit()
        before = rec.read_bytes()
        rc, out = tr("pass", "4", "--today", today)
        expect("pass: an earlier gate that fails again in the new list refuses the next pass",
               rc == 2 and "pass 1" in out and rec.read_bytes() == before)
    return ok, total


def prep_drills(here, fails):
    """Returns (drills as expected, drills run). Increment 6: anchor_track.py prep (1 guard carry, 2 re-hash,
    3 check) on synthetic memory folders, once with the guard absent and once with it present and a stamp
    dropped. Stand-in tree as in the pass drills; everything lives in a temporary folder."""
    import shutil
    py = sys.executable
    ok = total = 0
    today = "2026-12-16"
    stamped = "- The sample shelf holds 40 items of glaze stock (counted 2026-12-10)."
    dropped = "- The sample shelf holds 40 items of glaze stock."

    def run(argv):
        r = subprocess.run([py, "-I", "-B"] + [str(a) for a in argv], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def expect(label, good):
        nonlocal ok, total
        total += 1
        if good:
            ok += 1
        else:
            fails.append(f"drill '{label}'")

    def prow(rec):
        return [[c.strip() for c in l.strip().strip("|").split("|")] for l in rec.read_text().splitlines()
                if re.match(r"^\| P-\d{4} \|", l)]

    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        st_tree = t / "tree"
        shutil.copytree(here.parent, st_tree, ignore=shutil.ignore_patterns("__pycache__"))
        (st_tree / "checks" / "self_test.py").write_text(
            'print("stand-in self-test for the prep drills: it runs nothing")\nprint("RESULT: PASS")\n')
        C = st_tree / "checks"
        deny = t / "deny.json"
        deny.write_text('{"names": ["Qzxvlorpwyk"]}\n')

        def folder(tag, guard):
            b = t / tag
            mem = b / "memory"
            (mem / "topics").mkdir(parents=True)
            (mem / "MEMORY.md").write_text("# Memory\n- The sample shelf: topics/shelf.md\n- Live status: NOW.md\n")
            (mem / "NOW.md").write_text("# Now\n- [ ] Dust the sample shelf. exp:2027-01-20\n")
            (mem / "topics" / "shelf.md").write_text("# Shelf\n" + stamped + "\n")
            run([C / "anchor_snapshot.py", "take", mem, "--dest", b / "snap"])
            rc, out = run([C / "anchor_snapshot.py", "drill", b / "snap", "--scratch", b / "scratch"])
            tpl = (st_tree / "templates" / "REMEDIATION-RECORD.template.md").read_text()
            for line in out.splitlines():
                m = re.match(r"^- (\w+): ", line)
                if m:
                    tpl = re.sub(rf"^- {m.group(1)}: .*$", lambda _m: line, tpl, flags=re.M)
            cfg = None
            gb = "- guard_baseline: none sha256:none"
            if guard:
                cfg = b / "guard.json"
                cfg.write_text(json.dumps({"memory_dir": str(mem), "checks_dir": str(C), "snap_dir": str(b / "gsnaps"),
                                           "log_dir": str(b / "glogs"), "ref_salt": "a sample salt for the prep drills only",
                                           "topic_globs": ["topics/*.md"]}))
                run([C / "anchor_guard.py", "--config", cfg, "snapshot", "--label", "stage0"])
                man = sorted((b / "gsnaps").glob("*-stage0"))[-1] / "manifest.json"
                shutil.copyfile(man, b / "GUARD-BASELINE.json")
                gb = f"- guard_baseline: GUARD-BASELINE.json sha256:{_sha(b / 'GUARD-BASELINE.json')}"
            tpl = re.sub(r"^- guard_baseline: .*$", lambda _m: gb, tpl, flags=re.M)
            rec = b / "REMEDIATION-RECORD.md"
            rec.write_text(tpl)

            def tr(*argv):
                return run([C / "anchor_track.py"] + list(argv) + ["--record", rec, "--memory", mem,
                                                                  "--store", b / "store"])
            rc1, _ = run([C / "anchor_findings.py", "emit", st_tree, "--denylist", deny, "--store", b / "store",
                          "--memory", mem, "--record", rec, "--today", today] + (["--guard-config", cfg] if cfg else []))
            return b, mem, rec, cfg, tr, rc == 0 and rc1 in (0, 1)

        def prep(tr, cfg, *extra):
            return tr("prep", "--denylist", deny, "--today", today, *((["--guard-config", cfg]) if cfg else []), *extra)

        b, mem, rec, cfg, tr, made = folder("absent", guard=False)
        before = rec.read_bytes()
        rc, out = prep(tr, None)
        expect("prep: before Stage 5 refused naming the stage, exit 2, nothing written",
               made and rc == 2 and "proof runs start at Stage 5" in out and rec.read_bytes() == before)
        tr("findings"); tr("seen")
        tr("mode", "--set", "automated", "--approved-by", "drill")
        tr("approve", "--scope", "upfront", "--approved-by", "drill")
        rc0, _ = tr("run", "--today", today)
        rc, out = prep(tr, None)
        r = prow(rec)
        expect("prep, guard absent: exit 0; rows 1 guard carry, 2 re-hash, 3 check, in order",
               rc0 == 0 and rc == 0 and [x[1] for x in r] == ["1 guard carry", "2 re-hash", "3 check"])
        expect("prep, guard absent: step 1 records the absence (ABSENT, no events), never assumes it",
               r and r[0][6].startswith("ABSENT: Stage 0 records no guard") and r[0][2] == "none")
        expect("prep, guard absent: the check row names the re-hash hashes and a new list, PASS",
               len(r) == 3 and (r[2][4], r[2][5]) == (r[1][4], r[1][5]) and r[2][2].startswith("findings-v")
               and r[2][6] == "PASS")
        rc, out = tr("check")
        expect("prep: anchor_track check PASS on the proof input rows", rc == 0)
        gx = b / "guard-x.json"
        gx.write_text(json.dumps({"memory_dir": str(mem), "checks_dir": str(C), "snap_dir": str(b / "gx-snaps"),
                                  "log_dir": str(b / "gx-logs"), "ref_salt": "a sample salt for the prep drills only"}))
        (b / "gx-snaps").mkdir(); (b / "gx-logs").mkdir()
        before = rec.read_bytes()
        rc, out = prep(tr, gx)
        expect("prep: a guard config when Stage 0 records no guard is refused, exit 2, nothing written",
               rc == 2 and rec.read_bytes() == before)
        text = rec.read_text()
        lines = [l for l in text.splitlines() if l.startswith("| P-0001 |")]
        rec.write_text(text.replace(lines[1] + "\n" + lines[2], lines[2] + "\n" + lines[1], 1))
        rc, out = tr("check")
        expect("prep: a run whose rows show the check before the re-hash fails check", rc == 1)
        rec.write_text(text)

        b, mem, rec, cfg, tr, made = folder("present", guard=True)
        tr("findings"); tr("seen")
        tr("mode", "--set", "automated", "--approved-by", "drill")
        tr("approve", "--scope", "upfront", "--approved-by", "drill")
        rc0, _ = tr("run", "--today", today)
        p = mem / "topics" / "shelf.md"
        p.write_text(p.read_text().replace(stamped, dropped))
        rc, out = prep(tr, cfg)
        r = prow(rec)
        got = [l for l in p.read_text().splitlines() if "40 items" in l]
        expect("prep, guard present: a dropped stamp a snapshot line proves is carried byte-identical; exit 0",
               made and rc0 == 0 and rc == 0 and got == [dropped + " [carried 2026-12-10]"]
               and r and r[0][6] == "DONE: carried 1, ambiguous 0, no coverage 0, write skipped 0"
               and r[2][6] == "PASS")
        ev = re.match(r"^(carry-events/[0-9a-f]{64}\.json) sha256:", r[0][2]) if r else None
        evd = json.loads((b / ev.group(1)).read_text()) if ev else {}
        expect("prep, guard present: the carry is a recorded, attributed proof-run input",
               [(e["event"], e["attribution"]) for e in evd.get("events", [])] == [("carried", "platform")])
        rc, out = tr("check")
        expect("prep, guard present: anchor_track check PASS", rc == 0)
        rc, out = prep(tr, None)
        r = prow(rec)
        expect("prep, guard removed: recorded as ABSENT, the check NOT RUN, exit 1",
               rc == 1 and r[-3][6].startswith("ABSENT: no guard config named") and r[-1][6].startswith("NOT RUN"))
    return ok, total

def late_drills(here, fails):
    """Returns (drills as expected, drills run). Increment 7: a repair that moves a flagged line files its
    finding under a new id with no decision id; anchor_track check names it against the decision its class
    got at triage, open while the line is still flagged and resolved once it is fixed. Stand-in tree as in
    the pass drills; everything lives in a temporary folder."""
    import shutil
    py = sys.executable
    ok = total = 0
    today = "2026-12-16"
    bare = "- The sample shelf holds 40 items of glaze stock."
    fixed = "- The sample shelf holds 40 items of glaze stock (counted on the shelf, 2026-12-16)."
    added = "- The sample shelf stands in the back room (noted 2026-12-10)."

    def run(argv):
        r = subprocess.run([py, "-I", "-B"] + [str(a) for a in argv], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def expect(label, good):
        nonlocal ok, total
        total += 1
        if good:
            ok += 1
        else:
            fails.append(f"drill '{label}'")

    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        st_tree = t / "tree"
        shutil.copytree(here.parent, st_tree, ignore=shutil.ignore_patterns("__pycache__"))
        (st_tree / "checks" / "self_test.py").write_text(
            'print("stand-in self-test for the late-finding drills: it runs nothing")\nprint("RESULT: PASS")\n')
        C = st_tree / "checks"
        deny = t / "deny.json"
        deny.write_text('{"names": ["Qzxvlorpwyk"]}\n')
        b = t / "late"
        mem = b / "memory"
        (mem / "topics").mkdir(parents=True)
        (mem / "MEMORY.md").write_text("# Memory\n- The sample shelf: topics/shelf.md\n- Live status: NOW.md\n")
        (mem / "NOW.md").write_text("# Now\n- [ ] Dust the sample shelf. exp:2027-01-20\n")
        shelf = mem / "topics" / "shelf.md"
        shelf.write_text("# Shelf\n" + bare + "\n")
        run([C / "anchor_snapshot.py", "take", mem, "--dest", b / "snap"])
        rc, out = run([C / "anchor_snapshot.py", "drill", b / "snap", "--scratch", b / "scratch"])
        tpl = (st_tree / "templates" / "REMEDIATION-RECORD.template.md").read_text()
        for line in out.splitlines():
            m = re.match(r"^- (\w+): ", line)
            if m:
                tpl = re.sub(rf"^- {m.group(1)}: .*$", lambda _m: line, tpl, flags=re.M)
        tpl = re.sub(r"^- guard_baseline: .*$", lambda _m: "- guard_baseline: none sha256:none", tpl, flags=re.M)
        rec = b / "REMEDIATION-RECORD.md"
        rec.write_text(tpl)
        emit = [C / "anchor_findings.py", "emit", st_tree, "--denylist", deny, "--store", b / "store",
                "--memory", mem, "--record", rec, "--today", today]

        def tr(*argv):
            return run([C / "anchor_track.py"] + list(argv) + ["--record", rec, "--memory", mem, "--store", b / "store"])
        run(emit)
        tr("findings"); tr("seen")
        tr("mode", "--set", "automated", "--approved-by", "drill")
        tr("approve", "--scope", "upfront", "--approved-by", "drill")
        rc0, _ = tr("run", "--today", today)
        rc, out = tr("check")
        dec = re.findall(r"^\| (D-\d{4}) \| prov_unstamped \|", rec.read_text(), re.M)
        expect("late findings: none yet after triage, and check says 0",
               rc0 == 1 and rc == 0 and "findings first filed after triage: 0" in out and len(dec) == 1)
        shelf.write_text("# Shelf\n" + added + "\n" + bare + "\n")
        run(emit)
        rc, out = tr("check")
        expect("late findings: a moved, still-flagged line is named open under its class's triage decision",
               rc == 0 and dec and f"findings first filed after triage: 1, by the decision their class got at "
               f"triage: {dec[0]}: 1 (0 resolved, 1 open)" in out)
        shelf.write_text("# Shelf\n" + added + "\n" + fixed + "\n")
        run(emit)
        rc1, _ = tr("run", "--today", today)
        rc, out = tr("check")
        expect("late findings: once fixed, the same finding is named resolved; check PASS",
               rc1 == 0 and rc == 0 and dec and f"{dec[0]}: 1 (1 resolved, 0 open)" in out)
    return ok, total


def incident_drills(here, fails):
    """Returns (drills as expected, drills run). Failure reports for the closed beta (plan amendment 8, added
    in 1.4.0-beta.1): anchor_incident writes the report first, keeps the queue outside the tree, files only a
    body that passes the scrub and the template check, and anchor_status and check_updates count what is
    unfiled. A copy of this tree and a private folder in a temporary folder; nothing is filed or sent."""
    import shutil
    py = sys.executable
    ok = total = 0

    def expect(label, good):
        nonlocal ok, total
        total += 1
        if good:
            ok += 1
        else:
            fails.append(f"drill '{label}'")

    def tree_hash(root):
        h = hashlib.sha256()
        for p in sorted(Path(root).rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                h.update(str(p.relative_to(root)).encode() + b"\0" + p.read_bytes())
        return h.hexdigest()

    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        tree = t / "tree"
        shutil.copytree(here.parent, tree, ignore=shutil.ignore_patterns("__pycache__"))
        # anchor_status runs the self-test among its checks; the copy gets a stand-in so this never recurses
        (tree / "checks" / "self_test.py").write_text(
            'print("stand-in self-test for the incident drills: it runs nothing")\nprint("RESULT: PASS")\n')
        C = tree / "checks"
        priv = t / "private"
        priv.mkdir()
        deny = priv / "deny.json"
        deny.write_text('{"names": ["Qzxvlorpwyk"]}\n')
        empty = t / "private-empty"
        empty.mkdir()
        (empty / "deny.json").write_text('{"names": ["Qzxvlorpwyk"]}\n')
        q = priv / "incidents"
        mem = t / "memory"
        (mem / "topics").mkdir(parents=True)
        (mem / "topics" / "home.md").write_text("- the slip is B9\n")
        (t / "outside.md").write_text("not memory\n")

        def run(*a):
            r = subprocess.run([py, "-I", "-B", C / "anchor_incident.py", a[0], tree, "--denylist", deny] + list(a[1:]),
                               capture_output=True, text=True)
            return r.returncode, r.stdout + r.stderr

        seen = set()

        def newest():
            """The one incident folder the last command added (ids sort by second, then hash, so not by name)."""
            ds = {d for d in q.iterdir() if d.is_dir()} if q.is_dir() else set()
            added = ds - seen
            seen.update(ds)
            return added.pop() if len(added) == 1 else None

        def st(d):
            return json.loads((d / "state.json").read_text())

        def write(name, text):
            p = t / name
            p.write_text(text)
            return p

        before = tree_hash(tree)
        # 1 a planted failure (spec test 1): every field present, body built, queue outside the tree
        seeded_path, seeded_quote = "/".join(["", "home", "qzx", "private", "notes.md"]), '"the slip is B9"'
        out1 = write("out1.txt", f"memory_now: FAIL (NOW.md is over budget)\n"
                                 f"scrub_check: FAIL at {seeded_path}:4 quoting {seeded_quote}\nRESULT: FAIL\n")
        rc, out = run("new", "--stage", "Stage 1 check", "--output", out1,
                      "--memory", mem, "--artifact", "topics/home.md")
        d1 = newest()
        rep = json.loads((d1 / "report.json").read_text()) if d1 else {}
        body = (d1 / "body.md").read_text() if d1 and (d1 / "body.md").is_file() else ""
        title = (d1 / "title.txt").read_text() if d1 and (d1 / "title.txt").is_file() else ""
        expect("incident: a planted failure writes a report with every field and a fileable body (exit 0, queued)",
               rc == 0 and d1 is not None and st(d1) == {"state": "queued"} and body != ""
               and all(k in rep for k in ("version", "build", "stage", "output_verbatim", "verdicts", "artifacts",
                                          "artifact_count", "os", "python", "utc", "id"))
               and rep["output_verbatim"] == out1.read_text().rstrip("\n") and rep["artifact_count"] == 1
               and len(rep["verdicts"]) == 3)
        expect("incident: the queue sits beside the denylist config, and the tree is byte for byte unchanged",
               d1 is not None and d1.parent == q and tree_hash(tree) == before)
        expect("incident: in the body, outside paths, quoted text and the artifact are refs and hashes only",
               seeded_path not in body and seeded_quote not in body and "B9" not in body and "slip" not in body
               and "topics/home.md" not in body and "notes" not in body
               and hashlib.sha256(b"- the slip is B9\n").hexdigest() in body)
        rc, out = run("scrub", "--body", d1 / "body.md")
        rc2, out2 = subprocess.run([py, "-I", "-B", C / "anchor_incident.py", "verify-body", tree, "--body",
                                    d1 / "body.md"], capture_output=True, text=True).returncode, ""
        expect("incident: the body passes the scrub and matches the shipped template field for field (spec test 4)",
               rc == 0 and rc2 == 0 and title.startswith("[incident] Stage 1 check on "))
        # 2 template tampering: one heading changed, one line added
        tb = (d1 / "body.md").read_text()
        bad1 = write("bad1.md", tb.replace("### Stage", "### Stage name", 1))
        bad2 = write("bad2.md", tb + "Also, here is what happened.\n")
        r1 = subprocess.run([py, "-I", "-B", C / "anchor_incident.py", "verify-body", tree, "--body", bad1],
                            capture_output=True, text=True)
        r2 = subprocess.run([py, "-I", "-B", C / "anchor_incident.py", "verify-body", tree, "--body", bad2],
                            capture_output=True, text=True)
        expect("incident: a body that strays from the template (a heading changed, a line added) fails verify-body",
               r1.returncode == 1 and r2.returncode == 1)
        # 3 seeded content that must never leave (spec test 2), in positions the redaction does not cover
        out3 = write("out3.txt", "memory_now: FAIL\nQzxvlorpwyk asked to bring the kayak to Harbor Point\n")
        rc, out = run("new", "--stage", "Stage 1 check", "--output", out3)
        d3 = newest()
        expect("incident: a seeded name and a memory sentence in the output keep it local only (exit 3, no body)",
               rc == 3 and d3 != d1 and st(d3)["state"] == "local only" and not (d3 / "body.md").exists()
               and "Qzxvlorpwyk" not in out and "Harbor" not in out)
        rc, out = run("new", "--stage", "check for Qzxvlorpwyk", "--output", out1)
        d3b = newest()
        expect("incident: a denylisted name in the stage keeps it local only, title included",
               rc == 3 and st(d3b)["state"] == "local only" and not (d3b / "title.txt").exists())
        rc, out = run("offer", "--id", d3.name)
        expect("incident: offer refuses an incident kept local only and prints no command",
               rc == 1 and "REFUSED" in out and "gh issue create" not in out)
        # 4 a body changed after it passed: offer runs the scrub again and closes the path
        rc, out = run("new", "--stage", "Stage 1 check", "--output", out1)
        d4 = newest()
        (d4 / "body.md").write_text((d4 / "body.md").read_text().replace("### Build\n", "### Build\nQzxvlorpwyk\n"))
        rc, out = run("offer", "--id", d4.name)
        expect("incident: offer re-scrubs; a body edited to hold a name is refused and kept local only",
               rc == 1 and "REFUSED" in out and "gh issue create" not in out and st(d4)["state"] == "local only")
        # 5 offer, then the user says no (spec test 3): queued, counted, surfaced
        rc, out = run("offer", "--id", d1.name)
        expect("incident: offer on a passing body prints the body and the one command, and files nothing",
               rc == 0 and "gh issue create --repo wexxwuther/anchor-muse-memory" in out
               and st(d1) == {"state": "queued"})
        rc, out = run("decline", "--id", d1.name)
        line = [x for x in run("list")[1].splitlines() if x.startswith("incidents:")]
        expect("incident: a declined incident stays queued and is counted as unfiled",
               rc == 0 and st(d1)["state"] == "declined"
               and line == [f"incidents: 4 unfiled (1 can be filed, 3 kept local only; oldest {min(seen).name}). "
                            f"See 09-FAILURE-LOG.md; anchor_incident.py list names them."])
        r = subprocess.run([py, "-I", "-B", C / "anchor_status.py", tree, "--denylist", deny],
                           capture_output=True, text=True)
        r0 = subprocess.run([py, "-I", "-B", C / "anchor_status.py", tree, "--denylist", empty / "deny.json"],
                            capture_output=True, text=True)
        expect("incident: anchor_status shows the unfiled count on its incidents line, and its exit code is unchanged",
               bool(line) and line[0] in r.stdout.splitlines() and r.returncode == r0.returncode
               and "incidents: none unfiled" in r0.stdout.splitlines())
        (priv / "anchor-update.json").write_text('{"update_check": "off"}\n')
        r = subprocess.run([py, "-I", "-B", C / "check_updates.py", tree, "--denylist", deny],
                           capture_output=True, text=True, env={"PATH": str(t / "nobin")})
        expect("incident: check_updates, even with the update check off, shows the same incidents line (exit 0)",
               r.returncode == 0 and line and line[0] in r.stdout.splitlines())
        # 6 filed: only a real issue address on the repository, only for a passing incident
        bad = [run("filed", "--id", d1.name, "--issue-url", u)[0] for u in (
            "https://github.com/someone/else/issues/3", "https://github.com/wexxwuther/anchor-muse-memory/pull/3",
            "http://github.com/wexxwuther/anchor-muse-memory/issues/3")]
        rc_local = run("filed", "--id", d3.name, "--issue-url",
                       "https://github.com/wexxwuther/anchor-muse-memory/issues/3")[0]
        rc, out = run("filed", "--id", d1.name, "--issue-url",
                      "https://github.com/wexxwuther/anchor-muse-memory/issues/3")
        expect("incident: filed takes only an issue address on the repository, never for a local-only incident",
               bad == [1, 1, 1] and rc_local == 1 and rc == 0 and st(d1)["state"] == "filed")
        # 7 artifacts are files inside --memory; queue inside the tree is refused
        rc_a, _o = run("new", "--stage", "x", "--output", out1, "--memory", mem, "--artifact", "../outside.md")
        rc_b, _o = run("new", "--stage", "x", "--output", out1, "--artifact", "topics/home.md")
        inner = tree / "priv"
        inner.mkdir()
        (inner / "deny.json").write_text('{"names": ["Qzxvlorpwyk"]}\n')
        r = subprocess.run([py, "-I", "-B", C / "anchor_incident.py", "new", tree, "--denylist", inner / "deny.json",
                            "--stage", "x", "--output", out1], capture_output=True, text=True)
        expect("incident: an artifact outside --memory, an artifact with no --memory, and a queue inside the tree "
               "are each refused (exit 1)",
               rc_a == 1 and rc_b == 1 and r.returncode == 1 and not (inner / "incidents").exists())
        shutil.rmtree(inner)
        # 8 the shapes a red-team pass found the repository scrub missing (beta.1): joined names, grouped phone or
        # ID digits and text that is not UTF-8 keep an incident local only; an e-mail in capitals and a home
        # folder path leave only as keyed refs. The values are built here so this file holds none of them.
        phone, idnum = "-".join(["555", "123", "4567"]), "-".join(["123", "45", "6789"])
        home = "/".join(["", "home", "qzv", "notes.md"])
        mail = "QZX.VLOR" + "@" + "EXAMPLE.INVALID"
        rcs, outs = [], []
        for name, data in (("j.txt", "memory_now: FAIL near QzxvlorpwykVexhorl\n".encode()),
                           ("g.txt", f"memory_now: FAIL {phone} and {idnum}\n".encode()),
                           ("l.txt", "memory_now: FAIL Gr\xe9goire\n".encode("latin-1"))):
            (t / name).write_bytes(data)
            rc, out = run("new", "--stage", "Stage 1 check", "--output", t / name)
            dn = newest()
            rcs.append(rc == 3 and st(dn)["state"] == "local only" and not (dn / "body.md").exists())
            outs.append(out)
        expect("incident: a joined name, grouped phone or ID digits, and output that is not UTF-8 each keep it local "
               "only (exit 3, no body)", all(rcs) and not any(phone in o or idnum in o for o in outs))
        (t / "m.txt").write_text(f"scrub_check: FAIL for {mail} at {home}\n")
        rc, out = run("new", "--stage", "Stage 1 check", "--output", t / "m.txt")
        dn = newest()
        bm = (dn / "body.md").read_text() if (dn / "body.md").is_file() else ""
        expect("incident: an e-mail in capitals and a home folder path leave only as keyed refs, never as text",
               rc == 0 and bm and mail.lower() not in bm.lower() and "qzv" not in bm and "e:" in bm and "p:" in bm)
        expect("incident: after every drill the tree is still byte for byte what was shipped",
               tree_hash(tree) == before)
    return ok, total



def render_scope_drills(here, fails):
    """Returns (drills as expected, drills run). Plan amendment 9 (1.4.0-beta.2): a platform-shaped synthetic
    memory (pages reached only by injection, a dated note with a status word, an unstamped count on a rendered
    page) driven from Stage 0 through pass 7 on a stand-in copy of this tree, then Stage 5 setup. Everything
    lives in a temporary folder; this tree is never written."""
    import shutil
    py = sys.executable
    ok = total = 0
    today = "2026-12-20"

    def run(argv):
        r = subprocess.run([py, "-I", "-B"] + [str(a) for a in argv], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def expect(label, good):
        nonlocal ok, total
        total += 1
        if good:
            ok += 1
        else:
            fails.append(f"drill 'render scope: {label}'")

    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        st_tree = t / "tree"
        shutil.copytree(here.parent, st_tree, ignore=shutil.ignore_patterns("__pycache__"))
        (st_tree / "checks" / "self_test.py").write_text(
            'print("stand-in self-test for the render drills: it runs nothing")\nprint("RESULT: PASS")\n')
        C = st_tree / "checks"
        b = t / "work"
        mem = b / "memory"
        for d in ("topics", "people", "notes"):
            (mem / d).mkdir(parents=True)
        (mem / "MEMORY.md").write_text("# Memory\n- The sample boat: topics/boat.md\n- Live status: NOW.md\n")
        (mem / "NOW.md").write_text("# Now\n- [ ] Wax the sample hull. exp:2027-01-20\n")
        (mem / "topics" / "boat.md").write_text("# Boat\n- The sample boat is blue.\n")
        (mem / "people" / "qzx.md").write_text("# Qzx sample page\n- Keeps 48 files in the sample shed.\n")
        (mem / "notes" / "2026-12-01.md").write_text("# Sample note\n- Waiting on the sample dock quote.\n")
        run([C / "anchor_snapshot.py", "take", mem, "--dest", b / "snap"])
        rc, out = run([C / "anchor_snapshot.py", "drill", b / "snap", "--scratch", b / "scratch"])
        tpl = (st_tree / "templates" / "REMEDIATION-RECORD.template.md").read_text()
        for line in out.splitlines():
            m = re.match(r"^- (\w+): ", line)
            if m:
                tpl = re.sub(rf"^- {m.group(1)}: .*$", lambda _m: line, tpl, flags=re.M)
        tpl = re.sub(r"^- guard_baseline: .*$", "- guard_baseline: none sha256:none", tpl, flags=re.M)
        rec = b / "REMEDIATION-RECORD.md"
        rec.write_text(tpl)
        deny = t / "deny.json"
        deny.write_text('{"names": ["Qzxvlorpwyk"]}\n')
        rcfg = t / "render.json"
        rcfg.write_text('{"schema": "render-config/1", "render_files": ["people/*.md", "notes/*.md"]}\n')

        def emit():
            return run([C / "anchor_findings.py", "emit", st_tree, "--denylist", deny, "--store", b / "store",
                        "--memory", mem, "--record", rec, "--today", today])

        def tr(*argv):
            return run([C / "anchor_track.py"] + list(argv) + ["--record", rec, "--memory", mem, "--store", b / "store"])

        def marker():
            m = re.search(r"^- status: (.*)$", rec.read_text(), re.M)
            return m.group(1) if m else ""

        emit()
        tr("findings")
        tr("run", "--today", today)
        tr("seen")
        tr("mode", "--set", "automated", "--approved-by", "owner")
        for cls in ("index_over_cap", "now_expired", "fact_contradiction", "duplicate_rule", "card_not_found"):
            before = rec.read_bytes()
            rc, out = tr("decide", "--class", cls, "--action", "flag", "--approved-by", "owner")
            expect(f"flag is refused for {cls}, nothing written",
                   rc == 2 and "cannot be flagged" in out and rec.read_bytes() == before)
        for cls in ("orphan_file", "prov_unstamped", "status_in_durable"):
            rc, out = tr("decide", "--class", cls, "--action", "flag", "--approved-by", "owner")
            expect(f"flag is recorded for {cls}, a class on the list", rc == 0 and f"{cls} -> flag recorded" in out)
        rc, out = tr("render", "--config", rcfg, "--approved-by", "owner")
        expect("a render config before Stage 3 is refused", rc == 2 and "Stage 3 or Stage 4" in out)
        tr("approve", "--scope", "upfront", "--approved-by", "owner")
        rc, out = tr("run", "--today", today)
        expect("Automated reaches Stage 4 with the orphans, the status line and the unstamped count open",
               "Stage 4, pass 2" in marker())
        for bad, label in (('["NOW.md"]', "NOW.md"), ('["topics/*.md"]', "a topic file"),
                           ('["MEMORY.md"]', "the index")):
            bp = t / "bad-render.json"
            bp.write_text('{"schema": "render-config/1", "render_files": ' + bad + '}\n')
            before = rec.read_bytes()
            rc, out = tr("render", "--config", bp, "--approved-by", "owner")
            expect(f"a render config naming {label} is refused, nothing written",
                   rc == 2 and "agent's own files" in out and rec.read_bytes() == before)
        rc, out = tr("pass", "1", "--today", today)
        rc, out = tr("pass", "2", "--today", today)
        expect("with no render config, pass 2 FAILs on the injected pages (beta.1 behaviour kept)",
               rc == 1 and "render config: not declared" in out)
        expect("with no render config, the split verdict says ANCHOR FAIL and sets nothing aside",
               "  ANCHOR: FAIL, 2 open finding(s) for memory_orphans outside the render scope" in out
               and "  PLATFORM RENDER: PASS, 0 finding(s) on rendered lines; render config not declared; never gates"
               in out)
        rc, out = tr("render", "--config", rcfg, "--approved-by", "owner")
        expect("the render config is declared once in Stage 4 and copied beside the record",
               rc == 0 and re.search(r"^- render_config: render-config/[0-9a-f]{64}\.json sha256:[0-9a-f]{64}$",
                                     rec.read_text(), re.M) is not None)
        rc, out = tr("render", "--config", rcfg, "--approved-by", "owner")
        expect("a second render declaration is refused", rc == 2 and "declared once" in out)
        (mem / "stray.md").write_text("# Stray\n- A sample page nothing points to.\n")
        emit()
        rc, out = tr("pass", "2", "--today", today)
        expect("an orphan on a file that is not rendered still FAILs pass 2, and says so",
               rc == 1 and "not on a rendered line" in out)
        expect("the split verdict at that gate: ANCHOR FAIL for the one orphan, PLATFORM RENDER lists the two",
               "  ANCHOR: FAIL, 1 open finding(s) for memory_orphans outside the render scope" in out
               and "  PLATFORM RENDER: FAIL, 2 finding(s) on rendered lines (orphan_file: 2); never gates" in out)
        (mem / "stray.md").unlink()
        emit()
        rc, out = tr("pass", "2", "--today", today)
        expect("orphans only on rendered pages: pass 2 PASSes and lists them by class, with their flag decision",
               rc == 0 and "render-scoped: 2 open finding(s) (orphan_file: 2 [decision: flag])" in out
               and "agent files exempted: 0" in out)
        splits = {2: out}
        rc, out = tr("pass", "3", "--today", today)
        splits[3] = out
        rc, out = tr("pass", "4", "--today", today)
        splits[4] = out
        expect("the status line on a dated note is set aside: pass 4 PASSes", rc == 0 and "status_in_durable: 1" in out)
        rc5, splits[5] = tr("pass", "5", "--today", today)
        rc6, splits[6] = tr("pass", "6", "--today", today)
        rc, out = tr("pass", "7", "--today", today)
        splits[7] = out
        expect("passes 2 to 7 each print the split verdict: ANCHOR PASS, then PLATFORM RENDER, never gating",
               all(re.search(r"^  ANCHOR: PASS, 0 open finding\(s\) for \w+ outside the render scope$", splits[k], re.M)
                   and re.search(r"^  PLATFORM RENDER: (PASS|FAIL), \d+ finding\(s\) on rendered lines.*; never gates$",
                                 splits[k], re.M) for k in range(2, 8)))
        expect("the split verdict lists the scoped classes at their own gates (passes 2, 4 and 7)",
               "PLATFORM RENDER: FAIL, 2 finding(s) on rendered lines (orphan_file: 2)" in splits[2]
               and "PLATFORM RENDER: FAIL, 1 finding(s) on rendered lines (status_in_durable: 1)" in splits[4]
               and "PLATFORM RENDER: FAIL, 1 finding(s) on rendered lines (prov_unstamped: 1)" in splits[7])
        expect("pass 7 PASSes with the unstamped count on a rendered page set aside", rc == 0 and rc5 == 0 and rc6 == 0)
        expect("the exit state names itself as not a clean pass, on its own line",
               "\nSTAGE 4 COMPLETE WITH FLAGGED CLASSES OUTSTANDING (NOT A CLEAN PASS; IN REMEDIATION, PROOF STILL "
               "REQUIRED)\n" in out)
        expect("the exit state lists every flagged class with its count",
               "flagged class outstanding: orphan_file: 2" in out and "flagged class outstanding: prov_unstamped: 1" in out
               and "flagged class outstanding: status_in_durable: 1" in out)
        rc, sout = tr("status")
        expect("status repeats the exit state and the record stays in remediation",
               "NOT A CLEAN PASS" in sout and marker().startswith("in remediation"))
        everything = out + sout
        for p in st_tree.rglob("*"):
            if p.is_file() and p.suffix in (".py", ".md") and p.name != "self_test.py":
                everything += p.read_text(encoding="utf-8", errors="replace")
        expect("the bare words 'remediation complete' are printed and written nowhere",
               re.search(r"remediation complete", everything, re.I) is None)
        rc, out = tr("check")
        expect("check PASS with the render config cited", rc == 0)
        rp = next((b / "render-config").iterdir())
        keep = rp.read_bytes()
        rp.write_bytes(keep.replace(b"notes/*.md", b"notes/*.mdx"))
        rc, out = run([C / "check_disjoint.py", rec, b / "LEGACY-MANIFEST.md", b / "PROVENANCE-CONFIG.json"])
        expect("a render config changed after it was declared is REFERENCE DRIFT", rc == 1 and "REFERENCE DRIFT" in out)
        rp.write_bytes(keep)
        hist, jobs = b / "runs.log", b / "runs-jobs.txt"
        hist.write_text("")
        jobs.write_text("render-drill-job 25\n")
        other = t / "render-other.json"
        other.write_text('{"schema": "render-config/1", "render_files": ["people/*.md"]}\n')
        setup = [C / "anchor_proof.py", "setup", "--job", "render-drill-job", "--clock", "fixture", "--denylist", deny,
                 "--runs-history", hist, "--runs-jobs", jobs, "--approved-by", "drill", "--record", rec, "--memory", mem,
                 "--store", b / "store", "--render-config"]
        rc, out = run(setup + [other])
        expect("Stage 5 setup naming another render config is refused", rc == 2 and "same sha256" in out)
        rc, out = run(setup + ["none"])
        expect("Stage 5 setup saying none against a declared render config is refused", rc == 2)
        rc, out = run(setup + [rcfg])
        expect("Stage 5 setup naming the declared render config is filed", rc == 0 and "setup S-0001 filed" in out)
        rc, out = run([C / "anchor_proof.py", "day", "--job", "render-drill-job", "--today", today, "--record", rec,
                       "--memory", mem, "--store", b / "store"])
        expect("Stage 5 day 1 on the same folder: ANCHOR PASS, the four scoped findings in PLATFORM RENDER, streak 1",
               rc == 0 and "  ANCHOR: PASS" in out and "PLATFORM RENDER: FAIL, 4 finding(s) on rendered lines" in out
               and "outcome: PASS" in out and marker().endswith("streak 1 of 7)"))
        sys.path.insert(0, str(here))
        import anchor_proof as apf
        keys = {"people/qzx.md"}
        fs = [{"check_id": "memory_orphans", "class": "orphan_file", "location": "people/qzx.md:1"},
              {"check_id": "memory_orphans", "class": "orphan_file", "location": "stray.md:1"}]
        v = apf.judge({"prep_ok": True, "prep_problem": "", "runs": [{"check_id": "memory_orphans", "verdict": "FAIL"}],
                       "findings": fs, "keys": keys, "receipts_rc": 0, "runs_rc": 0, "index_chars": 10,
                       "index_cap": 2000})
        expect("a proof day puts an orphan on a rendered page in PLATFORM RENDER and one elsewhere in ANCHOR",
               v["anchor"] == "FAIL" and len(v["render"]) == 1 and v["render"][0]["location"] == "people/qzx.md:1")
        v = apf.judge({"prep_ok": True, "prep_problem": "", "runs": [{"check_id": "memory_now", "verdict": "FAIL"}],
                       "findings": [{"check_id": "memory_now", "class": "now_expired", "location": "people/qzx.md:1"}],
                       "keys": keys, "receipts_rc": 0, "runs_rc": 0, "index_chars": 10, "index_cap": 2000})
        expect("a proof day never sets aside a class off the list, even on a rendered page",
               v["anchor"] == "FAIL" and not v["render"])
        # anchor_status (1.4.0-beta.2): a failing memory check shows its own FAIL lines; the startup leg runs
        # only when a list is given, and says NOT RUN otherwise.
        m2 = t / "status-mem"
        m2.mkdir()
        (m2 / "MEMORY.md").write_text("# Memory\n## Rules (KEEP)\n- Never paste memory text into an issue.\n")
        (m2 / "NOW.md").write_text("- [ ] Wax the sample hull. exp:2020-01-01\n")
        lst = t / "startup-list.txt"
        lst.write_text("- 00-START-HERE.md\n")
        rc, out = run([C / "anchor_status.py", st_tree, "--denylist", deny, "--memory", m2, "--today", today])
        expect("anchor_status prints a failing memory check's own FAIL lines under its verdict",
               "memory_now: FAIL" in out and "EXPIRED 2020-01-01" in out)
        expect("anchor_status says the startup leg is NOT RUN without a list, and the verdict ignores it",
               "memory_startup: NOT RUN (give --startup" in out)
        rc, out = run([C / "anchor_status.py", st_tree, "--denylist", deny, "--memory", m2, "--today", today,
                       "--startup", lst])
        expect("anchor_status --startup runs the keep check: a list missing a keep rule FAILs that leg",
               "memory_startup: FAIL" in out and "missing KEEP rule" in out)
    return ok, total

def proof_drills(here, fails):
    """Returns (drills as expected, drills run). Increment 8 (added in 1.4.0): anchor_proof, Stage 5. A tiny
    memory folder is taken to Stage 5 on a stand-in tree, then proof days run under the fixture clock: a
    render-only finding does not flip ANCHOR, a warning day resets the streak to 0, check and status write
    nothing, only the setup's daily job files a day. Everything lives in a temporary folder."""
    import hashlib
    import shutil
    py = sys.executable
    ok = total = 0
    today = "2026-12-16"
    job = "drill-daily"

    def run(argv):
        r = subprocess.run([py, "-I", "-B"] + [str(a) for a in argv], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def expect(label, good):
        nonlocal ok, total
        total += 1
        if good:
            ok += 1
        else:
            fails.append(f"drill '{label}'")

    def state(folder):
        h = hashlib.sha256()
        for f in sorted(x for x in folder.rglob("*") if x.is_file()):
            h.update(str(f.relative_to(folder)).encode() + b"\0" + f.read_bytes())
        return h.hexdigest()

    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        st_tree = t / "tree"
        shutil.copytree(here.parent, st_tree, ignore=shutil.ignore_patterns("__pycache__"))
        (st_tree / "checks" / "self_test.py").write_text(
            'print("stand-in self-test for the proof drills: it runs nothing")\nprint("RESULT: PASS")\n')
        C = st_tree / "checks"
        deny = t / "deny.json"
        deny.write_text('{"names": ["Qzxvlorpwyk"]}\n')
        b = t / "proof"
        mem = b / "memory"
        (mem / "topics").mkdir(parents=True)
        (mem / "people").mkdir()
        index = "# Memory\n- The sample shelf: topics/shelf.md\n- The sample keeper: people/keeper.md\n- Live status: NOW.md\n"
        (mem / "MEMORY.md").write_text(index)
        (mem / "NOW.md").write_text("# Now\n- [ ] Dust the sample shelf. exp:2027-01-20\n")
        (mem / "topics" / "shelf.md").write_text(
            "# Shelf\n- The sample shelf holds 40 items of glaze stock (counted on the shelf, 2026-12-16).\n")
        keeper = mem / "people" / "keeper.md"
        keeper.write_text("# Keeper\n- The sample keeper looks after the shelf.\n")
        run([C / "anchor_snapshot.py", "take", mem, "--dest", b / "snap"])
        rc, out = run([C / "anchor_snapshot.py", "drill", b / "snap", "--scratch", b / "scratch"])
        tpl = (st_tree / "templates" / "REMEDIATION-RECORD.template.md").read_text()
        for line in out.splitlines():
            m = re.match(r"^- (\w+): ", line)
            if m:
                tpl = re.sub(rf"^- {m.group(1)}: .*$", lambda _m: line, tpl, flags=re.M)
        tpl = re.sub(r"^- guard_baseline: .*$", lambda _m: "- guard_baseline: none sha256:none", tpl, flags=re.M)
        rec = b / "REMEDIATION-RECORD.md"
        rec.write_text(tpl)
        run([C / "anchor_findings.py", "emit", st_tree, "--denylist", deny, "--store", b / "store",
             "--memory", mem, "--record", rec, "--today", today])
        common = ["--record", rec, "--memory", mem, "--store", b / "store"]

        def tr(*argv):
            return run([C / "anchor_track.py"] + list(argv) + common)

        def pf(*argv):
            return run([C / "anchor_proof.py"] + list(argv) + common)

        def status():
            m = re.search(r"^- status: (.*)$", rec.read_text(), re.M)
            return m.group(1) if m else ""
        tr("findings"); tr("seen")
        tr("mode", "--set", "automated", "--approved-by", "drill")
        tr("approve", "--scope", "upfront", "--approved-by", "drill")
        rc, out = tr("run", "--today", today)
        expect("proof: the drill folder reaches Stage 5 with an empty Stage 1",
               rc == 0 and status() == "in remediation (Stage 5)")
        hist, jobs = b / "runs.log", b / "runs-jobs.txt"
        hist.write_text("")
        jobs.write_text(f"{job} 25\n")
        bad_render = b / "render-bad.json"
        bad_render.write_text('{"schema": "render-config/1", "render_files": ["topics/*.md"]}\n')
        render = b / "render.json"
        render.write_text('{"schema": "render-config/1", "render_files": ["people/*.md"]}\n')
        setup = ["setup", "--job", job, "--clock", "fixture", "--denylist", deny, "--runs-history", hist,
                 "--runs-jobs", jobs, "--approved-by", "drill", "--render-config"]
        before = state(b)
        rc, out = pf(*setup, bad_render)
        expect("proof: a render config naming topic files (the agent's own lines) is refused, nothing written",
               rc == 2 and state(b) == before)
        rc, out = pf(*setup, render)
        expect("proof: setup with a render config for people/*.md is filed", rc == 0 and "setup S-0001 filed" in out)
        keeper.write_text("# Keeper\n- The sample keeper looks after the shelf.\n- The sample keeper holds 12 tickets for the shelf.\n")
        before = state(b)
        rc, out = pf("check", "--today", today)
        expect("proof: check is a look by hand: NOT A PROOF RUN, the first-day rule applied, nothing written",
               rc == 0 and "NOT A PROOF RUN" in out and "runs would be PASS (first day" in out and state(b) == before)
        rc, out = pf("day", "--job", "someone-else", "--today", today)
        expect("proof: a day under a job other than the setup's is refused, nothing written",
               rc == 2 and state(b) == before)
        rc, out = pf("day", "--job", job, "--today", today)
        expect("proof: a finding on a rendered line only: ANCHOR PASS, PLATFORM RENDER FAIL (1), never merged, streak 1",
               rc == 0 and "  ANCHOR: PASS" in out and "PLATFORM RENDER: FAIL" in out and "outcome: PASS" in out
               and status().endswith("streak 1 of 7)"))
        keeper.write_text("# Keeper\n- The sample keeper looks after the shelf.\n")
        (mem / "MEMORY.md").write_text(index + "\n<!-- padding for the warning-day drill: " + "glaze " * 2800 + "-->\n")
        rc, out = pf("day", "--job", job, "--today", "2026-12-17")
        expect("proof: the index at 90% or more of its cap is a WARNING day, and the streak goes back to 0",
               rc == 1 and "outcome: WARNING" in out and status().endswith("streak 0 of 7)"))
        (mem / "MEMORY.md").write_text(index)
        rc, out = pf("day", "--job", job, "--today", "2026-12-18")
        rows = re.findall(r"^\| D-\d{4} \|.*$", rec.read_text(), re.M)
        expect("proof: the next PASS day starts again at 1; three rows, no date in any row",
               rc == 0 and status().endswith("streak 1 of 7)") and len(rows) == 3
               and not any(re.search(r"\d{4}-\d{2}-\d{2}", r) for r in rows))
        expect("proof: a fixture-clock streak is marked a test and never reads as a completed proof",
               "fixture clock: a test streak, never a proof" in status() and "complete" not in status())
        before = state(b)
        rc, out = pf("status")
        expect("proof: status re-checks the chain (CONSISTENT) and writes nothing",
               rc == 0 and "RESULT: CONSISTENT" in out and state(b) == before)
        hl = hist.read_text().splitlines()
        expect("proof: each filed day wrote one run history line for the daily job, marked fixture",
               len(hl) == 3 and all(f" {job} OK " in x and x.endswith(" fixture") for x in hl))
    return ok, total


def update_drills(here, fails):
    """Returns (drills as expected, drills run). Update check (plan amendment 4, added in 1.4.0): check_updates
    runs a stand-in git that logs how it was called and answers from a file, so no drill touches the network;
    anchor_status only reads the stored result. Everything lives in a temporary folder."""
    import shutil
    py = sys.executable
    ok = total = 0
    today = datetime.now(timezone.utc).date().isoformat()

    def expect(label, good):
        nonlocal ok, total
        total += 1
        if good:
            ok += 1
        else:
            fails.append(f"drill '{label}'")

    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        st_tree = t / "tree"
        shutil.copytree(here.parent, st_tree, ignore=shutil.ignore_patterns("__pycache__"))
        (st_tree / "checks" / "self_test.py").write_text(
            'print("stand-in self-test for the update-check drills: it runs nothing")\nprint("RESULT: PASS")\n')
        C = st_tree / "checks"
        m = re.search(r"^Version:\s*((\d+\.\d+\.\d+)(?:-beta\.[1-9]\d*)?)\s*$", (st_tree / "README.md").read_text(), re.M)
        st_ver = m.group(1) if m else None
        st_rel = m.group(2) if m else None
        bindir = t / "bin"
        bindir.mkdir()
        log, mode, refs = t / "calls.jsonl", t / "git-mode", t / "git-refs"
        git = bindir / "git"
        git.write_text(
            f"#!{py} -I\n"
            "import json, os, sys, time\n"
            f"with open({str(log)!r}, 'a') as f:\n"
            "    f.write(json.dumps({'argv': sys.argv[1:], 'env': dict(os.environ), 'cwd': os.getcwd()}) + '\\n')\n"
            f"m = open({str(mode)!r}).read().strip()\n"
            "if m == 'fail':\n"
            "    sys.exit(128)\n"
            "if m == 'sleep':\n"
            "    time.sleep(8)\n"
            f"sys.stdout.write(open({str(refs)!r}).read())\n")
        git.chmod(0o755)
        mode.write_text("ok\n")
        log.write_text("")
        A, B = "a" * 40, "b" * 40

        def calls():
            return [json.loads(x) for x in log.read_text().splitlines() if x.strip()]

        def ctree(version):
            d = t / ("ct-" + (version or "none"))
            d.mkdir(exist_ok=True)
            (d / "README.md").write_text("# Stand-in\n" + (f"Version: {version}\n" if version else "No stamp here.\n"))
            return d

        def private(name):
            d = t / ("p-" + name)
            d.mkdir()
            (d / "deny.json").write_text('{"names": ["Qzxvlorpwyk"]}\n')
            return d

        def cu(tree, folder, extra_env=None):
            env = {"PATH": str(bindir)}
            env.update(extra_env or {})
            r = subprocess.run([py, "-I", "-B", C / "check_updates.py", tree, "--denylist", folder / "deny.json"],
                               capture_output=True, text=True, env=env)
            return r.returncode, r.stdout + r.stderr

        def status(folder, day=today):
            env = dict(os.environ)
            env["PATH"] = str(bindir) + os.pathsep + env.get("PATH", "")
            r = subprocess.run([py, "-I", "-B", C / "anchor_status.py", st_tree, "--denylist", folder / "deny.json",
                                "--today", day], capture_output=True, text=True, env=env)
            lines = (r.stdout + r.stderr).splitlines()
            upd = [x for x in lines if x.startswith("update check:")]
            rest = [x for x in lines if not x.startswith("update check:")]
            return r.returncode, upd, rest

        def state(folder):
            p = folder / "anchor-update-state.json"
            return json.loads(p.read_text()) if p.exists() else None

        # 1 CURRENT
        refs.write_text(f"{A}\trefs/tags/v1.3.0\n")
        f1 = private("current")
        rc, out = cu(ctree("1.3.0"), f1)
        expect("update check: installed equals the newest tag -> CURRENT, exit 0, state written",
               rc == 0 and "check_updates: CURRENT (installed 1.3.0, newest tag v1.3.0)" in out
               and (state(f1) or {}).get("verdict") == "CURRENT" and len(calls()) == 1)
        # fencing: exact command, only the kept environment, an empty temporary working folder
        c = calls()[-1] if calls() else {"argv": [], "env": {}, "cwd": ""}
        allowed = {"PATH", "GIT_TERMINAL_PROMPT", "GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL", "HOME",
                   "GIT_CEILING_DIRECTORIES", "LC_ALL"}
        cwd = Path(c["cwd"])
        expect("update check: git is fenced (fixed URL, no prompt, no system or global config, no credential "
               "helper, empty temporary folder outside the tree and the private folder)",
               c["argv"] == ["-c", "credential.helper=", "-c", "protocol.allow=never", "-c",
                             "protocol.https.allow=always", "ls-remote", "--tags", "--",
                             "https://github.com/wexxwuther/anchor-muse-memory.git"]
               and set(c["env"]) <= allowed and c["env"].get("GIT_TERMINAL_PROMPT") == "0"
               and c["env"].get("GIT_CONFIG_NOSYSTEM") == "1" and c["env"].get("GIT_CONFIG_GLOBAL") == os.devnull
               and c["env"].get("HOME") == c["cwd"] and not cwd.exists()
               and not str(cwd).startswith(str(st_tree)) and not str(cwd).startswith(str(f1)))
        # the rest of your environment stays out
        f1b = private("env")
        n = len(calls())
        cu(ctree("1.3.0"), f1b, {"ANCHOR_DRILL_SECRET": "x", "GIT_DIR": str(t / "nowhere"),
                                 "https_proxy": "http://127.0.0.1:9"})
        e = calls()[-1]["env"] if len(calls()) > n else {}
        expect("update check: only PATH and proxy or CA settings pass through to git; other variables stay out",
               e.get("https_proxy") == "http://127.0.0.1:9" and "ANCHOR_DRILL_SECRET" not in e and "GIT_DIR" not in e)
        # once a successful check per UTC day
        n = len(calls())
        rc, out = cu(ctree("1.3.0"), f1)
        expect("update check: a second run the same day prints the saved result and contacts nothing",
               rc == 0 and len(calls()) == n and "not contacted again" in out and "CURRENT" in out)
        # 2 UPDATE AVAILABLE, naming both versions and the tag; the commit is the peeled one
        refs.write_text(f"{A}\trefs/tags/v1.3.0\n{A}\trefs/tags/v1.4.0\n{B}\trefs/tags/v1.4.0^{{}}\n")
        f2 = private("update")
        rc, out = cu(ctree("1.3.0"), f2)
        s2 = state(f2) or {}
        expect("update check: a newer tag -> UPDATE AVAILABLE naming both versions, the tag and its commit; exit 0",
               rc == 0 and "UPDATE AVAILABLE (installed 1.3.0, newest tag v1.4.0 at commit bbbbbbbbbbbb)" in out
               and "Nothing was downloaded or installed" in out and s2.get("commit") == B
               and s2.get("tag_object") == A and s2.get("newest_tag") == "v1.4.0")
        # 3 UNREACHABLE: git failing, git missing, time limit; and a retry the same day after UNREACHABLE
        mode.write_text("fail\n")
        f3 = private("unreach")
        rc, out = cu(ctree("1.3.0"), f3)
        expect("update check: git failing -> UNREACHABLE, exit 2, said to be a result and not a pass",
               rc == 2 and "check_updates: UNREACHABLE (git ls-remote exited 128)" in out and "not a pass" in out
               and (state(f3) or {}).get("verdict") == "UNREACHABLE")
        mode.write_text("ok\n")
        refs.write_text(f"{A}\trefs/tags/v1.3.0\n")
        n = len(calls())
        rc, out = cu(ctree("1.3.0"), f3)
        expect("update check: after UNREACHABLE a later run the same day tries again",
               rc == 0 and len(calls()) == n + 1 and "CURRENT" in out)
        empty = t / "emptybin"
        empty.mkdir()
        f3b = private("nogit")
        r = subprocess.run([py, "-I", "-B", C / "check_updates.py", ctree("1.3.0"), "--denylist", f3b / "deny.json"],
                           capture_output=True, text=True, env={"PATH": str(empty)})
        expect("update check: no git program -> UNREACHABLE, exit 2",
               r.returncode == 2 and "no git program found" in r.stdout)
        mode.write_text("sleep\n")
        r = subprocess.run([py, "-I", "-B", "-c",
                            "import sys; sys.path.insert(0, sys.argv[1]); import check_updates as c; "
                            "print(c.ls_remote(sys.argv[2], timeout=1))", C, git],
                           capture_output=True, text=True, timeout=60)
        expect("update check: no answer within the time limit -> not ok, named as the time limit",
               "(False, 'no answer within 1 seconds')" in r.stdout and "TIMEOUT = 20" in (C / "check_updates.py").read_text())
        mode.write_text("ok\n")
        # 5 no version stamp: FAIL exit 1, nothing contacted
        f5 = private("nostamp")
        n = len(calls())
        rc, out = cu(ctree(None), f5)
        expect("update check: no Version: X.Y.Z line -> FAIL exit 1, git not called, FAIL stored",
               rc == 1 and len(calls()) == n and "check_updates: FAIL (no Version" in out
               and (state(f5) or {}).get("verdict") == "FAIL")
        # 6 tag parsing
        refs.write_text("\n".join([f"{A}\trefs/tags/v1.9.0", f"{A}\trefs/tags/v1.10.0", f"{B}\trefs/tags/v1.10.0^{{}}",
                                   f"{A}\trefs/tags/v2.0.0-rc1", f"{A}\trefs/tags/v01.20.0", f"{A}\trefs/tags/v3.0",
                                   f"{A}\trefs/tags/release-4.0.0", f"{A}\trefs/heads/v5.0.0", f"zz\trefs/tags/v6.0.0",
                                   "c" * 64 + "\trefs/tags/v1.2.0"]) + "\n")
        f6 = private("tags")
        rc, out = cu(ctree("1.3.0"), f6)
        expect("update check: only exact vX.Y.Z tags count, compared as numbers (v1.10.0 beats v1.9.0); "
               "pre-release, zero-padded, short, other names and peeled lines are not tags",
               rc == 0 and "newest tag v1.10.0 at commit bbbbbbbbbbbb" in out)
        refs.write_text(f"{A}\trefs/tags/v2.0.0-rc1\n{A}\trefs/heads/main\n")
        f6b = private("notags")
        rc, out = cu(ctree("1.3.0"), f6b)
        expect("update check: no vX.Y.Z tag listed -> UNREACHABLE, exit 2",
               rc == 2 and "the repository listed no vX.Y.Z tag" in out)
        # 7 ahead of the newest tag
        refs.write_text(f"{A}\trefs/tags/v1.2.0\n")
        f7 = private("ahead")
        rc, out = cu(ctree("1.3.0"), f7)
        expect("update check: installed ahead of the newest tag -> CURRENT naming both versions",
               rc == 0 and "check_updates: CURRENT (installed 1.3.0 is ahead of the newest tag v1.2.0)" in out)
        # 7b a closed beta (1.4.0-beta.N) ranks below its own release and above every older release;
        # only exact vX.Y.Z tags count, so a beta tag on the repository is never offered
        refs.write_text(f"{A}\trefs/tags/v1.3.0\n{B}\trefs/tags/v1.4.0-beta.1\n")
        f7b = private("beta-ahead")
        rc, out = cu(ctree("1.4.0-beta.1"), f7b)
        expect("update check: a beta is ahead of the older release, and a beta tag on the repository is ignored",
               rc == 0 and "check_updates: CURRENT (installed 1.4.0-beta.1 is ahead of the newest tag v1.3.0)" in out)
        refs.write_text(f"{A}\trefs/tags/v1.3.0\n{B}\trefs/tags/v1.4.0\n")
        f7c = private("beta-behind")
        rc, out = cu(ctree("1.4.0-beta.2"), f7c)
        expect("update check: the release of the same number is newer than any of its betas -> UPDATE AVAILABLE",
               rc == 0 and "UPDATE AVAILABLE (installed 1.4.0-beta.2, newest tag v1.4.0 at commit bbbbbbbbbbbb)" in out)
        # off switch, bad setting, private folder inside the tree
        fo = private("off")
        (fo / "anchor-update.json").write_text('{"update_check": "off"}\n')
        n = len(calls())
        rc, out = cu(ctree("1.3.0"), fo)
        expect("update check: your off setting -> OFF, exit 0, nothing contacted, nothing written",
               rc == 0 and "check_updates: OFF" in out and len(calls()) == n and state(fo) is None)
        fbad = private("badset")
        (fbad / "anchor-update.json").write_text('{"update_check": "sometimes"}\n')
        rc, out = cu(ctree("1.3.0"), fbad)
        expect("update check: an unusable setting -> FAIL exit 1, nothing contacted",
               rc == 1 and len(calls()) == n and "check_updates: FAIL" in out)
        inner = ctree("1.3.0") / "priv"
        inner.mkdir()
        (inner / "deny.json").write_text('{"names": ["Qzxvlorpwyk"]}\n')
        r = subprocess.run([py, "-I", "-B", C / "check_updates.py", ctree("1.3.0"), "--denylist", inner / "deny.json"],
                           capture_output=True, text=True, env={"PATH": str(bindir)})
        expect("update check: a private folder inside the tree is refused, FAIL exit 1, nothing contacted",
               r.returncode == 1 and len(calls()) == n and "inside the tree" in r.stdout)
        # anchor_status reads the stored result only (drills 3, 4 and 8)
        n = len(calls())
        fn = private("never")
        rc_none, upd, rest_none = status(fn)
        expect("anchor_status: no stored result -> 'update check: NOT RUN (never run ...)'",
               upd == ["update check: NOT RUN (never run; run check_updates.py)"])
        fs = private("stale")
        (fs / "anchor-update-state.json").write_text(json.dumps(
            {"schema": 1, "date": "2026-12-01", "verdict": "CURRENT", "installed": st_ver, "detail": "x"}))
        _rc, upd, _r = status(fs, "2026-12-17")
        expect("anchor_status: a result more than a day old -> 'update check: NOT RUN since <date>'",
               upd == ["update check: NOT RUN since 2026-12-01 (last result: CURRENT; run check_updates.py)"])
        fu = private("st-unreach")
        (fu / "anchor-update-state.json").write_text(json.dumps(
            {"schema": 1, "date": today, "verdict": "UNREACHABLE", "installed": st_ver, "detail": "no answer"}))
        rc_u, upd_u, rest_u = status(fu)
        expect("anchor_status: UNREACHABLE is shown and changes no other line and not the exit code",
               upd_u == [f"update check: UNREACHABLE (no answer; checked {today})"] and rc_u == rc_none
               and rest_u == rest_none)
        fa = private("st-update")
        (fa / "anchor-update-state.json").write_text(json.dumps(
            {"schema": 1, "date": today, "verdict": "UPDATE AVAILABLE", "installed": st_ver,
             "detail": "installed X, newest tag vY at commit Z"}))
        rc_a, upd_a, rest_a = status(fa)
        expect("anchor_status: a fresh UPDATE AVAILABLE prints the offer, not an install, and keeps the exit code",
               len(upd_a) == 1 and "UPDATE AVAILABLE" in upd_a[0] and "Offered, not installed" in upd_a[0]
               and rc_a == rc_none and rest_a == rest_none)
        fv = private("st-version")
        (fv / "anchor-update-state.json").write_text(json.dumps(
            {"schema": 1, "date": today, "verdict": "CURRENT", "installed": "0.0.1", "detail": "x"}))
        _rc, upd, _r = status(fv)
        expect("anchor_status: a result for another installed version is NOT RUN, not CURRENT",
               len(upd) == 1 and upd[0].startswith(f"update check: NOT RUN since {today} (the tree's version changed"))
        _rc, upd, _r = status(fo)
        expect("anchor_status: your off setting -> 'update check: OFF (your setting)'",
               upd == ["update check: OFF (your setting)"])
        expect("anchor_status: never runs git (the stand-in git, first on its PATH, was not called)",
               len(calls()) == n)
        # end to end: check_updates on the stand-in tree, then anchor_status shows its result
        # (a beta tree is checked against the tag of its own release number, which it is behind)
        refs.write_text(f"{A}\trefs/tags/v{st_rel}\n")
        fe = private("e2e")
        rc, out = cu(st_tree, fe)
        _rc, upd, _r = status(fe)
        want = ([f"update check: CURRENT (installed {st_ver}, newest tag v{st_ver}; checked {today})"]
                if st_ver == st_rel else
                [f"update check: UPDATE AVAILABLE (installed {st_ver}, newest tag v{st_rel} at commit {A[:12]}; "
                 f"checked {today}). Offered, not installed: update only when you choose to."])
        expect("update check end to end: check_updates' result is what anchor_status shows",
               st_ver is not None and rc == 0 and upd == want)
    return ok, total


if __name__ == "__main__":
    sys.exit(main())
