# Remediation: from as it is to a 7-day proof

Version: 1.1
Status: CURRENT

This is the one track for every memory folder. A new install and a folder that has grown messy over months take the same stages in the same order; what Stage 1 finds decides how much each later stage has to do, and nothing else does. `02-INSTALL.md` routes here. There is no separate path for a clean folder: on a clean folder the stages simply find nothing and say so in the record.

The build runs every step below, word for word, on the three sample folders, and fails if any step does not do what this document says. Try it on a copy of a sample before you run it on your own memory.

This walks one memory folder from "as it is" to seven passing passes and then a 7-day proof, using only the tools in the Anchor tree. It is written for the three sample folders that ship in the tree under `samples/remediation` (clean, mildly-dirty, bloated) so that every step can be run and checked, and it says at each step what you would do with your own memory instead.

How to read it:

- Every step you run is in a block marked `sh`. The text around it says what the step is for and what you should see.
- Every change you make to a file by hand is in a block marked `edit`. It names the file, then shows each line to take out (starting with `-`) and the line or lines to put in its place (starting with `+`). A `-` with no `+` after it means delete the line.
- A block marked `paste` means: copy the lines the step before it printed, and paste them over the matching placeholder lines in the record.
- A block with `fixture=` applies to that sample folder only. With your own memory, you make the same kind of change to your own lines; the text says how to decide.
- A step marked `expect=` ends with that exit code on that sample. Exit codes: 0 done, 1 a check failed, 2 refused (nothing written), 3 blocked, waiting on you (nothing written).
- Blocks marked `text` are shown, not run.

Nothing here writes into the Anchor tree. Nothing here writes into your memory folder except the edits you make yourself in `edit` blocks, the two moves in passes 1 and 2, and, if the guard is in your remediation, its carry before each proof day. The remediation's own files (record, findings store, snapshot, gate outputs, archive) all live in one work folder outside the memory folder.

## Before you start: six names

Set these once in your terminal. To rehearse on a sample, copy it first (for example `cp -R "$TREE/samples/remediation/bloated" /tmp/anchor-sample` and point `MEM` at the copy); never point `MEM` at the sample inside the tree. The build's scripted run sets these names from its own arguments.

```text
export TREE=/path/to/anchor-tree          # the Anchor tree (this release)
export MEM=/path/to/memory                # your memory folder
export WORK=/path/to/remediation-work     # a new, empty folder OUTSIDE the memory folder and the tree
export DENY=/path/to/scrub-denylist.json  # your scrub denylist (see 06-FINDINGS-AND-REBUILDS.md)
export TODAY=YYYY-MM-DD                   # today's date
export CLOCK=system                       # the proof clock in Stage 5; always system on your own memory
export PYTHONDONTWRITEBYTECODE=1          # keeps Python from writing cache files into the tree
```

The samples are pinned to `TODAY=2026-12-16`, the date their expiry markers were written against. For the same reason, to rehearse on a sample, set `CLOCK=fixture`: a proof day under the fixture clock takes its date from `--today`, is marked as a test in the record and the run history, and can never count as a proof. On your own memory, `CLOCK` is always `system`.

## Stage 0: snapshot

Start the record first: copy the template into the work folder.

```sh
cp "$TREE/templates/REMEDIATION-RECORD.template.md" "$WORK/REMEDIATION-RECORD.md"
```

Then take a full copy of the memory folder before anything else, and prove you can restore it. Every later stage checks for this and refuses without it.

```sh
python3 "$TREE/checks/anchor_snapshot.py" take "$MEM" --dest "$WORK/snapshot"
```

```sh
python3 "$TREE/checks/anchor_snapshot.py" drill "$WORK/snapshot" --scratch "$WORK/drill-scratch"
```

You should see `anchor_snapshot: PASS (drill passed ...)` and three lines that start with `- snapshot_manifest:`, `- restore_drill: PASS` and `- drill_receipt:`. That is the first relief: whatever happens next, this copy is proven to restore.

Paste the three lines the drill printed over the matching placeholder lines in the record:

```paste file=$WORK/REMEDIATION-RECORD.md keys=snapshot_manifest,restore_drill,drill_receipt
```

This walkthrough does not use the guard (checks/anchor_guard.py, optional; see 11-PLATFORM-JOBS-AND-STAMPS.md). Say so once, for the whole remediation, and fill in the two header lines:

```edit file=$WORK/REMEDIATION-RECORD.md
- - guard_baseline: <path to the guard's snapshot manifest, or none> sha256:<sha256 of that file, or none>
+ - guard_baseline: none sha256:none
- Agent: <your name or role>
+ Agent: the sample owner
- Memory folder: <the folder this record is for, as you name it; not its contents>
+ Memory folder: the sample memory folder
```

## Stage 1: diagnose

File the first findings list. It runs every check, reads only, and files a numbered list in the store.

```sh expect=clean:0,mildly-dirty:1,bloated:1
python3 "$TREE/checks/anchor_findings.py" emit "$TREE" --denylist "$DENY" --store "$WORK/store" --memory "$MEM" --record "$WORK/REMEDIATION-RECORD.md" --today "$TODAY"
```

Exit 1 here means "there are open findings", not that something broke. Now read the report. Its first lines say, in plain words, what the findings can cause (contradicting itself, inventing numbers, forgetting rulings, answering from stale status, notes that are never read). That symptom summary, with the verified snapshot, is the end of your first hour.

```sh
python3 "$TREE/checks/anchor_findings.py" report "$WORK/store/findings-v0001.json"
```

Cite the list in the record and say you have read the report:

```sh
python3 "$TREE/checks/anchor_track.py" findings --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

```sh
python3 "$TREE/checks/anchor_track.py" seen --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

## Mode: you choose

Two ways to run the rest. Nothing picks one for you.

- Automated: you approve once, up front. The tool records the recommended triage decision for each kind of finding, the cutoff as today, and runs each pass as soon as it may. You still make every repair yourself.
- Gated: you decide each kind of finding yourself (`anchor_track.py decide`), approve the cutoff, and approve each pass before it runs (`approve --scope pass:N`).

This walkthrough uses Automated. Replace `the sample owner` with your own name when you run it on your memory.

```sh
python3 "$TREE/checks/anchor_track.py" mode --set automated --approved-by "the sample owner" --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

## Stage 2 and 3: see what the approval would record

Before approving, look at what it would decide. On a folder with findings this stops and lists, for each kind of finding, the action it would record (keep, restructure, archive, flag), and says the cutoff would be today. On a clean folder there is nothing to decide: it records "no classes to triage" itself, and you are not asked anything.

```sh expect=clean:0,mildly-dirty:3,bloated:3
python3 "$TREE/checks/anchor_track.py" triage --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

If you disagree with a recommendation, record your own decision for that kind first (`anchor_track.py decide --class C --action A --approved-by NAME`); yours stands over the recommendation. The cutoff is the date from which every new number must carry the date it was read. Lines written before it are listed as legacy: not verified and not excused. You will still fix them in pass 7; legacy is a label, not an exemption.

Decisions lock when triage completes. `decide` refuses to change a decision once it is recorded, and nothing edits one later. If a decision turns out to be wrong for its kind of finding, start a new record on the same Stage 0 snapshot (copy the template again, paste the same Stage 0 lines, file Stage 1 again) and decide afresh there. The old record stays as history. `flag` is refused for every kind of finding except the four that can be set aside on rendered files (next section), and even for those it excuses nothing by itself.

Approve once:

```sh
python3 "$TREE/checks/anchor_track.py" approve --scope upfront --approved-by "the sample owner" --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

## Rendered files: only if your platform builds some memory files itself

Some platforms write files into the memory folder from their own stored records: people pages, group pages, dated notes. The agent reaches them by injection, not by a pointer, so they show up as orphans; dated notes carry status words; rendered pages carry numbers with no date. You cannot repair those lines, because the platform writes them again.

Declare such files once, in Stage 3 or Stage 4, before the pass that needs it. The file is a render-config/1 file, the same one the proof setup takes in Stage 5:

```text
{"schema": "render-config/1", "render_files": ["people/*.md", "groups/*.md", "notes/*.md"]}
```

```text
python3 "$TREE/checks/anchor_track.py" render --config /abs/path/render.json --approved-by "the sample owner" --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

Say `--config none` when the platform builds no files. From then on, in Stage 4 and in Stage 5 alike, a finding is set aside only when both hold: it is one of four kinds (`prov_unstamped`, `prov_stale`, `orphan_file`, `status_in_durable`), and it sits in a rendered file. Every pass prints a split verdict, as each proof day does: `ANCHOR`, which gates the pass, and `PLATFORM RENDER`, which lists what was set aside, by kind, and never gates. Then it prints the kinds again with any decision you recorded for them, the number of rendered files and `agent files exempted: 0`. Stage 1 diagnosis runs before any declaration and lists every finding; once one is declared, `status` and `check` add the set-aside count. Nothing else is ever set aside: the index, NOW.md, topics/ and any file the guard keeps are never rendered files, and an over-cap index, an expired item, a duplicate, a contradiction or a rule card fails its pass wherever it sits. The triage decision plays no part: a flag decision records what you chose, is refused for any other kind, and sets nothing aside by itself. Do not edit rendered files during the passes; the declaration keeps their lines out of the gates, so there is nothing there for a repair to do.

The declaration is a claim about your setup: nothing here proves the platform writes those files. It is copied beside the record and cited by its sha256; a change means a new record on the same snapshot. The samples below build no files, so this walkthrough does not declare one.

## Stage 4: the seven passes

`run` does every step the record allows, in order, and stops at the first pass whose check fails. On the clean sample it goes straight through all seven passes and stops before the proof run. On a dirty folder it stops at the first failing pass and tells you which.

```sh expect=clean:0,mildly-dirty:1,bloated:1
python3 "$TREE/checks/anchor_track.py" run --today "$TODAY" --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

From here on, the loop for each failing pass is always the same three steps:

1. Read the failing check's output. `run` prints its file name under `gate output:` in the work folder's gate-outputs folder; each FAIL line names a file and line.
2. Repair those lines by hand, as the pass's section below says.
3. File a new findings list (the `emit` step), then `run` again. `run` refuses a pass if an earlier pass's check has started failing again, and names it.

A pass that fails is recorded as FAIL and stays in the record as history; the record does not move on until the pass's check passes.

### Pass 1: index (memory_index_budget)

The index (MEMORY.md) is read at the start of every session and has a size limit (18,000 characters by default). Anything past the limit is never read, so rulings and pointers at the bottom are forgotten. Fix: take out what does not belong in an index. The index points; it does not store. Move notes out, into the topic file they belong to, or out of the memory folder entirely if they are not worth keeping. The snapshot keeps everything you remove.

On the bloated sample, 239 lines that start `- Noted in passing:` are trivia with no home. They go to an archive folder in the work folder, out of the memory folder:

```sh fixture=bloated
mkdir -p "$WORK/archive" && grep '^- Noted in passing: ' "$MEM/MEMORY.md" > "$WORK/archive/MEMORY-noted-in-passing.md" && grep -v '^- Noted in passing: ' "$MEM/MEMORY.md" > "$WORK/archive/MEMORY.md.kept" && mv "$WORK/archive/MEMORY.md.kept" "$MEM/MEMORY.md"
```

```sh fixture=bloated expect=bloated:1
python3 "$TREE/checks/anchor_findings.py" emit "$TREE" --denylist "$DENY" --store "$WORK/store" --memory "$MEM" --record "$WORK/REMEDIATION-RECORD.md" --today "$TODAY"
```

```sh fixture=bloated expect=bloated:1
python3 "$TREE/checks/anchor_track.py" run --today "$TODAY" --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

Pass 1 now passes. `run` goes on to pass 2 and stops there.

### Pass 2: entry (memory_orphans)

Every file in the memory folder must be reachable by a pointer chain from MEMORY.md or NOW.md, or the agent never opens it. Fix: for each orphan, either add a pointer to it in the index (if it holds lasting facts you want read), or move it out of the memory folder (if it does not). Do not copy its lines into other files to "save" them unless you check each one; an old note can hold an old value.

On the bloated sample, topics/old-notes.md holds three loose notes from an old paper notebook, one of them an old storage quote the renewal letter replaced. It is archived, not pointed to:

```sh fixture=bloated
mkdir -p "$WORK/archive" && mv "$MEM/topics/old-notes.md" "$WORK/archive/old-notes.md"
```

```sh fixture=bloated expect=bloated:1
python3 "$TREE/checks/anchor_findings.py" emit "$TREE" --denylist "$DENY" --store "$WORK/store" --memory "$MEM" --record "$WORK/REMEDIATION-RECORD.md" --today "$TODAY"
```

```sh fixture=bloated expect=bloated:1
python3 "$TREE/checks/anchor_track.py" run --today "$TODAY" --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

### Pass 3: status out (memory_now)

NOW.md holds live status only. Every open item (`- [ ]`) carries `exp:YYYY-MM-DD`, the date by which it must be looked at again; every closed item (`- [x]`) carries `outcome=` and where the result is recorded. For each FAIL line, decide with what you know today:

- Past its expiry and still true: give it a new expiry.
- Past its expiry and no longer true or no longer wanted: close it with an outcome, or delete it if nothing came of it.
- No expiry: add one.
- Closed with no outcome: add `outcome=` and the file that records the result. An item closes on a recorded outcome, never because time passed.

On the bloated sample: the haul-out inspection is still to book (new expiry); the question for Priya about last spring's calendar no longer matters (deleted); the kiln part gets an expiry; the tax return's outcome is recorded in topics/work.md.

```edit file=NOW.md fixture=bloated
- - [ ] Book the haul-out inspection with the marina office. exp:2026-01-15
+ - [ ] Book the haul-out inspection with the marina office. exp:2027-01-31
- - [ ] Ask Priya about the spring filing calendar. exp:2025-11-30
- - [ ] Replace the kiln thermocouple before the next firing.
+ - [ ] Replace the kiln thermocouple before the next firing. exp:2027-01-31
- - [x] Filed the quarterly sales tax return. exp:2026-12-01
+ - [x] Filed the quarterly sales tax return. exp:2026-12-01 outcome=topics/work.md
```

On the mildly-dirty sample, the same two kinds:

```edit file=NOW.md fixture=mildly-dirty
- - [ ] Book the haul-out inspection with the marina office. exp:2026-01-15
+ - [ ] Book the haul-out inspection with the marina office. exp:2027-01-31
- - [x] Filed the quarterly sales tax return. exp:2026-12-01
+ - [x] Filed the quarterly sales tax return. exp:2026-12-01 outcome=topics/work.md
```

```sh fixture=bloated,mildly-dirty expect=bloated:1,mildly-dirty:1
python3 "$TREE/checks/anchor_findings.py" emit "$TREE" --denylist "$DENY" --store "$WORK/store" --memory "$MEM" --record "$WORK/REMEDIATION-RECORD.md" --today "$TODAY"
```

```sh fixture=bloated,mildly-dirty expect=bloated:1,mildly-dirty:1
python3 "$TREE/checks/anchor_track.py" run --today "$TODAY" --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

On mildly-dirty this passes 3 and 4 and stops at pass 5.

### Pass 4: status out of durable files (memory_status_in_durable)

Topic and people files hold lasting facts. A line about something pending ("still waiting", "supposed to", "by Friday") goes stale there and is read later as if it were current. Fix: move it to NOW.md as an open item with an expiry, in plain words, and take it out of the topic file.

```edit file=topics/boat.md fixture=bloated
- - Still waiting on the marina office to call back about the spring launch date, they promised word last week.
```

```edit file=topics/home.md fixture=bloated
- - The roofer was supposed to confirm the start date by Friday and still has not.
```

```edit file=NOW.md fixture=bloated
- - [ ] Order winter storage tarps from the chandlery. exp:2027-01-10
+ - [ ] Order winter storage tarps from the chandlery. exp:2027-01-10
+ - [ ] Hear back from the marina office about the spring launch date. exp:2027-01-15
+ - [ ] Get the start date from the roofer. exp:2027-01-15
```

```sh fixture=bloated expect=bloated:1
python3 "$TREE/checks/anchor_findings.py" emit "$TREE" --denylist "$DENY" --store "$WORK/store" --memory "$MEM" --record "$WORK/REMEDIATION-RECORD.md" --today "$TODAY"
```

```sh fixture=bloated expect=bloated:1
python3 "$TREE/checks/anchor_track.py" run --today "$TODAY" --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

### Pass 5: one home (memory_one_home)

Each fact lives in exactly one file. When the same keyed fact (`fact:key=value`) is written in several places, the copies drift apart and the agent answers whichever it reads first. That is the "contradicts itself" symptom.

How to decide, for each key the check names:

1. List every place it is written and the source each copy names.
2. Pick the value from the newest source you can actually check. If you cannot tell which is right, stop and find out; do not pick one to make the check pass.
3. Keep that value in the one file the fact belongs to. In every other place, delete the line or rewrite it to point to that file, without the `fact:` key.

The same goes for a rule written word for word in two files: keep it in the file it belongs to and delete the copy.

On the bloated sample, the boat's berth is written in five places with three values (B14, B12, B9). The B9 copy is last spring's trip; the B12 copies come from the assignment card; the B14 copies come from the renewal letter dated 2026-10-02, the newest source. The berth's home is topics/boat.md. The marina's opening hours rule is written in both topics/boat.md and topics/home.md; it belongs with the boat.

```edit file=MEMORY.md fixture=bloated
- - Marina berth for Kestrel: fact:boat.slip=B14 per the office email.
```

```edit file=topics/boat.md fixture=bloated
- - Kestrel's berth this season: fact:boat.slip=B12 on the assignment card.
+ - Kestrel's berth this season: fact:boat.slip=B14 from the marina renewal letter.
```

```edit file=topics/home.md fixture=bloated
- - The dock box inventory lists the berth as fact:boat.slip=B14 from the renewal letter.
- - The marina office opens at eight in the morning on weekdays all season long.
```

```edit file=topics/work.md fixture=bloated
- - A client visit by boat last spring; the berth noted then was fact:boat.slip=B9 in the trip log.
+ - A client visit by boat last spring is written up in the trip log.
```

```edit file=people/sam-whitaker.md fixture=bloated
- - Sam keeps the spare dock key, tagged for the berth fact:boat.slip=B12 on the ring.
+ - Sam keeps the spare dock key on the ring; the berth is in topics/boat.md.
```

On the mildly-dirty sample, the berth is written twice with the same value. Its home is topics/boat.md; the copy in topics/home.md becomes a plain sentence:

```edit file=topics/home.md fixture=mildly-dirty
- - Dock gear lives in the garage corner bin, listed with the boat kit as fact:boat.slip=B12 from the spring assignment.
+ - Dock gear lives in the garage corner bin, listed with the boat kit; the berth is in topics/boat.md.
```

```sh fixture=bloated,mildly-dirty expect=bloated:1,mildly-dirty:1
python3 "$TREE/checks/anchor_findings.py" emit "$TREE" --denylist "$DENY" --store "$WORK/store" --memory "$MEM" --record "$WORK/REMEDIATION-RECORD.md" --today "$TODAY"
```

```sh fixture=bloated,mildly-dirty expect=bloated:1,mildly-dirty:1
python3 "$TREE/checks/anchor_track.py" run --today "$TODAY" --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

A repair that moves lines up or down a file gives the findings on those lines new ids (an id names its line). `anchor_track.py check` lists such findings and the decision their kind got at triage, so none of them is left without one.

### Pass 6: rule cards (memory_rule_cards)

A rule card is a one-line rule in the index, a label with the word rule or card in it, a colon, then the rule's sentence (`- Bilge rule: <sentence>`). Its sentence must appear word for word in the file where the full rule lives (the first letter's case may differ), so the agent follows the rule as it was ruled, not a paraphrase. Fix: put the card's sentence, word for word, into the rule's home file, keeping anything the home file adds after it. If the home file's wording is the one that was actually ruled, change the card instead. Never change the rule's meaning to make the two match.

On the bloated sample, topics/boat.md says the bilge rule in other words:

```edit file=topics/boat.md fixture=bloated
- - Before sleeping aboard Kestrel, make sure the bilge pump has been checked and the seacocks are closed.
+ - Bilge rule, word for word from the index card: check the bilge pump before every overnight stay aboard, no exceptions. Close the seacocks too.
```

```sh fixture=bloated expect=bloated:1
python3 "$TREE/checks/anchor_findings.py" emit "$TREE" --denylist "$DENY" --store "$WORK/store" --memory "$MEM" --record "$WORK/REMEDIATION-RECORD.md" --today "$TODAY"
```

```sh fixture=bloated expect=bloated:1
python3 "$TREE/checks/anchor_track.py" run --today "$TODAY" --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

### Pass 7: provenance forward (memory_provenance)

Every standing number (a dollar amount, a percent, a number next to a count word) carries the date it was read from its source, on the same line. A number with no date is the "invents numbers" symptom: the agent repeats it as current with nothing to check it against. Legacy lines (written before the cutoff) are listed in the legacy manifest, and they are fixed here like any other line: legacy says when a line was written, not that it may stay unsourced.

For each line the check names, one of three honest repairs:

- Re-read the source now, and add what you read and today's date: `(read from <source>, YYYY-MM-DD)`. Today's date, never the source's own date and never a date before the cutoff: that would be a retro-stamp, and `anchor_track.py retro-check` fails on it. Ask first if you are unsure: `anchor_track.py stamp-date --date YYYY-MM-DD` says whether a date is allowed.
- If a newer line replaces it, keep it as history with the word SUPERSEDED on the line.
- If you cannot find a source and the number is not worth keeping, delete the line.

Never add a date to a number you did not re-read. In the samples, the sources are part of the sample and are taken as re-read on 2026-12-16; on your own memory, stamp only what you actually read.

```sh fixture=bloated,mildly-dirty
python3 "$TREE/checks/anchor_track.py" stamp-date --date "$TODAY" --today "$TODAY" --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

On the bloated sample: nine numbers are re-read and stamped; the jib sheet and fuel prices have no source worth chasing and are deleted; the $425 storage quote is the line with two disagreeing sources (an old email quoting $425 on 2026-09-14, now archived with old-notes.md, and the renewal letter quoting $450 on 2026-10-02). No stamp is provable for it, so it is not stamped: the newer letter replaces it and it is kept as history.

```edit file=people/priya-nair.md fixture=bloated
- - Priya charges $150 for a filing review session.
+ - Priya charges $150 for a filing review session (read from her rate sheet, 2026-12-16).
```

```edit file=people/sam-whitaker.md fixture=bloated
- - Sam paid $60 for the studio pass.
+ - Sam paid $60 for the studio pass (read from the studio's receipt, 2026-12-16).
```

```edit file=topics/boat.md fixture=bloated
- - The haul-out and bottom paint quote came to $2,400 for the full job.
+ - The haul-out and bottom paint quote came to $2,400 for the full job (read from the yard's quote, 2026-12-16).
- - A new jib sheet runs about $85 at the chandlery.
- - The fuel dock charges $5 per gallon for marine diesel.
- - Winter storage for the season was quoted at $425 by the marina office.
+ - SUPERSEDED by the renewal letter below: winter storage was once quoted at $425 by the marina office.
```

```edit file=topics/home.md fixture=bloated
- - The roof repair estimate came in at $6,800 from the second roofer.
+ - The roof repair estimate came in at $6,800 from the second roofer (read from the estimate, 2026-12-16).
- - The studio listed 40 items in the online shop restock.
+ - The studio listed 40 items in the online shop restock (counted in the shop listing, 2026-12-16).
- - The glaze order from the spring totaled $212 at the supplier.
+ - The glaze order from the spring totaled $212 at the supplier (read from the invoice, 2026-12-16).
```

```edit file=topics/work.md fixture=bloated
- - The practice took on 9 new accounts during the spring rush.
+ - The practice took on 9 new accounts during the spring rush (counted from the client ledger, 2026-12-16).
- - Office supplies for the quarter came to $140 at the warehouse store.
+ - Office supplies for the quarter came to $140 at the warehouse store (read from the receipt, 2026-12-16).
- - The ledger software renewal costs $29 per month on the current plan.
+ - The ledger software renewal costs $29 per month on the current plan (read from the renewal notice, 2026-12-16).
```

On the mildly-dirty sample, one number:

```edit file=topics/work.md fixture=mildly-dirty
- - The practice serves 6 accounts on monthly retainers.
+ - The practice serves 6 accounts on monthly retainers (counted from the client ledger, 2026-12-16).
```

```sh fixture=bloated,mildly-dirty expect=bloated:0,mildly-dirty:0
python3 "$TREE/checks/anchor_findings.py" emit "$TREE" --denylist "$DENY" --store "$WORK/store" --memory "$MEM" --record "$WORK/REMEDIATION-RECORD.md" --today "$TODAY"
```

```sh fixture=bloated,mildly-dirty
python3 "$TREE/checks/anchor_track.py" run --today "$TODAY" --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

All seven passes now pass, and `run` stops before the proof run.

## Close out Stage 4

Three checks, every time, on every folder:

No line was stamped with a date before the cutoff that the snapshot cannot show was already there:

```sh
python3 "$TREE/checks/anchor_track.py" retro-check --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

The record agrees with itself, the store and every file it cites (and lists any finding first filed after triage with the decision that covers it):

```sh
python3 "$TREE/checks/anchor_track.py" check --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

Where it stands:

```sh
python3 "$TREE/checks/anchor_track.py" status --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

When pass 7 passes, the track prints how Stage 4 ended. With nothing set aside it prints `STAGE 4 COMPLETE (IN REMEDIATION, PROOF STILL REQUIRED)`. With findings on rendered files still open it prints `STAGE 4 COMPLETE WITH FLAGGED CLASSES OUTSTANDING (NOT A CLEAN PASS; IN REMEDIATION, PROOF STILL REQUIRED)`, then each kind with its count, then the render config's patterns and rendered files. Either way the record still reads "in remediation": only the 7-day proof below changes that.

## Stage 5: the 7-day proof

Stage 4 says the passes pass. Stage 5 proves the folder stays that way: seven days in a row on which the daily job's own run comes out clean. One streak, one logic, for every folder. The only thing that differs is the name the record gives it: "installation proof" when Stage 1 found nothing, "in remediation" when it found something. The checks, the thresholds and the verdicts are the same for both.

### Set it up once

The daily job keeps a run history, so a missed or failed day shows up. Start it empty, and name the daily job in a jobs file with the most hours allowed between its runs (25: one day plus an hour of slack):

```sh
: > "$WORK/runs.log"
printf 'anchor-daily 25\n' > "$WORK/runs-jobs.txt"
```

Then file the proof setup. It names the daily job, the clock, the denylist, the run history and jobs file, and the files your platform renders for display, if any. The samples render none, so they say `--render-config none`. If your platform builds pages for display from stored records (a people page rendered from a contact store, say; see 11-PLATFORM-JOBS-AND-STAMPS.md), name them in a render config instead:

```text
{"schema": "render-config/1", "render_files": ["people/*.md"]}
```

The patterns are relative to the memory folder. A render config may never name the index (MEMORY.md), NOW.md, anything under topics/, or a file the guard keeps: those are the agent's own lines, and setup refuses. If the record declared a render config in Stage 3 or 4, setup must name that same file (same sha256), or `none` if the record said none, so Stage 4 and Stage 5 set aside the same findings. If the guard is in this remediation, add `--guard-config` with its config file.

```sh
python3 "$TREE/checks/anchor_proof.py" setup --job anchor-daily --clock "$CLOCK" --denylist "$DENY" --runs-history "$WORK/runs.log" --runs-jobs "$WORK/runs-jobs.txt" --render-config none --approved-by "the sample owner" --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

Setup records the sha256 of every file it names. If one of them changes later, the next proof day is refused: run setup again, and the streak starts again at 0.

### Look before the first day

`check` shows what a proof day would say, from the newest findings list. It is a look by hand: it files nothing and the streak does not move.

```sh
python3 "$TREE/checks/anchor_proof.py" check --today "$TODAY" --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

### One proof day

A proof day runs, in this order: the fixed sequence before every proof run (`anchor_track.py prep`: guard carry, re-hash, check), the receipts check on every file in the memory folder, the run history check, and the index size. Then it gives two verdicts and never merges them:

- ANCHOR: the agent's own lines. Any check failing for a finding that is not set aside (one of the four kinds on a rendered file, as in Stage 4), a check that could not run, a failed receipts or run history check, or prep not finishing makes it FAIL. ANCHOR is what the streak counts.
- PLATFORM RENDER: findings of the four kinds that can be set aside (unstamped or stale numbers, orphan pages, status words) on the rendered files named at setup. Listed every day, with every finding, and never excused; it does not stop the streak, because the platform wrote those lines, not the agent.

A day whose ANCHOR passes but whose index is at 90% or more of its cap is a WARNING day. A warning day is a failed day: the streak goes back to 0. So does a FAIL day, and so does a missed date (the next day's run history check also fails if the job last ran more than 25 hours before).

```sh
python3 "$TREE/checks/anchor_proof.py" day --job anchor-daily --today "$TODAY" --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

The day is filed as a row in the record's Stage 5 table (both verdicts, the warnings, the outcome and the streak, each in its own column), with a day file under proof-days/ that holds the date, every check's verdict and output hash, and the guard carry events. When the guard carried a stamp, or could not, the event is listed with who it is attributed to (platform, platform suspected, or unattributed), so a reset caused by a platform writer dropping stamps reads as that in the record, not as your failure.

Where it stands, read only, with the last seven days:

```sh
python3 "$TREE/checks/anchor_proof.py" status --record "$WORK/REMEDIATION-RECORD.md" --memory "$MEM" --store "$WORK/store"
```

`status` also re-checks the chain: every day file's hash, its link to the day before, the dates in order, and each day's outcome and streak worked out again from its own facts. If any of that does not check out it says INCONSISTENT, and the next proof day is refused until it does.

### Make it the daily job

Only `anchor_proof.py day` files a proof day, and only the daily job should run it. `anchor_track.py prep` run by hand files proof inputs and never a proof day; `anchor_proof.py check` and `status` file nothing. On your own memory, run `day` from your scheduler once a day, under the system clock, with no `--today` (under the system clock `--today` may only name today's date). For cron, one line (07:00 every day; the paths are yours):

```text
0 7 * * * PYTHONDONTWRITEBYTECODE=1 python3 /path/to/anchor-tree/checks/anchor_proof.py day --job anchor-daily --record /path/to/remediation-work/REMEDIATION-RECORD.md --memory /path/to/memory --store /path/to/remediation-work/store >> /path/to/remediation-work/proof-cron.log 2>&1
```

One thing the record cannot tell: a hand run of `day` under the system clock looks the same as the scheduler's. Do not run it by hand on your own memory.

### When it is done

After seven proof days in a row under the system clock, the record's status reads `remediated (7-day proof complete; ...)`, or `installed (7-day installation proof complete; ...)` when Stage 1 found nothing. A streak under the fixture clock never reads that way, however long it runs: the samples here show a test streak, never a proof.

Anchor's own release follows the same rule. v1.4.0 is not tagged, and is not called a remediation product, until the reference live tree completes its full 7-day proof streak under the shipped tooling. Until then its status is "in remediation". A build that passes every step here on the samples has shown the tooling works on samples, and nothing more.

## Do not grade your own work with the track

The track's `run` says the passes pass; it is not the proof that the memory is fixed. Check the result with something the track did not build: the release's own checks run directly on the memory folder, and the questions the symptoms are about (does it give two answers, can each number say where it came from, does each ruling read as ruled, is anything stale reported as current). The build does this for the samples with an independent checker and the previous release's checks; with your own memory, run your release's checks on the folder directly.
