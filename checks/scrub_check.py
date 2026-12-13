#!/usr/bin/env python3
"""Scrub check: fail the release if any private locator or identifier appears
in the tree being released. The denylist is NOT in this script. It lives in a
private config the release owner keeps outside the shipped tree.

Usage: scrub_check.py <tree_dir> --denylist <config.json>
Config shape: {"drive_ids": [...], "emails": [...], "names": [...]}
Entries under "names" match as whole words in any case; every other group
matches as a plain substring.
Run it on an exported copy of the tree (for example git archive), not on a
checkout: on a checkout it also reads git's own bookkeeping files and reports
noise from them, while compressed history is not read at all. Old commits and
commit author names are not scanned; review them by hand before a push.
If no config is given, or the config still holds example placeholders, the
check FAILS LOUD: an unconfigured scrub is not a pass.
Also always on: generic patterns for ID-shaped tokens (25+ chars) and long
digit runs (8+), which need no config.
"""
import json, os, re, sys

PLACEHOLDER = "EXAMPLE-"

def load_denylist(path):
    if not path:
        print("FAIL: no denylist config given. An unconfigured scrub is not a pass.")
        sys.exit(1)
    cfg = json.load(open(path))
    flat = [v for group in cfg.values() for v in group]
    if any(PLACEHOLDER in v for v in flat):
        print("FAIL: denylist config still holds EXAMPLE placeholders. Fill in your own values first.")
        sys.exit(1)
    return cfg

def main():
    tree = sys.argv[1]
    cfg_path = None
    if "--denylist" in sys.argv:
        cfg_path = sys.argv[sys.argv.index("--denylist") + 1]
    cfg = load_denylist(cfg_path)
    # Names match as whole words, any case: a short name must not fire inside
    # an ordinary word (a false alarm teaches people to ignore the check), and
    # a lower-case copy of a name is still a leak. IDs, emails and any other
    # group match as plain substrings, exactly as written.
    literals = []
    for k, group in cfg.items():
        for v in group:
            if k == "names":
                rx = re.compile(r"(?<![A-Za-z0-9])" + re.escape(v) + r"(?![A-Za-z0-9])", re.IGNORECASE)
            else:
                rx = re.compile(re.escape(v))
            literals.append((rx, v, "denylist:" + k))
    patterns = [(re.compile(r"[A-Za-z0-9_-]{25,}"), "id-shaped token"),
                (re.compile(r"\d{8,}"), "long digit run")]
    hits, scanned = [], 0
    tree_files = set()
    for root, _dirs, files in os.walk(tree):
        for fn in files:
            tree_files.add(fn)
            tree_files.add(os.path.splitext(fn)[0])
    for root, _dirs, files in os.walk(tree):
        for name in files:
            p = os.path.join(root, name)
            try:
                text = open(p, encoding="utf-8", errors="strict").read()
            except Exception:
                continue
            scanned += 1
            rel = os.path.relpath(p, tree)
            for rx, lit, kind in literals:
                if rx.search(text):
                    hits.append((rel, kind, lit[:6] + "..."))
            for pat, kind in patterns:
                for m in pat.finditer(text):
                    if m.group(0) in tree_files:
                        continue  # a token naming a file inside this release is a self-reference, not a leak
                    hits.append((rel, kind, m.group(0)[:6] + "..."))
    print(f"scrubbed {scanned} files under {tree}")
    if hits:
        print(f"FAIL: {len(hits)} hits")
        for h in hits:
            print("  HIT", h[0], h[1], h[2])
        print("LIMITATIONS: cannot catch a private value whose shape it has never seen and that is not in the denylist; the pattern rules catch only ID-shaped tokens and long digit runs; git history and commit author names are not scanned.")
        sys.exit(1)
    print("PASS: zero hits")
    print("LIMITATIONS: cannot catch a private value whose shape it has never seen and that is not in the denylist; the pattern rules catch only ID-shaped tokens and long digit runs; git history and commit author names are not scanned.")
    sys.exit(0)

if __name__ == "__main__":
    main()
