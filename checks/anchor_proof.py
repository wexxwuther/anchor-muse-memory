#!/usr/bin/env python3
"""anchor_proof (v1.4.0 Increment 8, 2026-12-17): Stage 5, the proof run.

A remediation (or a new install) is finished when its daily check has
passed seven days in a row. This script is the only thing that files a
proof day, gives it its verdicts and moves the streak. anchor_track.py
prepares the inputs (prep) and never files a proof day; nothing else does.

Commands (each also takes --record FILE --memory DIR --store DIR)
  setup --job NAME --clock system|fixture --denylist ABS_FILE
        --runs-history ABS_FILE --runs-jobs ABS_FILE
        --render-config ABS_FILE|none [--guard-config ABS_FILE]
        --approved-by WHO
      Stage 5 only. Writes proof-setup/<sha256>.json beside the record and
      one row in its Proof setup table. A new setup starts the streak again
      at 0: the streak counts only days filed under the newest setup.
  day --job NAME [--today YYYY-MM-DD]
      The daily job's one command, and the only command that files a proof
      day. In this order: anchor_track.py prep (guard carry, re-hash,
      check), check_receipts.py over every .md in the memory folder,
      check_runs.py, check_index_budget.py; then the verdicts, one
      proof-days/<sha256>.json and one Stage 5 row, the status line, and
      last one run history line through log_run.py.
      --today sets the date under a fixture clock; under the system clock it
      may only name today's date. The runs jobs file names the daily job
      itself, so a missed or failed daily run fails the next day; on the
      first day under a setup its own "NEVER RAN" is expected and passes,
      noted in the day file. Under a fixture clock the run history line
      carries the fixture time and the word fixture.
      Exit 0: a PASS day filed. 1: a WARNING or FAIL day filed.
      2: refused or could not run; no day filed.
  status
      Reads only. Checks every Stage 5 row against its day file and the day
      before it, recomputes each outcome and streak, and prints where the
      proof stands. Exit 0 consistent, 1 inconsistent, 2 could not run.
  check [--today YYYY-MM-DD]
      Reads only, for a look by hand: the same verdict logic on the newest
      findings list in the store and on receipts, runs and the index as they
      are now. Prints NOT A PROOF RUN; files nothing; the streak does not move.

The verdicts (Decision 18; plan section 2)
  ANCHOR           the agent's own lines and the tooling. It gates the day.
                   FAIL when prep was refused or its guard carry or check
                   did not finish, when any check could not run, when any
                   check failed for a finding that is not a rendered line,
                   or when the receipts or runs check failed.
  PLATFORM RENDER  findings of the four classes that may be set aside
                   (unstamped or stale numbers, an orphan page, status words
                   in a durable file) on lines in files the setup declared
                   rendered by the platform (plan amendment 9: the same rule
                   Stage 4 uses). Listed and counted on every day, never
                   excused, never folded into ANCHOR. A file the setup does
                   not name stays ANCHOR, and so does every other kind of
                   finding in a rendered file.
  warnings         the index at 90% of its cap or more, while still under it.
  outcome          FAIL when ANCHOR fails; WARNING when ANCHOR passes with a
                   warning; else PASS. A WARNING day is a failed day.
  streak           a PASS day on the date after the last filed day adds 1;
                   any other PASS day starts again at 1 (the missed dates are
                   shown); a WARNING or FAIL day sets it to 0. Seven is a
                   complete proof, under the system clock only.
  A stamp the guard carried back after a platform rewrite passes, and the
  carry is attributed in the day file. A line the guard could not carry
  keeps failing; the day file says which lines, ambiguous (platform
  suspected) or no coverage (unattributed), so the reset reads as what it is.

One logic, two presentations. The verdict code never reads which kind of
run this is. The words only: "installation proof" when the Stage 1 findings
list was empty, "in remediation" otherwise.

The rules it keeps
  - One day per date, dates strictly increasing; a day refuses to file when
    the rows already filed do not check out (status says which).
  - The job name, the clock and every file the setup names (denylist, runs
    jobs file, render config, guard config) must be unchanged since setup;
    a change is refused and needs a new setup, which starts the streak again.
  - A fixture clock's days are marked; status calls them a test streak and
    never a proof.
  - The record cites everything by reference: findings list, saved output,
    day file. No date, path or memory text is written into its rows.
"""
import datetime
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import anchor_track as at  # noqa: E402
from anchor_diagnose import PROV_CLASSES  # noqa: E402

PROOF_VERSION = "anchor_proof 1.1 2026-12-20"
SETUP_SECTION, STAGE5_SECTION = "Proof setup", "Stage 5"
STREAK_GOAL = 7
WARN_AT = 0.90  # the index warning: at or above this share of its cap, while under the cap
CLOCKS = ("system", "fixture")
SETUP_REF_RX = re.compile(r"^(proof-setup/[0-9a-f]{64}\.json) sha256:([0-9a-f]{64})$")
ROW_REF_RX = re.compile(r"^(proof-days/[0-9a-f]{64}\.json) sha256:([0-9a-f]{64})$")
FINDINGS_REF_RX = re.compile(r"^(findings-v\d{4}\.json) sha256:([0-9a-f]{64})$")
INDEX_RX = re.compile(r"^index: .*; characters: (\d+); cap: (\d+)$", re.M)
ROW_COLS = ("day", "findings", "output", "anchor_verdict", "render_verdict", "warnings", "outcome", "streak",
            "day_record")
SETUP_COLS = ("setup", "reference", "approved_by")
LIMITS = ("LIMITATIONS: a run of 'day' by hand with the setup's job name cannot be told from the scheduled one; "
          "what holds it to the daily job is one day per date, dates strictly increasing, and the run history "
          "line it writes. The rendered-file list is the setup's declaration: nothing here can prove a platform "
          "builds those files, so the declaration is fixed at setup and a change starts the streak again. "
          "Under the system clock the date is this computer's local date.")
FLAGS = {"--record", "--memory", "--store", "--job", "--clock", "--denylist", "--runs-history", "--runs-jobs",
         "--render-config", "--guard-config", "--approved-by", "--today"}


def refused(msg, *more):
    return at.Stop(2, f"anchor_proof: REFUSED ({msg})", *more)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def dump(doc):
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode("utf-8")


def run(argv):
    r = subprocess.run([sys.executable, "-I", "-B"] + [str(a) for a in argv], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def abs_file(a, flag):
    v = a.get(flag)
    if not v:
        raise refused(f"give {flag}")
    p = Path(v)
    if not p.is_absolute() or not p.is_file():
        raise refused(f"{flag} must be an existing file given by absolute path")
    return p


# --- the verdict logic: one function, no presentation input

# Plan amendment 9 (2026-12-20): one render scope for Stage 4 and Stage 5, from anchor_track: an allow-listed
# class (at.RENDER_ELIGIBLE) on a rendered file, nothing else.
render_keys = at.render_keys


def is_render(f, keys):
    return at.render_scoped(f, keys)


def judge(x):
    """x: prep_ok, prep_problem, runs (check runs of the findings list, or None), findings (open findings),
    keys (render location prefixes), receipts_rc, runs_rc, index_chars, index_cap.
    Returns anchor, anchor_reasons, render findings, warnings, outcome. Never reads the presentation."""
    reasons, render = [], []
    if not x["prep_ok"]:
        reasons.append(x["prep_problem"])
    if x["runs"] is not None:
        for r in x["runs"]:
            mine = [f for f in x["findings"] if f["check_id"] == r["check_id"]]
            rend = [f for f in mine if is_render(f, x["keys"])]
            render += rend
            if r["verdict"] == "COULD NOT RUN":
                reasons.append(f"{r['check_id']} could not run")
            elif r["verdict"] == "FAIL" and (len(rend) < len(mine) or not mine):
                reasons.append(f"{r['check_id']} failed ({len(mine) - len(rend)} finding(s) not on a rendered line)")
            elif r["verdict"] == "PASS" and mine:
                reasons.append(f"{r['check_id']} passed in the run yet the list holds open findings for it")
    if x["receipts_rc"] != 0:
        reasons.append("check_receipts " + ("could not run" if x["receipts_rc"] == 2 else "failed"))
    if x["runs_rc"] != 0:
        reasons.append("check_runs " + ("could not run" if x["runs_rc"] == 2 else "failed"))
    warnings = []
    chars, cap = x["index_chars"], x["index_cap"]
    if chars is None or cap is None:
        reasons.append("the index size could not be read")
    elif chars <= cap and chars >= WARN_AT * cap:
        warnings.append(f"index at {100 * chars // cap}% of its cap")
    anchor = "FAIL" if reasons else "PASS"
    outcome = "FAIL" if anchor == "FAIL" else ("WARNING" if warnings else "PASS")
    return {"anchor": anchor, "anchor_reasons": reasons, "render": render, "warnings": warnings, "outcome": outcome}


def next_streak(prev, date, outcome, setup_id):
    """prev: the last filed day file, or None. Returns (streak_after, missed_dates)."""
    if prev is None or prev["setup"]["id"] != setup_id:
        missed, base = 0, 0
    else:
        gap = (date - datetime.date.fromisoformat(prev["date"])).days
        missed = gap - 1
        base = prev["streak_after"] if gap == 1 else 0
    return (base + 1 if outcome == "PASS" else 0), missed


def label(stage1_empty):
    return "installation proof" if stage1_empty else "in remediation"


def status_words(stage1_empty, streak, best, fixture):
    kind = label(stage1_empty)
    if fixture:
        return f"{kind} (Stage 5, fixture clock: a test streak, never a proof; streak {streak} of {STREAK_GOAL})"
    if best >= STREAK_GOAL:
        done = "installed (7-day installation proof complete" if stage1_empty else "remediated (7-day proof complete"
        return f"{done}; current streak {streak} of {STREAK_GOAL})"
    return f"{kind} (Stage 5, proof streak {streak} of {STREAK_GOAL})"


# --- the record

class Proof:
    def __init__(self, a):
        self.a = a
        self.st = at.State(a)
        if self.st.stage() != 5:
            raise refused(f"proof days start at Stage 5; the remediation is in Stage {self.st.stage()}")
        heads = set(self.st.rec.sec().values())
        if not any(h.startswith(SETUP_SECTION) for h in heads):
            raise refused(f"the record has no '## {SETUP_SECTION}' section; add it from "
                          "templates/REMEDIATION-RECORD.template.md of 1.4.0")
        self.base = self.st.rec.path.parent

    def rows(self, section, cols):
        out = []
        for c in self.st.rec.rows(section):
            if all(at.placeholder(x) or not x for x in c):
                continue
            if len(c) != len(cols):
                raise refused(f"a {section} row is: " + " | ".join(cols))
            out.append(c)
        return out

    def setups(self):
        out = []
        for k, c in enumerate(self.rows(SETUP_SECTION, SETUP_COLS), 1):
            m = SETUP_REF_RX.match(c[1])
            if c[0] != f"S-{k:04d}" or not m:
                raise refused(f"{SETUP_SECTION} row {c[0]}: rows are S-0001, S-0002, ... citing "
                              "proof-setup/<sha256>.json sha256:<sha256>")
            p = self.base / m.group(1)
            if not p.is_file() or sha(p) != m.group(2):
                raise refused(f"{SETUP_SECTION} {c[0]}: the setup file is missing or does not match its sha256")
            doc = json.loads(p.read_text())
            if doc.get("setup_id") != c[0]:
                raise refused(f"{SETUP_SECTION} {c[0]}: the setup file is for another setup")
            out.append({"id": c[0], "sha": m.group(2), "doc": doc})
        return out

    def stage1_empty(self):
        s1 = self.st.stage1
        doc = self.st.store_doc(s1[0], s1[1])
        return len(doc["findings"]) == 0

    def chain(self):
        """(day files in order, problems). Every check status makes, recomputed from the files."""
        bad, days = [], []
        try:
            setups = {s["id"]: s for s in self.setups()}
            rows = self.rows(STAGE5_SECTION, ROW_COLS)
        except at.Stop as e:
            return [], [e.lines[0]]
        prev, prev_sha = None, None
        for k, c in enumerate(rows, 1):
            where = f"{STAGE5_SECTION} {c[0]}"
            m = ROW_REF_RX.match(c[8])
            if c[0] != f"D-{k:04d}":
                bad.append(f"{where}: day ids must run D-0001, D-0002, ... in order")
                break
            if not m:
                bad.append(f"{where}: the day_record cell is proof-days/<sha256>.json sha256:<sha256>")
                break
            p = self.base / m.group(1)
            if not p.is_file() or sha(p) != m.group(2):
                bad.append(f"{where}: the day file is missing or does not match its sha256")
                break
            d = json.loads(p.read_text())
            want = [d["day"], d["findings_ref"], d["output_sha256"], d["anchor_verdict"], d["render_verdict_cell"],
                    d["warnings_cell"], d["outcome"], str(d["streak_after"]), c[8]]
            if c != want:
                bad.append(f"{where}: the row does not say what its day file says")
            s = setups.get(d["setup"]["id"])
            if s is None or s["sha"] != d["setup"]["sha256"]:
                bad.append(f"{where}: the day cites a setup the record does not hold")
            if (d["prev"] or None) != ({"day": prev["day"], "sha256": prev_sha} if prev else None):
                bad.append(f"{where}: the day does not cite the day before it")
            date = datetime.date.fromisoformat(d["date"])
            if prev and date <= datetime.date.fromisoformat(prev["date"]):
                bad.append(f"{where}: its date is not after the day before it")
            if s is not None and d["clock"] != s["doc"]["clock"]:
                bad.append(f"{where}: its clock is not its setup's")
            outcome = "FAIL" if d["anchor_verdict"] == "FAIL" else ("WARNING" if d["warnings"] else "PASS")
            if outcome != d["outcome"]:
                bad.append(f"{where}: its outcome does not follow from its verdicts")
            streak, missed = next_streak(prev, date, d["outcome"], d["setup"]["id"])
            if (streak, missed) != (d["streak_after"], d["missed_dates"]):
                bad.append(f"{where}: its streak does not follow from the day before it")
            days.append(d)
            prev, prev_sha = d, m.group(2)
        return days, bad

    def save_output(self, lines):
        return at.save_named(self.st, "gate-outputs", ("\n".join(lines) + "\n").encode("utf-8"), ".txt",
                             "anchor_proof")


render_files = at.render_files
agent_file = at.agent_file


def load_render(memory, cfg_path, guard_cfg):
    """Validate a render config; returns its patterns. Refuses anything that names an agent file."""
    try:
        doc = json.loads(Path(cfg_path).read_text())
    except ValueError:
        raise refused("the render config is not JSON")
    try:
        return at.render_patterns(memory, doc, guard_cfg.get("topic_globs", []) if guard_cfg else [])
    except ValueError as e:
        raise refused(str(e))


def day_render_files(memory, d):
    """The rendered files on a day: the setup's patterns, with the agent's own files always left out (a file
    made after setup that a pattern reaches is still never excused)."""
    if not d["render"]:
        return []
    globs = []
    if d["guard_config"]:
        globs = json.loads(Path(d["guard_config"]["path"]).read_text()).get("topic_globs", [])
    return [f for f in render_files(memory, d["render"]["patterns"]) if not agent_file(f, globs)]


# --- commands

def cmd_setup(pf, a):
    st = pf.st
    job = a.get("--job") or ""
    if not re.match(r"^[A-Za-z0-9._-]+$", job):
        raise refused("--job is the daily job's name: letters, digits, dot, dash, underscore")
    clock = a.get("--clock")
    if clock not in CLOCKS:
        raise refused("--clock is system or fixture; nothing picks one for you")
    if not a.get("--approved-by"):
        raise refused("give --approved-by")
    deny = abs_file(a, "--denylist")
    hist = abs_file(a, "--runs-history")
    jobs = abs_file(a, "--runs-jobs")
    named = [l.split("#", 1)[0].split() for l in jobs.read_text(encoding="utf-8").splitlines()]
    if not any(x and x[0] == job for x in named):
        raise refused("the runs jobs file must name the daily job itself (a line '<job> <max-hours>'), so a "
                      "missed or failed daily run shows in check_runs")
    gb = st.rec.ref("Stage 0", "guard_baseline")
    guard = None
    if gb is None:
        raise refused("Stage 0's guard_baseline line is not filled")
    if gb == ("none", "none"):
        if a.get("--guard-config"):
            raise refused("Stage 0 records no guard, so a proof run takes no guard config")
    else:
        gp = abs_file(a, "--guard-config")
        guard = {"path": str(gp), "sha256": sha(gp)}
    gcfg = json.loads(Path(guard["path"]).read_text()) if guard else None
    rc = a.get("--render-config")
    if not rc:
        raise refused("give --render-config: a render config, or none when the platform renders no files")
    render = None
    if rc != "none":
        rp = abs_file(a, "--render-config")
        pats = load_render(st.memory, rp, gcfg)
        render = {"path": str(rp), "sha256": sha(rp), "patterns": pats}
    # One rule for Stage 4 and Stage 5: when the record declared its render config, setup must name the same one.
    decl = st.render_ref
    if decl is not None:
        if decl == ("none", "none") and render is not None:
            raise refused("the record declares no rendered files (render config none); setup must say none too")
        if decl != ("none", "none") and (render is None or render["sha256"] != decl[1]):
            raise refused("setup must name the render config the record declares (same sha256), so Stage 4 and "
                          "Stage 5 set aside the same findings")
    for p, what in ((hist, "runs history"), (jobs, "runs jobs file"), (deny, "denylist")):
        for root, name in ((st.memory.resolve(), "memory folder"), (at.TREE, "tree")):
            if p.resolve() == root or root in p.resolve().parents:
                raise refused(f"the {what} is inside the {name}")
    setups = pf.setups()
    sid = f"S-{len(setups) + 1:04d}"
    doc = {"schema": "proof-setup/1", "setup_id": sid, "proof_version": PROOF_VERSION,
           "track_version": at.TRACK_VERSION, "job": job, "clock": clock,
           "denylist": {"path": str(deny), "sha256": sha(deny)}, "runs_history": str(hist),
           "runs_jobs": {"path": str(jobs), "sha256": sha(jobs)}, "render": render, "guard_config": guard,
           "warn_at": WARN_AT, "streak_goal": STREAK_GOAL, "presentation": label(pf.stage1_empty()),
           "stage1_findings": f"{st.stage1[0]} sha256:{st.stage1[1]}",
           "prev_setup": {"id": setups[-1]["id"], "sha256": setups[-1]["sha"]} if setups else None}
    s = at.save_named(st, "proof-setup", dump(doc), ".json", "setup")
    st.rec.add_row(SETUP_SECTION, [sid, f"proof-setup/{s}.json sha256:{s}", a["--approved-by"]])
    st.rec.set_kv("Status", "status", status_words(pf.stage1_empty(), 0, 0, clock == "fixture"))
    st.rec.save()
    out = [f"{PROOF_VERSION}: setup {sid} filed (proof-setup/{s}.json)",
           f"  job {job}; clock {clock}" + ("; days under it are marked and never count as a proof"
                                             if clock == "fixture" else ""),
           f"  rendered files: {len(render_files(st.memory, render['patterns'])) if render else 0} "
           f"({'none declared' if render is None else str(len(render['patterns'])) + ' pattern(s)'})",
           f"  guard: {'named' if guard else 'not in this remediation'}",
           "  streak: 0 (a new setup starts the streak again)",
           f"  presentation: {label(pf.stage1_empty())}"]
    return 0, out


def current_setup(pf):
    setups = pf.setups()
    if not setups:
        raise refused("no proof setup yet: run anchor_proof.py setup first")
    s = setups[-1]
    d = s["doc"]
    checks = [(d["denylist"], "the denylist"), (d["runs_jobs"], "the runs jobs file")]
    if d["render"]:
        checks.append((d["render"], "the render config"))
    if d["guard_config"]:
        checks.append((d["guard_config"], "the guard config"))
    for ref, what in checks:
        p = Path(ref["path"])
        if not p.is_file() or sha(p) != ref["sha256"]:
            raise refused(f"{what} changed or is gone since setup {s['id']}; run setup again (the streak starts "
                          "again at 0)")
    return s


def gather(pf, s, today, fixture):
    """Run receipts, runs and index checks; returns facts and saved output shas."""
    st = pf.st
    d = s["doc"]
    mds = sorted(p for p in st.memory.rglob("*.md") if p.is_file() and not p.is_symlink())
    rrc, rout = run([HERE / "check_receipts.py"] + mds)
    now = f"{today.isoformat()}T12:00:00Z" if fixture else None
    nrc, nout = run([HERE / "check_runs.py", "--history", d["runs_history"], "--jobs", d["runs_jobs"]["path"]]
                    + (["--now", now] if now else []))
    irc, iout = run([HERE / "check_index_budget.py", st.memory / "MEMORY.md"])
    m = INDEX_RX.search(iout)
    return {"receipts_rc": rrc, "receipts_out": rout, "runs_rc": nrc, "runs_out": nout, "runs_now": now or "system",
            "index_rc": irc, "index_out": iout, "index_chars": int(m.group(1)) if m else None,
            "index_cap": int(m.group(2)) if m else None, "receipts_files": len(mds)}


def first_day_runs(g, d, first):
    """On the first day under a setup the daily job's own history is empty: its "NEVER RAN" (and nothing else)
    passes. The day and check commands both apply this one rule; returns the note to print, or None."""
    fails = [l.strip()[5:] for l in g["runs_out"].splitlines() if l.startswith("  FAIL ")]
    if g["runs_rc"] == 1 and first and fails == [f"{d['job']}: NEVER RAN (no line in the run history)"]:
        g["runs_rc"] = 0
        return "first day under this setup: the daily job's own history starts with it"
    return None


def salt_of(d):
    if not d["guard_config"]:
        return None
    g = json.loads(Path(d["guard_config"]["path"]).read_text())
    src = json.loads(Path(g["decision14_config"]).read_text()) if "decision14_config" in g else g
    return src["ref_salt"]


def cmd_day(pf, a):
    st = pf.st
    s = current_setup(pf)
    d = s["doc"]
    if a.get("--job") != d["job"]:
        raise refused(f"a proof day is filed only by the daily job named at setup {s['id']}; --job does not match")
    fixture = d["clock"] == "fixture"
    if fixture:
        if not a.get("--today"):
            raise refused("this setup's clock is fixture: give --today")
        today = at.iso(a["--today"], "--today")
    else:
        today = datetime.date.today()
        if a.get("--today") and at.iso(a["--today"], "--today") != today:
            raise refused("this setup's clock is system: --today may only name today's date")
    days, bad = pf.chain()
    if bad:
        raise refused("the filed proof days do not check out; anchor_proof.py status says which", *bad)
    if days and today <= datetime.date.fromisoformat(days[-1]["date"]):
        raise refused("one proof day per date, dates strictly increasing; this date is already filed or earlier "
                      "than the last day")
    prev = days[-1] if days else None
    prev_sha = ROW_REF_RX.match(pf.rows(STAGE5_SECTION, ROW_COLS)[-1][8]).group(2) if days else None
    did = f"D-{len(days) + 1:04d}"
    out = [f"{PROOF_VERSION}: proof day {did} ({'fixture clock' if fixture else 'system clock'})"]
    # 1 prep: guard carry, re-hash, check
    before = {c[0] for c in at.proof_rows(st)}
    argv = [HERE / "anchor_track.py", "prep", "--denylist", d["denylist"]["path"], "--record", st.rec.path,
            "--memory", st.memory, "--store", st.store]
    if d["guard_config"]:
        argv += ["--guard-config", d["guard_config"]["path"]]
    if fixture:
        argv += ["--today", today.isoformat()]
    prc, pout = run(argv)
    st.rec = at.Record(st.rec.path)
    st.load()
    new = [c for c in at.proof_rows(st) if c[0] not in before]
    rid = new[0][0] if new else None
    prep_ok, problem, fref, lst, carry = True, None, "none", None, None
    if prc == 2 or len(new) != 3:
        prep_ok, problem = False, "prep was refused or filed no proof inputs: " + (pout.splitlines() or ["?"])[0]
    else:
        crow, _rh, chk = new
        bad_rows = [x for x in at.check_proof_rows(st) if f" {rid}:" in x]
        if bad_rows:
            prep_ok, problem = False, f"the proof inputs for {rid} do not check out: {bad_rows[0]}"
        if crow[2] != "none":
            ev = json.loads((pf.base / crow[2].split(" ")[0]).read_text())
            carry = {"events_ref": crow[2], "counts": ev["counts"],
                     "attributed": [{"ref": e["ref"], "event": e["event"], "attribution": e["attribution"]}
                                    for e in ev["events"]]}
        else:
            carry = {"events_ref": "none", "result": crow[6]}
        if prep_ok and not crow[6].startswith(("DONE", "ABSENT: Stage 0 records no guard")):
            prep_ok, problem = False, f"the guard carry did not finish ({crow[6].split(':')[0]})"
        mm = FINDINGS_REF_RX.match(chk[2])
        if mm:
            fref = chk[2]
            lst = st.store_doc(mm.group(1), mm.group(2))
        if prep_ok and (chk[6] not in ("PASS", "FAIL") or lst is None):
            prep_ok, problem = False, f"the check did not file a comparable findings list ({chk[6]})"
    out.append(f"  1 prep: exit {prc}" + (f", run {rid}" if rid else "") +
               (f", findings {fref.split(' ')[0]}" if lst else ""))
    # 2-4 receipts, runs, index
    g = gather(pf, s, today, fixture)
    shas = {k: at.save_named(st, "gate-outputs", g[k + "_out"].encode("utf-8"), ".txt", "day")
            for k in ("receipts", "runs", "index")}
    prep_sha = at.save_named(st, "gate-outputs", pout.encode("utf-8"), ".txt", "day")
    runs_note = first_day_runs(g, d, not (prev and prev["setup"]["id"] == s["id"]))
    out.append(f"  2 receipts: {'PASS' if g['receipts_rc'] == 0 else 'FAIL'} ({g['receipts_files']} file(s))")
    out.append(f"  3 runs: {'PASS' if g['runs_rc'] == 0 else 'FAIL'}" + (f" ({runs_note})" if runs_note else ""))
    out.append(f"  4 index: {g['index_chars']} of {g['index_cap']} characters")
    salt = salt_of(d)
    rfiles = day_render_files(st.memory, d)
    keys = render_keys(rfiles, salt)
    openf = [f for f in lst["findings"] if f["status"] != "resolved"] if lst else []
    v = judge({"prep_ok": prep_ok, "prep_problem": problem, "runs": lst["runs"] if lst else None,
               "findings": openf, "keys": keys, "receipts_rc": g["receipts_rc"], "runs_rc": g["runs_rc"],
               "index_chars": g["index_chars"], "index_cap": g["index_cap"]})
    streak, missed = next_streak(prev, today, v["outcome"], s["id"])
    rend = [{"finding_id": f["finding_id"], "class": f["class"], "location": f["location"]} for f in v["render"]]
    unresolved_prov = {f["location"] for f in openf if f["class"] in PROV_CLASSES and not is_render(f, keys)}
    reset_attr = []
    if carry and carry.get("attributed"):
        reset_attr = [e for e in carry["attributed"] if e["event"] != "carried" and e["ref"] in unresolved_prov]
    rcell = f"FAIL ({len(rend)})" if rend else "PASS (0)"
    wcell = "; ".join(v["warnings"]) if v["warnings"] else "none"
    day = {"schema": "proof-day/1", "day": did, "date": today.isoformat(), "clock": d["clock"],
           "proof_version": PROOF_VERSION, "track_version": at.TRACK_VERSION, "job": d["job"],
           "setup": {"id": s["id"], "sha256": s["sha"]}, "prev": {"day": prev["day"], "sha256": prev_sha} if prev else None,
           "prep": {"run": rid, "exit": prc, "output_sha256": prep_sha}, "findings_ref": fref,
           "tree_hash": lst["tree_hash"] if lst else None, "memory_hash": lst["memory_hash"] if lst else None,
           "checks": [{"check_id": r["check_id"], "verdict": r["verdict"]} for r in lst["runs"]] if lst else [],
           "receipts": {"exit": g["receipts_rc"], "files": g["receipts_files"], "output_sha256": shas["receipts"]},
           "runs": {"exit": g["runs_rc"], "now": g["runs_now"], "note": runs_note, "output_sha256": shas["runs"]},
           "index": {"characters": g["index_chars"], "cap": g["index_cap"], "warn_at": WARN_AT,
                     "output_sha256": shas["index"]},
           "render": {"files": len(rfiles), "findings": rend}, "render_verdict_cell": rcell,
           "carry": carry, "reset_attributed_to": reset_attr,
           "anchor_verdict": v["anchor"], "anchor_reasons": v["anchor_reasons"], "warnings": v["warnings"],
           "warnings_cell": wcell, "outcome": v["outcome"], "missed_dates": missed,
           "streak_before": prev["streak_after"] if prev and prev["setup"]["id"] == s["id"] else 0,
           "streak_after": streak, "presentation": label(pf.stage1_empty()), "fixture": fixture}
    out.append(f"  ANCHOR: {v['anchor']}" + (f" ({'; '.join(v['anchor_reasons'])})" if v["anchor_reasons"] else ""))
    out.append(f"  PLATFORM RENDER: {'FAIL' if rend else 'PASS'}, {len(rend)} finding(s) on rendered lines"
               + (": " + ", ".join(f"{x['class']} {x['location']}" for x in rend) if rend else ""))
    out.append(f"  warnings: {wcell}")
    if carry and carry.get("counts"):
        c = carry["counts"]
        out.append(f"  guard carry: carried {c['carried']} (platform), ambiguous {c['ambiguous']} "
                   f"(platform suspected), no coverage {c['no_coverage']} (unattributed)")
    if reset_attr:
        out.append("  the reset is attributed: " + ", ".join(f"{e['ref']} {e['event']} ({e['attribution']})"
                                                             for e in reset_attr))
    if missed:
        out.append(f"  missed: {missed} date(s) with no proof day since the last one; the streak started again")
    out.append(f"  outcome: {v['outcome']}" + (" (a warning day is a failed day)" if v["outcome"] == "WARNING" else ""))
    out.append(f"  streak: {streak} of {STREAK_GOAL}" + ("  [fixture clock: a test streak, never a proof]"
                                                          if fixture else ""))
    osha = pf.save_output(out)
    day["output_sha256"] = osha
    dsha = at.save_named(st, "proof-days", dump(day), ".json", "day")
    dref = f"proof-days/{dsha}.json sha256:{dsha}"
    st.rec.add_row(STAGE5_SECTION, [did, fref, osha, v["anchor"], rcell, wcell, v["outcome"], str(streak), dref])
    best = max([x["streak_after"] for x in [y for y in pf.chain()[0] if y["setup"]["id"] == s["id"]]] + [streak])
    st.rec.set_kv("Status", "status", status_words(pf.stage1_empty(), streak, best, fixture))
    try:
        st.rec.save()
        saved = True
    except at.Stop:
        saved = False
    note = f"{did} {v['outcome'] if saved else 'not filed'}"
    if fixture:
        # A fixture day's history line carries the fixture time, so check_runs reads the test streak's own
        # clock; it is marked as a fixture line.
        with open(d["runs_history"], "a", encoding="utf-8") as fh:
            fh.write(f"{today.isoformat()}T12:00:00+00:00 {d['job']} {'OK' if saved else 'FAIL'} {note} fixture\n")
        lrc = 0 if saved else 1
    else:
        lrc, _lout = run([HERE / "log_run.py", "--log", d["runs_history"], "--job", d["job"], "--status",
                          "OK" if saved else "FAIL", "--note", note])
    if not saved:
        raise at.Stop(2, "anchor_proof: FAIL (the record changed on disk while the day ran; the day was NOT filed)",
                      *out)
    out.append(f"  filed: {did} in '{STAGE5_SECTION}' ({dref.split(' ')[0]}); output gate-outputs/{osha}.txt")
    out.append("  run history: " + ("logged" if lrc == 0 else f"NOT logged (exit {lrc})")
               + (" (fixture time)" if fixture else ""))
    out.append(f"  status: {st.rec.kv('Status', 'status')}")
    return (0 if v["outcome"] == "PASS" else 1), out


def cmd_status(pf, a):
    days, bad = pf.chain()
    out = [f"{PROOF_VERSION}: status (reads only)"]
    try:
        setups = pf.setups()
    except at.Stop as e:
        return 1, out + [e.lines[0]]
    if not setups:
        out.append("  no proof setup yet: run anchor_proof.py setup first")
    else:
        s = setups[-1]
        fixture = s["doc"]["clock"] == "fixture"
        mine = [x for x in days if x["setup"]["id"] == s["id"]]
        streak = mine[-1]["streak_after"] if mine else 0
        best = max([x["streak_after"] for x in mine] + [0])
        out.append(f"  {status_words(pf.stage1_empty(), streak, best, fixture)}")
        out.append(f"  setup {s['id']}: job {s['doc']['job']}, clock {s['doc']['clock']}; "
                   f"{len(mine)} day(s) under it, {len(days)} in all")
        for x in mine[-STREAK_GOAL:]:
            out.append(f"  {x['day']} {x['date']}: {x['outcome']}; ANCHOR {x['anchor_verdict']}; "
                       f"PLATFORM RENDER {x['render_verdict_cell']}; streak {x['streak_after']}"
                       + (f"; {x['missed_dates']} missed date(s) before it" if x["missed_dates"] else ""))
        if fixture:
            out.append("  fixture clock: a test streak, never a proof")
    for b in bad:
        out.append(f"  INCONSISTENT {b}")
    out.append("RESULT: " + ("INCONSISTENT" if bad else "CONSISTENT"))
    out.append(LIMITS)
    return (1 if bad else 0), out


def cmd_check(pf, a):
    st = pf.st
    s = current_setup(pf)
    d = s["doc"]
    fixture = d["clock"] == "fixture"
    today = at.iso(a["--today"], "--today") if a.get("--today") else datetime.date.today()
    n, p, psha = st.latest()
    lst = json.loads(p.read_text())
    g = gather(pf, s, today, fixture or bool(a.get("--today")))
    days, _bad = pf.chain()
    runs_note = first_day_runs(g, d, not (days and days[-1]["setup"]["id"] == s["id"]))
    rfiles = day_render_files(st.memory, d)
    openf = [f for f in lst["findings"] if f["status"] != "resolved"]
    v = judge({"prep_ok": True, "prep_problem": None, "runs": lst["runs"], "findings": openf,
               "keys": render_keys(rfiles, salt_of(d)), "receipts_rc": g["receipts_rc"], "runs_rc": g["runs_rc"],
               "index_chars": g["index_chars"], "index_cap": g["index_cap"]})
    import anchor_diagnose as ad
    same = ad.dir_hash(st.memory) == lst["memory_hash"]
    out = [f"{PROOF_VERSION}: check: NOT A PROOF RUN (a look by hand; nothing filed, the streak does not move)",
           f"  findings list: {p.name}" + ("" if same else " (made before the memory folder last changed; "
                                                             "only the daily job's prep files a fresh one)"),
           f"  ANCHOR would be {v['anchor']}" + (f" ({'; '.join(v['anchor_reasons'])})" if v["anchor_reasons"] else ""),
           f"  PLATFORM RENDER would be {'FAIL' if v['render'] else 'PASS'} ({len(v['render'])})",
           f"  runs would be {'PASS' if g['runs_rc'] == 0 else 'FAIL'}" + (f" ({runs_note})" if runs_note else ""),
           f"  warnings: {'; '.join(v['warnings']) or 'none'}",
           f"  outcome would be {v['outcome']}"]
    return (0 if v["outcome"] == "PASS" else 1), out


COMMANDS = {"setup": cmd_setup, "day": cmd_day, "status": cmd_status, "check": cmd_check}


def parse(argv):
    if not argv or argv[0] not in COMMANDS:
        raise at.Stop(2, __doc__.split("Commands", 1)[1].split("The verdicts", 1)[0].rstrip())
    cmd, rest, a, i = argv[0], argv[1:], {}, 0
    while i < len(rest):
        if rest[i] not in FLAGS or i + 1 >= len(rest):
            raise at.Stop(2, f"anchor_proof: COULD NOT RUN (unknown or incomplete argument {rest[i]!r})")
        if rest[i] in a:
            raise at.Stop(2, f"anchor_proof: COULD NOT RUN ({rest[i]} given twice)")
        a[rest[i]] = rest[i + 1]
        i += 2
    return cmd, a


def main(argv=None):
    try:
        cmd, a = parse(sys.argv[1:] if argv is None else argv)
        pf = Proof(a)
        code, lines = COMMANDS[cmd](pf, a)
    except at.Stop as e:
        code, lines = e.code, [l.replace("anchor_track: ", "anchor_proof: ", 1) for l in e.lines]
    except (KeyError, ValueError, TypeError, OSError) as e:
        code, lines = 2, [f"anchor_proof: COULD NOT RUN ({type(e).__name__}: {e})"]
    for line in lines:
        print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
