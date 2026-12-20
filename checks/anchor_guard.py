#!/usr/bin/env python3
"""anchor_guard v1.2, 2026-12-20: keep Anchor's write-time stamps on
topic files that platform jobs rewrite.

What changed in v1.2 (plan amendment 9):
  - A fifth carry rule: every word of four or more letters on the new line
    must be on the old line. A rewrite that brings in a new word ("closed"
    where the old line said "owes") is a new statement, and the old stamp
    never saw it: the line is NO MATCH and keeps failing the stamp check
    until someone reads its source and stamps it. Rule 3's overlap still
    applies to the shorter words.
  - carry prints "CARRIED, unreviewed: N" as its own line: every stamp it
    carried (or would carry) is a stamp nobody re-read, so the count never
    folds silently into a provenance PASS.

What changed in v1.1:
  - explain REF prints, for one flagged topic line, every old candidate the
    carry rules consider: which snapshot and file (as refs) it came from,
    its stamp kind, its word overlap, whether its numbers equal the new
    line's, and how far apart the candidates' stamps are in days. Never
    text or stamp values.
  - merge_different_stamps (config, default false): when 2 or 3 old lines
    each pass all four rules on their own, each with word overlap of at
    least merge_overlap (default 0.75), and their stamps differ, the line
    is MERGED: every candidate's stamp is kept, as " [carried A; B]",
    oldest first. Nothing is picked: the new line is a rewrite of each of
    those old lines, so it keeps each of their write-time stamps, and the
    stamp check's age rule reads the newest. Off, such a line stays
    AMBIGUOUS as in v1.
  - The config may give memory_dir, checks_dir and ref_salt directly
    instead of decision14_config, so the tool needs no second config file.

The memory platform runs jobs of its own (curation, upkeep) that can rewrite
Anchor's topic files at any time. A rewrite can keep a standing number and
drop the date or build mark that made the line pass the stamp check
(check_provenance.py). No setting turns those jobs off. This tool does three
things, all on the topic files named in its config and nowhere else:

  snapshot   Copies the topic files (read only) into a dated snapshot folder
             with a sha256 manifest, prunes snapshots older than keep_hours,
             and reports, in counts only, what changed since the last
             snapshot: files changed, lines added and removed, stamped lines
             removed. A change that anchor_guard did not make is reported as
             PLATFORM WRITE DETECTED.

  carry      Runs check_provenance.py on the topic files. For each line it
             flags that appeared inside the window, it looks for the stamped
             line it came from in the snapshots of the window. The old line
             must be gone from every current topic file, must not be
             SUPERSEDED, and must match on all four rules:
               1. every number on the new line is on the old line (a day,
                  month or year of an old ISO date counts);
               2. every ISO date on the new line is on the old line;
               3. at least min_overlap (default 0.6) of the new line's words
                  of three or more letters are on the old line;
               4. every capitalized word on the new line, other than the
                  first word of a sentence and month names that match an old
                  date, is on the old line;
               5. every word of four or more letters on the new line is on
                  the old line (v1.2).
             The stamp carried is the old line's single build mark if it has
             one, else its newest valid YYYY-MM-DD date: exactly what made
             check_provenance pass the old line and what its age check
             reads. More than one match is fine only if every match gives
             the same stamp; otherwise the line is AMBIGUOUS and left alone.
             Without --apply nothing is written. With --apply the stamp is
             appended as " [carried <stamp>]", each file is written with a
             hash compare-and-swap (if the file changed since it was read,
             that file is skipped and named), every carry is logged, the
             stamp check is run again, and a snapshot labelled after-carry
             is taken so the guard's own writes are never reported as a
             platform write.

  seed       Imports an existing copy of a topic file (for example a copy
             taken before a known rewrite) as a snapshot with a given time.

Output never prints a memory line's text or a page path: pages appear as
keyed refs, page:<first 12 hex of HMAC-SHA256(ref_salt, relative path)>,
plus ":<line>" for a line. The carry log holds refs, line
numbers and stamps, never text.

Config (JSON, --config ABS_PATH): either decision14_config (absolute path to
another JSON file; memory_dir, checks_dir and ref_salt are read from it) or memory_dir,
checks_dir and ref_salt given directly; snap_dir, log_dir, topic_globs (globs
relative to memory_dir), keep_hours (default 72), window_hours (default 48),
min_overlap (default 0.6), merge_different_stamps (default false),
merge_overlap (default 0.75, between min_overlap and 1).

Usage:
  anchor_guard.py --config ABS_PATH snapshot [--label WORD]
  anchor_guard.py --config ABS_PATH carry [--apply]
  anchor_guard.py --config ABS_PATH explain page:XXXXXXXXXXXX:N
  anchor_guard.py --config ABS_PATH seed --at YYYY-MM-DDTHH:MM:SSZ --file SRC=RELPATH [--file ...]

Exit codes: 0 done and nothing left; 1 carry left lines unmatched,
ambiguous or skipped (explain: the line would not carry or merge); 2 could
not run (config, lock, check error, unknown ref, crash).
"""
import fcntl
import hashlib
import hmac
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

VERSION = "anchor_guard v1.2 2026-12-20"
DATE_RX = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
BUILD_RX = re.compile(r"\bbuild[=:]\s*[A-Za-z0-9][\w.:-]{3,}")
SUPERSEDED_RX = re.compile(r"\bSUPERSEDED\b")
PROV_RX = re.compile(r"\s*FAIL (\S+?):(\d+) no provenance: (.*)$")
NUM_RX = re.compile(r"\d[\d,]*(?:\.\d+)?")
CITE_RX = re.compile(r"message:[A-Za-z0-9][A-Za-z0-9._:-]{7,199}")
LINK_TARGET_RX = re.compile(r"\]\([^)\s]*\)")
WORD_RX = re.compile(r"[A-Za-z][A-Za-z']+")
MONTHS = {m: i for i, ms in enumerate(
    [("january", "jan"), ("february", "feb"), ("march", "mar"), ("april", "apr"), ("may",),
     ("june", "jun"), ("july", "jul"), ("august", "aug"), ("september", "sep", "sept"),
     ("october", "oct"), ("november", "nov"), ("december", "dec")], 1) for m in ms}
SNAP_NAME_RX = re.compile(r"^(\d{8}T\d{6}Z)(?:-([a-z0-9-]{1,32}))?$")


class GuardError(Exception):
    pass


# === config ===

def load_config(argv):
    if "--config" not in argv:
        raise GuardError("no --config given; pass --config with an absolute path")
    i = argv.index("--config")
    if i + 1 >= len(argv):
        raise GuardError("--config needs a path")
    path = Path(argv[i + 1])
    if not path.is_absolute() or not path.is_file():
        raise GuardError("config must be an existing file given by absolute path")
    try:
        raw = json.loads(path.read_text())
        if not isinstance(raw, dict):
            raise TypeError("config is not an object")
        if "decision14_config" in raw:
            if any(k in raw for k in ("memory_dir", "checks_dir", "ref_salt")):
                raise GuardError("give decision14_config or memory_dir/checks_dir/ref_salt, not both")
            d14 = json.loads(Path(raw["decision14_config"]).read_text())
            src = "decision14 config"
        else:
            d14, src = raw, "config"
    except (OSError, ValueError, KeyError, TypeError) as ex:
        raise GuardError(f"config or decision14 config unreadable ({type(ex).__name__})")
    cfg = {"keep_hours": 72, "window_hours": 48, "min_overlap": 0.6, "check_timeout_s": 600,
           "merge_different_stamps": False, "merge_overlap": 0.75}
    cfg.update({k: v for k, v in raw.items() if k not in ("memory_dir", "checks_dir", "ref_salt")})
    for k in ("memory_dir", "checks_dir"):
        if not isinstance(d14.get(k), str):
            raise GuardError(f"{src} key {k} missing")
        if not Path(d14[k]).is_absolute():
            raise GuardError(f"{src} key {k} must be an absolute path")
        cfg[k] = Path(d14[k]).resolve()
        if not cfg[k].is_dir():
            raise GuardError(f"{k} is not a directory")
    salt = d14.get("ref_salt")
    if not isinstance(salt, str) or len(salt) < 16 or salt == "CHANGE-ME":
        raise GuardError(f"ref_salt in the {src} is missing, short or the example value")
    cfg["ref_salt"] = salt
    for k in ("snap_dir", "log_dir"):
        if not isinstance(cfg.get(k), str) or not Path(cfg[k]).is_absolute():
            raise GuardError(f"config key {k} must be an absolute path")
        cfg[k] = Path(cfg[k])
        cfg[k].mkdir(parents=True, exist_ok=True)
        try:
            cfg[k].resolve().relative_to(cfg["memory_dir"])
            raise GuardError(f"{k} must be outside memory_dir")
        except ValueError:
            pass
    g = cfg.get("topic_globs")
    if not isinstance(g, list) or not g or not all(isinstance(x, str) and x and not x.startswith("/") and ".." not in x
                                                    for x in g):
        raise GuardError("topic_globs must be a non-empty list of relative globs")
    for k in ("keep_hours", "window_hours"):
        if not isinstance(cfg[k], (int, float)) or cfg[k] <= 0:
            raise GuardError(f"{k} must be a positive number")
    if not isinstance(cfg["min_overlap"], (int, float)) or not 0.5 <= cfg["min_overlap"] <= 1:
        raise GuardError("min_overlap must be between 0.5 and 1")
    if not isinstance(cfg["merge_different_stamps"], bool):
        raise GuardError("merge_different_stamps must be true or false")
    if not isinstance(cfg["merge_overlap"], (int, float)) or not cfg["min_overlap"] <= cfg["merge_overlap"] <= 1:
        raise GuardError("merge_overlap must be between min_overlap and 1")
    if cfg["window_hours"] > cfg["keep_hours"]:
        raise GuardError("window_hours cannot be longer than keep_hours")
    return cfg


def ref(cfg, rel, line=None):
    r = "page:" + hmac.new(cfg["ref_salt"].encode(), rel.encode(), hashlib.sha256).hexdigest()[:12]
    return f"{r}:{line}" if line is not None else r


def topic_files(cfg):
    mem = cfg["memory_dir"]
    out = {}
    for g in cfg["topic_globs"]:
        for p in sorted(mem.glob(g)):
            if p.is_symlink() or not p.is_file() or p.suffix != ".md":
                continue
            rp = p.resolve()
            try:
                rel = str(rp.relative_to(mem))
            except ValueError:
                continue
            out[rel] = rp
    return out


def sha(b):
    return hashlib.sha256(b).hexdigest()


def now_utc():
    return datetime.now(timezone.utc).replace(microsecond=0)


# === line rules ===

def stamped(line):
    return bool(SUPERSEDED_RX.search(line) or BUILD_RX.search(line) or valid_dates(line))


def valid_dates(line):
    out = []
    for m in DATE_RX.finditer(line):
        try:
            out.append(date(int(m[1]), int(m[2]), int(m[3])))
        except ValueError:
            continue
    return out


def stamp_token(line):
    """The stamp that made check_provenance pass this line: its single build
    mark, else its newest valid ISO date. None if there is no single one."""
    builds = {re.sub(r"\s+", "", b) for b in BUILD_RX.findall(line)}
    if len(builds) == 1:
        return builds.pop()
    if len(builds) > 1:
        return None
    ds = valid_dates(line)
    return max(ds).isoformat() if ds else None


def _clean(line):
    t = LINK_TARGET_RX.sub("] ", CITE_RX.sub(" ", line))
    return t


def numbers(line):
    t = DATE_RX.sub(" ", _clean(line))
    t = BUILD_RX.sub(" ", t)
    return {n.replace(",", "").rstrip("0").rstrip(".") if "." in n else n.replace(",", "").lstrip("0") or "0"
            for n in NUM_RX.findall(t)}


def date_parts(line):
    parts = set()
    for d in valid_dates(line):
        parts |= {str(d.year), str(d.month), str(d.day)}
    return parts


def words(line):
    return {w.lower() for w in WORD_RX.findall(_clean(line)) if len(w) >= 3}


def capitalized(line):
    """Capitalized words that are not the first word of a sentence."""
    out = []
    t = _clean(line).strip()
    t = re.sub(r"^[-*+]\s+|^\d+[.)]\s+", "", t)
    sentence_start = True
    for m in re.finditer(r"[A-Za-z][A-Za-z']*|[.!?:;]", t):
        tok = m.group(0)
        if tok in ".!?:;":
            sentence_start = True
            continue
        if tok[0].isupper() and not sentence_start:
            out.append(tok)
        sentence_start = False
    return out


def overlap(new, old):
    nw = words(new)
    return len(nw & words(old)) / len(nw) if nw else 0.0


def merged_token(toks):
    """All candidates' stamps, oldest date first, then build marks."""
    ds = sorted(t for t in toks if not t.startswith("build"))
    bs = sorted(t for t in toks if t.startswith("build"))
    return "; ".join(ds + bs)


def matches(new, old, min_overlap):
    """True if new is a rewrite of old under the four rules."""
    if not numbers(new) <= (numbers(old) | date_parts(old)):
        return False
    if not {d.isoformat() for d in valid_dates(new)} <= {d.isoformat() for d in valid_dates(old)}:
        return False
    nw = words(new)
    if not nw or len(nw & words(old)) / len(nw) < min_overlap:
        return False
    if {w for w in nw if len(w) >= 4} - words(old):
        return False  # rule 5 (v1.2): a new word of four or more letters is a new statement
    ow = {w.lower() for w in WORD_RX.findall(_clean(old))}
    old_months = {d.month for d in valid_dates(old)}
    for c in capitalized(new):
        lc = c.lower()
        if lc in ow:
            continue
        if lc in MONTHS and MONTHS[lc] in old_months:
            continue
        return False
    return True


# === snapshots ===

def list_snaps(cfg):
    out = []
    for d in cfg["snap_dir"].iterdir():
        m = SNAP_NAME_RX.match(d.name)
        if d.is_symlink() or not (d.is_dir() and m and (d / "manifest.json").is_file()):
            continue
        t = datetime.strptime(m[1], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        out.append((t, d))
    return sorted(out)


def read_snap(d):
    man = json.loads((d / "manifest.json").read_text())
    files = {}
    for rel, meta in man.get("files", {}).items():
        p = d / "files" / rel
        b = p.read_bytes()
        if sha(b) != meta.get("sha256"):
            raise GuardError(f"snapshot {d.name} is damaged (a file's hash does not match its manifest)")
        files[rel] = b.decode(errors="replace")
    return man, files


def write_snap(cfg, files, when, label=None):
    name = when.strftime("%Y%m%dT%H%M%SZ") + (f"-{label}" if label else "")
    d = cfg["snap_dir"] / name
    if d.exists():
        raise GuardError(f"snapshot {name} exists already")
    tmp = Path(tempfile.mkdtemp(dir=cfg["snap_dir"], prefix=".tmp-"))
    man = {"version": VERSION, "created": when.isoformat(), "label": label, "files": {}}
    for rel, b in files.items():
        p = tmp / "files" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
        man["files"][rel] = {"sha256": sha(b), "size": len(b)}
    (tmp / "manifest.json").write_text(json.dumps(man, indent=1, sort_keys=True))
    os.replace(tmp, d)
    return d


def prune(cfg, keep_after):
    n = 0
    for t, d in list_snaps(cfg):
        if t < keep_after:
            shutil.rmtree(d)
            n += 1
    return n


def change_report(cfg, prev_files, cur_files, prev_name):
    changed = added = removed = stamped_removed = 0
    for rel in sorted(set(prev_files) | set(cur_files)):
        a = prev_files.get(rel, "").splitlines()
        b = cur_files.get(rel, "").splitlines()
        if a == b:
            continue
        changed += 1
        sa, sb = set(x.strip() for x in a), set(x.strip() for x in b)
        added += sum(1 for x in b if x.strip() and x.strip() not in sa)
        gone = [x for x in a if x.strip() and x.strip() not in sb]
        removed += len(gone)
        stamped_removed += sum(1 for x in gone if stamped(x) and not SUPERSEDED_RX.search(x))
    print(f"since snapshot {prev_name}: {changed} topic file(s) changed, {added} line(s) added, "
          f"{removed} removed, {stamped_removed} stamped line(s) removed")
    return changed


def cmd_snapshot(cfg, argv, label=None, quiet_detect=False):
    if "--label" in argv:
        i = argv.index("--label")
        label = argv[i + 1] if i + 1 < len(argv) else None
        if not label or not re.fullmatch(r"[a-z0-9-]{1,32}", label):
            raise GuardError("--label must be 1-32 of a-z, 0-9 and -")
    files = {rel: p.read_bytes() for rel, p in topic_files(cfg).items()}
    snaps = list_snaps(cfg)
    when = now_utc()
    if snaps and snaps[-1][0] >= when:
        when = snaps[-1][0] + timedelta(seconds=1)
    d = write_snap(cfg, files, when, label)
    print(f"{VERSION}")
    print(f"snapshot {d.name}: {len(files)} topic file(s), {sum(len(b) for b in files.values())} bytes")
    if snaps:
        _, prev = read_snap(snaps[-1][1])
        n = change_report(cfg, prev, {k: v.decode(errors='replace') for k, v in files.items()}, snaps[-1][1].name)
        if n and not quiet_detect:
            print(f"PLATFORM WRITE DETECTED: {n} topic file(s) changed since the last snapshot "
                  "and anchor_guard did not write them")
    else:
        print("first snapshot: nothing to compare")
    pruned = prune(cfg, when - timedelta(hours=cfg["keep_hours"]))
    print(f"pruned {pruned} snapshot(s) older than {cfg['keep_hours']} hours")
    return 0


def cmd_seed(cfg, argv):
    if "--at" not in argv:
        raise GuardError("seed needs --at YYYY-MM-DDTHH:MM:SSZ")
    at = argv[argv.index("--at") + 1] if argv.index("--at") + 1 < len(argv) else ""
    try:
        when = datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        raise GuardError("--at must be YYYY-MM-DDTHH:MM:SSZ (UTC)")
    files = {}
    for i, a in enumerate(argv):
        if a == "--file" and i + 1 < len(argv):
            src, _, rel = argv[i + 1].partition("=")
            if not src or not rel or rel.startswith("/") or ".." in rel or not rel.endswith(".md"):
                raise GuardError("--file needs SRC=RELPATH with a relative .md path")
            files[rel] = Path(src).read_bytes()
    if not files:
        raise GuardError("seed needs at least one --file SRC=RELPATH")
    d = write_snap(cfg, files, when, "seed")
    print(f"{VERSION}")
    print(f"seeded snapshot {d.name}: {len(files)} file(s); sha256 " +
          ", ".join(f"{ref(cfg, r)}={sha(b)[:16]}" for r, b in sorted(files.items())))
    return 0


# === carry ===

def run_prov(cfg, paths):
    if not paths:
        return []
    try:
        r = subprocess.run([sys.executable, "-I", str(cfg["checks_dir"] / "check_provenance.py"), *map(str, paths)],
                           capture_output=True, text=True, timeout=cfg["check_timeout_s"])
    except subprocess.TimeoutExpired:
        raise GuardError("check_provenance timed out")
    if r.stderr.strip() or r.returncode not in (0, 1):
        raise GuardError(f"check_provenance exited {r.returncode}"
                         + (f" with {len(r.stderr.encode())} bytes on stderr" if r.stderr.strip() else ""))
    out = []
    for ln in r.stdout.splitlines():
        m = PROV_RX.match(ln)
        if m:
            out.append((Path(m[1]).resolve(), int(m[2])))
    if r.returncode == 1 and not out and "STALE" not in r.stdout:
        raise GuardError("check_provenance failed but printed no line this tool can read")
    return out


def cas_write(path, old_hash, new_bytes):
    """Write new_bytes over path only if path still hashes to old_hash.
    Returns True on success, False if the file changed underneath."""
    if sha(path.read_bytes()) != old_hash:
        return False
    mode = path.stat().st_mode
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".anchor_guard-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(new_bytes)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode & 0o7777)
        if sha(path.read_bytes()) != old_hash:
            os.unlink(tmp)
            return False
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    return sha(path.read_bytes()) == sha(new_bytes)


def gather(cfg):
    """Current topic files, flagged lines, window snapshots and the old-line pool."""
    cur = topic_files(cfg)
    by_path = {p: rel for rel, p in cur.items()}
    flagged = [(by_path[p], n) for p, n in run_prov(cfg, list(cur.values())) if p in by_path]
    now = now_utc()
    snaps = [(t, d) for t, d in list_snaps(cfg) if t >= now - timedelta(hours=cfg["window_hours"])]
    g = {"cur": cur, "by_path": by_path, "flagged": flagged, "snaps": snaps}
    if not snaps:
        return g
    cur_text = {rel: p.read_bytes() for rel, p in cur.items()}
    cur_lines = {rel: b.decode(errors="replace").splitlines() for rel, b in cur_text.items()}
    present = {x.strip() for ls in cur_lines.values() for x in ls}
    _, base = read_snap(snaps[0][1])
    base_lines = {x.strip() for t in base.values() for x in t.splitlines()}
    pool = []   # (snapshot name, relative path, old line)
    seen = set()
    for _, d in snaps:
        _, files = read_snap(d)
        for rel, t in files.items():
            for x in t.splitlines():
                s = x.strip()
                if s and s not in seen and s not in present and stamped(s) and not SUPERSEDED_RX.search(s):
                    seen.add(s)
                    pool.append((d.name, rel, s))
    g.update(cur_text=cur_text, cur_lines=cur_lines, base_lines=base_lines, pool=pool)
    return g


def classify(cfg, g, rel, n):
    """(verdict, hits, token) for one flagged line under the carry rules."""
    line = g["cur_lines"][rel][n - 1] if 0 < n <= len(g["cur_lines"][rel]) else ""
    if line.strip() in g["base_lines"]:
        return "OLD", [], None
    hits = [(name, orel, o) for name, orel, o in g["pool"] if matches(line, o, cfg["min_overlap"])]
    toks = {stamp_token(o) for _, _, o in hits}
    if not hits:
        return "NO MATCH", hits, None
    if None in toks:
        return "AMBIGUOUS", hits, None
    if len(toks) == 1:
        return "CARRY", hits, next(iter(toks))
    if (cfg["merge_different_stamps"] and 2 <= len(hits) <= 3
            and all(overlap(line, o) >= cfg["merge_overlap"] for _, _, o in hits)):
        return "MERGED", hits, merged_token(toks)
    return "AMBIGUOUS", hits, None


def cmd_carry(cfg, argv):
    apply = "--apply" in argv
    print(f"{VERSION} carry ({'APPLY' if apply else 'dry run, nothing written'})")
    g = gather(cfg)
    cur, by_path, flagged, snaps = g["cur"], g["by_path"], g["flagged"], g["snaps"]
    if not snaps:
        print("no snapshot inside the window: nothing to carry from")
        print(f"flagged lines in topic files: {len(flagged)}; carried 0")
        print("RESULT: FAIL" if flagged else "RESULT: PASS")
        return 1 if flagged else 0
    cur_text, pool = g["cur_text"], g["pool"]
    print(f"window: {len(snaps)} snapshot(s), oldest {snaps[0][1].name}; candidate stamped lines gone from the "
          f"topic files: {len(pool)}")
    plan, counts = {}, {"CARRY": 0, "MERGED": 0, "AMBIGUOUS": 0, "NO MATCH": 0, "OLD": 0}
    for rel, n in flagged:
        r = ref(cfg, rel, n)
        verdict, hits, tok = classify(cfg, g, rel, n)
        counts[verdict] += 1
        if verdict == "OLD":
            print(f"  OLD {r} (was already there at the start of the window; not carried)")
        elif verdict == "NO MATCH":
            print(f"  NO MATCH {r}")
        elif verdict == "AMBIGUOUS":
            nt = len({stamp_token(o) for _, _, o in hits})
            print(f"  AMBIGUOUS {r} ({len(hits)} matches, {nt} different stamps)")
        elif verdict == "MERGED":
            print(f"  MERGED {r} ({len(hits)} matches, {len(tok.split('; '))} different stamps, all kept)")
            plan.setdefault(rel, []).append((n, tok, ",".join(sorted({h[0] for h in hits})), len(hits)))
        else:
            kind = "build mark" if tok.startswith("build") else "date"
            print(f"  CARRY {r} ({len(hits)} match{'es' if len(hits) != 1 else ''}, stamp is a {kind}, "
                  f"from snapshot {hits[0][0]})")
            plan.setdefault(rel, []).append((n, tok, hits[0][0], len(hits)))
    print("counts: " + ", ".join(f"{k}={v}" for k, v in counts.items()))
    print(f"CARRIED, unreviewed: {counts['CARRY'] + counts['MERGED']} (a carried stamp was re-read by nobody; "
          f"it says the old line was stamped, not that the new line is true)")
    skipped = 0
    if apply and plan:
        log = cfg["log_dir"] / "carry-log.jsonl"
        for rel, items in sorted(plan.items()):
            b = cur_text[rel]
            lines = b.decode().split("\n")
            for n, tok, _, _ in items:
                lines[n - 1] = lines[n - 1].rstrip() + f" [carried {tok}]"
            ok = cas_write(cur[rel], sha(b), "\n".join(lines).encode())
            if not ok:
                skipped += len(items)
                print(f"  SKIPPED {ref(cfg, rel)}: the file changed while this run read it; nothing written there")
                continue
            with log.open("a") as f:
                for n, tok, snap, k in items:
                    f.write(json.dumps({"time": now_utc().isoformat(), "ref": ref(cfg, rel, n), "stamp": tok,
                                        "from_snapshot": snap, "matches": k}) + "\n")
        after = run_prov(cfg, list(cur.values()))
        left = sum(1 for p, n in after if p in by_path and (by_path[p], n) in
                   {(rel, n) for rel, items in plan.items() for n, *_ in items})
        print(f"applied: {counts['CARRY'] + counts['MERGED'] - skipped} carried, {skipped} skipped; carried lines still flagged "
              f"after the run: {left}")
        if left:
            raise GuardError("a carried line is still flagged by check_provenance; stop and look")
        cmd_snapshot(cfg, [], label="after-carry", quiet_detect=True)
    not_done = (counts["AMBIGUOUS"] + counts["NO MATCH"] + counts["OLD"] + skipped
                + (0 if apply else counts["CARRY"] + counts["MERGED"]))
    print(f"RESULT: {'PASS' if not not_done else 'FAIL'} ({not_done} flagged line(s) in topic files not carried)")
    return 0 if not not_done else 1


def cmd_explain(cfg, argv):
    i = argv.index("explain")
    want = argv[i + 1] if i + 1 < len(argv) else ""
    if not re.fullmatch(r"page:[0-9a-f]{12}:\d+", want):
        raise GuardError("explain needs a ref: page, a colon, 12 hex digits, a colon, a line number")
    print(f"{VERSION} explain")
    g = gather(cfg)
    hit = [(rel, n) for rel, n in g["flagged"] if ref(cfg, rel, n) == want]
    if not hit:
        raise GuardError("not a flagged line in the topic files in this run")
    rel, n = hit[0]
    if not g["snaps"]:
        print(f"EXPLAIN {want}: no snapshot inside the window")
        return 1
    line = g["cur_lines"][rel][n - 1]
    verdict, hits, tok = classify(cfg, g, rel, n)
    print(f"EXPLAIN {want}: {verdict} (merge_different_stamps={'on' if cfg['merge_different_stamps'] else 'off'}, "
          f"merge_overlap {cfg['merge_overlap']}, min_overlap {cfg['min_overlap']})")
    print(f"  line has {len(numbers(line))} number(s), {len(valid_dates(line))} ISO date(s), "
          f"{len(words(line))} word(s) of 3+ letters; window has {len(g['snaps'])} snapshot(s), "
          f"{len(g['pool'])} candidate old line(s)")
    if verdict == "OLD":
        print("  the line was already there at the start of the window")
    dates = []
    for k, (name, orel, o) in enumerate(hits, 1):
        t = stamp_token(o)
        kind = "none (several build marks)" if t is None else ("build mark" if t.startswith("build") else "date")
        if t and not t.startswith("build"):
            dates.append((k, date.fromisoformat(t)))
        extra = len(numbers(o) - numbers(line))
        print(f"  candidate {k}: snapshot {name}, file {ref(cfg, orel)}"
              f"{' (same file as the line)' if orel == rel else ' (another file)'}; stamp: {kind}; "
              f"word overlap {overlap(line, o):.2f}; numbers: "
              f"{'same as the line' if extra == 0 else f'the old line has {extra} more'}; "
              f"{len(valid_dates(o))} ISO date(s) on the old line")
    if len(dates) >= 2:
        dates.sort(key=lambda x: x[1])
        span = (dates[-1][1] - dates[0][1]).days
        print(f"  stamp dates: candidate {dates[-1][0]} is newest, {span} day(s) after candidate {dates[0][0]}")
    if hits:
        print(f"  candidates from one snapshot: {'yes' if len({h[0] for h in hits}) == 1 else 'no'}; "
              f"from one file: {'yes' if len({h[1] for h in hits}) == 1 else 'no'}")
    if verdict == "AMBIGUOUS" and hits:
        why = []
        if any(stamp_token(o) is None for _, _, o in hits):
            why.append("a candidate has more than one build mark")
        if not 2 <= len(hits) <= 3:
            why.append(f"{len(hits)} candidates (merge takes 2 or 3)")
        low = sum(1 for _, _, o in hits if overlap(line, o) < cfg["merge_overlap"])
        if low:
            why.append(f"{low} candidate(s) under merge_overlap")
        if not cfg["merge_different_stamps"]:
            why.append("merge_different_stamps is off")
        print("  not merged because: " + "; ".join(why))
    return 0 if verdict in ("CARRY", "MERGED") else 1


def entry(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        cfg = load_config(argv)
        lock = open(cfg["snap_dir"] / ".lock", "w")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise GuardError("another anchor_guard run holds the lock")
        cmds = [a for a in argv if a in ("snapshot", "carry", "seed", "explain")]
        if len(cmds) != 1:
            raise GuardError("give exactly one of snapshot, carry, seed, explain")
        return {"snapshot": cmd_snapshot, "carry": cmd_carry, "seed": cmd_seed,
                "explain": cmd_explain}[cmds[0]](cfg, argv)
    except GuardError as ex:
        print(f"GUARD FAIL: {ex}")
        print("RESULT: FAIL")
        return 2
    except Exception as ex:  # fail loud, never leak text
        print(f"GUARD ERROR: anchor_guard crashed ({type(ex).__name__})")
        print("RESULT: FAIL")
        return 2


LIMITATIONS = ("LIMITATIONS: puts back a stamp only when an old stamped line matches on numbers, dates, "
               "words and names; cannot tell whether that old stamp is still true, and cannot stop a platform job "
               "from rewriting the file again.")


def main():
    rc = entry()
    print(LIMITATIONS)
    return rc


if __name__ == "__main__":
    sys.exit(main())
