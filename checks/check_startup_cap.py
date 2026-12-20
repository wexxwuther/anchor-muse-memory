#!/usr/bin/env python3
"""Startup cap check. A startup list must name the entry document,
hold at most CAP non-keep fact entries, and carry every keep-protected
rule from the source memory file. Keep-protected lines are:
  (a) any line carrying a literal [KEEP] marker, and
  (b) every content line inside a protected section of the source
      file. A protected section starts at a heading that contains
      one of the keep-section names as a whole word (word
      boundaries, case-insensitive), so a heading like Housekeeping
      does NOT make a section protected. The default keep-section
      names are KEEP and PROTECTED; repeat --keep-section NAME to
      add a project-specific section name.
Protection follows heading depth: a protected heading at level L
stays protected through deeper subheadings (level > L); protection
ends only at a heading of level <= L that is not itself protected.
The --source memory file is required: if it is missing or
unreadable, the keep check cannot run and the run fails loudly
with a nonzero exit; it never reports PASS without a source.
Keep lines are mandatory in the startup list and exempt from the cap;
the cap applies to non-keep fact entries only. Usage:
  check_startup_cap.py <startup_list> --source <memory_file>
      [--cap 10] [--keep-section NAME ...] [--entry NAME]
Entries are lines starting with "- ". Keep lines are compared as
text after the leading "- " is stripped from both sides.
The entry document (default 00-START-HERE, or --entry NAME) must be named
by an entry, as a whole word; a comment or heading that mentions it does
not count. When the source holds no protected line at all, the run says so
in a WARNING line (no owner rule is protected), and the exit code is not
changed by it. A list or source that cannot be read exits 2 (could not
run), never 1. Keep the startup list outside the memory folder the other
checks scan (as a .txt file, say): inside it, the one-home check reads every
keep rule twice."""
import re
import sys
from pathlib import Path

CAP = 10
ENTRY = "00-START-HERE"
DEFAULT_KEEP_SECTIONS = ("KEEP", "PROTECTED")
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")

def section_patterns(names):
    return [re.compile(r"\b" + re.escape(n) + r"\b", re.IGNORECASE) for n in names]

def entries(text):
    return [l[2:].strip() for l in text.splitlines() if l.startswith("- ")]

def keep_lines(text, patterns):
    keeps = []
    protected_level = None
    for l in text.splitlines():
        m = HEADING.match(l)
        if m:
            level = len(m.group(1))
            if protected_level is not None and level > protected_level:
                continue
            protected_level = level if any(p.search(m.group(2)) for p in patterns) else None
            continue
        stripped = l[2:].strip() if l.startswith("- ") else l.strip()
        if not stripped:
            continue
        if "[KEEP]" in l or protected_level is not None:
            if stripped not in keeps:
                keeps.append(stripped)
    return keeps

LIMITS = ("LIMITATIONS: counts list entries and matches keep lines as text; cannot judge whether the chosen "
          "facts are the right ones.")


def could_not_run(msg):
    print(f"COULD NOT RUN: {msg}")
    print("RESULT: FAIL (not run is not a pass)")
    print(LIMITS)
    return 2


def main():
    args = sys.argv[1:]
    if not args or args[0].startswith("--"):
        return could_not_run("give the startup list first")
    lst = Path(args[0])
    cap = CAP
    if "--cap" in args:
        k = args.index("--cap")
        if k + 1 >= len(args) or not args[k + 1].isdigit():
            return could_not_run("--cap needs a whole number")
        cap = int(args[k + 1])
    names = list(DEFAULT_KEEP_SECTIONS)
    for i, a in enumerate(args):
        if a == "--keep-section" and i + 1 < len(args):
            names.append(args[i + 1])
    entry = ENTRY
    if "--entry" in args:
        k = args.index("--entry")
        if k + 1 >= len(args) or not args[k + 1].strip():
            return could_not_run("--entry needs a document name")
        entry = args[k + 1]
    try:
        text = lst.read_text(errors="ignore")
    except OSError:
        return could_not_run(f"the startup list {lst} is missing or unreadable")
    ents = entries(text)
    fails = []
    erx = re.compile(r"(?<![\w-])" + re.escape(entry) + r"(?![\w-])")
    if not any(erx.search(e) for e in ents):
        fails.append(f"entry document {entry} is not named by any entry in the list")
    if "--source" not in args or args.index("--source") + 1 >= len(args):
        print(f"startup list: {lst}")
        print("ERROR: keep check could not run: no readable memory file was supplied (missing --source <memory_file>). A run with no memory source never passes.")
        print("RESULT: FAIL")
        print(LIMITS)
        return 2
    src_path = Path(args[args.index("--source") + 1])
    try:
        src = src_path.read_text(errors="ignore")
    except OSError:
        print(f"startup list: {lst}")
        print(f"ERROR: keep check could not run: memory file {src_path} is missing or unreadable. A run with no memory source never passes.")
        print("RESULT: FAIL")
        print(LIMITS)
        return 2
    keeps = keep_lines(src, section_patterns(names))
    for k in keeps:
        if k not in ents:
            fails.append(f"missing KEEP rule: {k[:60]}")
    fact_ents = [e for e in ents if e not in keeps]
    if len(fact_ents) > cap:
        fails.append(f"startup list holds {len(fact_ents)} non-keep fact entries, cap is {cap}")
    print(f"startup list: {lst}")
    print(f"entries: {len(ents)} total, {len(fact_ents)} non-keep fact entries (cap {cap})")
    print(f"protected lines: {len(keeps)} (mandatory in the list, exempt from cap)")
    if not keeps:
        print("WARNING: 0 protected lines found in the source; no owner rule is protected. Put the owner's rules "
              "under a heading that names KEEP or PROTECTED, or mark each with [KEEP].")
    if fails:
        print("FAILURES:")
        for f in fails: print(f"  - {f}")
        print("RESULT: FAIL")
        print(LIMITS)
        return 1
    print("RESULT: PASS")
    print(LIMITS)
    return 0

if __name__ == "__main__":
    sys.exit(main())
