#!/usr/bin/env python3
"""anchor_findings (v1.4.0 Increment 2 draft, Stage 0 gate added in Increment 3,
2026-12-16): the findings list as a stored, versioned, append-only record.

anchor_diagnose.diagnose() is still the only thing that finds anything. This
script takes what one diagnose run found and files it as the next version of
one findings list, in a store folder you name. Every later stage reads the
list from the store by reference; nothing after Stage 1 finds problems again
on its own.

Commands
  emit <tree> --denylist <json> --store <dir> [--memory <dir> --record <file>]
       [--today YYYY-MM-DD] [--guard-config ABS_PATH]
      Runs diagnose() once and writes findings-vNNNN.json (the next version)
      and diff-vMMMM-vNNNN.json (what changed since the version before it).
      With --memory it is Stage 1, so it first runs the Stage 0 gate
      (anchor_snapshot.py gate) on --record and refuses, writing nothing,
      unless the record cites a verified, drilled snapshot of that folder.
      It then says whether the folder still matches the snapshot.
      Exit 0: written, and every check passed. Exit 1: written, and some
      check failed. Exit 2: nothing written (refused, or could not run).
  validate --store <dir>
      Checks every version in the store against the contract below and
      against the version before it. Exit 0 PASS, 1 FAIL, 2 could not run.
  ref <findings-vNNNN.json>
      Prints the reference other records use: "<file name> sha256:<hex>".
  report <findings-vNNNN.json> [--template <file>]
      Prints the inventory report for one version, in plain words first and
      counts after, from templates/INVENTORY-REPORT.template.md.

The contract (schema "findings/2"), one JSON file per version, keys sorted:
  schema, list_version (1, 2, ...), parent (null for version 1, else
  {list_version, sha256} of the version before it), diagnose_version,
  checker_version, tree_hash, memory_hash, location_mode ("path" or
  "guard"), runs[] (as diagnose() gives them), findings[].
  findings[i]: finding_id, check_id, checker_version, tree_hash, layer,
    location, class, evidence {reason, span_sha256}, provenance_state,
    candidates, decision_id, status, transitions[].
  transitions[j]: list_version, tree_hash, memory_hash, status,
    provenance_state, candidates. The finding's own status,
    provenance_state and candidates always equal its last transition's.
  status is one of open, resolved, reopened.
  provenance_state is null for a finding that is not about provenance, and
    otherwise exactly one of stamped, unstamped, legacy, ambiguous.
    ambiguous carries every candidate the guard named and never a picked
    one; any other state carries none.
  decision_id is null until triage gives the finding a decision, and then
    holds only the decision's id (D-0001 style). The decision itself lives
    in the remediation record, never here.

The rules the store keeps
  - A version is never changed or overwritten. Files are created with
    exclusive create, so an existing name refuses the write.
  - A finding is never dropped. A finding the new run no longer reports
    gets a "resolved" transition; one that comes back gets "reopened".
    Its other fields stay as first filed.
  - A transition is appended only when status, provenance_state or
    candidates change, and it carries the tree and memory hashes of the run
    that showed the change.
  - A finding is marked resolved only if its own check ran and its output
    could be read. If the check could not run, or printed nothing readable,
    the finding is carried unchanged and the diff lists it as not_proven.
  - The store refuses a run whose scope differs from the version before it
    (a different set of checks, or path locations against guard refs),
    because findings missing for that reason are not resolved.
  - The store folder may not be inside the memory folder or the tree, so
    filing a list never changes what the next run checks.

What it does not do: it does not triage, declare a cutoff, mark anything
"legacy", or change any memory file. Since Increment 4 it has one more
write, assign_decisions(), which anchor_track.py triage calls: the next
version with each open finding's decision id set, nothing else changed. It puts no memory line's text into the store: a finding carries
where, the check's reason code and the sha256 of the cited span, as
diagnose() gives it.
"""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anchor_diagnose import CHECKER_VERSION, DIAGNOSE_VERSION, PROV_CLASSES, diagnose, h  # noqa: E402

FINDINGS_VERSION = "anchor_findings 0.2 2026-12-16"
SCHEMA = "findings/2"
DIFF_SCHEMA = "findings-diff/1"
STATUSES = {"open", "resolved", "reopened"}
PSTATES = {"stamped", "unstamped", "legacy", "ambiguous"}
VERSION_RX = re.compile(r"^findings-v(\d{4})\.json$")
DIFF_RX = re.compile(r"^diff-v(\d{4})-v(\d{4})\.json$")
DECISION_RX = re.compile(r"^D-\d{4}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
TOP_KEYS = {"schema", "list_version", "parent", "diagnose_version", "checker_version", "tree_hash",
            "memory_hash", "location_mode", "runs", "findings"}
FINDING_KEYS = {"finding_id", "check_id", "checker_version", "tree_hash", "layer", "location", "class",
                "evidence", "provenance_state", "candidates", "decision_id", "status", "transitions"}
TRANSITION_KEYS = {"list_version", "tree_hash", "memory_hash", "status", "provenance_state", "candidates"}
FIXED_KEYS = ["finding_id", "check_id", "checker_version", "tree_hash", "layer", "location", "class", "evidence"]
LIMITS = ("LIMITATIONS: files and checks the findings list only; it finds nothing itself, and a finding "
          "whose line was edited gets a new id, so it reads as one resolved and one new.")


def dump(doc):
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode("utf-8")


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_new(path, data):
    """Exclusive create: an existing file refuses the write."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)


def versions(store):
    """[(n, path)] sorted; raises on a gap or a stray findings file name."""
    found = []
    for p in sorted(Path(store).iterdir()):
        m = VERSION_RX.match(p.name)
        if m:
            found.append((int(m.group(1)), p))
        elif p.name.startswith("findings-"):
            raise ValueError(f"unexpected file in store: {p.name}")
    for i, (n, _p) in enumerate(found):
        if n != i + 1:
            raise ValueError(f"store has a gap: expected version {i + 1:04d}, found {n:04d}")
    return found


def sort_key(f):
    return (f["layer"], f["check_id"], f["location"], f["finding_id"])


def location_mode(guard_config):
    return "guard" if guard_config is not None else "path"


def state(f):
    return (f["status"], f["provenance_state"], list(f["candidates"]))


def build_version(run, parent, mode):
    """Make version N from one diagnose run and the parent version (or None)."""
    n = 1 if parent is None else parent[0]["list_version"] + 1
    th, mh = run["tree_hash"], run["memory_hash"]
    unreliable = {r["check_id"] for r in run["runs"] if r["verdict"] == "COULD NOT RUN"}
    unreliable |= {f["check_id"] for f in run["findings"] if f["class"] == "unreadable_failure"}
    current = {f["finding_id"]: f for f in run["findings"]}
    prev = {} if parent is None else {f["finding_id"]: f for f in parent[0]["findings"]}
    out, diff = {}, {"opened": [], "resolved": [], "reopened": [], "changed_provenance": [], "not_proven": []}

    def step(status, pstate, cands):
        return {"list_version": n, "tree_hash": th, "memory_hash": mh, "status": status,
                "provenance_state": pstate, "candidates": list(cands)}

    for fid, f in current.items():
        if fid in prev:
            g = json.loads(json.dumps(prev[fid]))
            status = "reopened" if g["status"] == "resolved" else g["status"]
            new = (status, f["provenance_state"], list(f["candidates"]))
            if new != state(g):
                g["transitions"].append(step(*new))
                g["status"], g["provenance_state"], g["candidates"] = new[0], new[1], list(new[2])
                if status == "reopened" and prev[fid]["status"] == "resolved":
                    diff["reopened"].append(fid)
                else:
                    diff["changed_provenance"].append(fid)
            out[fid] = g
        else:
            g = {k: f[k] for k in FIXED_KEYS}
            g.update({"provenance_state": f["provenance_state"], "candidates": list(f["candidates"]),
                      "decision_id": None, "status": "open"})
            g["transitions"] = [step("open", f["provenance_state"], f["candidates"])]
            out[fid] = g
            diff["opened"].append(fid)
    for fid, g in prev.items():
        if fid in current:
            continue
        g = json.loads(json.dumps(g))
        if g["status"] != "resolved":
            if g["check_id"] in unreliable:
                diff["not_proven"].append(fid)
            else:
                g["transitions"].append(step("resolved", g["provenance_state"], g["candidates"]))
                g["status"] = "resolved"
                diff["resolved"].append(fid)
        out[fid] = g
    doc = {"schema": SCHEMA, "list_version": n,
           "parent": None if parent is None else {"list_version": parent[0]["list_version"], "sha256": parent[1]},
           "diagnose_version": run["diagnose_version"], "checker_version": CHECKER_VERSION,
           "tree_hash": th, "memory_hash": mh, "location_mode": mode, "runs": run["runs"],
           "findings": sorted(out.values(), key=sort_key)}
    for k in diff:
        diff[k] = sorted(diff[k])
    return doc, diff


def inside(child, parent):
    try:
        Path(child).resolve().relative_to(Path(parent).resolve())
        return True
    except ValueError:
        return False


def arg(args, flag):
    return args[args.index(flag) + 1] if flag in args else None


def file_run(store, run, mode):
    """File one diagnose run as the store's next version. Returns (exit code, lines to print, diff).
    Exit 0 written; 2 refused or could not run (nothing written)."""
    store = Path(store)
    try:
        have = versions(store)
        parent = None
        if have:
            problems = validate_store(store)
            if problems:
                return 2, ["anchor_findings: REFUSED (the store does not validate; run validate --store)"], None
            p = have[-1][1]
            parent = (json.loads(p.read_text()), file_sha(p))
    except (OSError, ValueError, json.JSONDecodeError) as e:
        return 2, [f"anchor_findings: COULD NOT RUN ({e})"], None
    if parent is not None:
        if parent[0]["location_mode"] != mode:
            return 2, [f"anchor_findings: REFUSED (scope changed: locations were {parent[0]['location_mode']}, "
                       f"this run gives {mode})"], None
        before = sorted(r["check_id"] for r in parent[0]["runs"])
        now = sorted(r["check_id"] for r in run["runs"])
        if before != now:
            return 2, ["anchor_findings: REFUSED (scope changed: this run does not run the same checks as "
                       f"version {parent[0]['list_version']:04d})"], None
    doc, diff = build_version(run, parent, mode)
    problems = check_version(doc, parent[0] if parent else None, parent[1] if parent else None)
    if problems:
        return 2, ["anchor_findings: FAIL (the new version breaks the contract; nothing written)"] + \
            ["  " + x for x in problems], None
    n = doc["list_version"]
    vpath = store / f"findings-v{n:04d}.json"
    dpath = store / f"diff-v{n - 1:04d}-v{n:04d}.json"
    data = dump(doc)
    for p in (vpath, dpath):
        if p.exists():
            return 2, [f"anchor_findings: REFUSED (would overwrite {p.name})"], None
    ddoc = {"schema": DIFF_SCHEMA,
            "from": doc["parent"],
            "to": {"list_version": n, "sha256": hashlib.sha256(data).hexdigest()},
            **diff,
            "still_open": sum(1 for f in doc["findings"] if f["status"] != "resolved"),
            "total": len(doc["findings"])}
    try:
        write_new(vpath, data)
        write_new(dpath, dump(ddoc))
    except FileExistsError as e:
        return 2, [f"anchor_findings: REFUSED (would overwrite {Path(e.filename).name})"], None
    lines = [f"{FINDINGS_VERSION}: filed {vpath.name} sha256:{ddoc['to']['sha256']}",
             f"  opened {len(diff['opened'])}, resolved {len(diff['resolved'])}, reopened {len(diff['reopened'])}, "
             f"provenance changed {len(diff['changed_provenance'])}, not proven {len(diff['not_proven'])}",
             f"  still open {ddoc['still_open']} of {ddoc['total']}"]
    return 0, lines, ddoc


def assign_decisions(store, mapping):
    """Triage's one write to the store: the next version, identical to the newest one except that every
    finding not resolved carries the decision id of its class (by reference only). Transitions, hashes and
    runs are carried unchanged; the diff lists the findings that were given a decision. Returns
    (exit code, lines, reference "findings-vNNNN.json sha256:<hex>"). Exit 2: nothing written."""
    store = Path(store)
    try:
        have = versions(store)
        if not have:
            return 2, ["anchor_findings: REFUSED (no findings list to decide on)"], None
        if validate_store(store):
            return 2, ["anchor_findings: REFUSED (the store does not validate; run validate --store)"], None
        p = have[-1][1]
        parent = json.loads(p.read_text())
        psha = file_sha(p)
    except (OSError, ValueError, json.JSONDecodeError) as e:
        return 2, [f"anchor_findings: COULD NOT RUN ({e})"], None
    if any(not DECISION_RX.match(str(v)) for v in mapping.values()):
        return 2, ["anchor_findings: REFUSED (a decision id is not D-0000 style)"], None
    doc = json.loads(json.dumps(parent))
    n = parent["list_version"] + 1
    doc["list_version"], doc["parent"] = n, {"list_version": parent["list_version"], "sha256": psha}
    decided = []
    for f in doc["findings"]:
        if f["status"] == "resolved":
            continue
        want = mapping.get(f["class"])
        if want is None:
            return 2, [f"anchor_findings: REFUSED (class {f['class']} has no decision)"], None
        if f["decision_id"] is not None and f["decision_id"] != want:
            return 2, [f"anchor_findings: REFUSED (finding {f['finding_id']} already carries a decision)"], None
        if f["decision_id"] is None:
            f["decision_id"] = want
            decided.append(f["finding_id"])
    if not decided:
        return 2, ["anchor_findings: REFUSED (every finding already carries its decision; nothing to file)"], None
    problems = check_version(doc, parent, psha)
    if problems:
        return 2, ["anchor_findings: FAIL (the new version breaks the contract; nothing written)"] + \
            ["  " + x for x in problems], None
    data = dump(doc)
    vpath, dpath = store / f"findings-v{n:04d}.json", store / f"diff-v{n - 1:04d}-v{n:04d}.json"
    vsha = hashlib.sha256(data).hexdigest()
    ddoc = {"schema": DIFF_SCHEMA, "from": doc["parent"], "to": {"list_version": n, "sha256": vsha},
            "opened": [], "resolved": [], "reopened": [], "changed_provenance": [], "not_proven": [],
            "decided": sorted(decided),
            "still_open": sum(1 for f in doc["findings"] if f["status"] != "resolved"),
            "total": len(doc["findings"])}
    try:
        write_new(vpath, data)
        write_new(dpath, dump(ddoc))
    except FileExistsError as e:
        return 2, [f"anchor_findings: REFUSED (would overwrite {Path(e.filename).name})"], None
    return 0, [f"{FINDINGS_VERSION}: filed {vpath.name} sha256:{vsha}",
               f"  decision ids set on {len(decided)} findings; nothing else changed"], f"{vpath.name} sha256:{vsha}"


def cmd_emit(args):
    if not args or args[0].startswith("--"):
        print("anchor_findings: COULD NOT RUN (emit needs the tree path first)")
        return 2
    tree = Path(args[0])
    store, denylist = arg(args, "--store"), arg(args, "--denylist")
    memory, today, guard = arg(args, "--memory"), arg(args, "--today"), arg(args, "--guard-config")
    if store is None or denylist is None:
        print("anchor_findings: COULD NOT RUN (emit needs --store and --denylist)")
        return 2
    store = Path(store)
    snap = None
    if memory is not None:
        record = arg(args, "--record")
        if record is None:
            print("anchor_findings: REFUSED (Stage 1 needs Stage 0 first: give --record, a remediation record whose "
                  "Stage 0 cites a drilled snapshot of this memory folder; see anchor_snapshot.py take and drill)")
            return 2
        from anchor_snapshot import gate
        ok, glines, snap = gate(record, memory)
        for line in glines:
            print(line)
        if not ok:
            print("anchor_findings: REFUSED (the Stage 0 gate failed; nothing written)")
            return 2
    for name, root in (("memory folder", memory), ("tree", tree)):
        if root is not None and inside(store, root):
            print(f"anchor_findings: REFUSED (the store may not be inside the {name})")
            return 2
    try:
        store.mkdir(parents=True, exist_ok=True)
        if versions(store) and validate_store(store):  # fail before the slow run
            print("anchor_findings: REFUSED (the store does not validate; run validate --store)")
            return 2
    except (OSError, ValueError) as e:
        print(f"anchor_findings: COULD NOT RUN ({e})")
        return 2
    try:
        run, _order = diagnose(tree, denylist, Path(memory) if memory else None, guard, today)
    except Exception as e:  # diagnose itself failed: nothing is filed
        print(f"anchor_findings: COULD NOT RUN (diagnose failed: {type(e).__name__})")
        return 2
    code, lines, _ddoc = file_run(store, run, location_mode(guard))
    for line in lines:
        print(line)
    if code:
        return code
    if snap is not None:
        print("  memory diagnosed: " + ("the same content as the snapshot" if run["memory_hash"] == snap["memory_hash"]
                                         else "CHANGED SINCE SNAPSHOT (diagnosed content is not the snapshot's)"))
    ok = all(r["verdict"] == "PASS" for r in run["runs"])
    print("anchor_findings: " + ("PASS" if ok else "FAIL"))
    print(LIMITS)
    return 0 if ok else 1


def check_finding(f, n, where):
    p = []
    if not isinstance(f, dict) or set(f) != FINDING_KEYS:
        return [f"{where}: keys are not the contract's keys"]
    fid = f["finding_id"]
    ev = f["evidence"]
    if not (isinstance(ev, dict) and set(ev) == {"reason", "span_sha256"} and HEX64.match(str(ev["span_sha256"]))):
        p.append(f"{where} {fid}: evidence must be {{reason, span_sha256}}")
    elif h(f"{f['check_id']}\0{f['location']}\0{ev['span_sha256']}")[:16] != fid:
        p.append(f"{where} {fid}: finding_id does not match check_id, location and span hash")
    if not HEX64.match(str(f["tree_hash"])):
        p.append(f"{where} {fid}: tree_hash is not a sha256")
    if f["status"] not in STATUSES:
        p.append(f"{where} {fid}: status {f['status']!r} is not open, resolved or reopened")
    ps = f["provenance_state"]
    if f["class"] in PROV_CLASSES:
        if ps not in PSTATES:
            p.append(f"{where} {fid}: provenance_state must be one of stamped, unstamped, legacy, ambiguous")
    elif ps is not None:
        p.append(f"{where} {fid}: provenance_state must be null for class {f['class']}")
    c = f["candidates"]
    if not isinstance(c, list):
        p.append(f"{where} {fid}: candidates must be a list")
    elif ps == "ambiguous" and not c:
        p.append(f"{where} {fid}: ambiguous finding carries no candidates")
    elif ps != "ambiguous" and c:
        p.append(f"{where} {fid}: only an ambiguous finding carries candidates")
    if f["decision_id"] is not None and not DECISION_RX.match(str(f["decision_id"])):
        p.append(f"{where} {fid}: decision_id must be null or D-0000 style")
    t = f["transitions"]
    if not isinstance(t, list) or not t:
        return p + [f"{where} {fid}: transitions must be a non-empty list"]
    for j, s in enumerate(t):
        if not isinstance(s, dict) or set(s) != TRANSITION_KEYS:
            p.append(f"{where} {fid}: transition {j} keys are not the contract's keys")
            return p
        if s["status"] not in STATUSES:
            p.append(f"{where} {fid}: transition {j} status is not allowed")
        if not HEX64.match(str(s["tree_hash"])):
            p.append(f"{where} {fid}: transition {j} has no tree_hash")
        if j and s["list_version"] <= t[j - 1]["list_version"]:
            p.append(f"{where} {fid}: transitions are not in version order")
    if t[0]["status"] != "open":
        p.append(f"{where} {fid}: first transition must be open")
    if t[-1]["list_version"] > n:
        p.append(f"{where} {fid}: transition from a later version")
    last = t[-1]
    if (f["status"], f["provenance_state"], f["candidates"]) != (last["status"], last["provenance_state"],
                                                                  last["candidates"]):
        p.append(f"{where} {fid}: status, provenance_state and candidates must equal the last transition")
    for j in range(1, len(t)):
        a, b = t[j - 1]["status"], t[j]["status"]
        if (a, b) not in {("open", "resolved"), ("reopened", "resolved"), ("resolved", "reopened"),
                          ("open", "open"), ("reopened", "reopened")}:
            p.append(f"{where} {fid}: transition {a} -> {b} is not allowed")
    return p


def check_version(doc, parent=None, parent_sha=None, alone=False):
    """Contract problems in one version, read against its parent (alone=True: the version by itself)."""
    p = []
    if not isinstance(doc, dict) or set(doc) != TOP_KEYS:
        return ["top-level keys are not the contract's keys"]
    n = doc["list_version"]
    where = f"v{n:04d}" if isinstance(n, int) else "v????"
    if doc["schema"] != SCHEMA:
        p.append(f"{where}: schema is not {SCHEMA}")
    if doc["location_mode"] not in {"path", "guard"}:
        p.append(f"{where}: location_mode must be path or guard")
    if alone:
        pass
    elif parent is None:
        if n != 1 or doc["parent"] is not None:
            p.append(f"{where}: version 1 must have no parent")
    else:
        if n != parent["list_version"] + 1:
            p.append(f"{where}: list_version must follow its parent")
        if doc["parent"] != {"list_version": parent["list_version"], "sha256": parent_sha}:
            p.append(f"{where}: parent reference does not match the parent file's sha256")
        if doc["location_mode"] != parent["location_mode"]:
            p.append(f"{where}: location_mode changed from its parent")
    ids = [f.get("finding_id") if isinstance(f, dict) else None for f in doc["findings"]]
    if len(ids) != len(set(ids)):
        p.append(f"{where}: a finding_id appears twice")
    if doc["findings"] != sorted(doc["findings"], key=lambda f: sort_key(f) if isinstance(f, dict) and
                                 FINDING_KEYS <= set(f) else ("", "", "", "")):
        p.append(f"{where}: findings are not in contract order")
    for f in doc["findings"]:
        p += check_finding(f, n, where)
    if parent is not None and not p:
        mine = {f["finding_id"]: f for f in doc["findings"]}
        for g in parent["findings"]:
            fid = g["finding_id"]
            f = mine.get(fid)
            if f is None:
                p.append(f"{where} {fid}: a finding of the parent was dropped")
                continue
            if any(f[k] != g[k] for k in FIXED_KEYS):
                p.append(f"{where} {fid}: a filed field changed")
            if f["transitions"][:len(g["transitions"])] != g["transitions"]:
                p.append(f"{where} {fid}: an earlier transition was changed or removed")
            if g["decision_id"] is not None and f["decision_id"] != g["decision_id"]:
                p.append(f"{where} {fid}: decision_id changed after it was set")
        for f in doc["findings"]:
            if f["finding_id"] not in {g["finding_id"] for g in parent["findings"]}:
                if len(f["transitions"]) != 1 or f["transitions"][0]["list_version"] != n:
                    p.append(f"{where} {f['finding_id']}: a new finding must start with one open transition")
    return p


def validate_store(store):
    problems = []
    parent = parent_sha = None
    for n, path in versions(store):
        try:
            doc = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError) as e:
            problems.append(f"{path.name}: unreadable ({type(e).__name__})")
            break
        if path.read_bytes() != dump(doc):
            problems.append(f"{path.name}: not in canonical form (edited by hand?)")
        problems += [f"{path.name}: {x}" for x in check_version(doc, parent, parent_sha)]
        if doc.get("list_version") != n:
            problems.append(f"{path.name}: list_version does not match the file name")
        dpath = Path(store) / f"diff-v{n - 1:04d}-v{n:04d}.json"
        try:
            d = json.loads(dpath.read_text())
            if d.get("schema") != DIFF_SCHEMA or d.get("to") != {"list_version": n, "sha256": file_sha(path)} \
                    or d.get("from") != doc.get("parent"):
                problems.append(f"{dpath.name}: does not point at {path.name} and its parent")
        except (OSError, json.JSONDecodeError):
            problems.append(f"{dpath.name}: missing or unreadable")
        parent, parent_sha = doc, file_sha(path)
    return problems


def cmd_validate(args):
    store = arg(args, "--store")
    if store is None or not Path(store).is_dir():
        print("anchor_findings: COULD NOT RUN (validate needs --store <existing folder>)")
        return 2
    try:
        have = versions(store)
        problems = validate_store(store)
    except ValueError as e:
        problems, have = [str(e)], []
    print(f"{FINDINGS_VERSION}: store holds {len(have)} version(s)")
    for p in problems:
        print(f"  FAIL {p}")
    print("anchor_findings: " + ("PASS" if not problems and have else "FAIL"))
    print(LIMITS)
    return 0 if not problems and have else 1


def cmd_ref(args):
    if not args or not Path(args[0]).is_file() or not VERSION_RX.match(Path(args[0]).name):
        print("anchor_findings: COULD NOT RUN (ref needs a findings-vNNNN.json file)")
        return 2
    print(f"{Path(args[0]).name} sha256:{file_sha(args[0])}")
    return 0


SYMPTOMS = [
    ({"fact_contradiction", "fact_duplicate", "duplicate_rule"},
     "It can contradict itself: {n} fact(s) or rule(s) are written in more than one place."),
    ({"prov_unstamped", "prov_stale"},
     "It can invent numbers and dates: {n} stored number(s) or date(s) have no source, or a stale one."),
    ({"index_over_cap"}, "It can forget rulings: the index is over its size limit, so part of it may not be read."),
    ({"card_not_found"}, "It can follow the wrong rule: {n} rule card(s) do not match the rule in their own file."),
    ({"now_missing_exp", "now_expired", "now_closed_no_outcome", "status_in_durable"},
     "It can answer from stale status: {n} status item(s) have no expiry, are past it, closed with no "
     "outcome, or sit in a file meant for lasting facts."),
    ({"orphan_file"}, "Some notes are never read: {n} file(s) that nothing points to."),
]


def render_report(doc, template_text):
    live = [f for f in doc["findings"] if f["status"] != "resolved"]
    lines = []
    used = set()
    for classes, text in SYMPTOMS:
        n = sum(1 for f in live if f["class"] in classes)
        used |= classes
        if n:
            lines.append("- " + text.format(n=n))
    other = [f for f in live if f["class"] not in used]
    if other:
        lines.append(f"- {len(other)} other finding(s) from the release checks or a check that could not run "
                     "or be read: see the counts below.")
    if not live:
        summary = "No problems found. Every check ran and passed; there is nothing to fix."
        if any(r["verdict"] != "PASS" for r in doc["runs"]):
            summary = "Not every check passed; see the counts below."
    else:
        summary = f"{len(live)} open finding(s). In plain words, what they can cause:\n" + "\n".join(lines)
    counts = [f"list version {doc['list_version']:04d}; tree {doc['tree_hash'][:12]}; memory "
              f"{(doc['memory_hash'] or 'not given')[:12]}; checks {doc['checker_version']}"]
    for run in doc["runs"]:
        n = sum(1 for f in live if f["check_id"] == run["check_id"])
        counts.append(f"  {run['check_id']}: {run['verdict']}, {n} open finding(s)")
    by_class = {}
    for f in live:
        by_class[f["class"]] = by_class.get(f["class"], 0) + 1
    for cls in sorted(by_class):
        counts.append(f"  class {cls}: {by_class[cls]}")
    states = {}
    for f in live:
        if f["provenance_state"]:
            states[f["provenance_state"]] = states.get(f["provenance_state"], 0) + 1
    if states:
        counts.append("  provenance: " + ", ".join(f"{k} {v}" for k, v in sorted(states.items())))
    resolved = len(doc["findings"]) - len(live)
    counts.append(f"  resolved since version 0001: {resolved}")
    body = template_text.split("<!-- report starts -->", 1)[1].lstrip("\n")
    return (body.replace("{summary}", summary).replace("{counts}", "\n".join(counts))
            .replace("{list_version}", f"{doc['list_version']:04d}"))


def cmd_report(args):
    if not args or not Path(args[0]).is_file():
        print("anchor_findings: COULD NOT RUN (report needs a findings-vNNNN.json file)")
        return 2
    tpl = arg(args, "--template") or str(Path(__file__).resolve().parent.parent / "templates" /
                                         "INVENTORY-REPORT.template.md")
    try:
        doc = json.loads(Path(args[0]).read_text())
        text = Path(tpl).read_text()
    except (OSError, json.JSONDecodeError) as e:
        print(f"anchor_findings: COULD NOT RUN ({type(e).__name__})")
        return 2
    problems = check_version(doc, alone=True)
    if problems or "<!-- report starts -->" not in text:
        print("anchor_findings: COULD NOT RUN (the list breaks the contract, or the template has no report "
              "marker)")
        return 2
    sys.stdout.write(render_report(doc, text))
    return 0


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in {"emit", "validate", "ref", "report"}:
        print(__doc__.split("Commands", 1)[1].split("The contract", 1)[0].rstrip())
        return 2
    return {"emit": cmd_emit, "validate": cmd_validate, "ref": cmd_ref, "report": cmd_report}[sys.argv[1]](
        sys.argv[2:])


if __name__ == "__main__":
    sys.exit(main())
