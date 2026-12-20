#!/usr/bin/env python3
"""check_disjoint: one home for each remediation fact.

The remediation keeps three files, and each fact lives in exactly one:
  - the provenance config holds the cutoff date;
  - the remediation record holds the triage decisions (decision id, class,
    action) and cites everything else by reference;
  - the legacy manifest holds the legacy files and lines, each citing the
    id of its decision.
A reference is a path and the sha256 of that file. Check output is cited by
its findings list version and sha256, never pasted.

Usage: check_disjoint.py <record.md> <legacy-manifest.md> <provenance-config.json>
                         [--store <findings store>]

It fails (exit 1) on:
  DUPLICATE FACT     the cutoff date, a decision, or a legacy file restated
                     in a second file; the line names both places. A line
                     speaking of the cutoff with any date fails; the cutoff
                     date itself fails anywhere but in metadata (a
                     reference line, a table row, a header field)
  DECISION NOT IN RECORD   a manifest row cites a decision id the record lacks
  REFERENCE BROKEN / REFERENCE DRIFT / REFERENCE POINTS ELSEWHERE
                     a reference whose file is missing, whose sha256 no longer
                     matches, or that points at a file other than the one given
  BASELINES MERGED   the Stage 0 snapshot and the guard baseline cite one file
  NOT A REFERENCE    a pass, proof or proof input row that cites output by
                     anything but a findings version (or, for a guard carry,
                     a carry events file) and sha256, plus an output sha256;
                     a proof day row without its day file, or a proof setup
                     row without its setup file, each with its sha256
  CHECK OUTPUT COPIED      a check's printed output pasted into the record
  BAD VALUE          a malformed action, line range, decision id, cutoff date
                     or config key
Placeholders (<...>) are counted as unfilled, not failed: a record fills up
stage by stage. With --store, findings references are also opened and
hashed. Exit 2 when a file cannot be read.
"""
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path

ACTIONS = {"keep", "restructure", "archive", "flag"}
DATE_RX = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
CUTOFF_WORD_RX = re.compile(r"cut[- ]?off", re.I)
HEADER_RX = re.compile(r"^[A-Z][A-Za-z ]{0,30}: ")
REF_RX = re.compile(r"^- (\w+): (.+?) sha256:(.+?)\s*$")
ROW_RX = re.compile(r"^\|(.*)\|\s*$")
DEC_RX = re.compile(r"\bD-\d{4}\b")
ACTION_WORD_RX = re.compile(r"\b(keep|restructure|archive|flag)\b", re.I)
FINDINGS_REF_RX = re.compile(r"^findings-v\d{4}\.json sha256:[0-9a-f]{64}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
LINES_RX = re.compile(r"^(all|\d+(-\d+)?(,\s*\d+(-\d+)?)*)$")
COPIED_RX = re.compile(r'^(RESULT:|LIMITATIONS:|FINDINGS LIST:|anchor_status:|anchor_findings:|  FAIL |\s*"finding_id")')
CONFIG_KEYS = {"schema", "cutoff_date", "legacy_manifest"}
LIMITS = ("LIMITATIONS: compares the three files by their fixed line shapes and exact values; a fact restated "
          "in other words (a date written as a month and day, say, or the cutoff date inside a reference "
          "path, a table row or a header field, which are read as metadata) is not caught.")


def placeholder(v):
    return v.strip().startswith("<")


def sections(lines):
    """line number -> current '## ' heading."""
    cur, out = "", {}
    for i, l in enumerate(lines, 1):
        if l.startswith("## "):
            cur = l[3:].strip()
        out[i] = cur
    return out


def table_rows(lines, sec, heading_prefix):
    """(line no, cells) for data rows of the table under a heading."""
    rows = []
    for i, l in enumerate(lines, 1):
        if not sec[i].startswith(heading_prefix):
            continue
        m = ROW_RX.match(l)
        if not m:
            continue
        cells = [c.strip() for c in m.group(1).split("|")]
        if all(set(c) <= set("-: ") for c in cells):
            continue
        rows.append((i, cells))
    return rows[1:] if rows else rows  # first row is the header


def refs(lines):
    out = {}
    for i, l in enumerate(lines, 1):
        m = REF_RX.match(l)
        if m:
            out[m.group(1)] = (i, m.group(2).strip(), m.group(3).strip())
    return out


def main():
    args = sys.argv[1:]
    store = None
    if "--store" in args:
        k = args.index("--store")
        store = Path(args[k + 1])
        del args[k:k + 2]
    if len(args) != 3:
        print(__doc__.split("It fails", 1)[0].strip())
        return 2
    rec_p, man_p, cfg_p = (Path(a) for a in args)
    try:
        rec_l = rec_p.read_text().splitlines()
        man_l = man_p.read_text().splitlines()
        cfg_t = cfg_p.read_text()
        cfg = json.loads(cfg_t)
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as e:
        print(f"check_disjoint: COULD NOT RUN ({type(e).__name__})")
        return 2
    cfg_l = cfg_t.splitlines()
    R, M, C = rec_p.name, man_p.name, cfg_p.name
    fails, unfilled = [], 0

    def fail(where, code, detail=""):
        fails.append(f"  FAIL {where} {code}" + (f": {detail}" if detail else ""))

    def cfg_line(key):
        for i, l in enumerate(cfg_l, 1):
            if f'"{key}"' in l:
                return i
        return 1

    # The config: its own shape.
    if not isinstance(cfg, dict) or set(cfg) != CONFIG_KEYS:
        extra = sorted(set(cfg) - CONFIG_KEYS) if isinstance(cfg, dict) else []
        fail(f"{C}:{cfg_line(extra[0]) if extra else 1}", "BAD VALUE",
             f"config keys must be exactly {', '.join(sorted(CONFIG_KEYS))}")
        cfg = cfg if isinstance(cfg, dict) else {}
    cutoff = cfg.get("cutoff_date")
    if cutoff is None:
        unfilled += 1
    else:
        try:
            datetime.date.fromisoformat(str(cutoff))
        except ValueError:
            fail(f"{C}:{cfg_line('cutoff_date')}", "BAD VALUE", "cutoff_date is not a YYYY-MM-DD date")
            cutoff = None
    if cfg.get("schema") != "provenance-config/1":
        fail(f"{C}:{cfg_line('schema')}", "BAD VALUE", "schema must be provenance-config/1")

    rsec, msec = sections(rec_l), sections(man_l)
    decisions = {}
    for i, cells in table_rows(rec_l, rsec, "Stage 2"):
        if len(cells) != 4 or not re.match(r"^D-\d{4}$", cells[0]):
            if not all(placeholder(c) or not c for c in cells):
                fail(f"{R}:{i}", "BAD VALUE", "a decision row is: decision id | class | action | approved_by")
            continue
        if cells[2] not in ACTIONS:
            fail(f"{R}:{i}", "BAD VALUE", "action must be keep, restructure, archive or flag")
        if cells[0] in decisions:
            fail(f"{R}:{i}", "DUPLICATE FACT (decision)", f"also at {R}:{decisions[cells[0]]}")
        decisions.setdefault(cells[0], i)
    entries = {}
    for i, cells in table_rows(man_l, msec, "Entries"):
        if len(cells) != 3:
            fail(f"{M}:{i}", "BAD VALUE", "an entry row is: file | lines | decision id")
            continue
        f, rng, dec = cells
        if not re.match(r"^D-\d{4}$", dec):
            fail(f"{M}:{i}", "BAD VALUE", "the decision column holds a decision id and nothing else")
        elif dec not in decisions:
            fail(f"{M}:{i}", "DECISION NOT IN RECORD", dec)
        if not LINES_RX.match(rng):
            fail(f"{M}:{i}", "BAD VALUE", "lines must be 'all' or ranges like 1-40, 52")
        if f in entries:
            fail(f"{M}:{i}", "DUPLICATE FACT (legacy entry)", f"also at {M}:{entries[f]}")
        entries.setdefault(f, i)

    # One home for the cutoff date (plan amendment 9, 2026-12-20). Any line that speaks of the cutoff (the word,
    # in any case, or "cut-off" / "cut off") and holds a date fails. The cutoff date itself fails anywhere else
    # too, except in metadata, where the same date is a different fact: a reference line (a path with its
    # sha256, such as a snapshot folder named for the day), a table row (ids, names and hashes), and the header
    # fields above the first section (Version:, Status:, Agent:, Memory folder: and the like).
    for name, lines in ((R, rec_l), (M, man_l)):
        first_sec = next((i for i, l in enumerate(lines, 1) if l.startswith("## ")), len(lines) + 1)
        for i, l in enumerate(lines, 1):
            says = CUTOFF_WORD_RX.search(l) and DATE_RX.search(l)
            meta = bool(REF_RX.match(l)) or bool(ROW_RX.match(l)) or (i < first_sec and HEADER_RX.match(l))
            if says or (cutoff and cutoff in l and not meta):
                where = f"also at {C}:{cfg_line('cutoff_date')}" if cutoff and cutoff in l else \
                    f"a cutoff date restated; the one home is {C}:{cfg_line('cutoff_date')}"
                fail(f"{name}:{i}", "DUPLICATE FACT (cutoff date)", where)

    # One home for decisions.
    entry_rows = {i for _f, i in entries.items()}
    for name, lines in ((M, man_l), (C, cfg_l)):
        for i, l in enumerate(lines, 1):
            if name == M and i in entry_rows:
                continue
            for d in DEC_RX.findall(l):
                if name == C or ACTION_WORD_RX.search(l):
                    home = f"also at {R}:{decisions[d]}" if d in decisions else "the one home is the record"
                    fail(f"{name}:{i}", "DUPLICATE FACT (decision)", f"{d}; {home}")

    # One home for legacy entries.
    for f, mi in entries.items():
        rx = re.compile(r"(?<![\w./-])" + re.escape(f) + r"(?![\w./-])")
        for name, lines in ((R, rec_l), (C, cfg_l)):
            for i, l in enumerate(lines, 1):
                if "sha256:" in l and REF_RX.match(l):
                    continue
                if rx.search(l):
                    fail(f"{name}:{i}", "DUPLICATE FACT (legacy entry)", f"also at {M}:{mi}")

    # References.
    def check_ref(owner, owner_path, ref, want_path=None):
        nonlocal unfilled
        i, path, sha = ref
        if placeholder(path) or placeholder(sha):
            unfilled += 1
            return None
        if not HEX64.match(sha):
            fail(f"{owner}:{i}", "BAD VALUE", "a reference's sha256 is 64 lower-case hex digits")
            return None
        target = Path(path) if Path(path).is_absolute() else owner_path.parent / path
        if not target.is_file():
            fail(f"{owner}:{i}", "REFERENCE BROKEN", "the cited file does not exist")
            return None
        if hashlib.sha256(target.read_bytes()).hexdigest() != sha:
            fail(f"{owner}:{i}", "REFERENCE DRIFT", "the cited file's sha256 no longer matches")
        if want_path is not None and target.resolve() != want_path.resolve():
            fail(f"{owner}:{i}", "REFERENCE POINTS ELSEWHERE", f"it should cite the file given as {want_path.name}")
        return target

    rrefs, mrefs = refs(rec_l), refs(man_l)
    for key, want in (("provenance_config", cfg_p), ("legacy_manifest", man_p)):
        if key in rrefs:
            check_ref(R, rec_p, rrefs[key], want)
        else:
            fail(f"{R}:1", "BAD VALUE", f"the record has no {key} reference line")
    if "provenance_config" in mrefs:
        check_ref(M, man_p, mrefs["provenance_config"], cfg_p)
    else:
        fail(f"{M}:1", "BAD VALUE", "the manifest has no provenance_config reference line")
    lm = cfg.get("legacy_manifest")
    if isinstance(lm, str):
        target = Path(lm) if Path(lm).is_absolute() else cfg_p.parent / lm
        if not target.is_file() or target.resolve() != man_p.resolve():
            fail(f"{C}:{cfg_line('legacy_manifest')}", "REFERENCE POINTS ELSEWHERE",
                 f"legacy_manifest should name the file given as {M}")
    snap, guard = rrefs.get("snapshot_manifest"), rrefs.get("guard_baseline")
    for key, ref in (("snapshot_manifest", snap), ("drill_receipt", rrefs.get("drill_receipt")),
                     ("guard_baseline", guard), ("render_config", rrefs.get("render_config"))):
        if ref is not None and not (key in ("guard_baseline", "render_config") and ref[1] == "none" and ref[2] == "none"):
            check_ref(R, rec_p, ref)
    if snap and guard and not placeholder(snap[1]) and guard[1] != "none":
        if snap[2] == guard[2] or (rec_p.parent / snap[1]).resolve() == (rec_p.parent / guard[1]).resolve():
            fail(f"{R}:{guard[0]}", "BASELINES MERGED", f"also at {R}:{snap[0]}")

    # Findings references and check output.
    frefs = []
    for owner, rr in ((R, rrefs), (M, mrefs)):
        if "findings" in rr:
            i, path, sha = rr["findings"]
            if placeholder(path):
                unfilled += 1
            elif not FINDINGS_REF_RX.match(f"{path} sha256:{sha}"):
                fail(f"{owner}:{i}", "NOT A REFERENCE", "findings are cited as findings-vNNNN.json sha256:<hex>")
            else:
                frefs.append((owner, i, path, sha))
    for heading, cols in (("Stage 4", (2, 3)), ("Stage 5", (1, 2))):
        for i, cells in table_rows(rec_l, rsec, heading):
            if all(placeholder(c) or not c for c in cells):
                unfilled += 1
                continue
            if heading == "Stage 5":
                # Increment 8: day | findings | output | anchor_verdict | render_verdict | warnings |
                # outcome | streak | day_record. findings is none when the day's check did not run.
                m5 = re.match(r"^(proof-days/[0-9a-f]{64}\.json) sha256:([0-9a-f]{64})$", cells[8]) \
                    if len(cells) == 9 else None
                if not m5:
                    fail(f"{R}:{i}", "NOT A REFERENCE", "a proof day row is: day | findings | output | anchor_verdict "
                                                        "| render_verdict | warnings | outcome | streak | day_record, "
                                                        "citing its day file as proof-days/<sha256>.json sha256:<hex>")
                    continue
                check_ref(R, rec_p, (i, m5.group(1), m5.group(2)))
                if cells[1] == "none":
                    if not HEX64.match(cells[2]):
                        fail(f"{R}:{i}", "NOT A REFERENCE", "cite the saved output by its sha256")
                    continue
            fcell, ocell = cells[cols[0]], cells[cols[1]]
            if not FINDINGS_REF_RX.match(fcell):
                fail(f"{R}:{i}", "NOT A REFERENCE", "cite the findings version and its sha256")
            else:
                p, s = fcell.split(" sha256:")
                frefs.append((R, i, p, s))
            if not HEX64.match(ocell):
                fail(f"{R}:{i}", "NOT A REFERENCE", "cite the saved output by its sha256")
            if heading == "Stage 4" and not (len(cells) == 7 and HEX64.match(cells[4]) and HEX64.match(cells[5])):
                fail(f"{R}:{i}", "NOT A REFERENCE", "a Stage 4 row names the tree_hash and memory_hash its verdict is valid for")
    for i, cells in table_rows(rec_l, rsec, "Proof setup"):
        if all(placeholder(c) or not c for c in cells):
            unfilled += 1
            continue
        m6 = re.match(r"^(proof-setup/[0-9a-f]{64}\.json) sha256:([0-9a-f]{64})$", cells[1]) if len(cells) == 3 else None
        if not m6:
            fail(f"{R}:{i}", "NOT A REFERENCE", "a proof setup row is: setup | proof-setup/<sha256>.json "
                                                "sha256:<hex> | approved_by")
            continue
        check_ref(R, rec_p, (i, m6.group(1), m6.group(2)))
    for i, cells in table_rows(rec_l, rsec, "Proof inputs"):
        if all(placeholder(c) or not c for c in cells):
            unfilled += 1
            continue
        if len(cells) != 7 or not (HEX64.match(cells[4]) and HEX64.match(cells[5])):
            fail(f"{R}:{i}", "NOT A REFERENCE", "a proof input row is: run | step | reference | output | tree_hash | "
                                                "memory_hash | result, with both hashes as sha256")
            continue
        refc, ocell = cells[2], cells[3]
        if ocell != "none" and not HEX64.match(ocell):
            fail(f"{R}:{i}", "NOT A REFERENCE", "cite the saved output by its sha256, or none")
        if refc == "none":
            continue
        if FINDINGS_REF_RX.match(refc):
            p, s = refc.split(" sha256:")
            frefs.append((R, i, p, s))
        elif re.match(r"^carry-events/[0-9a-f]{64}\.json sha256:[0-9a-f]{64}$", refc):
            p, s = refc.split(" sha256:")
            check_ref(R, rec_p, (i, p, s))
        else:
            fail(f"{R}:{i}", "NOT A REFERENCE", "cite a findings version or a carry events file with its sha256, or none")
    if store is not None:
        for owner, i, path, sha in frefs:
            t = store / path
            if not t.is_file():
                fail(f"{owner}:{i}", "REFERENCE BROKEN", f"{path} is not in the store")
            elif hashlib.sha256(t.read_bytes()).hexdigest() != sha:
                fail(f"{owner}:{i}", "REFERENCE DRIFT", f"{path} sha256 does not match")
    for i, l in enumerate(rec_l, 1):
        if COPIED_RX.match(l):
            fail(f"{R}:{i}", "CHECK OUTPUT COPIED", "cite the output by its sha256 instead")

    print(f"files: record {R}, manifest {M}, config {C}")
    print(f"decisions: {len(decisions)}; legacy entries: {len(entries)}; references to findings: {len(frefs)}; "
          f"unfilled: {unfilled}")
    if fails:
        print("FAILURES:")
        for f in fails:
            print(f)
        print("RESULT: FAIL")
        print(LIMITS)
        return 1
    print("RESULT: PASS")
    print(LIMITS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
