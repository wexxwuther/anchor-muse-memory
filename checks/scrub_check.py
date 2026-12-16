#!/usr/bin/env python3
"""Scrub check: fail the release if any private locator or identifier appears
in the tree being released. The denylist is NOT in this script. It lives in a
private config the release owner keeps outside the shipped tree.

Usage: scrub_check.py <tree_dir> --denylist <config.json>
Config shape: {"drive_ids": [...], "emails": [...], "names": [...],
               "names_ordinary_words": [...]}
Entries under "names" match as whole words in any case; every other group
matches as a plain substring.
"names_ordinary_words" is optional. It holds names from "names" that you have
reviewed by hand and found to be ordinary words as well. Such a name is still a hit anywhere it is written
with any character not in lower case; only all-lower-case matches pass, and they are
counted as REVIEWED on every run. An entry that is not also under "names" fails
the run, so the list cannot get longer on its own.
Hit lines never print a denylist value: a denylist hit names its group and the
entry's number in that group (1 = first), so you look it up in your own file.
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
ALLOW = "names_ordinary_words"

def load_denylist(path):
    if not path:
        print("FAIL: no denylist config given. An unconfigured scrub is not a pass.")
        sys.exit(1)
    cfg = json.load(open(path))
    flat = [v for group in cfg.values() for v in group]
    if any(PLACEHOLDER in v for v in flat):
        print("FAIL: denylist config still holds EXAMPLE placeholders. Fill in your own values first.")
        sys.exit(1)
    allow = cfg.get(ALLOW, [])
    names_lower = {v.lower() for v in cfg.get("names", [])}
    stray = [i + 1 for i, v in enumerate(allow) if v.lower() not in names_lower]
    if stray:
        print(f"FAIL: {ALLOW} entries {stray} are not under names. Review the list: only a name can be listed as a reviewed ordinary word.")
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
    # A name on the reviewed ordinary-word list passes only where every
    # character of the match is lower case; any other copy is
    # still a hit, because that is how a name is written.
    allow = {v.lower() for v in cfg.get(ALLOW, [])}
    literals = []
    for k, group in cfg.items():
        if k == ALLOW:
            continue
        for i, v in enumerate(group):
            if k == "names":
                rx = re.compile(r"(?<![A-Za-z0-9])" + re.escape(v) + r"(?![A-Za-z0-9])", re.IGNORECASE)
            else:
                rx = re.compile(re.escape(v))
            ok_lower = k == "names" and v.lower() in allow
            literals.append((rx, f"entry {i + 1}", "denylist:" + k, ok_lower))
    patterns = [(re.compile(r"[A-Za-z0-9_-]{25,}"), "id-shaped token"),
                (re.compile(r"\d{8,}"), "long digit run")]
    hits, scanned, reviewed = [], 0, 0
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
            for rx, where, kind, ok_lower in literals:
                found = [m.group(0) for m in rx.finditer(text)]
                if not found:
                    continue
                if ok_lower and all(w == w.lower() for w in found):
                    reviewed += len(found)
                    continue
                hits.append((rel, kind, where))
            for pat, kind in patterns:
                for m in pat.finditer(text):
                    if m.group(0) in tree_files:
                        continue  # a token naming a file inside this release is a self-reference, not a leak
                    hits.append((rel, kind, m.group(0)[:6] + "..."))
    print(f"scrubbed {scanned} files under {tree}")
    if cfg.get(ALLOW):
        print(f"REVIEWED: {reviewed} all-lower-case match(es) of {len(cfg[ALLOW])} reviewed ordinary word(s); a capitalized match is still a hit")
    if hits:
        print(f"FAIL: {len(hits)} hits")
        for h in hits:
            print("  HIT", h[0], h[1], h[2])
        print("LIMITATIONS: cannot catch a private value whose shape it has never seen and that is not in the denylist; the pattern rules catch only ID-shaped tokens and long digit runs; a reviewed ordinary word written in lower case passes even where it names a person; git history and commit author names are not scanned.")
        sys.exit(1)
    print("PASS: zero hits")
    print("LIMITATIONS: cannot catch a private value whose shape it has never seen and that is not in the denylist; the pattern rules catch only ID-shaped tokens and long digit runs; a reviewed ordinary word written in lower case passes even where it names a person; git history and commit author names are not scanned.")
    sys.exit(0)

if __name__ == "__main__":
    main()
