# Startup Cap and Keep Markers

Version: 1.3
Status: CURRENT

## The startup rule

A new session loads only two things at startup:

1. The entry document, `00-START-HERE.md`.
2. A short startup list of facts, capped at 10 non-keep entries.

Everything else is read on demand, when the work needs it. Loading
the whole memory at startup wastes context and buries the facts
that matter under facts that do not.

## The check

`checks/check_startup_cap.py` reads a startup list file and fails
when:

- the entry document is not named in the list,
- the list holds more than 10 non-keep fact entries,
- a keep-protected rule from the source memory file is missing,
- no readable source memory file is supplied: the keep check
  cannot run, so the run fails loudly with a nonzero exit. A run
  with no memory source never passes.

The check prints the number of protected lines it found, so a
source file with no protected lines shows zero and the gap is
visible instead of silent.

```
python3 checks/check_startup_cap.py startup.txt --source MEMORY.md
```

Add a project-specific section name with a repeatable flag:

```
python3 checks/check_startup_cap.py startup.txt --source MEMORY.md --keep-section "HOT RULES"
```

## The KEEP rule

A line is keep-protected in either of two ways:

- it carries a literal [KEEP] marker, or
- it sits inside a protected section of the memory file: a section
  whose heading contains one of the keep-section names as a whole
  word (word boundaries, case-insensitive). The default names are
  KEEP and PROTECTED. A heading like Housekeeping does not count:
  the letters are there, the word is not. A project with its own
  section name adds it with the repeatable `--keep-section NAME`
  flag instead of relying on a built-in list. Every content line
  in a protected section is protected, marker or not.

Protection follows heading depth. A protected heading at level L
(for example `## KEEP`) stays protected through deeper subheadings
(`###`, `####`) under it; protection ends only at a heading of
level L or higher that is not itself protected. Organizing keep
rules into subsections never switches their protection off.

A keep-protected rule can never be removed by the startup cap or
by budget trimming. Keep rules are the load bearing rules: safety
limits, approval boundaries, and standing orders from the owner.
If the cap and a keep rule ever conflict, the keep rule wins and
the cap gives way.

The check verifies every keep-protected line from the source file
appears in the startup list. Keep lines are mandatory in the list
and exempt from the cap; the cap counts only the other fact
entries.

## Drills

Fixtures live in `checks/fixtures`:

- `startup_ok.txt` is within cap and holds both keep rules: PASS.
- `startup_over_cap.txt` holds both keep rules and 11 non-keep
  fact entries: FAIL on the cap alone.
- `startup_missing_keep.txt` is within cap but drops a keep rule:
  FAIL.
- `startup_housekeeping.txt` against `source_housekeeping.md`:
  the source has a Housekeeping section whose lines are absent
  from the list, plus a genuine KEEP Rules section fully present:
  PASS, because Housekeeping is not a protected section.
- `startup_protected_ok.txt` against
  `source_protected_subsection.md`: the source has a `## KEEP`
  section with a `### Safety` subsection; all three protected
  rules are in the list, and a rule under the following `## Notes`
  section is not required: PASS.
- `startup_protected_missing_sub.txt` against the same source:
  one rule under the `### Safety` subsection is dropped from the
  list: FAIL, naming the dropped rule. Before protection followed
  heading depth, this drill passed silently.
- The self-test (`checks/self_test.py`) runs every startup-cap
  drill above and fails if any exit code is not the expected one.
- No-source drill: run the check with no `--source`, and again
  with a `--source` path that does not exist: FAIL both times,
  nonzero exit, with an error naming the missing source.
