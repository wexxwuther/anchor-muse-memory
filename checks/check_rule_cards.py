#!/usr/bin/env python3
"""Rule card check: every rule card in the index quotes its rule word for word.

A rule card is a short copy of a rule kept in MEMORY.md so it loads at
startup; the full rule lives in a topic file. A card that has drifted from
its rule teaches the agent a rule nobody wrote. This check finds the cards in
<memory>/MEMORY.md and fails each card whose sentence does not appear word
for word in the file that owns it.

A card is a list line in MEMORY.md whose label, the words before the first
colon, ends in "rule" or "rule card" (any case): "- Bilge rule: ...",
"- Rule card: ...", "- Rule: ...". The card sentence is the text after the
colon, with any closing . ! or ? taken off, since a quoted rule often runs
on inside a longer sentence in its topic file.

The owning file: if the card line names a .md file inside the memory folder,
in brackets after the label or after the sentence ("- Bilge rule
(topics/boat.md): ..." or "- Bilge rule: ... (topics/boat.md)"), only that
file is searched, and the bracket is not part of the sentence. Otherwise every
.md file in the folder except MEMORY.md and NOW.md is searched, and the card
passes if one of them holds the sentence.

Word for word means a case-sensitive substring match, with one allowance:
the sentence's first letter may differ in case, because a card often starts
lower case where the rule starts a sentence. --strict removes that allowance.

Usage: check_rule_cards.py <memory folder> [--strict]
Exit codes: 0 pass (also when there are no cards), 1 a card was not found,
            2 could not run (missing folder or MEMORY.md, unreadable file)."""
import re
import sys
from pathlib import Path

CARD_RX = re.compile(r"^\s*[-*+]\s+(?:\*\*)?([^:*\n]{1,60}?)(?:\*\*)?\s*:\s*(.+?)\s*$")
LABEL_RX = re.compile(r"(?:^|\s)rule(?:\s+card)?(?:\s*\([^)]*\))?$", re.IGNORECASE)
OWNER_TAIL_RX = re.compile(r"\s*\([^)]*\.md[^)]*\)\s*$")
PATH_RX = re.compile(r"(?<![\w./-])((?:[\w-]+/)*[\w.-]+\.md)\b")
LIMITS = ("LIMITATIONS: finds cards only in the '<label> rule: <sentence>' list "
          "form and compares exact text; it cannot tell whether a card that "
          "matches is the right rule, or find a card written in another form.")


def fail_to_run(msg):
    print(f"COULD NOT RUN: {msg}")
    print("RESULT: FAIL (not run is not a pass)")
    print(LIMITS)
    sys.exit(2)


def read(p):
    try:
        return p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        fail_to_run(f"cannot read {p}: {e}")


def main():
    args = sys.argv[1:]
    strict = "--strict" in args
    args = [a for a in args if a != "--strict"]
    if len(args) != 1:
        fail_to_run("give exactly one memory folder")
    root = Path(args[0])
    index = root / "MEMORY.md"
    if not root.is_dir():
        fail_to_run(f"no such folder: {root}")
    if not index.is_file():
        fail_to_run(f"no MEMORY.md in {root}")
    others = {p: read(p) for p in sorted(root.rglob("*.md"))
              if p.resolve() != index.resolve() and p.relative_to(root).as_posix() != "NOW.md"}
    cards, fails = 0, []
    in_fence = False
    for i, line in enumerate(read(index).splitlines(), 1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        m = CARD_RX.match(line) if not in_fence else None
        if not m or not LABEL_RX.search(m.group(1).strip()):
            continue
        sentence = OWNER_TAIL_RX.sub("", m.group(2)).rstrip(".!?").strip()
        if not sentence:
            continue
        cards += 1
        named = sorted({root / p for p in PATH_RX.findall(m.group(1) + " " + m.group(2)) if (root / p) in others})
        where = {p: others[p] for p in named} if named else others
        tries = [sentence]
        if not strict:
            tries.append(sentence[0].swapcase() + sentence[1:])
        if not any(t in text for t in tries for text in where.values()):
            scope = ", ".join(p.relative_to(root).as_posix() for p in named) if named else "any file but MEMORY.md and NOW.md"
            fails.append(f"{index}:{i} CARD NOT FOUND: the card sentence is not word for word in {scope}")
    print(f"index: {index}; cards: {cards}; files searched: {len(others)}; mode: {'strict' if strict else 'first letter case allowed'}")
    for x in fails:
        print(f"  FAIL {x}")
    if fails:
        print(f"RESULT: FAIL ({len(fails)} problem(s))")
        print(LIMITS)
        return 1
    print("RESULT: PASS")
    print(LIMITS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
