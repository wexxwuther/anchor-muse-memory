# Remediation Record

Version: 1.1
Status: TEMPLATE

This is the check-in template (05-FIRST-CHECK-IN-TEMPLATE.md) extended with the remediation stages. Keep one record per memory folder, outside that folder. Fill each stage when it ends; never fill a stage ahead of time.

The record holds decisions and references, and nothing it can point to instead:

- Check outputs are cited, never copied: a findings list version and its sha256, or an output file's sha256.
- The cutoff date is not written here. The provenance config holds it; this record cites that config and its sha256.
- The list of legacy files and lines is not written here. The legacy manifest holds it; this record cites the manifest and its sha256.
- The Stage 0 snapshot manifest and the guard's snapshots are two separate baselines. Cite each on its own line; never point both lines at one file.

`checks/check_disjoint.py <this record> <legacy manifest> <provenance config>` fails if a fact sits in two of the three files, if a reference's sha256 no longer matches its file, or if check output was pasted in.

Agent: <your name or role>
Memory folder: <the folder this record is for, as you name it; not its contents>

## Status

- status: <in remediation (Stage N, pass N) | remediated>

## Stage 0: Snapshot

Run `checks/anchor_snapshot.py take <memory folder> --dest <new folder>`, then `drill <that folder> --scratch <another new folder>`. A PASS drill prints these three lines; paste them here. Every later stage runs `checks/anchor_snapshot.py gate` on this record first and refuses without them.

- snapshot_manifest: <path to the snapshot's SNAPSHOT-MANIFEST.json> sha256:<sha256 of that file>
- restore_drill: <PASS | FAIL | NOT RUN>
- drill_receipt: <path to the snapshot's DRILL-RECEIPT.json> sha256:<sha256 of that file>
- guard_baseline: <path to the guard's snapshot manifest, or none> sha256:<sha256 of that file, or none>

guard_baseline says, once, for the whole remediation, whether the guard (checks/anchor_guard.py, optional) is part of it. Write `none sha256:none` without the guard. With the guard, copy the manifest.json of a guard snapshot taken now into this record's folder under a name of its own (the guard prunes its snapshots after keep_hours) and cite the copy; never the Stage 0 manifest, and never a file inside the Stage 0 snapshot folder. With the guard, file the Stage 1 findings list with `--guard-config`, so the findings are keyed by the guard's refs.

## Stage 1: Diagnose

- findings: <findings-vNNNN.json> sha256:<sha256 of that file>
- report_seen: <yes | no>

## Mode

Automated or Gated: you choose, after you have seen the diagnose report. Nothing here picks one for you, and nothing runs that needs a mode until you have chosen. You can switch at a stage boundary (before Stage 2, 3 or 4, while that stage has not started); `checks/anchor_track.py mode` adds the row and refuses a switch in the middle of a stage. A switch applies from its boundary on, and approvals given under the old mode do not carry over.

- Automated: `anchor_track.py triage` first lists what the up-front approval would decide; you approve once, up front (`anchor_track.py approve --scope upfront`), and the runner proceeds on the recommended action for each class, reporting after each step. You can still decide any class yourself first; your decision stands over the recommendation.
- Gated: you decide each class (`anchor_track.py decide`), approve the cutoff, and approve each pass before it runs (`approve --scope pass:N`).

| mode_id | boundary | mode | approved_by |
|---|---|---|---|

## Approvals

Written by `anchor_track.py`. Each approval cites the mode row it was given under; it counts only while that row is the mode in force.

| approval | scope | mode_id | approved_by |
|---|---|---|---|

## Stage 2: Triage

One row per decision. A decision covers one class from the findings list. action is one of keep, restructure, archive, flag.

| decision | class | action | approved_by |
|---|---|---|---|

Written by `anchor_track.py triage` when every open class has a decision (or at once, when the findings list is empty). triaged_findings is the findings list version that carries each finding's decision id.

- triage_result: <every open class decided (N classes) | no classes to triage (auto-recorded, zero findings)>
- triaged_findings: <findings-vNNNN.json> sha256:<sha256 of that file>

## Stage 3: Cutoff

Written by `anchor_track.py cutoff`, once. It writes the provenance config and the legacy manifest next to this record and cites both here. cutoff_by is who set it: an approval id, or auto when the findings list is empty.

- provenance_config: <path to provenance config> sha256:<sha256 of that file>
- legacy_manifest: <path to legacy manifest> sha256:<sha256 of that file>
- cutoff_by: <approval id | auto (zero findings)>
- render_config: <render-config/<sha256>.json sha256:<sha256 of that file> | none sha256:none>
- render_by: <who approved the render config>

The render config is declared once, in Stage 3 or Stage 4, with `anchor_track.py render --config FILE|none --approved-by NAME`. It names the files the platform builds itself (people pages, dated notes), in the render-config/1 format that `anchor_proof.py setup` takes, and it is copied beside this record. From then on only findings of four classes (prov_unstamped, prov_stale, orphan_file, status_in_durable) on those files are set aside, in Stage 4 and Stage 5 alike, and listed every time. The index, NOW.md, topics/ and guard-kept files are never rendered files. A change means a new record on the same Stage 0 snapshot.

## Stage 4: Passes

Written by `anchor_track.py pass N`, one row per pass run. Seven passes, each gated by exactly one check (plan amendment 3): 1 index (memory_index_budget), 2 entry (memory_orphans), 3 status out (memory_now), 4 status out of durable files (memory_status_in_durable), 5 one home (memory_one_home), 6 rule cards (memory_rule_cards), 7 provenance forward (memory_provenance). findings is the findings list version the gate was checked against; output is the sha256 of the gate check's saved output (gate-outputs/<sha256>.txt next to this record); tree_hash and memory_hash are the hashes the verdict is valid for, and nothing else. A FAIL row stays as history; a pass counts only with verdict PASS.

| pass | gate | findings | output | tree_hash | memory_hash | verdict |
|---|---|---|---|---|---|---|

## Proof setup

Written by `checks/anchor_proof.py setup`, once before the first proof day and again whenever something it names changes. A setup names the daily job, the clock (system, or fixture for a test streak that never counts as a proof), the denylist, the run history and jobs file `check_runs.py` reads, the files the platform renders from stored records (or none), and the guard config when Stage 0 chose the guard. It lives in proof-setup/<sha256>.json beside this record; a new setup starts the streak again at 0.

| setup | reference | approved_by |
|---|---|---|

## Stage 5: Proof

Written by `checks/anchor_proof.py day`, run by the daily job and by nothing else: one row per date. It runs `anchor_track.py prep` (the Proof inputs below), then the receipts, runs and index checks, and files the day. findings is the list prep filed (none when the check did not run); output is the sha256 of the day's saved output (gate-outputs/<sha256>.txt); day_record is proof-days/<sha256>.json, which holds the date, every check's verdict, the rendered findings, the guard carry's attribution and the streak arithmetic. anchor_verdict gates the day; render_verdict lists the platform's rendered lines and never gates or excuses anything; a WARNING day is a failed day. Seven PASS days in a row under the system clock complete the proof. `checks/anchor_proof.py status` checks every row against its day file.

| day | findings | output | anchor_verdict | render_verdict | warnings | outcome | streak | day_record |
|---|---|---|---|---|---|---|---|---|

## Proof inputs

Written by `anchor_track.py prep`, three rows per run, always in this order: 1 guard carry, 2 re-hash, 3 check. Run it before every proof run. The guard carry row cites the carry events file (carry-events/<sha256>.json next to this record: every flagged line, each carried, ambiguous, no coverage or write skipped, with its attribution) and the guard's saved output; without the guard it says ABSENT and why. tree_hash and memory_hash on the carry row are the hashes before the carry; on the re-hash and check rows, after it. The check row cites the findings list it filed and must name the re-hash row's hashes.

| run | step | reference | output | tree_hash | memory_hash | result |
|---|---|---|---|---|---|---|

Anything not checked says UNVERIFIED in its own sentence.
