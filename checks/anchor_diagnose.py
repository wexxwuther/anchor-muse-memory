#!/usr/bin/env python3
"""anchor_diagnose (v1.4.0 Snippet 0/1 draft, 2026-12-16): one function,
diagnose(), that runs the same checks anchor_status.py runs and turns their
output into ONE findings list. anchor_status.py renders both of its outputs
from that list: the usual PASS/FAIL lines, and with --report-only an
inventory plus the findings list itself.

What it does not do:
  - It adds no detection of its own. Every finding is a FAIL line printed
    by a check that ships in this tree: the seven checks below, the same
    ones anchor_status.py runs. 0.2 (snippet S02) adds four memory checks
    that ship as their own scripts: check_index_budget.py (index over its
    cap), check_rule_cards.py (a rule card not word for word in its file),
    check_orphans.py (a file no pointer reaches) and
    check_status_in_durable.py (live status in a durable file). The 1.3.0
    checks run with the same arguments as before; with today given,
    check_now gets --today, nothing else changes.
  - It writes nothing, anywhere. Checks run with Python's bytecode cache off,
    so not even a __pycache__ folder appears. The optional guard step runs
    anchor_guard carry as a dry run, which writes only its lock file in the
    guard's own snapshot folder, outside the tree and the memory folder.
  - It never puts a memory line's text or a scrub value into a finding. A
    finding carries where, the check's reason code, and a sha256 of the
    cited span, never the span. Where is a page:<HMAC12>:<line> ref when a
    guard config gives a salt; without one it is the file's path relative
    to the memory folder and the line, so a list made without a guard
    config names files and stays on the machine that made it.
  - It never emits provenance_state "legacy": that needs the cutoff, which
    does not exist until Stage 3. Without a guard config every provenance
    finding is "unstamped"; with one, a line the guard calls AMBIGUOUS is
    "ambiguous" and carries every candidate ref the guard names, never a
    picked one.

Findings list schema (version "findings/1"), JSON, keys sorted:
  schema, diagnose_version, tree_hash, memory_hash, runs[], findings[]
  runs[i]:     check_id, layer, exit_code, verdict (PASS|FAIL|COULD NOT RUN)
  findings[i]: finding_id, check_id, checker_version, tree_hash, layer,
               location, class, evidence {reason, span_sha256},
               provenance_state (null unless class is a provenance class),
               candidates (list of refs; empty unless ambiguous),
               decision_id (always null here), status ("open")
finding_id = sha256(check_id + "\\0" + location + "\\0" + span_sha256)[:16].
tree_hash and memory_hash = sha256 over the sorted (relative path, file
sha256) pairs of every regular file, .git excluded.

A check that fails but prints no line this module can read becomes one
finding of class "unreadable_failure": a failure is never dropped.
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

DIAGNOSE_VERSION = "anchor_diagnose 0.2 2026-12-16"
SCHEMA = "findings/1"
CHECKER_VERSION = "anchor 1.4.0-s02 checks"


def h(s):
    return hashlib.sha256(s.encode("utf-8", errors="replace")).hexdigest()


def dir_hash(root):
    """sha256 over sorted (relative path, file sha256) pairs; .git skipped."""
    if root is None:
        return None
    root = Path(root)
    pairs = []
    for p in sorted(root.rglob("*")):
        if ".git" in p.relative_to(root).parts or not p.is_file() or p.is_symlink():
            continue
        pairs.append(f"{p.relative_to(root).as_posix()}\0{hashlib.sha256(p.read_bytes()).hexdigest()}")
    return h("\n".join(pairs))


def jobs(tree, denylist, memory, today=None):
    checks = tree / "checks"
    py = [sys.executable, "-B"]
    out = [
        ("entry_point", "release", py + [str(checks / "check_entry_point.py"), str(tree)]),
        ("version_stamps", "release", py + [str(checks / "check_version_stamps.py"), str(tree)]),
        ("self_test", "release", py + [str(checks / "self_test.py")]),
        ("scrub", "release", py + [str(checks / "scrub_check.py"), str(tree), "--denylist", str(denylist)]),
    ]
    if memory is not None:
        out += [
            ("memory_now", "memory", py + [str(checks / "check_now.py"), str(memory / "NOW.md")]),
            ("memory_provenance", "memory", py + [str(checks / "check_provenance.py"), str(memory)]),
            ("memory_one_home", "memory", py + [str(checks / "check_one_home.py"), str(memory)]),
            ("memory_index_budget", "memory", py + [str(checks / "check_index_budget.py"), str(memory / "MEMORY.md")]),
            ("memory_rule_cards", "memory", py + [str(checks / "check_rule_cards.py"), str(memory)]),
            ("memory_orphans", "memory", py + [str(checks / "check_orphans.py"), str(memory)]),
            ("memory_status_in_durable", "memory", py + [str(checks / "check_status_in_durable.py"), str(memory)]),
        ]
        if today is not None:
            out[4][2].extend(["--today", today])
    return out


def rel_loc(where, memory):
    """'/abs/path/file.md:12' -> ('rel/path/file.md', 12)."""
    path, _, line = where.rpartition(":")
    try:
        rel = Path(path).resolve().relative_to(memory.resolve()).as_posix()
    except ValueError:
        rel = Path(path).name
    return rel, int(line)


# Each parser takes (stdout, ctx) and returns a list of (location, class, reason, span).
def p_entry_point(out, ctx):
    r = []
    for m in re.finditer(r"^  - (.*)$", out, re.M):
        s = m.group(1)
        cls = "unreferenced_doc" if s.startswith("unreferenced doc:") else "entry_doc_count"
        r.append((s.split(": ", 1)[1] if cls == "unreferenced_doc" else "tree-root", cls, cls, s))
    return r


def p_version_stamps(out, ctx):
    return [(m.group(1), "unstamped_doc", "missing " + m.group(2), m.group(0))
            for m in re.finditer(r"^  - (\S+) \(missing ([^)]*)\)$", out, re.M)]


def p_self_test(out, ctx):
    return []  # any self-test failure is an unreadable_failure: it names a drill, not a place


def p_scrub(out, ctx):
    return [(m.group(1), "scrub_hit", m.group(2), m.group(0))
            for m in re.finditer(r"^  HIT (\S+) (\S+) (.*)$", out, re.M)]


NOW_REASONS = [("no exp:YYYY-MM-DD marker", "now_missing_exp"),
               ("exp date is not YYYY-MM-DD", "now_bad_exp_date"),
               ("closed with no outcome=", "now_closed_no_outcome"),
               ("EXPIRED", "now_expired")]


def p_now(out, ctx):
    r = []
    for m in re.finditer(r"^  FAIL line (\d+): (.*)$", out, re.M):
        cls = next((c for k, c in NOW_REASONS if m.group(2).startswith(k)), "now_other")
        r.append((("NOW.md", int(m.group(1))), cls, cls, m.group(2)))
    return r


def p_prov(out, ctx):
    r = []
    for m in re.finditer(r"^  FAIL (.+?:\d+) (no provenance|STALE \(stamped [^)]*\)): (.*)$", out, re.M):
        cls = "prov_unstamped" if m.group(2) == "no provenance" else "prov_stale"
        r.append((rel_loc(m.group(1), ctx["memory"]), cls, cls, m.group(3)))
    return r


def p_one_home(out, ctx):
    r = []
    for m in re.finditer(r"^  FAIL (DUPLICATE RULE|CONTRADICTION|DUPLICATE fact)(.*)$", out, re.M):
        kind, rest = m.group(1), m.group(2)
        cls = {"DUPLICATE RULE": "duplicate_rule", "CONTRADICTION": "fact_contradiction",
               "DUPLICATE fact": "fact_duplicate"}[kind]
        places = re.findall(r"(\S+?\.md:\d+)", rest)
        loc = rel_loc(places[-1], ctx["memory"]) if places else ("unknown", 0)
        # 0.2: the span names places relative to the memory folder, so the
        # finding id does not change with where the folder sits on disk.
        span = re.sub(r"(\S+?\.md:\d+)", lambda x: "%s:%d" % rel_loc(x.group(1), ctx["memory"]), rest)
        r.append((loc, cls, cls, span))
    return r


def p_located(code, cls):
    """Parser for the 1.4.0 memory checks: '  FAIL <path>:<line> <CODE>...'."""
    rx = re.compile(r"^  FAIL (.+?:\d+) " + re.escape(code) + r"\b(.*)$", re.M)
    return lambda out, ctx: [(rel_loc(m.group(1), ctx["memory"]), cls, cls, code + m.group(2)) for m in rx.finditer(out)]


PARSERS = {"entry_point": p_entry_point, "version_stamps": p_version_stamps, "self_test": p_self_test,
           "scrub": p_scrub, "memory_now": p_now, "memory_provenance": p_prov, "memory_one_home": p_one_home,
           "memory_index_budget": p_located("OVER CAP", "index_over_cap"),
           "memory_rule_cards": p_located("CARD NOT FOUND", "card_not_found"),
           "memory_orphans": p_located("ORPHAN", "orphan_file"),
           "memory_status_in_durable": p_located("STATUS IN DURABLE FILE", "status_in_durable")}
PROV_CLASSES = {"prov_unstamped", "prov_stale"}


def guard_ref(salt, rel, line):
    import hmac
    return "page:" + hmac.new(salt.encode(), rel.encode(), hashlib.sha256).hexdigest()[:12] + f":{line}"


def guard_info(tree, guard_config):
    """Dry-run carry and explain: {ref: (verdict, [candidate refs])}, plus the salt and memory dir."""
    cfg = json.loads(Path(guard_config).read_text())
    src = json.loads(Path(cfg["decision14_config"]).read_text()) if "decision14_config" in cfg else cfg
    guard = [sys.executable, "-B", str(tree / "checks" / "anchor_guard.py"), "--config", str(guard_config)]
    out = subprocess.run(guard + ["carry"], capture_output=True, text=True).stdout
    if "GUARD FAIL" in out or "GUARD ERROR" in out:
        raise RuntimeError("anchor_guard could not run: " + next(l for l in out.splitlines() if l.startswith("GUARD")))
    info = {}
    for m in re.finditer(r"^  (OLD|NO MATCH|AMBIGUOUS|MERGED|CARRY) (page:[0-9a-f]{12}:\d+)", out, re.M):
        verdict, r = m.group(1), m.group(2)
        cands = []
        if verdict == "AMBIGUOUS":
            ex = subprocess.run(guard + ["explain", r], capture_output=True, text=True).stdout
            cands = [f"{a} {b}" for a, b in re.findall(r"candidate \d+: snapshot (\S+), file (page:[0-9a-f]{12})", ex)]
        info[r] = (verdict, sorted(cands))
    return info, src["ref_salt"]


def run_check(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def diagnose(tree, denylist, memory=None, guard_config=None, today=None, outputs=None):
    """Run every check once; return (findings list dict, [(label, ok)] in runner order). When outputs is a
    dict, each check's printed output is also kept in it under its check id (the findings list is unchanged)."""
    tree = Path(tree)
    memory = Path(memory) if memory is not None else None
    tree_hash = dir_hash(tree)
    ginfo, salt = ({}, None)
    if guard_config is not None:
        ginfo, salt = guard_info(tree, guard_config)
    runs, findings, order = [], {}, []
    for check_id, layer, cmd in jobs(tree, denylist, memory, today):
        rc, out = run_check(cmd)
        if outputs is not None:
            outputs[check_id] = out
        verdict = "PASS" if rc == 0 else ("COULD NOT RUN" if rc == 2 else "FAIL")
        runs.append({"check_id": check_id, "layer": layer, "exit_code": rc, "verdict": verdict})
        order.append((check_id, rc == 0))
        parsed = PARSERS[check_id](out, {"memory": memory}) if rc != 0 else []
        if rc != 0 and not parsed:
            parsed = [("check:" + check_id, "unreadable_failure", verdict.lower(), out)]
        for loc, cls, reason, span in parsed:
            if isinstance(loc, tuple):
                rel, line = loc
                location = guard_ref(salt, rel, line) if salt else f"{rel}:{line}"
            else:
                location = loc
            span_sha = h(span)
            fid = h(f"{check_id}\0{location}\0{span_sha}")[:16]
            pstate, cands = None, []
            if cls in PROV_CLASSES:
                pstate = "unstamped"
                g = ginfo.get(location)
                if g and g[0] == "AMBIGUOUS":
                    pstate, cands = "ambiguous", g[1]
            findings[fid] = {
                "finding_id": fid, "check_id": check_id, "checker_version": CHECKER_VERSION,
                "tree_hash": tree_hash, "layer": layer, "location": location, "class": cls,
                "evidence": {"reason": reason, "span_sha256": span_sha},
                "provenance_state": pstate, "candidates": cands, "decision_id": None, "status": "open",
            }
    doc = {"schema": SCHEMA, "diagnose_version": DIAGNOSE_VERSION, "tree_hash": tree_hash,
           "memory_hash": dir_hash(memory), "runs": runs,
           "findings": [findings[k] for k in sorted(findings, key=lambda k: (findings[k]["layer"],
                        findings[k]["check_id"], findings[k]["location"], k))]}
    return doc, order


def inventory(doc):
    """Plain-language inventory rendered only from the findings list."""
    lines = [f"{doc['diagnose_version']}: report only, nothing was changed",
             f"tree {doc['tree_hash'][:12]}; memory {(doc['memory_hash'] or 'not given')[:12]}"]
    for run in doc["runs"]:
        n = sum(1 for f in doc["findings"] if f["check_id"] == run["check_id"])
        lines.append(f"  {run['check_id']}: {run['verdict']}, {n} finding(s)")
    by_class = {}
    for f in doc["findings"]:
        by_class[f["class"]] = by_class.get(f["class"], 0) + 1
    lines.append(f"findings: {len(doc['findings'])}")
    for cls in sorted(by_class):
        lines.append(f"  {cls}: {by_class[cls]}")
    states = {}
    for f in doc["findings"]:
        if f["provenance_state"]:
            states[f["provenance_state"]] = states.get(f["provenance_state"], 0) + 1
    if states:
        lines.append("provenance: " + ", ".join(f"{k} {v}" for k, v in sorted(states.items())))
    return "\n".join(lines)
