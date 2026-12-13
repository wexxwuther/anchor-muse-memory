#!/usr/bin/env python3
"""Receipt gate as a script.

A done claim is any line holding the word DONE in capitals. Each one must
either say UNVERIFIED on the same line, or carry a claim tag like [t1] with a
matching receipt line in the same file:

  RECEIPT[t1]: build=<id> cmd=<exact command> out=<output file> sha256=<hash>

All four parts must be present and not empty. If the claim line names a
build (build=<id>), the receipt's build must match it.

Options:
  --out-dir <dir>  also open each out= file under <dir> (or as an absolute
                   path) and fail if it is missing, empty, or its sha256 does
                   not match.
  --require-id     every receipt must also carry id=<the record checked>, so
                   a claim about one record proves it checked that record and
                   not just that some record exists.

Usage: check_receipts.py <file> [...] [--out-dir DIR] [--require-id]
Exit codes: 0 pass, 1 a claim lacks a valid receipt, 2 could not run."""
import hashlib
import re
import sys
from pathlib import Path

DONE_RX = re.compile(r"\bDONE\b")
TAG_RX = re.compile(r"(?<!RECEIPT)\[([A-Za-z0-9_-]+)\]")
RECEIPT_RX = re.compile(r"RECEIPT\[([A-Za-z0-9_-]+)\]:(.*)")
KEY_RX = re.compile(r"\b(build|cmd|out|sha256|id)=")
CLAIM_BUILD_RX = re.compile(r"\bbuild=(\S+)")
REQUIRED = ("build", "cmd", "out", "sha256")
LIMITS = ("LIMITATIONS: finds claims by the word DONE in capitals and "
          "receipts by the RECEIPT[tag] shape; a claim worded any other way "
          "is not seen. Without --out-dir it checks that a receipt is "
          "complete, not that its output exists. It cannot tell whether the "
          "command proves the claim.")


def fail_to_run(msg):
    print(f"COULD NOT RUN: {msg}")
    print("RESULT: FAIL (not run is not a pass)")
    print(LIMITS)
    sys.exit(2)


def parse_fields(body):
    fields = {}
    marks = list(KEY_RX.finditer(body))
    for n, m in enumerate(marks):
        end = marks[n + 1].start() if n + 1 < len(marks) else len(body)
        fields[m.group(1)] = body[m.end():end].strip()
    return fields


def main():
    args = sys.argv[1:]
    out_dir, require_id = None, False
    if "--require-id" in args:
        require_id = True
        args.remove("--require-id")
    if "--out-dir" in args:
        k = args.index("--out-dir")
        if k + 1 >= len(args):
            fail_to_run("--out-dir needs a folder")
        out_dir = Path(args[k + 1])
        if not out_dir.is_dir():
            fail_to_run(f"--out-dir is not a folder: {out_dir}")
        del args[k:k + 2]
    if not args:
        fail_to_run("give at least one file to check")
    fails, claims, receipts_seen = [], 0, 0
    for name in args:
        p = Path(name)
        if not p.is_file():
            fail_to_run(f"no such file: {p}")
        try:
            lines = p.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError) as e:
            fail_to_run(f"cannot read {p}: {e}")
        receipts = {}
        for i, line in enumerate(lines, 1):
            m = RECEIPT_RX.search(line)
            if m:
                receipts_seen += 1
                if m.group(1) in receipts:
                    fails.append(f"{p}:{i} second receipt for tag [{m.group(1)}]; one tag, one receipt")
                receipts[m.group(1)] = (i, parse_fields(m.group(2)))
        for i, line in enumerate(lines, 1):
            if RECEIPT_RX.search(line) or not DONE_RX.search(line):
                continue
            claims += 1
            where = f"{p}:{i}"
            if "UNVERIFIED" in line:
                continue
            tags = TAG_RX.findall(line)
            if not tags:
                fails.append(f"{where} DONE with no claim tag and not marked UNVERIFIED: {line.strip()[:80]}")
                continue
            tag = tags[0]
            if tag not in receipts:
                fails.append(f"{where} DONE [{tag}] has no RECEIPT[{tag}] line in this file")
                continue
            rline, fields = receipts[tag]
            missing = [k for k in REQUIRED if not fields.get(k)]
            if require_id and not fields.get("id"):
                missing.append("id")
            if missing:
                fails.append(f"{p}:{rline} RECEIPT[{tag}] is missing {', '.join(missing)}")
                continue
            cb = CLAIM_BUILD_RX.search(line)
            if cb and cb.group(1) != fields["build"]:
                fails.append(f"{where} claim names build {cb.group(1)} but RECEIPT[{tag}] says {fields['build']}")
            if out_dir is not None:
                op = Path(fields["out"])
                op = op if op.is_absolute() else out_dir / op
                if not op.is_file():
                    fails.append(f"{p}:{rline} RECEIPT[{tag}] output not found: {op}")
                elif op.stat().st_size == 0:
                    fails.append(f"{p}:{rline} RECEIPT[{tag}] output is empty: {op}")
                elif hashlib.sha256(op.read_bytes()).hexdigest() != fields["sha256"].lower():
                    fails.append(f"{p}:{rline} RECEIPT[{tag}] sha256 does not match {op}")
    print(f"files: {len(args)}; DONE claims: {claims}; receipts: {receipts_seen}; output files checked: {'yes' if out_dir else 'no'}")
    for f in fails:
        print(f"  FAIL {f}")
    if fails:
        print(f"RESULT: FAIL ({len(fails)} problem(s))")
        print(LIMITS)
        return 1
    print("RESULT: PASS")
    print(LIMITS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
