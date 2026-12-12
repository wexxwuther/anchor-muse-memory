# Private Tags

Version: 1.0
Status: CURRENT

## The rule

A line tagged [PRIVATE] in source notes is private. It must never be
written into any memory file, check-in, receipt, or shared document.
Tagging is done by the person taking the notes, at the moment of
writing, on the line itself.

## The filter

`checks/filter_private.py` enforces the rule at copy time. It reads
text and writes back only the lines that do not carry the tag:

```
python3 checks/filter_private.py < notes.txt > memory-draft.txt
```

Any line containing the exact tag [PRIVATE] is dropped whole. The
filter never edits a line and keeps it; a tagged line is removed or
the run stops.

## Drill

`checks/fixtures/notes_with_private.txt` holds planted tagged lines.
The drill runs the filter and passes only when no tagged line
survives in the output. The same drill is also run against a broken
pass-through variant, and there it must fail, which proves the drill
can tell the difference.

## Limit

The filter sees only the exact tag. A private line that was never
tagged passes through. Tagging discipline is the first line of
defense; the filter is the second.
