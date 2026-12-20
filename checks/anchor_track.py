#!/usr/bin/env python3
"""anchor_track (v1.4.0 Increment 4 draft, pass bodies added in Increment 5,
2026-12-16, prep added in Increment 6, 2026-12-17): the remediation's state machine. It reads the remediation record, works out which stage the
remediation is in, and does only what the record allows next: file the
findings, record the mode you chose, record decisions and approvals, run
triage, declare the cutoff, and let a pass start. It writes the record and,
once, the provenance config and the legacy manifest. It never changes a
memory file itself. prep runs anchor_guard.py carry --apply when the record
chose the guard at Stage 0, and that guard run can add a " [carried <stamp>]"
suffix to topic-file lines (see "Before every proof run" below).

Every command takes --record <remediation record> --memory <memory folder>
--store <findings store>, and runs the Stage 0 gate (anchor_snapshot.py
gate) first: nothing happens without a verified, drilled snapshot.

Commands
  status                        where the remediation stands and what comes next
  findings                      Stage 1: cite the store's newest findings list
  seen                          Stage 1: record that you have seen the report
  mode --set automated|gated --approved-by NAME
                                choose or switch the mode, at a stage boundary only
  approve --scope upfront|pass:N --approved-by NAME
                                upfront: Automated's one approval; pass:N: Gated
  decide --class C --action keep|restructure|archive|flag --approved-by NAME
                                one class's triage decision (either mode)
  triage                        Stage 2: finish triage, or say what it waits on
  cutoff [--date YYYY-MM-DD] [--approved-by NAME] [--today YYYY-MM-DD]
                                Stage 3: declare the cutoff, once
  render --config ABS_FILE|none --approved-by NAME [--guard-config FILE]
                                Stage 3 or 4: declare the render config, once
                                (see "Rendered files" below)
  pass N [--today YYYY-MM-DD]   Stage 4: run pass N's gate, its one check, and
                                file the verdict (see "The passes" below)
  stamp-date --date YYYY-MM-DD [--today YYYY-MM-DD]
                                may a provenance stamp carry this date?
  retro-check                   any line stamped before the cutoff that the
                                snapshot does not prove was there?
  check                         is the record consistent with itself, the
                                store and the files it cites? Also lists the
                                findings first filed after triage (a moved
                                or reworded line gets a new id) by the
                                decision their class got at triage
  prep --denylist FILE [--guard-config FILE] [--today YYYY-MM-DD]
                                Stage 5: the fixed steps before every proof
                                run (see "Before every proof run" below)
  run [--today YYYY-MM-DD]      do every step the record allows, in order,
                                reporting after each; stops where it must

Exit codes
  0  done, or allowed
  1  a check failed (check, retro-check)
  2  refused, or could not run; nothing written
  3  blocked: waiting on your choice, decision or approval; nothing written

The rules it keeps
  - No default mode. A dirty findings list blocks triage until you choose
    Automated or Gated. Before Stage 4 everyone chooses, whatever the findings,
    because a pass is the first step that needs an approval rhythm.
  - Mode switches only at a stage boundary (the stage before it complete,
    the next not started). A switch in the middle of a stage is refused
    and names the next boundary. Each switch is its own row.
  - Approvals cite the mode row they were given under and count only
    while that row is in force.
  - Decisions live only in the record (Stage 2 table). The findings list
    gets each decision's id, by reference, in a new version of the list
    (anchor_findings.assign_decisions); nothing else of the decision.
  - The cutoff date lives only in the provenance config. The config and
    the legacy manifest are written once; a second cutoff is refused.
  - Zero findings: triage and cutoff are recorded automatically
    ("no classes to triage", cutoff today, cutoff_by auto). The rule is
    the findings list's length; there is no other branch.
  - A pass is refused with no cutoff in the record, with a config whose
    sha256 does not match the record, when the three files fail
    check_disjoint, when a retro-stamp is found, or out of order.

The passes (Increment 5; plan amendment 3, 2026-12-16)
  Seven passes, in this order, each gated by exactly one check, the same
  command anchor_diagnose runs for that check:
    1 index                        memory_index_budget
    2 entry                        memory_orphans
    3 status out                   memory_now
    4 status out of durable files  memory_status_in_durable
    5 one home                     memory_one_home
    6 rule cards                   memory_rule_cards
    7 provenance forward           memory_provenance
  The repair itself is done in the memory folder by you or your agent,
  following the walkthrough; this tool never changes a memory file. Then
  anchor_findings.py emit files a new findings list version, and
  pass N, in this order:
    - the entry rules above (cutoff, config, check_disjoint, retro-stamps,
      order, mode and approval);
    - the newest findings list must have been made from this tree and this
      memory folder as they are now (tree_hash and memory_hash); a verdict
      is valid only against the hashes it names;
    - passes 1 to N-1 must still PASS in that list (read from its runs,
      not run again), so the seven verdicts end true of one tree;
    - it runs its one check, saves the output next to the record in
      gate-outputs/<sha256>.txt, and compares: the check's verdict and the
      findings it reports must equal the list's run verdict and the list's
      open findings for that check (ids in path mode, counts in guard mode).
      A mismatch is refused and nothing is written: the pass never trusts
      its own reading over the findings list, and never re-derives one;
    - it files one Stage 4 row: pass, gate, findings list (reference), the
      output's sha256, tree_hash, memory_hash, verdict. A FAIL row is kept
      as history and does not move the stage marker; only PASS does.
  Exit 0 PASS, 1 FAIL (filed), 2 refused, 3 blocked.

Rendered files (plan amendment 9, 2026-12-20)
  A platform can build some memory files itself (people pages, dated
  notes) and reach them without a pointer from the index. render declares
  them once, as render-config/1 (the format anchor_proof.py setup takes),
  copied beside the record as render-config/<sha256>.json. From then on a
  finding is set aside, in Stage 4 and in Stage 5 alike, only when both
  hold: its class is prov_unstamped, prov_stale, orphan_file or
  status_in_durable, and its file is a rendered file. Every other finding
  gates as before; the index, NOW.md, topics/ and guard-kept files are
  never rendered files. The triage decision plays no part, and decide
  refuses flag for any class not on that list. A pass whose open findings
  are all set aside files PASS and prints them by class; when pass 7
  passes with any still open it prints, on its own line:
    STAGE 4 COMPLETE WITH FLAGGED CLASSES OUTSTANDING (NOT A CLEAN PASS;
    IN REMEDIATION, PROOF STILL REQUIRED)
  then each class with its count, and the render config's patterns and
  rendered files with "agent files exempted: 0". The record stays "in
  remediation". When the findings list keys locations by guard refs, pass
  and status take --guard-config (the one the list was filed with).
  The declaration is a setup claim: nothing here proves the platform
  writes those files. A change means a new record on the same snapshot.

Before every proof run (Increment 6)
  prep runs three steps, always in this order, and files each as a row of
  the record's Proof inputs table (run id P-NNNN, step, reference, output,
  tree_hash, memory_hash, result):
    1 guard carry  anchor_guard.py --config C carry --apply, when Stage 0
                   chose the guard (guard_baseline cites a kept copy of a
                   guard snapshot manifest). Every event is written to
                   carry-events/<sha256>.json beside the record and
                   attributed: carried (platform), ambiguous
                   (platform-suspected, nothing carried), no coverage
                   (unattributed: no snapshot in the window, no matching
                   stamped line, or unstamped when the window opens).
                   Hashes are taken before the carry. With guard_baseline
                   "none sha256:none" the row says ABSENT and why; a guard
                   config is then refused, because the guard is chosen at
                   Stage 0 for the whole remediation. A record that chose
                   the guard but names no config records the removal as
                   ABSENT, and the check does not run (the store keys its
                   findings by guard refs).
    2 re-hash      the tree and memory folder hashes after the carry.
    3 check        anchor_findings.py emit with the same inputs; the new
                   list must name exactly the re-hash hashes. PASS or FAIL
                   is the list's verdict; NOT RUN after a failed or
                   removed guard.
  Refused (exit 2, nothing written): before Stage 5, with no Proof inputs
  section, no --denylist, a failing check_disjoint, a retro-stamp, an
  anchor_guard.py that is not the pinned v1.2, a config that names another
  memory folder or tree, merge_different_stamps on (two disagreeing
  candidates must carry nothing), or guard snapshots, logs or baseline that
  overlap the Stage 0 snapshot folder (the baselines stay separate).
  A " [carried X]" suffix passes the retro-stamp check only when a recorded
  carry event names that exact line's sha256.
  Exit 0 when the carry is clean and the check PASSes, 1 otherwise.
  prep files proof inputs only. The proof day itself (receipts, runs,
  verdicts, streak) is anchor_proof.py day, which runs prep first.
  prep run by hand files proof inputs and never a proof day.
"""
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import anchor_findings as af  # noqa: E402
from anchor_diagnose import PROV_CLASSES  # noqa: E402
from check_disjoint import ACTIONS, REF_RX, placeholder, sections, table_rows  # noqa: E402

TRACK_VERSION = "anchor_track 0.6 2026-12-20"
SECTIONS = ["Status", "Stage 0", "Stage 1", "Mode", "Approvals", "Stage 2", "Stage 3", "Stage 4", "Stage 5"]
MODES = ("automated", "gated")  # listed in this order everywhere; neither is a default
# Plan amendment 3 (2026-12-16): one pass per memory check anchor_diagnose runs, each
# gated by exactly that check; every finding class has exactly one pass that owns it.
PASSES = {1: "index", 2: "entry", 3: "status out", 4: "status out of durable files", 5: "one home",
          6: "rule cards", 7: "provenance forward"}
GATES = {1: "memory_index_budget", 2: "memory_orphans", 3: "memory_now", 4: "memory_status_in_durable",
         5: "memory_one_home", 6: "memory_rule_cards", 7: "memory_provenance"}
PASS_RX = r"pass:[1-7]"
HEX64_RX = re.compile(r"^[0-9a-f]{64}$")
TREE = HERE.parent
# Increment 6: the guard this track was built and tested against. prep refuses any other
# anchor_guard.py, so a changed guard cannot carry stamps into a proof run unnoticed.
GUARD_VERSION = "anchor_guard v1.2 2026-12-20"
# The pinned sha256 of anchor_guard v1.2, written in groups of four so the scrub reads no id-shaped token.
GUARD_SHA256 = "".join("f1f8 6186 b938 830c 758d b1c1 c660 8eaf 05cd 81fa af94 c912 d888 f6cd f031 37f7".split())
PROOF_SECTION = "Proof inputs"
STEPS = ("1 guard carry", "2 re-hash", "3 check")
CARRIED_RX = re.compile(r" \[carried ([^\]]+)\]$")
CONFIG_NAME, MANIFEST_NAME = "PROVENANCE-CONFIG.json", "LEGACY-MANIFEST.md"
# The bundled recommendation Automated proceeds on. A class with no entry
# here has no recommendation: Automated blocks on it and asks you.
RECOMMEND = {"prov_unstamped": "flag", "prov_stale": "flag",
             "now_closed_no_outcome": "restructure", "now_expired": "restructure",
             "now_missing_exp": "restructure", "fact_duplicate": "restructure",
             "fact_contradiction": "restructure", "duplicate_rule": "restructure",
             "index_over_cap": "restructure", "card_not_found": "restructure",
             "status_in_durable": "restructure", "orphan_file": "archive"}
LEGACY_ACTIONS = {"keep", "flag"}
# Plan amendment 9 (2026-12-20): one render scope for Stage 4 and Stage 5. A finding is render-scoped only when
# its class is on this closed list AND its file is a rendered file under the record's one render-config/1
# declaration. The triage decision plays no part, so no decision can excuse a finding; and "flag" is refused for
# every class not on this list (the index cap, every status-file class, duplicates, contradictions, rule cards).
RENDER_ELIGIBLE = frozenset({"prov_unstamped", "prov_stale", "orphan_file", "status_in_durable"})
RENDER_DIR = "render-config"
NOT_CLEAN = "STAGE 4 COMPLETE WITH FLAGGED CLASSES OUTSTANDING (NOT A CLEAN PASS; IN REMEDIATION, PROOF STILL REQUIRED)"
CLEAN = "STAGE 4 COMPLETE (IN REMEDIATION, PROOF STILL REQUIRED)"
DATE_RX = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LIMITS = ("LIMITATIONS: reads the record by its fixed line shapes; it cannot tell when a row added to the "
          "record by hand was written, so a mode row added by hand in the middle of a stage is caught only "
          "where an approval or decision cites the wrong mode. A pass files its gate's verdict; it cannot tell "
          "whether the repair before it was the right one, only whether the gate check passes on the tree "
          "it names. prep records the guard's carry events; it cannot tell a platform job from any other writer, "
          "so 'platform' means 'a snapshot line proves the stamp was there', not proof of who removed it, and a "
          "file the guard skips because it changed during the carry is logged but not drilled. prep files proof "
          "inputs only; a proof day, its verdicts and the streak come from anchor_proof.py day.")


def render_files(memory, patterns):
    """The .md files under the memory folder that a render-config/1 pattern reaches (relative paths)."""
    import fnmatch
    files = sorted(str(p.relative_to(memory).as_posix()) for p in Path(memory).rglob("*.md")
                   if p.is_file() and not p.is_symlink())
    return [f for f in files if any(fnmatch.fnmatchcase(f, pat) for pat in patterns)]


def agent_file(f, globs):
    """The agent's own files are never rendered files: the index, NOW.md, anything under topics/, and any file
    the guard config keeps."""
    import fnmatch
    return f in ("MEMORY.md", "NOW.md") or f.startswith("topics/") or any(fnmatch.fnmatchcase(f, g) for g in globs)


def render_patterns(memory, doc, globs):
    """Validate a render-config/1 document; returns its patterns or raises ValueError with the reason."""
    if not isinstance(doc, dict) or doc.get("schema") != "render-config/1" or set(doc) != {"schema", "render_files"} \
            or not isinstance(doc["render_files"], list) or not doc["render_files"] \
            or not all(isinstance(x, str) and x for x in doc["render_files"]):
        raise ValueError('the render config is {"schema": "render-config/1", "render_files": [patterns]}, '
                         "at least one pattern")
    pats = doc["render_files"]
    for p in pats:
        if p.startswith("/") or ".." in Path(p).parts:
            raise ValueError("render config patterns are relative to the memory folder and stay inside it")
    for f in render_files(memory, pats):
        if agent_file(f, globs):
            raise ValueError("the render config names one of the agent's own files (the index, NOW.md, a topic "
                             "file or a file the guard keeps); those lines are never rendered lines")
    return pats


def scoped_files(memory, patterns, globs):
    """The rendered files now: the patterns' files with the agent's own files always left out (a file made after
    the declaration that a pattern reaches is still never excused)."""
    return [f for f in render_files(memory, patterns) if not agent_file(f, globs)]


def render_keys(files, salt):
    """The location prefixes of the rendered files: 'rel' in path mode, 'page:<HMAC12>' in guard mode."""
    import hmac
    if salt is None:
        return set(files)
    return {"page:" + hmac.new(salt.encode(), f.encode(), hashlib.sha256).hexdigest()[:12] for f in files}


def render_scoped(f, keys):
    """True only for an allow-listed class on a rendered file."""
    return bool(keys) and f["class"] in RENDER_ELIGIBLE and f["location"].rsplit(":", 1)[0] in keys


def guard_salt_and_globs(path):
    """(ref_salt, topic_globs) from a guard config, the way anchor_findings and anchor_proof read it."""
    g = json.loads(Path(path).read_text())
    src = json.loads(Path(g["decision14_config"]).read_text()) if "decision14_config" in g else g
    return src["ref_salt"], g.get("topic_globs", [])


class Stop(Exception):
    """A command ends here: (exit code, lines)."""

    def __init__(self, code, *lines):
        super().__init__(lines[0] if lines else "")
        self.code, self.lines = code, list(lines)


def refused(msg, *more):
    return Stop(2, f"anchor_track: REFUSED ({msg})", *more)


def blocked(msg, *more):
    return Stop(3, f"anchor_track: BLOCKED ({msg})", *more)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def iso(v, what):
    if v is None or not DATE_RX.match(v):
        raise refused(f"{what} must be YYYY-MM-DD")
    try:
        return datetime.date.fromisoformat(v)
    except ValueError:
        raise refused(f"{what} is not a real date")


# the record

class Record:
    def __init__(self, path):
        self.path = Path(path)
        try:
            self.raw = self.path.read_bytes()
            self.lines = self.raw.decode("utf-8").split("\n")
        except (OSError, UnicodeDecodeError) as e:
            raise Stop(2, f"anchor_track: COULD NOT RUN (cannot read the record: {type(e).__name__})")
        sec = sections(self.lines)
        have = set(sec.values())
        for s in SECTIONS:
            if not any(h.startswith(s) for h in have):
                raise Stop(2, f"anchor_track: COULD NOT RUN (the record has no '## {s}' section; start it from "
                              "templates/REMEDIATION-RECORD.template.md of 1.4.0)")

    def sec(self):
        return sections(self.lines)

    def span(self, prefix):
        sec = self.sec()
        idx = [i for i in range(1, len(self.lines) + 1) if sec[i].startswith(prefix)]
        return idx

    def kv(self, prefix, key):
        for i in self.span(prefix):
            l = self.lines[i - 1]
            if l.startswith(f"- {key}: "):
                return l[len(key) + 4:].strip()
        return None

    def ref(self, prefix, key):
        """(path, sha) of a filled reference line, or None."""
        for i in self.span(prefix):
            m = REF_RX.match(self.lines[i - 1])
            if m and m.group(1) == key:
                if placeholder(m.group(2)) or placeholder(m.group(3)):
                    return None
                return m.group(2).strip(), m.group(3).strip()
        return None

    def set_kv(self, prefix, key, value):
        span = self.span(prefix)
        for i in span:
            if self.lines[i - 1].startswith(f"- {key}: "):
                self.lines[i - 1] = f"- {key}: {value}"
                return
        last = [i for i in span if self.lines[i - 1].startswith("- ")]
        at = last[-1] if last else span[0] + 1
        self.lines.insert(at, f"- {key}: {value}")

    def rows(self, prefix):
        return [cells for _i, cells in table_rows(self.lines, self.sec(), prefix)]

    def add_row(self, prefix, cells):
        span = self.span(prefix)
        tbl = [i for i in span if self.lines[i - 1].startswith("|")]
        if not tbl:
            raise Stop(2, f"anchor_track: COULD NOT RUN (the record's '{prefix}' section has no table)")
        self.lines.insert(tbl[-1], "| " + " | ".join(cells) + " |")

    def target(self, path):
        p = Path(path)
        return p if p.is_absolute() else self.path.parent / p

    def save(self):
        """Replace the record in one step, refusing if it changed since it was read."""
        if self.path.read_bytes() != self.raw:
            raise refused("the record changed on disk while this command ran; nothing written")
        data = "\n".join(self.lines).encode("utf-8")
        fd, tmp = tempfile.mkstemp(prefix=".track-", dir=self.path.parent)
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp, self.path)
        self.raw = data


# derived state

class State:
    def __init__(self, args):
        self.args = args
        rec, mem, store = args.get("--record"), args.get("--memory"), args.get("--store")
        if not (rec and mem and store):
            raise Stop(2, "anchor_track: COULD NOT RUN (give --record, --memory and --store)")
        self.rec = Record(rec)
        self.memory, self.store = Path(mem), Path(store)
        from anchor_snapshot import gate
        ok, glines, snap = gate(self.rec.path, self.memory)
        self.gate_lines = glines
        if not ok:
            raise Stop(2, *glines, "anchor_track: REFUSED (the Stage 0 gate failed; nothing written)")
        self.snapshot = snap
        self.snap_dir = self.rec.target(self.rec.ref("Stage 0", "snapshot_manifest")[0]).parent
        self.today = iso(args.get("--today"), "--today") if args.get("--today") else datetime.date.today()
        self.load()

    def load(self):
        r = self.rec
        self.stage1 = r.ref("Stage 1", "findings")
        self.triaged = r.ref("Stage 2", "triaged_findings")
        self.cfg_ref = r.ref("Stage 3", "provenance_config")
        self.man_ref = r.ref("Stage 3", "legacy_manifest")
        self.render_ref = r.ref("Stage 3", "render_config")
        self.modes = []
        for c in r.rows("Mode"):
            if all(placeholder(x) or not x for x in c):
                continue
            if len(c) != 4:
                raise Stop(2, "anchor_track: COULD NOT RUN (a Mode row is: mode_id | boundary | mode | approved_by)")
            m = re.match(r"^before Stage (\d)$", c[1])
            self.modes.append({"id": c[0], "boundary": int(m.group(1)) if m else None, "mode": c[2], "by": c[3]})
        self.approvals = []
        for c in r.rows("Approvals"):
            if all(placeholder(x) or not x for x in c):
                continue
            if len(c) != 4:
                raise Stop(2, "anchor_track: COULD NOT RUN (an Approvals row is: approval | scope | mode_id | approved_by)")
            self.approvals.append({"id": c[0], "scope": c[1], "mode_id": c[2], "by": c[3]})
        self.decisions = []
        for c in r.rows("Stage 2"):
            if len(c) == 4 and re.match(r"^D-\d{4}$", c[0]):
                self.decisions.append({"id": c[0], "class": c[1], "action": c[2], "by": c[3]})
        self.pass_rows = []
        for c in r.rows("Stage 4"):
            if all(placeholder(x) or not x for x in c):
                continue
            if len(c) != 7 or not c[0].isdigit():
                raise Stop(2, "anchor_track: COULD NOT RUN (a Stage 4 row is: pass | gate | findings | output | "
                              "tree_hash | memory_hash | verdict)")
            self.pass_rows.append(c)

    # --- stores and lists
    def store_doc(self, name, want_sha=None):
        p = self.store / name
        if not p.is_file():
            raise refused(f"{name} is not in the store")
        if want_sha is not None and sha(p) != want_sha:
            raise refused(f"{name} in the store does not match the sha256 the record cites")
        return json.loads(p.read_text())

    def latest(self):
        try:
            have = af.versions(self.store)
        except (OSError, ValueError) as e:
            raise Stop(2, f"anchor_track: COULD NOT RUN (the store: {e})")
        if not have:
            raise refused("the store holds no findings list; run anchor_findings.py emit first")
        problems = af.validate_store(self.store)
        if problems:
            raise refused("the store does not validate; run anchor_findings.py validate --store")
        n, p = have[-1]
        return n, p, sha(p)

    def open_findings(self, doc):
        return [f for f in doc["findings"] if f["status"] != "resolved"]

    def render_scope(self, doc, guard_cfg=None):
        """None when the record declares no render config (or declares none); else a dict with the
        declaration's patterns, the rendered files now and their location keys for this list's mode."""
        if self.render_ref is None or self.render_ref == ("none", "none"):
            return None
        p = self.rec.target(self.render_ref[0])
        if not p.is_file() or sha(p) != self.render_ref[1]:
            raise refused("the render config the record cites is missing or no longer matches its sha256")
        salt, globs = None, []
        if guard_cfg:
            try:
                salt, globs = guard_salt_and_globs(guard_cfg)
            except (OSError, ValueError, KeyError):
                raise refused("--guard-config cannot be read for its ref salt")
        if doc["location_mode"] == "guard" and salt is None:
            raise refused("this findings list keys locations by guard refs; give --guard-config (the one the list "
                          "was filed with) so rendered files can be matched")
        pats = json.loads(p.read_text())["render_files"]
        files = scoped_files(self.memory, pats, globs)
        return {"name": self.render_ref[0], "patterns": pats, "files": files, "keys": render_keys(files, salt)}

    def scope_lines(self, doc, scope, gates=None):
        """The render-scope report for the open findings of these gates (all gates when None)."""
        if scope is None:
            return ["  render config: not declared (nothing is set aside)"]
        openf = [f for f in self.open_findings(doc) if gates is None or f["check_id"] in gates]
        sc = [f for f in openf if render_scoped(f, scope["keys"])]
        by = {}
        for f in sc:
            by[f["class"]] = by.get(f["class"], 0) + 1
        dec = {d["class"]: d["action"] for d in self.decisions}
        return [f"  render-scoped: {len(sc)} open finding(s)" + (" (" + ", ".join(
                    f"{c}: {n}" + (f" [decision: {dec[c]}]" if c in dec else "") for c, n in sorted(by.items()))
                + ")" if by else ""),
                f"  render-config/1: {len(scope['patterns'])} pattern(s), {len(scope['files'])} rendered file(s), "
                "agent files exempted: 0"]

    def exit_lines(self, doc, scope):
        """Stage 4's exit state. It never claims the remediation is finished: the record stays in remediation."""
        sc = [f for f in self.open_findings(doc) if scope and render_scoped(f, scope["keys"])]
        if not sc:
            return [CLEAN]
        by = {}
        for f in sc:
            by[f["class"]] = by.get(f["class"], 0) + 1
        return [NOT_CLEAN] + [f"  flagged class outstanding: {c}: {k} finding(s) on rendered lines"
                              for c, k in sorted(by.items())] + \
            [f"  render-config/1: {len(scope['patterns'])} pattern(s), {len(scope['files'])} rendered file(s), "
             "agent files exempted: 0"]

    # --- stages
    def passed(self):
        return {int(c[0]) for c in self.pass_rows if c[6] == "PASS"}

    def stage(self):
        if self.stage1 is None:
            return 1
        if self.triaged is None:
            return 2
        if self.cfg_ref is None or self.man_ref is None:
            return 3
        if self.passed() >= set(PASSES):
            return 5
        return 4

    def next_pass(self):
        return min(set(PASSES) - self.passed()) if self.stage() == 4 else None

    def marker(self):
        s = self.stage()
        if s == 4:
            return f"in remediation (Stage 4, pass {self.next_pass()})"
        return f"in remediation (Stage {s})"

    def started(self, s):
        if s == 2:
            return bool(self.decisions) or self.triaged is not None
        if s == 3:
            return self.cfg_ref is not None or any(a["scope"] == "cutoff" for a in self.approvals)
        if s == 4:
            return bool(self.pass_rows) or any(a["scope"].startswith("pass:") for a in self.approvals)
        return True

    def governing(self, s):
        """The mode row in force for stage s, or None."""
        rows = [m for m in self.modes if m["boundary"] is not None and m["boundary"] <= s]
        return rows[-1] if rows else None

    def upfront_for(self, s):
        g = self.governing(s)
        if g is None or g["mode"] != "automated":
            return None
        for a in self.approvals:
            if a["scope"] == "upfront" and a["mode_id"] == g["id"]:
                return a
        return None

    def gated_approval(self, s, scope):
        g = self.governing(s)
        if g is None or g["mode"] != "gated":
            return None
        for a in self.approvals:
            if a["scope"] == scope and a["mode_id"] == g["id"]:
                return a
        return None

    def next_id(self, prefix, existing):
        n = 1 + max([int(x[2:]) for x in existing if re.match(rf"^{prefix}-\d{{4}}$", x)] or [0])
        return f"{prefix}-{n:04d}"

    def set_marker(self):
        self.rec.set_kv("Status", "status", self.marker())

    # --- the cutoff as the record cites it
    def cutoff(self):
        """The verified cutoff date, or raise refused."""
        if self.cfg_ref is None:
            raise refused("no cutoff in the record: Stage 3 is not complete")
        p = self.rec.target(self.cfg_ref[0])
        if not p.is_file():
            raise refused("the provenance config the record cites does not exist")
        if sha(p) != self.cfg_ref[1]:
            raise refused("the provenance config's sha256 does not match the record (changed after the cutoff "
                          "was declared)")
        try:
            cfg = json.loads(p.read_text())
            d = datetime.date.fromisoformat(cfg["cutoff_date"])
        except (ValueError, KeyError, TypeError):
            raise refused("the provenance config holds no valid cutoff_date")
        return d

    def disjoint(self):
        cfg, man = self.rec.target(self.cfg_ref[0]), self.rec.target(self.man_ref[0])
        r = subprocess.run([sys.executable, "-I", str(HERE / "check_disjoint.py"), str(self.rec.path), str(man),
                            str(cfg), "--store", str(self.store)], capture_output=True, text=True)
        return r.returncode, r.stdout


# retro-stamps

def retro_hits(st, cutoff):
    """[file:line] of standing-number lines whose newest date is before the cutoff and that the snapshot
    does not prove were already there with that date."""
    import check_provenance as cp
    rx = cp.count_rx(cp.NOUNS)

    def stamped(root):
        out = {}
        for f in sorted(Path(root).rglob("*.md")):
            if f.is_symlink() or not f.is_file():
                continue
            rel = str(f.relative_to(root))
            fence = False
            for i, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if line.lstrip().startswith("```"):
                    fence = not fence
                    continue
                if fence or line.lstrip().startswith("#"):
                    continue
                scrubbed = cp.ID_RX.sub(" ", cp.PATH_RX.sub(" ", cp.DATE_RX.sub(" ", line)))
                if not rx.search(scrubbed):
                    continue
                out[(rel, i)] = (line, cp.newest_date(line))
        return out

    before = stamped(st.snap_dir / "files")
    proof = {(cp.DATE_RX.sub("", l).strip(), str(d)) for l, d in before.values() if d is not None}
    carried = carried_proof(st)
    hits = []
    for (rel, i), (line, d) in sorted(stamped(st.memory).items()):
        if d is None or d >= cutoff:
            continue
        if (cp.DATE_RX.sub("", line).strip(), str(d)) in proof:
            continue
        if CARRIED_RX.search(line) and hashlib.sha256(line.encode("utf-8")).hexdigest() in carried:
            continue  # the guard put this stamp back, from a snapshot line that held it (Increment 6)
        hits.append(f"{rel}:{i}")
    return hits


def carried_proof(st):
    """sha256 of every line the guard carried a stamp onto, from the carry-events files the record's
    Proof inputs cite and that still match their sha256. A file that does not match proves nothing."""
    out = set()
    for c in proof_rows(st):
        if c[1] != STEPS[0] or c[2] == "none":
            continue
        m = re.match(r"^(carry-events/[0-9a-f]{64}\.json) sha256:([0-9a-f]{64})$", c[2])
        if not m:
            continue
        f = st.rec.path.parent / m.group(1)
        if not f.is_file() or sha(f) != m.group(2):
            continue
        try:
            doc = json.loads(f.read_text())
            out |= {e["line_sha256"] for e in doc["events"] if e.get("event") == "carried" and e.get("line_sha256")}
        except (ValueError, KeyError, TypeError):
            continue
    return out


def proof_rows(st):
    if not any(h.startswith(PROOF_SECTION) for h in set(st.rec.sec().values())):
        return []
    return [c for c in st.rec.rows(PROOF_SECTION) if not all(placeholder(x) or not x for x in c)]


# commands

def describe_next(st):
    s = st.stage()
    if s == 1:
        return "file the findings list: anchor_track.py findings (after anchor_findings.py emit)"
    if s == 2:
        return "triage: anchor_track.py triage says what it needs"
    if s == 3:
        return "cutoff: anchor_track.py cutoff says what it needs"
    if s == 4:
        return f"pass {st.next_pass()}: anchor_track.py pass {st.next_pass()} says whether it may start"
    return ("proof days: checks/anchor_proof.py day, run by the daily job only (anchor_proof.py setup first); "
            "it runs prep (guard carry, re-hash, check) itself, and this tool never files a proof day")


def cmd_status(st, a):
    s = st.stage()
    g = st.governing(s)
    out = [f"{TRACK_VERSION}: {st.marker()}"]
    out += st.gate_lines
    out.append(f"  record says: {st.rec.kv('Status', 'status') or '(no status line)'}")
    out.append("  mode: " + (f"{g['mode']} ({g['id']}, from before Stage {g['boundary']})" if g else
                             "not chosen (Automated or Gated; you choose, nothing picks one for you)"))
    out.append(f"  decisions: {len(st.decisions)}; approvals: {len(st.approvals)}; passes PASS: {len(st.passed())} of {len(PASSES)}")
    out.append("  next: " + describe_next(st))
    if st.stage() >= 3:
        if st.render_ref is None:
            out.append("  render config: not declared yet (anchor_track.py render --config FILE|none --approved-by NAME)")
        else:
            try:
                n_, lp_, _s = st.latest()
                doc = json.loads(lp_.read_text())
                scope = st.render_scope(doc, a.get("--guard-config"))
                out += st.scope_lines(doc, scope)
                if s == 5:
                    out += st.exit_lines(doc, scope)
            except Stop as e:
                out.append("  render scope: not shown (" + e.lines[0] + ")")
    return 0, out


def cmd_findings(st, a):
    if st.stage1 is not None:
        raise refused("Stage 1 already cites a findings list; a later list is filed by the passes")
    n, p, h = st.latest()
    doc = json.loads(p.read_text())
    if doc["memory_hash"] != st.snapshot["memory_hash"]:
        raise refused("the newest findings list was not made from the snapshot's content; diagnose the folder "
                      "as snapshotted (anchor_findings.py emit --memory --record)")
    st.rec.set_kv("Stage 1", "findings", f"{p.name} sha256:{h}")
    st.load()
    st.set_marker()
    st.rec.save()
    return 0, [f"anchor_track: Stage 1 cites {p.name} ({len(st.open_findings(doc))} open findings); "
               f"now {st.marker()}"]


def cmd_seen(st, a):
    if st.stage1 is None:
        raise refused("there is no findings list in Stage 1 to have seen")
    if st.rec.kv("Stage 1", "report_seen") == "yes":
        return 0, ["anchor_track: report_seen is already yes"]
    st.rec.set_kv("Stage 1", "report_seen", "yes")
    st.rec.save()
    return 0, ["anchor_track: Stage 1 report_seen: yes"]


def need(a, flag):
    v = a.get(flag)
    if not v or v.startswith("--"):
        raise refused(f"give {flag}")
    if "|" in v or "\n" in v:
        raise refused(f"{flag} may not hold | or a line break")
    return v.strip()


def cmd_mode(st, a):
    mode = need(a, "--set").lower()
    by = need(a, "--approved-by")
    if mode not in MODES:
        raise refused("--set takes automated or gated")
    if st.stage1 is None or st.rec.kv("Stage 1", "report_seen") != "yes":
        raise blocked("the mode is chosen after the diagnose report has been seen: run findings, then seen")
    s = st.stage()
    if s > 4:
        raise refused("there is no stage left that a mode governs")
    if st.started(s):
        raise refused(f"Stage {s} has started; a mode switch takes effect only at a stage boundary. The next "
                      f"boundary is before Stage {s + 1}" if s < 4 else
                      "Stage 4 has started; a mode switch takes effect only at a stage boundary, and none is left "
                      "before the passes end")
    g = st.governing(s)
    if g is not None and g["mode"] == mode:
        return 0, [f"anchor_track: the mode in force for Stage {s} is already {mode} ({g['id']}); nothing written"]
    mid = st.next_id("M", [m["id"] for m in st.modes])
    st.rec.add_row("Mode", [mid, f"before Stage {s}", mode, by])
    st.rec.save()
    return 0, [f"anchor_track: mode {mode} recorded as {mid}, in force from before Stage {s}"]


def cmd_approve(st, a):
    scope = need(a, "--scope")
    by = need(a, "--approved-by")
    s = st.stage()
    if scope == "upfront":
        if s > 4:
            raise refused("nothing is left for an up-front approval to cover")
        g = st.governing(s)
        if g is None:
            raise blocked("choose a mode first (Automated or Gated)")
        if g["mode"] != "automated":
            raise refused(f"an up-front approval belongs to Automated; the mode in force for Stage {s} is gated, "
                          "which approves at each step")
        have = st.upfront_for(s)
        if have:
            return 0, [f"anchor_track: {have['id']} already approves Automated under {g['id']}; nothing written"]
    elif re.match(rf"^{PASS_RX}$", scope):
        n = int(scope[5:])
        if s != 4:
            raise refused(f"a pass approval is given in Stage 4; the remediation is in Stage {s}")
        if n != st.next_pass():
            raise refused(f"the next pass is {st.next_pass()}; passes run in order")
        g = st.governing(4)
        if g is None:
            raise blocked("choose a mode first (Automated or Gated)")
        if g["mode"] != "gated":
            raise refused("per-pass approvals belong to Gated; the mode in force for Stage 4 is automated")
        have = st.gated_approval(4, scope)
        if have:
            return 0, [f"anchor_track: {have['id']} already approves pass {n}; nothing written"]
    else:
        raise refused("--scope takes upfront or pass:N (the cutoff is approved by cutoff --approved-by)")
    aid = st.next_id("A", [x["id"] for x in st.approvals])
    st.rec.add_row("Approvals", [aid, scope, g["id"], by])
    st.rec.save()
    return 0, [f"anchor_track: approval {aid} ({scope}) recorded under {g['id']}"]


def triage_list(st):
    name, h = st.stage1
    n, p, latest_sha = st.latest()
    if p.name != name or latest_sha != h:
        raise refused(f"the store's newest list is {p.name}, not the {name} Stage 1 cites; triage decides on "
                      "the list Stage 1 cites")
    return st.store_doc(name, h)


def cmd_decide(st, a):
    cls, action, by = need(a, "--class"), need(a, "--action").lower(), need(a, "--approved-by")
    if st.stage() != 2:
        raise refused(f"decisions are recorded in Stage 2; the remediation is in Stage {st.stage()}")
    if action not in ACTIONS:
        raise refused("--action takes keep, restructure, archive or flag")
    if action == "flag" and cls not in RENDER_ELIGIBLE:
        raise refused(f"{cls} cannot be flagged: only " + ", ".join(sorted(RENDER_ELIGIBLE)) + " may be, and even "
                      "then only their findings on rendered files are set aside (a render config, Stage 3)")
    if st.governing(2) is None:
        raise blocked("choose a mode first (Automated or Gated)")
    doc = triage_list(st)
    classes = {f["class"] for f in st.open_findings(doc)}
    if cls not in classes:
        raise refused(f"{cls} is not a class of any open finding in {st.stage1[0]}")
    if any(d["class"] == cls for d in st.decisions):
        raise refused(f"{cls} already has a decision; a decision is not changed once recorded. To correct a "
                      "class's decision, start a new record on the same Stage 0 snapshot (12-REMEDIATION.md, Stage 2)")
    did = st.next_id("D", [d["id"] for d in st.decisions])
    st.rec.add_row("Stage 2", [did, cls, action, by])
    st.rec.save()
    st.load()
    left = sorted(classes - {d["class"] for d in st.decisions})
    return 0, [f"anchor_track: {did} {cls} -> {action} recorded", f"  classes still undecided: {len(left)}"]


def cmd_triage(st, a):
    if st.stage() != 2:
        raise refused(f"triage is Stage 2; the remediation is in Stage {st.stage()}")
    doc = triage_list(st)
    open_ = st.open_findings(doc)
    if not open_:
        st.rec.set_kv("Stage 2", "triage_result", "no classes to triage (auto-recorded, zero findings)")
        st.rec.set_kv("Stage 2", "triaged_findings", f"{st.stage1[0]} sha256:{st.stage1[1]}")
        st.load()
        st.set_marker()
        st.rec.save()
        return 0, ["anchor_track: triage: zero findings; recorded 'no classes to triage' (no decision asked "
                   f"for); now {st.marker()}"]
    classes = sorted({f["class"] for f in open_})
    g = st.governing(2)
    if g is None:
        raise blocked(f"{len(open_)} open findings in {len(classes)} classes; choose a mode first: "
                      "anchor_track.py mode --set automated|gated --approved-by NAME")
    decided = {d["class"]: d for d in st.decisions}
    undecided = [c for c in classes if c not in decided]
    if undecided and g["mode"] == "gated":
        raise blocked(f"Gated: {len(undecided)} of {len(classes)} classes wait on your decision",
                      *[f"  undecided: {c} (recommended: {RECOMMEND.get(c, 'none')})" for c in undecided])
    if undecided:
        up = st.upfront_for(2)
        if up is None:
            counts = {c: sum(1 for f in open_ if f["class"] == c) for c in undecided}
            raise blocked("Automated: the up-front approval is not recorded: anchor_track.py approve --scope upfront "
                          "--approved-by NAME. It would record these decisions (decide any class yourself first to "
                          "override), the cutoff as today unless you give one, and passes 1 to 7",
                          *[f"  would decide: {c} ({counts[c]} findings) -> {RECOMMEND.get(c, 'none: you decide')}"
                            for c in undecided])
        norec = [c for c in undecided if c not in RECOMMEND]
        if norec:
            raise blocked("Automated: no recommendation exists for these classes; decide them yourself",
                          *[f"  undecided: {c}" for c in norec])
        for c in undecided:
            did = st.next_id("D", [d["id"] for d in st.decisions])
            st.rec.add_row("Stage 2", [did, c, RECOMMEND[c], up["id"]])
            st.load()
    mapping = {d["class"]: d["id"] for d in st.decisions}
    extra = sorted(set(mapping) - set(classes))
    if extra:
        raise refused("a decision covers a class with no open finding: " + ", ".join(extra))
    if st.rec.path.read_bytes() != st.rec.raw:
        raise refused("the record changed on disk while this command ran; nothing written")
    code, lines, ref = af.assign_decisions(st.store, mapping)
    if code:
        raise Stop(2, *lines)
    st.rec.set_kv("Stage 2", "triage_result", f"every open class decided ({len(classes)} classes)")
    st.rec.set_kv("Stage 2", "triaged_findings", ref)
    st.load()
    st.set_marker()
    st.rec.save()
    return 0, lines + [f"anchor_track: triage complete: {len(open_)} findings carry their decision ids in "
                       f"{ref.split()[0]}; now {st.marker()}"]


def legacy_entries(st, doc):
    by_dec = {d["id"]: d for d in st.decisions}
    files = {}
    for f in st.open_findings(doc):
        if f["class"] not in PROV_CLASSES:
            continue
        d = by_dec.get(f["decision_id"])
        if d is None:
            raise refused(f"finding {f['finding_id']} carries no decision in the record")
        if d["action"] not in LEGACY_ACTIONS:
            continue
        path, line = f["location"].rsplit(":", 1)
        e = files.setdefault(path, {"decisions": set(), "lines": set()})
        e["decisions"].add(d["id"])
        e["lines"].add(int(line))
    rows = []
    for path in sorted(files):
        e = files[path]
        if len(e["decisions"]) != 1:
            raise refused(f"one file holds legacy lines under {len(e['decisions'])} decisions; the manifest gives "
                          "each file one decision")
        ls, runs = sorted(e["lines"]), []
        for n in ls:
            if runs and n == runs[-1][1] + 1:
                runs[-1][1] = n
            else:
                runs.append([n, n])
        rng = ", ".join(str(x) if x == y else f"{x}-{y}" for x, y in runs)
        if "|" in path:
            raise refused("a memory file name holds |, which the manifest table cannot carry")
        rows.append((path, rng, e["decisions"].pop()))
    return rows


def cmd_render(st, a):
    """Stage 3 or 4: declare the render config once (render-config/1, or none)."""
    if st.stage() not in (3, 4):
        raise refused(f"a render config is declared in Stage 3 or Stage 4; the remediation is in Stage {st.stage()}")
    if st.render_ref is not None:
        raise refused("this record already declares its render config; it is declared once (a change means a new "
                      "record on the same Stage 0 snapshot)")
    by, cfg = need(a, "--approved-by"), need(a, "--config")
    if cfg == "none":
        value = "none sha256:none"
        said = "none (the platform renders no files; nothing is set aside)"
    else:
        cp = Path(cfg)
        if not cp.is_absolute() or not cp.is_file():
            raise refused("--config takes a render config file by absolute path, or none")
        data = cp.read_bytes()
        globs = []
        if a.get("--guard-config"):
            try:
                globs = guard_salt_and_globs(a["--guard-config"])[1]
            except (OSError, ValueError, KeyError):
                raise refused("--guard-config cannot be read")
        try:
            pats = render_patterns(st.memory, json.loads(data.decode("utf-8")), globs)
        except (ValueError, UnicodeDecodeError) as e:
            raise refused(str(e) if isinstance(e, ValueError) and str(e).startswith("the render") else
                          "the render config is not JSON")
        osha = save_named(st, RENDER_DIR, data, ".json", "render")
        value = f"{RENDER_DIR}/{osha}.json sha256:{osha}"
        said = f"{len(pats)} pattern(s), {len(scoped_files(st.memory, pats, globs))} rendered file(s) now"
    st.rec.set_kv("Stage 3", "render_config", value)
    st.rec.set_kv("Stage 3", "render_by", by)
    st.rec.save()
    st.load()
    return 0, [f"anchor_track: render config declared: {said}", "  only " + ", ".join(sorted(RENDER_ELIGIBLE)) +
               " findings on rendered files are set aside, in Stage 4 and Stage 5 alike"]


def cmd_cutoff(st, a):
    if st.stage() != 3:
        if st.cfg_ref is not None:
            raise refused("the cutoff is declared once; this record already cites a provenance config")
        raise refused(f"the cutoff is Stage 3; the remediation is in Stage {st.stage()}")
    folder = st.rec.path.parent
    cfg_p, man_p = folder / CONFIG_NAME, folder / MANIFEST_NAME
    for p in (cfg_p, man_p):
        if p.exists():
            raise refused(f"{p.name} already exists next to the record; the cutoff is declared once")
    doc = st.store_doc(*st.triaged)
    date_arg = a.get("--date")
    if st.open_findings(doc):
        g = st.governing(3)
        if g is None:
            raise blocked("choose a mode first (Automated or Gated)")
        if g["mode"] == "gated":
            if not a.get("--approved-by"):
                raise blocked(f"Gated: the cutoff waits on your approval: anchor_track.py cutoff --approved-by NAME "
                              f"[--date YYYY-MM-DD] (default today, {st.today})")
            by = need(a, "--approved-by")
            aid = st.next_id("A", [x["id"] for x in st.approvals])
            st.rec.add_row("Approvals", [aid, "cutoff", g["id"], by])
            cutoff_by = aid
        else:
            up = st.upfront_for(3)
            if up is None:
                raise blocked("Automated: the up-front approval is not recorded for this mode")
            if date_arg and not a.get("--approved-by"):
                raise blocked("a cutoff date other than the recommended one (today) needs --approved-by NAME")
            if date_arg:
                by = need(a, "--approved-by")
                aid = st.next_id("A", [x["id"] for x in st.approvals])
                st.rec.add_row("Approvals", [aid, "cutoff", g["id"], by])
                cutoff_by = aid
            else:
                cutoff_by = up["id"]
    else:
        if date_arg:
            raise refused("with zero findings the cutoff is recorded automatically as today")
        cutoff_by = "auto (zero findings)"
    d = iso(date_arg, "--date") if date_arg else st.today
    if d > st.today:
        raise refused("the cutoff cannot be in the future")
    rows = legacy_entries(st, doc)
    cfg = {"cutoff_date": d.isoformat(), "legacy_manifest": MANIFEST_NAME, "schema": "provenance-config/1"}
    cfg_bytes = (json.dumps(cfg, indent=1, sort_keys=True) + "\n").encode()
    tpl = (HERE.parent / "templates" / "LEGACY-MANIFEST.template.md").read_text()
    tpl = tpl.replace("Status: TEMPLATE", "Status: DECLARED")
    tpl = re.sub(r"^- provenance_config: .*$", f"- provenance_config: {CONFIG_NAME} sha256:"
                 f"{hashlib.sha256(cfg_bytes).hexdigest()}", tpl, flags=re.M)
    tpl = re.sub(r"^- findings: .*$", f"- findings: {st.triaged[0]} sha256:{st.triaged[1]}", tpl, flags=re.M)
    tpl = tpl.rstrip("\n") + "\n" + "".join(f"| {p} | {r} | {dd} |\n" for p, r, dd in rows)
    man_bytes = tpl.encode()
    st.rec.set_kv("Stage 3", "provenance_config", f"{CONFIG_NAME} sha256:{hashlib.sha256(cfg_bytes).hexdigest()}")
    st.rec.set_kv("Stage 3", "legacy_manifest", f"{MANIFEST_NAME} sha256:{hashlib.sha256(man_bytes).hexdigest()}")
    st.rec.set_kv("Stage 3", "cutoff_by", cutoff_by)
    st.load()
    st.set_marker()
    if st.rec.path.read_bytes() != st.rec.raw:
        raise refused("the record changed on disk while this command ran; nothing written")
    made = []
    fd, tmp = tempfile.mkstemp(prefix=".track-", suffix=".md", dir=folder)
    try:
        af.write_new(cfg_p, cfg_bytes)
        made.append(cfg_p)
        af.write_new(man_p, man_bytes)
        made.append(man_p)
        with os.fdopen(fd, "wb") as fh:
            fh.write("\n".join(st.rec.lines).encode())
        r = subprocess.run([sys.executable, "-I", str(HERE / "check_disjoint.py"), tmp, str(man_p), str(cfg_p),
                            "--store", str(st.store)], capture_output=True, text=True)
        if r.returncode != 0:
            raise refused("the three files would fail check_disjoint; nothing kept",
                          *[l for l in r.stdout.splitlines() if l.startswith("  FAIL")])
        os.replace(tmp, st.rec.path)
        made = []
    except FileExistsError:
        raise refused("the config or manifest appeared while this command ran; the cutoff is declared once")
    finally:
        for p in made:
            p.unlink()
        if os.path.exists(tmp):
            os.unlink(tmp)
    return 0, [f"anchor_track: cutoff declared ({cutoff_by}); {CONFIG_NAME} and {MANIFEST_NAME} written once, "
               f"legacy entries: {len(rows)}; check_disjoint PASS; now {st.marker()}"]


def save_named(st, folder, data, suffix, who):
    """Write data next to the record as <folder>/<sha256><suffix>, exclusive create; an existing file with
    the same name must hold the same bytes. Returns the sha256."""
    d = st.rec.path.parent / folder
    d.mkdir(exist_ok=True)
    osha = hashlib.sha256(data).hexdigest()
    gp = d / f"{osha}{suffix}"
    if gp.exists():
        if gp.read_bytes() != data:
            raise refused(f"{who}: {folder}/{gp.name} exists with other bytes; nothing written")
    else:
        fd = os.open(gp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
    return osha


def pass_entry(st, n):
    """Checks, in order, whether pass n may start. Returns lines; raises Stop."""
    try:
        cut = st.cutoff()
    except Stop as e:
        msg = e.lines[0].split("(", 1)[1]
        raise refused(f"pass {n}: " + (msg[:-1] if msg.endswith(")") else msg))
    if st.stage() != 4:
        raise refused(f"pass {n}: the remediation is in Stage {st.stage()}")
    code, out = st.disjoint()
    if code != 0:
        raise refused(f"pass {n}: the record, manifest and config fail check_disjoint",
                      *[l for l in out.splitlines() if l.startswith("  FAIL")])
    hits = retro_hits(st, cut)
    if hits:
        raise refused(f"pass {n}: {len(hits)} line(s) carry a stamp dated before the cutoff that the snapshot does "
                      "not show (a retro-stamp)", *[f"  RETRO-STAMP {x}" for x in hits])
    if n in st.passed():
        raise refused(f"pass {n} already has a PASS row")
    if n != st.next_pass():
        raise refused(f"pass {n}: passes run in order; the next is pass {st.next_pass()}")
    g = st.governing(4)
    if g is None:
        raise blocked(f"pass {n}: choose a mode first (Automated or Gated)")
    if g["mode"] == "gated":
        ap = st.gated_approval(4, f"pass:{n}")
        if ap is None:
            raise blocked(f"Gated: pass {n} waits on your approval: anchor_track.py approve --scope pass:{n} "
                          "--approved-by NAME")
    else:
        ap = st.upfront_for(4)
        if ap is None:
            raise blocked(f"Automated: the up-front approval is not recorded for this mode (pass {n})")
    return g, ap


def pass_body(st, n, today):
    """Run pass n's one gate check against the current tree; file the row. Returns (code, lines)."""
    import anchor_diagnose as ad
    g, ap = pass_entry(st, n)
    gate = GATES[n]
    ln, lp, lsha = st.latest()
    doc = json.loads(lp.read_text())
    tree_hash, mem_hash = ad.dir_hash(TREE), ad.dir_hash(st.memory)
    if doc["tree_hash"] != tree_hash or doc["memory_hash"] != mem_hash:
        what = " and ".join(x for x, bad in (("tree", doc["tree_hash"] != tree_hash),
                                             ("memory folder", doc["memory_hash"] != mem_hash)) if bad)
        raise refused(f"pass {n}: the newest findings list, {lp.name}, was made from a different {what} than the "
                      "one here now; file a new version first (anchor_findings.py emit), then run the pass")
    runs = {r["check_id"]: r for r in doc["runs"]}
    if gate not in runs:
        raise refused(f"pass {n}: {lp.name} holds no run of {gate}")
    scope = st.render_scope(doc, st.args.get("--guard-config"))
    keys = scope["keys"] if scope else set()
    for k in range(1, n):
        rk = runs.get(GATES[k], {}).get("verdict")
        openk = [f for f in doc["findings"] if f["check_id"] == GATES[k] and f["status"] != "resolved"]
        clears = rk == "PASS" or (rk == "FAIL" and openk and all(render_scoped(f, keys) for f in openk))
        if not clears:
            raise refused(f"pass {n}: pass {k}'s gate ({GATES[k]}) does not pass in {lp.name}; repair it, file a "
                          f"new findings list, and run pass {k} again before pass {n}")
    cmd = next(c for cid, _l, c in ad.jobs(TREE, None, st.memory, str(today) if today else None) if cid == gate)
    rc, out = ad.run_check(cmd)
    verdict = "PASS" if rc == 0 else ("COULD NOT RUN" if rc == 2 else "FAIL")
    if verdict != runs[gate]["verdict"] or rc != runs[gate]["exit_code"]:
        raise refused(f"pass {n}: the gate says {verdict} (exit {rc}) but {lp.name} says {runs[gate]['verdict']} "
                      f"(exit {runs[gate]['exit_code']}) for {gate}; the list is stale or the run differs "
                      "(was it filed with the same --today?); nothing written")
    parsed = ad.PARSERS[gate](out, {"memory": st.memory}) if rc != 0 else []
    if rc != 0 and not parsed:
        parsed = [("check:" + gate, "unreadable_failure", verdict.lower(), out)]
    listed = [f for f in doc["findings"] if f["check_id"] == gate and f["status"] != "resolved"]
    if doc["location_mode"] == "path":
        ids = set()
        for loc, _cls, _r, span in parsed:
            location = f"{loc[0]}:{loc[1]}" if isinstance(loc, tuple) else loc
            ids.add(ad.h(f"{gate}\0{location}\0{ad.h(span)}")[:16])
        same = ids == {f["finding_id"] for f in listed}
        how = "ids"
    else:
        same = len(parsed) == len(listed)
        how = "counts (guard refs: ids are not rebuilt here)"
    if not same or len(parsed) != len(listed):
        raise refused(f"pass {n}: the gate reports {len(parsed)} finding(s) and {lp.name} holds {len(listed)} open "
                      f"for {gate}; they must match by {how}; nothing written")
    scoped = [f for f in listed if render_scoped(f, keys)]
    row_verdict = "PASS" if verdict == "PASS" or (verdict == "FAIL" and listed and len(scoped) == len(listed)) \
        else "FAIL"
    # The split verdict, at every pass gate (Greg's "Split the verdict", as Stage 5 prints it): ANCHOR gates the
    # pass; PLATFORM RENDER lists what the render scope set aside and never gates or excuses anything.
    rby = {}
    for f in scoped:
        rby[f["class"]] = rby.get(f["class"], 0) + 1
    split = [f"  ANCHOR: {row_verdict}, {len(listed) - len(scoped)} open finding(s) for {gate} outside the render scope",
             f"  PLATFORM RENDER: {'FAIL' if scoped else 'PASS'}, {len(scoped)} finding(s) on rendered lines"
             + (" (" + ", ".join(f"{c}: {k}" for c, k in sorted(rby.items())) + ")" if rby else "")
             + ("; render config not declared" if scope is None else "") + "; never gates"]
    slines = st.scope_lines(doc, scope, {gate})
    saved = out if scope is None else out.rstrip("\n") + "\nanchor_track render scope:\n" + "\n".join(split + slines) \
        + "\n"
    osha = save_named(st, "gate-outputs", saved.encode("utf-8"), ".txt", f"pass {n}")
    before = st.marker()
    st.rec.add_row("Stage 4", [str(n), gate, f"{lp.name} sha256:{lsha}", osha, tree_hash, mem_hash, row_verdict])
    st.pass_rows.append([str(n), gate, f"{lp.name} sha256:{lsha}", osha, tree_hash, mem_hash, row_verdict])
    st.set_marker()
    st.rec.save()
    lines = [f"anchor_track: pass {n} ({PASSES[n]}, gate {gate}): {row_verdict} ({g['mode']}, {ap['id']})",
             f"  gate output: gate-outputs/{osha}.txt; findings: {lp.name} ({len(listed)} open for {gate}, "
             f"matched by {how.split(' ')[0]})",
             f"  valid for tree {tree_hash[:12]} and memory {mem_hash[:12]} only",
             f"  report: {before} -> {st.marker()}"]
    lines += split + slines
    if row_verdict != "PASS":
        if scoped:
            lines.append(f"  {len(listed) - len(scoped)} finding(s) for {gate} are not on a rendered line or not of a "
                         "class that can be set aside")
        lines.append(f"  the stage marker does not move on a FAIL; repair, file a new findings list, run pass {n} again")
    elif st.stage() == 5:
        lines += st.exit_lines(doc, scope)
    return (0 if row_verdict == "PASS" else 1), lines


def cmd_pass(st, a):
    n = a.get("_n")
    if n not in {str(k) for k in PASSES}:
        raise refused("pass takes a number from 1 to 7")
    return pass_body(st, int(n), st.today if a.get("--today") else None)


def cmd_stamp_date(st, a):
    d = iso(a.get("--date"), "--date")
    cut = st.cutoff()
    if d < cut:
        raise refused(f"a stamp dated {d} is before the cutoff: a retro-stamp; stamp a number with the date "
                      "it was read from its source, on or after the cutoff")
    if d > st.today:
        raise refused(f"a stamp dated {d} is in the future")
    return 0, [f"anchor_track: a stamp dated {d} is allowed (on or after the cutoff)"]


def cmd_retro(st, a):
    cut = st.cutoff()
    hits = retro_hits(st, cut)
    out = [f"anchor_track: retro-check against the snapshot: {len(hits)} retro-stamp(s)"]
    out += [f"  RETRO-STAMP {x}" for x in hits]
    out.append("RESULT: " + ("FAIL" if hits else "PASS"))
    return (1 if hits else 0), out


def cmd_check(st, a):
    bad = []
    if st.rec.kv("Status", "status") != st.marker():
        bad.append(f"status line says '{st.rec.kv('Status', 'status')}', the record's state is '{st.marker()}'")
    for i, m in enumerate(st.modes, 1):
        if m["id"] != f"M-{i:04d}":
            bad.append(f"mode row {i}: id {m['id']} is not M-{i:04d}")
        if m["mode"] not in MODES:
            bad.append(f"{m['id']}: mode must be automated or gated")
        if m["boundary"] not in (2, 3, 4):
            bad.append(f"{m['id']}: boundary must be 'before Stage 2', 3 or 4")
        if i > 1 and m["boundary"] is not None and st.modes[i - 2]["boundary"] is not None \
                and m["boundary"] < st.modes[i - 2]["boundary"]:
            bad.append(f"{m['id']}: a mode row may not go back to an earlier boundary")
    mids = {m["id"]: m for m in st.modes}
    for i, ap in enumerate(st.approvals, 1):
        if ap["id"] != f"A-{i:04d}":
            bad.append(f"approval row {i}: id {ap['id']} is not A-{i:04d}")
        m = mids.get(ap["mode_id"])
        want = "automated" if ap["scope"] == "upfront" else "gated"
        if m is None:
            bad.append(f"{ap['id']}: cites mode row {ap['mode_id']}, which does not exist")
        elif m["mode"] != want:
            bad.append(f"{ap['id']}: a {ap['scope']} approval cites a {m['mode']} mode row")
        if not re.match(rf"^(upfront|cutoff|{PASS_RX})$", ap["scope"]):
            bad.append(f"{ap['id']}: scope must be upfront, cutoff or pass:N")
    aids = {ap["id"] for ap in st.approvals}
    for d in st.decisions:
        if re.match(r"^A-\d{4}$", d["by"]) and d["by"] not in aids:
            bad.append(f"{d['id']}: approved_by cites {d['by']}, which is not in Approvals")
    if len({d["class"] for d in st.decisions}) != len(st.decisions):
        bad.append("two decisions cover one class")
    if st.triaged is not None:
        try:
            doc = st.store_doc(*st.triaged)
            first = st.store_doc(*st.stage1)
        except Stop as e:
            bad.append(e.lines[0])
            doc = first = None
        if doc is not None:
            by_id = {d["id"]: d for d in st.decisions}
            open_ = st.open_findings(doc)
            if st.triaged != st.stage1 and doc["parent"] != {"list_version": first["list_version"],
                                                              "sha256": st.stage1[1]}:
                bad.append("triaged_findings is not the version made from the list Stage 1 cites")
            if sorted(f["finding_id"] for f in doc["findings"]) != sorted(f["finding_id"] for f in first["findings"]):
                bad.append("triaged_findings does not hold the same findings as the Stage 1 list")
            for f in open_:
                d = by_id.get(f["decision_id"])
                if d is None:
                    bad.append(f"finding {f['finding_id']} ({f['class']}): no decision in the record")
                elif d["class"] != f["class"]:
                    bad.append(f"finding {f['finding_id']}: its decision {d['id']} is for class {d['class']}")
            classes = {f["class"] for f in open_}
            for d in st.decisions:
                if d["class"] not in classes:
                    bad.append(f"{d['id']}: class {d['class']} has no open finding")
            if not open_ and st.decisions:
                bad.append("zero findings, yet the record holds decisions")
    if st.cfg_ref is not None:
        try:
            st.cutoff()
            code, out = st.disjoint()
            if code != 0:
                bad.append("check_disjoint FAIL")
                bad += [l.strip() for l in out.splitlines() if l.startswith("  FAIL")]
        except Stop as e:
            bad.append(e.lines[0])
    passed_so_far, current = set(), 0
    if st.pass_rows:
        import anchor_diagnose as ad
        now_tree, now_mem = ad.dir_hash(TREE), ad.dir_hash(st.memory)
    for i, c in enumerate(st.pass_rows, 1):
        where = f"Stage 4 row {i} (pass {c[0]})"
        n = int(c[0])
        if n not in PASSES:
            bad.append(f"{where}: no such pass")
            continue
        if c[1] != GATES[n]:
            bad.append(f"{where}: gate is {c[1]}, pass {n}'s one gate is {GATES[n]}")
        if c[6] not in ("PASS", "FAIL"):
            bad.append(f"{where}: verdict must be PASS or FAIL")
        if not (HEX64_RX.match(c[3]) and HEX64_RX.match(c[4]) and HEX64_RX.match(c[5])):
            bad.append(f"{where}: output, tree_hash and memory_hash must each be a sha256")
            continue
        if any(k not in passed_so_far for k in range(1, n)) or n in passed_so_far:
            bad.append(f"{where}: out of order (passes so far: {sorted(passed_so_far)})")
        m = re.match(r"^(findings-v\d{4}\.json) sha256:([0-9a-f]{64})$", c[2])
        if not m:
            bad.append(f"{where}: findings must be cited as findings-vNNNN.json sha256:<hex>")
        else:
            try:
                ldoc = st.store_doc(m.group(1), m.group(2))
                if (ldoc["tree_hash"], ldoc["memory_hash"]) != (c[4], c[5]):
                    bad.append(f"{where}: its hashes are not the hashes of the list it cites")
                run = next((r for r in ldoc["runs"] if r["check_id"] == c[1]), None)
                # A PASS row needs a PASS run, or (plan amendment 9) a FAIL run whose open findings are all
                # set aside; a FAIL row needs a FAIL run (one filed before the render config was declared stays
                # FAIL as history, which is the stricter reading).
                may_pass = run is not None and run["verdict"] == "PASS"
                if run is not None and run["verdict"] == "FAIL" and c[6] == "PASS" \
                        and st.render_ref not in (None, ("none", "none")):
                    rscope = st.render_scope(ldoc, a.get("--guard-config"))
                    openg = [f for f in st.open_findings(ldoc) if f["check_id"] == c[1]]
                    may_pass = bool(openg) and all(render_scoped(f, rscope["keys"]) for f in openg)
                if run is None or (c[6] == "PASS" and not may_pass) or (c[6] == "FAIL" and run["verdict"] == "PASS"):
                    bad.append(f"{where}: its verdict is not the verdict {m.group(1)} holds for {c[1]}")
            except Stop as e:
                bad.append(f"{where}: {e.lines[0]}")
        gp = st.rec.path.parent / "gate-outputs" / f"{c[3]}.txt"
        if not gp.is_file() or sha(gp) != c[3]:
            bad.append(f"{where}: gate-outputs/{c[3][:12]}... is missing or does not match its sha256")
        if c[6] == "PASS":
            passed_so_far.add(n)
            if (c[4], c[5]) == (now_tree, now_mem):
                current += 1
    bad += check_proof_rows(st)
    out = [f"{TRACK_VERSION}: check of {st.rec.path.name} ({st.marker()})"]
    if st.pass_rows:
        out.append(f"  Stage 4: {len(st.passed())} of {len(PASSES)} passes PASS; {current} of those PASS verdicts "
                   "name the tree and memory folder as they are now (an older verdict stays history, not a "
                   "claim about now)")
    out += after_triage(st)
    out += [f"  FAIL {b}" for b in bad]
    out.append("RESULT: " + ("FAIL" if bad else "PASS"))
    out.append(LIMITS)
    return (1 if bad else 0), out


def after_triage(st):
    """Increment 7: the findings first filed after triage. A finding's id names its line, so a repair that moves
    or rewords a line files the same problem under a new id with no decision id of its own (triage writes
    decision ids once). Each such finding is reported against the decision its class got at triage, or as a
    class triage never saw. Read only; it adds lines to check's report and never changes its verdict."""
    if st.triaged is None:
        return []
    try:
        tdoc = st.store_doc(*st.triaged)
        have = af.versions(st.store)
    except (Stop, OSError, ValueError):
        return []
    seen = {f["finding_id"] for f in tdoc["findings"]}
    late = {}
    for n, p in have:
        if n <= tdoc["list_version"]:
            continue
        for f in json.loads(p.read_text())["findings"]:
            if f["finding_id"] not in seen:
                late[f["finding_id"]] = f
    if not late:
        return ["  findings first filed after triage: 0"]
    decided = {d["class"]: d["id"] for d in st.decisions}
    by = {}
    for f in late.values():
        k = decided.get(f["class"], "no decision")
        by.setdefault(k, [0, 0])[f["status"] == "resolved"] += 1
    parts = [f"{k}: {o + r} ({r} resolved, {o} open)" for k, (o, r) in sorted(by.items())]
    lines = [f"  findings first filed after triage: {len(late)}, by the decision their class got at triage: "
             + "; ".join(parts)]
    if "no decision" in by:
        lines.append("  NOTE: 'no decision' means a class triage never saw; its findings are reported, never "
                     "decided for you")
    return lines


# Increment 6: the fixed sequence before every proof run (guard carry, re-hash, check)

EVENT_OF = {"CARRY": ("carried", "provable", "platform"),
            "AMBIGUOUS": ("ambiguous", "candidates disagree or one has no stamp", "platform-suspected"),
            "NO MATCH": ("no_coverage", "no_matching_stamped_line", "unattributed"),
            "OLD": ("no_coverage", "unstamped_at_window_open", "unattributed")}
LINE_RX = re.compile(r"^  (OLD|NO MATCH|AMBIGUOUS|MERGED|CARRY) (page:[0-9a-f]{12}:\d+)(?: \((\d+) match)?")
SKIP_RX = re.compile(r"^  SKIPPED (page:[0-9a-f]{12}): ")
COUNTS_RX = re.compile(r"^counts: CARRY=(\d+), MERGED=(\d+), AMBIGUOUS=(\d+), NO MATCH=(\d+), OLD=(\d+)$")
NOSNAP_RX = re.compile(r"^flagged lines in topic files: (\d+); carried 0$")


def guard_plan(st, a):
    """Is the guard in this remediation, and may it run? Returns (cfg path or None, cfg or None, how).
    Refuses (nothing written) on any setup that would let the guard merge baselines, carry by a rule the
    proof does not allow, or check a different folder."""
    gb = st.rec.ref("Stage 0", "guard_baseline")
    if gb is None:
        raise refused("prep: Stage 0's guard_baseline line is not filled; write 'none sha256:none' when the guard is "
                      "not part of this remediation, or cite the guard baseline you keep next to the record")
    named = a.get("--guard-config")
    ln, lp, _lsha = st.latest()
    mode = json.loads(lp.read_text())["location_mode"]
    if gb == ("none", "none"):
        if named:
            raise refused("prep: Stage 0 records no guard (guard_baseline none), so its carries would have no baseline "
                          "in this record; the guard is chosen at Stage 0, for the whole remediation")
        if mode != "path":
            raise refused(f"prep: Stage 0 records no guard but {lp.name} is in guard mode")
        return None, None, "absent"
    if mode != "guard":
        raise refused(f"prep: Stage 0 cites a guard baseline but {lp.name} is in path mode (made without the guard); "
                      "the findings were never keyed to the guard's refs")
    gpath = st.rec.target(gb[0])
    if not gpath.is_file() or sha(gpath) != gb[1]:
        raise refused("prep: the guard baseline Stage 0 cites is missing or no longer matches its sha256")
    try:
        gdoc = json.loads(gpath.read_text())
        assert isinstance(gdoc.get("files"), dict) and str(gdoc.get("version", "")).startswith("anchor_guard ")
    except (ValueError, AssertionError, AttributeError):
        raise refused("prep: the guard baseline Stage 0 cites is not an anchor_guard snapshot manifest")
    if not named:
        return None, None, "removed"
    cpath = Path(named)
    if not cpath.is_absolute() or not cpath.is_file():
        raise refused("prep: --guard-config must be an existing file given by absolute path")
    if sha(HERE / "anchor_guard.py") != GUARD_SHA256:
        raise refused(f"prep: checks/anchor_guard.py is not the {GUARD_VERSION} this track was built and tested "
                      "against (sha256 differs); nothing ran")
    try:
        raw = json.loads(cpath.read_text())
        for k in ("snap_dir", "log_dir"):
            if not isinstance(raw.get(k), str) or not Path(raw[k]).is_dir():
                raise refused(f"prep: the guard config's {k} does not exist; a guard that has never taken a snapshot "
                              "has nothing to carry from")
    except ValueError:
        raise refused("prep: the guard config is not JSON")
    import anchor_guard as ag
    try:
        cfg = ag.load_config(["--config", str(cpath)])
    except ag.GuardError as e:
        raise refused(f"prep: the guard config does not load: {e}")
    if cfg["merge_different_stamps"]:
        raise refused("prep: merge_different_stamps is on; in a proof run two candidates with different stamps "
                      "carry nothing, so turn it off in the guard config")
    if cfg["memory_dir"] != st.memory.resolve():
        raise refused("prep: the guard config's memory_dir is not the --memory folder")
    if cfg["checks_dir"] != HERE:
        raise refused("prep: the guard config's checks_dir is not this tree's checks folder")
    s0 = st.snap_dir.resolve()
    for k in ("snap_dir", "log_dir"):
        rp = cfg[k].resolve()
        if rp == s0 or s0 in rp.parents or rp in s0.parents:
            raise refused(f"prep: the guard's {k} overlaps the Stage 0 snapshot folder; the two are separate "
                          "baselines and may not share a folder (BASELINES MERGED)")
        for name, root in (("tree", TREE), ("findings store", st.store.resolve())):
            if rp == root or root in rp.parents:
                raise refused(f"prep: the guard's {k} is inside the {name}")
    if s0 == gpath.resolve().parent or s0 in gpath.resolve().parents:
        raise refused("prep: the guard baseline Stage 0 cites sits inside the Stage 0 snapshot folder "
                      "(BASELINES MERGED)")
    return cpath, cfg, "present"


def guard_carry(st, cpath, cfg, rid):
    """Run anchor_guard carry --apply; return (result cell, events ref, output sha, ok)."""
    import anchor_guard as ag
    log = cfg["log_dir"] / "carry-log.jsonl"
    log_before = log.read_bytes() if log.is_file() else b""
    r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "anchor_guard.py"), "--config", str(cpath), "carry",
                        "--apply"], capture_output=True, text=True)
    out = r.stdout + r.stderr
    osha = save_named(st, "gate-outputs", out.encode("utf-8"), ".txt", "prep")
    lines = out.splitlines()
    events, problems, window = {}, [], None
    if r.returncode == 2:
        why = next((l for l in lines if l.startswith(("GUARD FAIL", "GUARD ERROR"))), "no reason printed")
        problems.append("the guard could not run or stopped: " + why.split(":", 1)[-1].strip())
    elif r.returncode not in (0, 1):
        problems.append(f"the guard exited {r.returncode}")
    elif not lines or lines[0] != f"{GUARD_VERSION} carry (APPLY)":
        problems.append(f"the guard's first line is not '{GUARD_VERSION} carry (APPLY)'")
    for l in lines:
        m = LINE_RX.match(l)
        if m:
            if m.group(1) == "MERGED":
                problems.append("the guard merged stamps, which the proof does not allow")
                continue
            ev, reason, attr = EVENT_OF[m.group(1)]
            events[m.group(2)] = {"ref": m.group(2), "event": ev, "reason": reason, "attribution": attr,
                                  "matches": int(m.group(3)) if m.group(3) else 0}
    if any(l == "no snapshot inside the window: nothing to carry from" for l in lines):
        window = "no snapshot inside the window"
        m = next((NOSNAP_RX.match(l) for l in lines if NOSNAP_RX.match(l)), None)
        g = ag.gather(cfg)
        refs = sorted(ag.ref(cfg, rel, n) for rel, n in g["flagged"])
        if m is None or int(m.group(1)) != len(refs):
            problems.append("the guard's flagged count does not equal the flagged lines read here")
        for x in refs:
            events[x] = {"ref": x, "event": "no_coverage", "reason": "no_snapshot_in_window",
                         "attribution": "unattributed", "matches": 0}
    elif r.returncode in (0, 1) and not problems:
        m = next((COUNTS_RX.match(l) for l in lines if COUNTS_RX.match(l)), None)
        got = {k: sum(1 for l in lines if LINE_RX.match(l) and LINE_RX.match(l).group(1) == k)
               for k in ("CARRY", "MERGED", "AMBIGUOUS", "NO MATCH", "OLD")}
        if m is None or [int(x) for x in m.groups()] != [got[k] for k in ("CARRY", "MERGED", "AMBIGUOUS", "NO MATCH",
                                                                          "OLD")]:
            problems.append("the guard's counts line does not equal the lines it printed")
        window = next((l.split(";")[0] for l in lines if l.startswith("window: ")), "window not printed")
    skipped_files = {SKIP_RX.match(l).group(1) for l in lines if SKIP_RX.match(l)}
    for e in events.values():
        if e["event"] == "carried" and e["ref"].rsplit(":", 1)[0] in skipped_files:
            e.update(event="write_skipped", reason="the file changed while the guard read it; nothing written there")
    carried = [e for e in events.values() if e["event"] == "carried"]
    if carried:
        new_log = log.read_bytes()[len(log_before):] if log.is_file() else b""
        logged = {}
        for raw in new_log.decode("utf-8", "replace").splitlines():
            try:
                j = json.loads(raw)
                logged[j["ref"]] = j["stamp"]
            except (ValueError, KeyError, TypeError):
                problems.append("the guard's carry log has a line that is not a carry entry")
        files = ag.topic_files(cfg)
        by_page = {ag.ref(cfg, rel): rel for rel in files}
        for e in carried:
            page, n = e["ref"].rsplit(":", 1)
            rel = by_page.get(page)
            text = files[rel].read_text(encoding="utf-8").split("\n") if rel else []
            line = text[int(n) - 1] if rel and 0 < int(n) <= len(text) else None
            m = CARRIED_RX.search(line) if line is not None else None
            if m is None:
                problems.append(f"{e['ref']}: the guard reported a carry, but the line holds no carried stamp")
                continue
            if logged.get(e["ref"]) != m.group(1):
                problems.append(f"{e['ref']}: the stamp on the line is not the stamp the guard logged")
            e.update(stamp=m.group(1), stamp_kind="build mark" if m.group(1).startswith("build") else "date",
                     line_sha256=hashlib.sha256(line.encode("utf-8")).hexdigest())
    counts = {k: sum(1 for e in events.values() if e["event"] == k)
              for k in ("carried", "ambiguous", "no_coverage", "write_skipped")}
    doc = {"schema": "carry-events/1", "run": rid, "track_version": TRACK_VERSION, "guard_version": GUARD_VERSION,
           "guard_sha256": GUARD_SHA256, "guard_exit": r.returncode, "guard_output_sha256": osha,
           "window": window, "counts": counts, "problems": problems,
           "events": [events[k] for k in sorted(events)]}
    esha = save_named(st, "carry-events", (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode("utf-8"),
                      ".json", "prep")
    tally = (f"carried {counts['carried']}, ambiguous {counts['ambiguous']}, no coverage {counts['no_coverage']}, "
             f"write skipped {counts['write_skipped']}")
    if problems:
        return f"FAIL: {problems[0]} ({tally})", f"carry-events/{esha}.json sha256:{esha}", osha, False, doc
    return f"DONE: {tally}", f"carry-events/{esha}.json sha256:{esha}", osha, True, doc


def cmd_prep(st, a):
    """The fixed sequence before every proof run, each step a row in Proof inputs, in this order:
    1 guard carry (or the guard's absence, recorded), 2 re-hash, 3 check."""
    import anchor_diagnose as ad
    if not any(h.startswith(PROOF_SECTION) for h in set(st.rec.sec().values())):
        raise refused(f"prep: the record has no '## {PROOF_SECTION}' section; add it from "
                      "templates/REMEDIATION-RECORD.template.md of 1.4.0")
    if st.stage() != 5:
        raise refused(f"prep: proof runs start at Stage 5; the remediation is in Stage {st.stage()}")
    if not a.get("--denylist"):
        raise refused("prep: give --denylist (the check step files a findings list)")
    st.cutoff()
    code, dout = st.disjoint()
    if code != 0:
        raise refused("prep: the record, manifest and config fail check_disjoint",
                      *[l for l in dout.splitlines() if l.startswith("  FAIL")])
    hits = retro_hits(st, st.cutoff())
    if hits:
        raise refused(f"prep: {len(hits)} line(s) carry a stamp dated before the cutoff that neither the snapshot nor "
                      "a recorded guard carry shows (a retro-stamp)", *[f"  RETRO-STAMP {x}" for x in hits])
    cpath, cfg, how = guard_plan(st, a)
    ln, _lp, _lsha = st.latest()
    rid = st.next_id("P", [c[0] for c in proof_rows(st)])
    rows, out, ok = [], [f"anchor_track: prep {rid} (the sequence before a proof run: guard carry, re-hash, check)"], True
    t0, m0 = ad.dir_hash(TREE), ad.dir_hash(st.memory)
    # 1 guard carry
    if how == "present":
        result, ref_, osha, gok, edoc = guard_carry(st, cpath, cfg, rid)
        ok = ok and gok
        rows.append([rid, STEPS[0], ref_, osha, t0, m0, result])
        out.append(f"  1 guard carry: {result}; events {ref_.split(' ')[0]}; output gate-outputs/{osha}.txt")
    elif how == "removed":
        result = "ABSENT: no guard config named, though Stage 0 cites a guard baseline (guard removed)"
        rows.append([rid, STEPS[0], "none", "none", t0, m0, result])
        out.append(f"  1 guard carry: {result}")
    else:
        result = "ABSENT: Stage 0 records no guard (guard_baseline none)"
        rows.append([rid, STEPS[0], "none", "none", t0, m0, result])
        out.append(f"  1 guard carry: {result}")
    # 2 re-hash
    t1, m1 = ad.dir_hash(TREE), ad.dir_hash(st.memory)
    rows.append([rid, STEPS[1], "none", "none", t1, m1, "DONE"])
    out.append(f"  2 re-hash: tree {t1[:12]}, memory {m1[:12]}" + (" (the carry changed the memory folder)"
                                                                     if m1 != m0 else ""))
    # 3 check
    if not ok:
        rows.append([rid, STEPS[2], "none", "none", t1, m1, "NOT RUN: the guard carry failed"])
        out.append("  3 check: NOT RUN (the guard carry failed; look at the carry output before any proof run)")
    elif how == "removed":
        rows.append([rid, STEPS[2], "none", "none", t1, m1,
                     "NOT RUN: the store keys findings by guard refs and no guard config was named"])
        out.append("  3 check: NOT RUN (the findings store is keyed by the guard's refs; without the guard config "
                   "no comparable list can be filed)")
        ok = False
    else:
        cmd = [sys.executable, "-I", "-B", str(HERE / "anchor_findings.py"), "emit", str(TREE), "--denylist",
               a["--denylist"], "--store", str(st.store), "--memory", str(st.memory), "--record", str(st.rec.path)]
        if a.get("--today"):
            cmd += ["--today", a["--today"]]
        if cpath is not None:
            cmd += ["--guard-config", str(cpath)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        csha = save_named(st, "gate-outputs", (r.stdout + r.stderr).encode("utf-8"), ".txt", "prep")
        n2, p2, s2 = st.latest()
        doc = json.loads(p2.read_text()) if r.returncode in (0, 1) else None
        bad = None
        if r.returncode not in (0, 1):
            bad = f"the findings list could not be filed (exit {r.returncode})"
        elif n2 != ln + 1:
            bad = "the check did not file exactly one new findings list version"
        elif (doc["tree_hash"], doc["memory_hash"]) != (t1, m1):
            bad = "the tree or memory folder changed between the re-hash and the check"
        elif doc["location_mode"] != ("guard" if cpath else "path"):
            bad = "the new list's location mode is not the store's"
        if bad:
            ok = False
            fref = f"{p2.name} sha256:{s2}" if r.returncode in (0, 1) else "none"
            rows.append([rid, STEPS[2], fref, csha, t1, m1, f"FAIL: {bad}"])
            out.append(f"  3 check: FAIL ({bad}); output gate-outputs/{csha}.txt")
        else:
            verdict = "PASS" if r.returncode == 0 else "FAIL"
            ok = ok and verdict == "PASS"
            open_n = sum(1 for f in doc["findings"] if f["status"] != "resolved")
            amb = sum(1 for f in doc["findings"] if f["status"] != "resolved" and f["provenance_state"] == "ambiguous")
            rows.append([rid, STEPS[2], f"{p2.name} sha256:{s2}", csha, t1, m1, verdict])
            out.append(f"  3 check: {verdict}; filed {p2.name} ({open_n} open finding(s), {amb} ambiguous); "
                       f"output gate-outputs/{csha}.txt")
    for c in rows:
        st.rec.add_row(PROOF_SECTION, c)
    try:
        st.rec.save()
    except Stop:
        raise Stop(2, "anchor_track: FAIL (the record changed on disk while prep ran, so its rows were NOT written; "
                      "the steps above did run: look at them before anything else)", *out)
    out.append(f"  recorded: 3 rows for {rid} in '{PROOF_SECTION}'; prep files no proof day (anchor_proof.py day does)")
    return (0 if ok else 1), out


def check_proof_rows(st):
    """Problems with the Proof inputs rows: order, references, and hashes that must agree."""
    bad, runs = [], {}
    rows = proof_rows(st)
    for c in rows:
        if len(c) != 7:
            bad.append(f"a {PROOF_SECTION} row is: run | step | reference | output | tree_hash | memory_hash | result")
            return bad
        runs.setdefault(c[0], []).append(c)
    for k, rid in enumerate(runs, 1):
        rs = runs[rid]
        where = f"{PROOF_SECTION} {rid}"
        if rid != f"P-{k:04d}":
            bad.append(f"{where}: run ids must run P-0001, P-0002, ... in order")
        if [c[1] for c in rs] != list(STEPS):
            bad.append(f"{where}: steps must be exactly {', '.join(STEPS)}, in that order")
            continue
        carry, rehash, chk = rs
        if not all(HEX64_RX.match(c[4]) and HEX64_RX.match(c[5]) for c in rs):
            bad.append(f"{where}: tree_hash and memory_hash must each be a sha256")
            continue
        if carry[6].startswith("ABSENT"):
            if carry[2] != "none":
                bad.append(f"{where}: an absent guard cites no carry events")
        else:
            m = re.match(r"^(carry-events/[0-9a-f]{64}\.json) sha256:([0-9a-f]{64})$", carry[2])
            f = st.rec.path.parent / m.group(1) if m else None
            if f is None or not f.is_file() or sha(f) != m.group(2):
                bad.append(f"{where}: the carry events file is missing or does not match its sha256")
            else:
                ed = json.loads(f.read_text())
                if ed.get("run") != rid or ed.get("guard_output_sha256") != carry[3]:
                    bad.append(f"{where}: the carry events file is for another run or another guard output")
            gp = st.rec.path.parent / "gate-outputs" / f"{carry[3]}.txt"
            if not gp.is_file() or sha(gp) != carry[3]:
                bad.append(f"{where}: the guard output is missing or does not match its sha256")
        if (chk[4], chk[5]) != (rehash[4], rehash[5]):
            bad.append(f"{where}: the check row names other hashes than the re-hash before it")
        if chk[6] in ("PASS", "FAIL") or (chk[6].startswith("FAIL:") and chk[2] != "none"):
            mm = re.match(r"^(findings-v\d{4}\.json) sha256:([0-9a-f]{64})$", chk[2])
            if not mm:
                bad.append(f"{where}: the check row cites its findings list as findings-vNNNN.json sha256:<hex>")
            else:
                try:
                    ldoc = st.store_doc(mm.group(1), mm.group(2))
                    if chk[6] in ("PASS", "FAIL") and (ldoc["tree_hash"], ldoc["memory_hash"]) != (chk[4], chk[5]):
                        bad.append(f"{where}: the check row's hashes are not the hashes of the list it cites")
                except Stop as e:
                    bad.append(f"{where}: {e.lines[0]}")
            gp = st.rec.path.parent / "gate-outputs" / f"{chk[3]}.txt"
            if not gp.is_file() or sha(gp) != chk[3]:
                bad.append(f"{where}: the check output is missing or does not match its sha256")
        elif chk[6].startswith("FAIL:"):
            gp = st.rec.path.parent / "gate-outputs" / f"{chk[3]}.txt"
            if not gp.is_file() or sha(gp) != chk[3]:
                bad.append(f"{where}: the check output is missing or does not match its sha256")
        elif not chk[6].startswith("NOT RUN"):
            bad.append(f"{where}: a check row's result is PASS, FAIL or NOT RUN")
        elif carry[6].startswith("DONE") or carry[6] == "ABSENT: Stage 0 records no guard (guard_baseline none)":
            bad.append(f"{where}: the check was not run though nothing before it stopped the sequence")
    return bad


def cmd_run(st, a):
    out = []
    while True:
        s = st.stage()
        step = {1: None, 2: cmd_triage, 3: cmd_cutoff, 4: cmd_pass}.get(s)
        if step is None:
            out.append(f"anchor_track: run stops: {describe_next(st)}")
            return (0 if s == 5 else 3), out
        a2 = {k: v for k, v in a.items() if k in ("--record", "--memory", "--store", "--today")}
        if s == 4:
            a2["_n"] = str(st.next_pass())
        try:
            code, lines = step(st, a2)
        except Stop as e:
            out += e.lines
            return e.code, out
        out += lines
        if s != 4:
            out.append(f"  report: {st.marker()}")
        if s == 4 and code != 0:
            return code, out
        st.rec = Record(st.rec.path)
        st.load()


COMMANDS = {"status": cmd_status, "findings": cmd_findings, "seen": cmd_seen, "mode": cmd_mode,
            "approve": cmd_approve, "decide": cmd_decide, "triage": cmd_triage, "cutoff": cmd_cutoff,
            "pass": cmd_pass, "stamp-date": cmd_stamp_date, "retro-check": cmd_retro, "check": cmd_check,
            "run": cmd_run, "prep": cmd_prep, "render": cmd_render}
FLAGS = {"--record", "--memory", "--store", "--today", "--set", "--approved-by", "--scope", "--class",
         "--action", "--date", "--denylist", "--guard-config", "--config"}


def parse(argv):
    if not argv or argv[0] not in COMMANDS:
        raise Stop(2, __doc__.split("Commands", 1)[1].split("The rules", 1)[0].rstrip())
    cmd, rest, a = argv[0], argv[1:], {}
    if cmd == "pass":
        if not rest or rest[0].startswith("--"):
            raise refused("pass takes a number from 1 to 7")
        a["_n"], rest = rest[0], rest[1:]
    i = 0
    while i < len(rest):
        if rest[i] not in FLAGS or i + 1 >= len(rest):
            raise Stop(2, f"anchor_track: COULD NOT RUN (unknown or incomplete argument {rest[i]!r})")
        if rest[i] in a:
            raise Stop(2, f"anchor_track: COULD NOT RUN ({rest[i]} given twice)")
        a[rest[i]] = rest[i + 1]
        i += 2
    return cmd, a


def main(argv=None):
    try:
        cmd, a = parse(sys.argv[1:] if argv is None else argv)
        st = State(a)
        code, lines = COMMANDS[cmd](st, a)
    except Stop as e:
        code, lines = e.code, e.lines
    for line in lines:
        print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
