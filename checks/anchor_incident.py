#!/usr/bin/env python3
"""anchor_incident (v1.4.0 closed beta, plan amendment 8, 2026-12-17): when an
Anchor check fails, crashes or refuses, write a structured incident report at
that moment, before any retry or repair, and keep it in a local queue. A report
that passes the scrub can be filed as a GitHub issue on the public repository,
by you, after your user says yes; this script never files anything itself.

Usage:
  anchor_incident.py new   <tree> --denylist <config.json> --stage <name> --output <file>
                           [--verdicts <file>] [--memory <folder> --artifact <path> ...]
  anchor_incident.py list  <tree> --denylist <config.json>
  anchor_incident.py offer <tree> --denylist <config.json> --id <incident id>
  anchor_incident.py decline <tree> --denylist <config.json> --id <incident id>
  anchor_incident.py filed <tree> --denylist <config.json> --id <incident id> --issue-url <url>
  anchor_incident.py scrub <tree> --denylist <config.json> --body <file>
  anchor_incident.py verify-body <tree> --body <file>

<tree> is your installed Anchor. The queue is the folder incidents/ beside your
denylist config, the private folder that also holds the update check's files;
it is never inside the tree, so the tree stays exactly what was shipped.

new      reads the failing output you saved to a file (verbatim, as the check printed it), the
         verdict lines (taken from that output when --verdicts is not given) and, for each
         --artifact, that file's size, line count and sha256. It writes incidents/<id>/report.json
         (the full local record, verbatim) and, when the scrub passes, incidents/<id>/body.md (the
         issue body, built from the shipped template). Exit 0: written and fileable. Exit 3:
         written and kept local only (the scrub failed). Exit 1: nothing could be written.
offer    runs the scrub and the template check on the body again, prints the body and the exact
         command that files it, and asks you to show both to your user. Exit 1 if either fails:
         that incident is never filed, in whole or in part.
decline  records that your user said no. The incident stays queued, unfiled.
filed    records the issue's address once the command has created it.
list     one line per incident and its state; the same count anchor_status prints.

What a report holds: the Anchor version and build, the stage, the failing output, the verdict
lines, counts, refs and hashes of the artifacts (never their contents), the operating system,
the Python version and the UTC time. In the fileable body, every file path outside the shipped
tree, every fact key and every quoted string in the output becomes a hashed ref (f:, k:, q:, p:
and 12 hex digits); the local report keeps the output exactly as printed.

The scrub is mechanical and fails closed. A body passes only if (1) no denylist entry from your
config appears in it, (2) it holds no e-mail address, no absolute path, no digit run of 8 or more
and no long token that is not a hash, and (3) every word in it is a word Anchor's own check
scripts or the issue template use. Anything else, a person's name or a line of memory text
included, fails the body and keeps the incident local.
"""
import ast, hashlib, hmac, json, os, platform, re, secrets, sys
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True

REPO = "wexxwuther/anchor-muse-memory"
TEMPLATE_REL = ".github/ISSUE_TEMPLATE/anchor-incident.md"
QUEUE = "incidents"
MULTI = ("output", "verdicts", "artifacts")
FIELDS = ("version", "build", "stage", "output", "verdicts", "artifacts", "os", "python", "utc")
ISSUE_URL = re.compile(r"^https://github\.com/" + re.escape(REPO) + r"/issues/[1-9]\d{0,6}$")
ID_RE = re.compile(r"^\d{8}T\d{6}Z-[0-9a-f]{8}$")
STAGE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._-]{0,60}$")
VERDICT_RE = re.compile(r"\b(PASS|FAIL|FAILED|FLAG|WARN|WARNING|NOT RUN|UNREACHABLE|REFUSED|REFUSES|ERROR|"
                        r"COULD NOT RUN|Traceback)\b")
# Words the scrub accepts without question beyond the code's own vocabulary: operating system names.
EXTRA_WORDS = {"linux", "darwin", "windows", "macos", "freebsd", "openbsd", "netbsd", "cygwin", "msys"}
LIMITS = ("LIMITATIONS: the scrub accepts only Anchor's own words, refs and hashes, so a report about an "
          "unusual failure may be kept local only; that is the design, not a fault. It cannot tell whether a "
          "word Anchor itself uses was, in your output, part of a memory line; the refs and quoting rules "
          "carry that. Filing is a public GitHub issue posted under your user's own account.")


_SALT = [b""]


def h12(text):
    """A keyed hash: the same ref gives the same 12 hex digits on this install, and nobody without the
    install's own salt (incidents/.salt, never filed) can test a guess against it."""
    return hmac.new(_SALT[0], text.encode("utf-8", "surrogateescape"), hashlib.sha256).hexdigest()[:12]


def load_salt(denylist):
    q = queue_dir(denylist)
    q.mkdir(parents=True, exist_ok=True)
    f = q / ".salt"
    if not f.is_file():
        f.write_text(secrets.token_hex(32) + "\n")
    _SALT[0] = bytes.fromhex(f.read_text().strip())


def anchor_version(tree):
    readme = Path(tree) / "README.md"
    m = re.search(r"^Version:\s*(\d+\.\d+\.\d+(?:-beta\.[1-9]\d*)?)\s*$",
                  readme.read_text(errors="ignore"), re.M) if readme.is_file() else None
    return m.group(1) if m else None


def build_id(tree):
    f = Path(tree) / "BUILD"
    if not f.is_file():
        return None
    t = f.read_text(errors="ignore").strip()
    return t if re.fullmatch(r"[0-9A-Za-z.+-]{1,80}", t) else None


def queue_dir(denylist):
    return Path(denylist).resolve().parent / QUEUE


def inside(child, parent):
    try:
        Path(child).resolve().relative_to(Path(parent).resolve())
        return True
    except ValueError:
        return False


def tree_files(tree):
    """Relative paths of the shipped tree's own files; these stay readable in a body."""
    out = set()
    for root, dirs, files in os.walk(tree):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for f in files:
            rel = os.path.relpath(os.path.join(root, f), tree).replace(os.sep, "/")
            out.add(rel)
            if rel.startswith("checks/") and rel.count("/") == 1:
                out.add(rel.split("/", 1)[1])
    return out


def vocabulary(tree):
    """Every word in the string constants and names of Anchor's own check scripts (their messages, codes and
    verdicts; docstrings and comments are left out, since they quote sample folders), plus the issue
    template, lower case. The self-test (it seeds sample names on purpose) and the samples are not read."""
    words = set(EXTRA_WORDS)
    texts = []
    for p in sorted((Path(tree) / "checks").glob("*.py")):
        if p.name == "self_test.py":
            continue
        try:
            mod = ast.parse(p.read_text(errors="ignore"))
        except SyntaxError:
            continue
        docs = set()
        for node in ast.walk(mod):
            if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
                first = node.body[0]
                if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                    docs.add(id(first.value))
        for node in ast.walk(mod):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
                texts.append(node.value)
            elif isinstance(node, ast.Name):
                texts.append(node.id)
    tpl = Path(tree) / TEMPLATE_REL
    if tpl.is_file():
        texts.append(tpl.read_text(errors="ignore"))
    for t in texts:
        for w in re.findall(r"[A-Za-z]+", t):
            words.add(w.lower())
    return words


# ---- redaction for the fileable body ----

PATHISH = re.compile(r"(?<![\w:/.-])((?:[A-Za-z]:\\|~/|/)?[\w.-]+(?:[/\\][\w.-]+)*\.[A-Za-z][A-Za-z0-9]{0,4})(:\d+)?(?![\w/])")
ABSPATH = re.compile(r"(?<![\w])(?:[A-Za-z]:\\[^\s]*|~/[^\s]*|/(?:[\w.-]+/)*[\w.-]+/?)")
FACTKEY = re.compile(r"\bfact:[^\s,;)]+")
QUOTED = re.compile(r"\"[^\"\n]*\"|'[^'\n]*'|`[^`\n]*`|\u201c[^\u201d\n]*\u201d|\u2018[^\u2019\n]*\u2019")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


# The file names Anchor itself gives the parts of a memory folder (its checks look for them by name). Bare, with no folder in
# front, they name a role every install has, not anything of the user's, so they stay readable.
ROLE_NAMES = {"NOW.md", "MEMORY.md", "SKILL.md", "IMPROVEMENTS.md", "FIRST-CHECK-IN.md", "REMEDIATION-RECORD.md"}


MEMQUOTE = re.compile(r"(:\s)(-\s.*)$", re.M)
FACTVAL = re.compile(r"\b(is|but)\s+(\S+)(\s+at\s)")


def redact(text, shipped):
    """Hashes the refs that can carry memory content; the shipped tree's own file names stay. A memory line
    that a check quotes after ': - ' (a list item), and a fact's value in 'is X at' or 'but X at', become one
    keyed hash each."""
    text = MEMQUOTE.sub(lambda m: m.group(1) + "m:" + h12(m.group(2)), text)
    text = "\n".join(FACTVAL.sub(lambda m: m.group(1) + " v:" + h12(m.group(2)) + m.group(3), ln)
                     if "fact:" in ln else ln for ln in text.split("\n"))
    text = QUOTED.sub(lambda m: "q:" + h12(m.group(0)), text)
    text = FACTKEY.sub(lambda m: "k:" + h12(m.group(0)), text)
    text = EMAIL.sub(lambda m: "e:" + h12(m.group(0)), text)

    def path_sub(m):
        p, line = m.group(1), m.group(2) or ""
        if p.replace("\\", "/") in shipped or p in ROLE_NAMES:
            return m.group(0)
        return ("p:" if p.startswith(("/", "~")) or re.match(r"[A-Za-z]:\\", p) else "f:") + h12(p) + line
    text = PATHISH.sub(path_sub, text)
    text = ABSPATH.sub(lambda m: m.group(0) if m.group(0) == "/" else "p:" + h12(m.group(0)), text)
    return text


# ---- the template ----

def load_template(tree):
    t = (Path(tree) / TEMPLATE_REL).read_text()
    m = re.match(r"---\n(.*?)\n---\n", t, re.S)
    if not m:
        raise ValueError("the issue template has no front matter")
    title = re.search(r'^title:\s*"(.*)"\s*$', m.group(1), re.M)
    if not title:
        raise ValueError("the issue template has no title line")
    body = t[m.end():]
    names = re.findall(r"\{\{(\w+)\}\}", body)
    if tuple(names) != FIELDS:
        raise ValueError("the issue template's fields are not the nine report fields in order")
    return title.group(1), body


def render(template_body, fields):
    out = template_body
    for k in FIELDS:
        out = out.replace("{{" + k + "}}", fields[k], 1)
    return out


def template_regex(template_body):
    parts = re.split(r"\{\{(\w+)\}\}", template_body)
    rx = ""
    for i, part in enumerate(parts):
        if i % 2 == 0:
            rx += re.escape(part)
        else:
            rx += "(?P<%s>.*?)" % part if part in MULTI else "(?P<%s>[^\n]*)" % part
    return re.compile(rx, re.S)


def verify_body(tree, body):
    """(ok, reason). The body must be the template with each field filled: same lines, same order, nothing
    added or dropped, and filling the template with what it holds gives the body back byte for byte."""
    try:
        _title, tb = load_template(tree)
    except (OSError, ValueError) as e:
        return False, f"template unusable: {e}"
    m = template_regex(tb).fullmatch(body)
    if not m:
        return False, "the body does not follow the shipped template line for line"
    fields = m.groupdict()
    for k in FIELDS:
        v = fields[k]
        if k not in MULTI and ("\n" in v or not v.strip()):
            return False, f"field {k} is empty or spans lines"
        if k in MULTI and any(ln.lstrip().startswith("```") for ln in v.split("\n")):
            return False, f"field {k} holds a code fence"
    if render(tb, fields) != body:
        return False, "the body does not rebuild from the template byte for byte"
    return True, "the body matches the shipped template field for field"


# ---- the scrub ----

def load_denylist(path):
    cfg = json.loads(Path(path).read_text())
    if not isinstance(cfg, dict) or not all(isinstance(v, list) for v in cfg.values()):
        raise ValueError("denylist config is not {group: [values]}")
    if any("EXAMPLE-" in str(v) for g in cfg.values() for v in g):
        raise ValueError("denylist config still holds EXAMPLE placeholders")
    return cfg


TOKEN = re.compile(r"[^\s]+")
OK_TOKEN = [
    re.compile(r"^[fkqpemv]:[0-9a-f]{12}(:\d{1,6})?$"),     # hashed refs
    re.compile(r"^(?:[0-9a-f]{12}|[0-9a-f]{40}|[0-9a-f]{64})$"),  # hashes
    re.compile(r"^\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?)?$"),  # dates and UTC times
    re.compile(r"^\d{8}T\d{6}Z-[0-9a-f]{8}$"),                # incident ids
    re.compile(r"^v?\d+\.\d+\.\d+(?:-beta\.[1-9]\d*)?(?:\+[0-9a-f]{12})?$"),  # Anchor versions and builds
    re.compile(r"^\d+(?:\.\d+)+(?:[-+~][A-Za-z0-9]+(?:\.[A-Za-z0-9]+)*)*$"),  # OS and Python release strings
]


GROUPED = re.compile(r"(?<![\w.-])(?:\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}|\d{3}[-. ]\d{2}[-. ]\d{4})(?![\w-]|\.\d)")


def scrub(tree, body, denylist_cfg):
    """Returns a list of (line number, reason); empty means the body passes. Values are never printed."""
    problems = []
    words = vocabulary(tree)
    shipped = tree_files(tree)
    names = [n for n in denylist_cfg.get("names", []) if n]
    ordinary = {n.lower() for n in denylist_cfg.get("names_ordinary_words", [])}
    others = [(g, i, v) for g, vals in denylist_cfg.items() if g not in ("names", "names_ordinary_words")
              for i, v in enumerate(vals) if v]
    in_front = False
    for no, line in enumerate(body.split("\n"), 1):
        for idx, n in enumerate(names):
            for m in re.finditer(r"(?<!\w)" + re.escape(n) + r"(?!\w)", line, re.I):
                if not (n.lower() in ordinary and m.group(0) == m.group(0).lower()):
                    problems.append((no, f"denylist names entry {idx + 1}"))
        for g, i, v in others:
            if v.lower() in line.lower():
                problems.append((no, f"denylist {g} entry {i + 1}"))
        if "\ufffd" in line:
            problems.append((no, "a character that was not UTF-8 text"))
        if GROUPED.search(line):
            problems.append((no, "digits grouped like a phone or ID number"))
        if EMAIL.search(line):
            problems.append((no, "an e-mail address"))
        if re.search(r"\d{8,}", re.sub(r"\b[0-9a-f]{12,64}\b|\d{8}T\d{6}Z", "", line)):
            problems.append((no, "a digit run of 8 or more"))
        for tok in TOKEN.findall(line):
            core = tok.strip(".,;:()[]{}<>|*#=!?\"'`")
            if not core or any(r.match(core) for r in OK_TOKEN):
                continue
            if core.replace("\\", "/") in shipped or re.sub(r":\d+$", "", core) in shipped:
                continue
            if re.match(r"^(?:/|~/|[A-Za-z]:\\)", core):
                problems.append((no, "an absolute path"))
                continue
            if len(core) >= 25 and not re.fullmatch(r"[A-Za-z_]+", core):
                problems.append((no, "a long token that is not a hash"))
                continue
            for w in re.findall(r"[^\W\d_]+", core):
                if w.lower() not in words:
                    problems.append((no, "a word Anchor's own scripts never use"))
                    break
    return problems


# ---- the queue ----

def state_of(d):
    try:
        return json.loads((d / "state.json").read_text())
    except (OSError, ValueError):
        return {"state": "unreadable"}


def set_state(d, st):
    tmp = d / "state.json.tmp"
    tmp.write_text(json.dumps(st, indent=1, sort_keys=True) + "\n")
    os.replace(tmp, d / "state.json")


def incidents(denylist):
    q = queue_dir(denylist)
    if not q.is_dir():
        return []
    return [(d.name, state_of(d)) for d in sorted(q.iterdir()) if d.is_dir() and ID_RE.match(d.name)]


def unfiled_summary(denylist):
    """(unfiled count, of which local only, oldest id) for anchor_status and check_updates."""
    rows = [(i, s) for i, s in incidents(denylist) if s.get("state") != "filed"]
    local = sum(1 for _i, s in rows if s.get("state") == "local only")
    return len(rows), local, (rows[0][0] if rows else None)


def status_line(denylist):
    if not denylist:
        return "incidents: NOT RUN (no --denylist given; the incident queue lives beside it)"
    try:
        n, local, oldest = unfiled_summary(denylist)
    except OSError:
        return "incidents: NOT RUN (the incident queue could not be read)"
    if n == 0:
        return "incidents: none unfiled"
    fileable = n - local
    return (f"incidents: {n} unfiled ({fileable} can be filed, {local} kept local only; oldest {oldest}). "
            f"See 09-FAILURE-LOG.md; anchor_incident.py list names them.")


# ---- commands ----

def arg(args, name, many=False):
    if many:
        return [args[i + 1] for i, a in enumerate(args) if a == name and i + 1 < len(args)]
    return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else None


def cmd_new(tree, denylist, args):
    stage, out_path = arg(args, "--stage"), arg(args, "--output")
    if not stage or not STAGE_RE.match(stage):
        print("anchor_incident: FAIL (--stage must name the stage or pass in letters, digits, spaces, . _ -)")
        return 1
    if not out_path or not Path(out_path).is_file():
        print("anchor_incident: FAIL (--output must name the file holding the failing output)")
        return 1
    if inside(queue_dir(denylist), tree):
        print("anchor_incident: FAIL (the denylist config's folder is inside the tree; keep it private, outside)")
        return 1
    try:
        load_salt(denylist)
    except (OSError, ValueError) as e:
        print(f"anchor_incident: FAIL (could not set up the incident queue: {e.__class__.__name__})")
        return 1
    version, build = anchor_version(tree), build_id(tree)
    if version is None:
        print("anchor_incident: FAIL (no Version: line in the tree's README.md)")
        return 1
    output = Path(out_path).read_text(errors="replace").rstrip("\n")
    vpath = arg(args, "--verdicts")
    if vpath:
        verdicts = Path(vpath).read_text(errors="replace").rstrip("\n").split("\n")
    else:
        verdicts = [ln for ln in output.split("\n") if VERDICT_RE.search(ln)]
    memory = arg(args, "--memory")
    wanted = arg(args, "--artifact", many=True)
    if wanted and not (memory and Path(memory).is_dir()):
        print("anchor_incident: FAIL (--artifact needs --memory <your memory folder>; artifacts are files inside it)")
        return 1
    for a in wanted:
        if not inside(Path(memory) / a, memory):
            print("anchor_incident: FAIL (an --artifact is outside the --memory folder; name files inside it)")
            return 1
    arts = []
    for a in wanted:
        p = Path(memory) / a
        rel = os.path.relpath(p, memory).replace(os.sep, "/")
        if p.is_file():
            data = p.read_bytes()
            arts.append({"ref": "f:" + h12(rel), "bytes": len(data), "lines": data.count(b"\n"),
                         "sha256": hashlib.sha256(data).hexdigest()})
        else:
            arts.append({"ref": "f:" + h12(rel), "missing": True})
    now = datetime.now(timezone.utc)
    utc = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    report = {"schema": "anchor-incident/1", "version": version, "build": build or "none", "stage": stage,
              "output_verbatim": output, "verdicts": verdicts, "artifacts": arts,
              "artifact_count": len(arts), "os": f"{platform.system()} {platform.release()}".strip(),
              "python": platform.python_version(), "utc": utc}
    iid = now.strftime("%Y%m%dT%H%M%SZ") + "-" + hashlib.sha256(
        json.dumps(report, sort_keys=True).encode("utf-8", "surrogateescape")).hexdigest()[:8]
    report["id"] = iid
    d = queue_dir(denylist) / iid
    try:
        d.mkdir(parents=True, exist_ok=False)
        (d / "report.json").write_text(json.dumps(report, indent=1, sort_keys=True) + "\n")
    except OSError as e:
        print(f"anchor_incident: FAIL (could not write the incident: {e.__class__.__name__})")
        return 1
    shipped = tree_files(tree)
    art_lines = [f"count {len(arts)}"] + [
        (f"{x['ref']} missing" if x.get("missing") else f"{x['ref']} bytes {x['bytes']} lines {x['lines']} sha256 {x['sha256']}")
        for x in arts]
    fields = {"version": version, "build": build or "none", "stage": stage,
              "output": redact(output, shipped) or "(no output)",
              "verdicts": redact("\n".join(verdicts), shipped) or "(no verdict lines)",
              "artifacts": "\n".join(art_lines), "os": report["os"], "python": report["python"], "utc": utc}
    try:
        title_t, tb = load_template(tree)
        body = render(tb, fields)
        title = title_t.replace("{{stage}}", stage).replace("{{version}}", version)
        cfg = load_denylist(denylist)
    except (OSError, ValueError) as e:
        set_state(d, {"state": "local only", "why": f"could not build the body: {e}"})
        print(f"INCIDENT {iid} written to the local queue; it cannot be filed ({e}).")
        return 3
    ok_t, why_t = verify_body(tree, body)
    probs = scrub(tree, body + "\n" + title, cfg)
    if probs or not ok_t:
        set_state(d, {"state": "local only", "why": "scrub failed" if probs else why_t,
                      "scrub": [f"line {n}: {r}" for n, r in probs]})
        print(f"INCIDENT {iid} written to the local queue.")
        print(f"SCRUB: FAIL ({len(probs)} problem(s)); this incident is kept local only and is never filed:")
        for n, r in probs[:20]:
            print(f"  line {n}: {r}")
        if not ok_t:
            print(f"  template: {why_t}")
        print(LIMITS)
        return 3
    (d / "body.md").write_text(body)
    (d / "title.txt").write_text(title + "\n")
    set_state(d, {"state": "queued"})
    print(f"INCIDENT {iid} written to the local queue.")
    print("SCRUB: PASS. Next: anchor_incident.py offer ... --id " + iid + " and ask your user once.")
    print(LIMITS)
    return 0


def find(denylist, iid):
    if not iid or not ID_RE.match(iid):
        return None
    d = queue_dir(denylist) / iid
    return d if d.is_dir() else None


def cmd_offer(tree, denylist, args):
    d = find(denylist, arg(args, "--id"))
    if d is None:
        print("anchor_incident: FAIL (no such incident in the queue)")
        return 1
    st = state_of(d)
    if st.get("state") == "filed":
        print(f"anchor_incident: already filed at {st.get('issue_url')}")
        return 1
    if st.get("state") == "local only" or not (d / "body.md").is_file():
        print("anchor_incident: REFUSED (this incident failed the scrub; it is kept local only and never filed)")
        return 1
    body, title = (d / "body.md").read_text(), (d / "title.txt").read_text().strip()
    ok_t, why_t = verify_body(tree, body)
    try:
        probs = scrub(tree, body + "\n" + title, load_denylist(denylist))
    except (OSError, ValueError) as e:
        print(f"anchor_incident: REFUSED (denylist config unusable: {e})")
        return 1
    if probs or not ok_t:
        set_state(d, {"state": "local only", "why": "scrub failed at offer" if probs else why_t,
                      "scrub": [f"line {n}: {r}" for n, r in probs]})
        print("anchor_incident: REFUSED (the body no longer passes the scrub or the template check; kept local only)")
        return 1
    print("Show your user this issue, exactly, and ask once whether to post it. It is public, under their account.")
    print("TITLE: " + title)
    print("BODY:")
    print(body)
    print("COMMAND (run only after their yes):")
    print(f"gh issue create --repo {REPO} --title \"{title}\" --body-file \"{d / 'body.md'}\"")
    print(f"THEN: anchor_incident.py filed <tree> --denylist <config> --id {d.name} --issue-url <the address gh printed>")
    print(f"ON A NO OR NO ANSWER: anchor_incident.py decline <tree> --denylist <config> --id {d.name}")
    return 0


def cmd_decline(tree, denylist, args):
    d = find(denylist, arg(args, "--id"))
    if d is None:
        print("anchor_incident: FAIL (no such incident in the queue)")
        return 1
    st = state_of(d)
    if st.get("state") == "filed":
        print("anchor_incident: FAIL (already filed)")
        return 1
    if st.get("state") != "local only":
        st = {"state": "declined"}
    st["declined_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    set_state(d, st)
    print(f"incident {d.name}: not filed; it stays in the local queue, and anchor_status keeps counting it.")
    return 0


def cmd_filed(tree, denylist, args):
    d = find(denylist, arg(args, "--id"))
    url = arg(args, "--issue-url") or ""
    if d is None:
        print("anchor_incident: FAIL (no such incident in the queue)")
        return 1
    if not ISSUE_URL.match(url):
        print(f"anchor_incident: FAIL (an issue address on {REPO} looks like https://github.com/{REPO}/issues/<number>)")
        return 1
    if state_of(d).get("state") not in ("queued", "declined"):
        print("anchor_incident: FAIL (only a queued incident that passed the scrub can be filed)")
        return 1
    set_state(d, {"state": "filed", "issue_url": url,
                  "filed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    print(f"incident {d.name}: filed at {url}")
    return 0


def cmd_list(tree, denylist, args):
    rows = incidents(denylist)
    for iid, st in rows:
        print(f"{iid}: {st.get('state', 'unreadable')}" + (f" {st['issue_url']}" if st.get("issue_url") else ""))
    print(status_line(denylist))
    return 0


def main():
    args = sys.argv[1:]
    if len(args) < 2 or args[0] not in ("new", "list", "offer", "decline", "filed", "scrub", "verify-body"):
        print(__doc__.split("\n\n")[1])
        return 2
    cmd, tree = args[0], Path(args[1])
    if not (tree / "README.md").is_file():
        print("anchor_incident: FAIL (the first argument must be your installed Anchor tree)")
        return 1
    if cmd == "verify-body":
        ok, why = verify_body(tree, Path(arg(args, "--body")).read_text())
        print(f"verify-body: {'PASS' if ok else 'FAIL'} ({why})")
        return 0 if ok else 1
    denylist = arg(args, "--denylist")
    if not denylist or not Path(denylist).is_file():
        print("anchor_incident: FAIL (--denylist must name your denylist config; the queue lives beside it)")
        return 1
    if cmd == "scrub":
        body = Path(arg(args, "--body")).read_text()
        try:
            probs = scrub(tree, body, load_denylist(denylist))
        except (OSError, ValueError) as e:
            print(f"scrub: FAIL (denylist config unusable: {e})")
            return 1
        for n, r in probs:
            print(f"  line {n}: {r}")
        print(f"scrub: {'PASS' if not probs else 'FAIL'} ({len(probs)} problem(s))")
        return 0 if not probs else 1
    return {"new": cmd_new, "list": cmd_list, "offer": cmd_offer, "decline": cmd_decline,
            "filed": cmd_filed}[cmd](tree, denylist, args)


if __name__ == "__main__":
    sys.exit(main())
