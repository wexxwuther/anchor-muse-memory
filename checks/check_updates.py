#!/usr/bin/env python3
"""Update check for an installed Anchor: is a newer release tagged on the
public repository? It reports and stops. It never downloads, installs or
changes anything in the tree or your memory folder.

Usage: check_updates.py <tree> --denylist <config.json>

<tree> is your installed Anchor; its README.md "Version: X.Y.Z" line is the
installed version. A closed-beta tree reads "Version: X.Y.Z-beta.N"; a beta
ranks below its release, so v1.4.0 is newer than 1.4.0-beta.1 and 1.4.0-beta.1
is ahead of v1.3.0. The private folder that holds your denylist config also
holds this check's two small files:
  anchor-update.json        your setting, optional: {"update_check": "off"}
                            turns the check off ("on" or no file: on)
  anchor-update-state.json  the last result, written by this check only
anchor_status.py reads the state file and prints one "update check:" line
every run; it never runs this check and never opens a connection.
After its verdict this check also prints one "incidents:" line: failure
reports in the local queue beside your denylist config that are not yet
filed (09-FAILURE-LOG.md). It reads the queue only and never changes the
exit code; filing is always your own step.

This is the one Anchor script that uses the network. It runs your git
program once, as `git ls-remote --tags` against the fixed repository URL
below, with no terminal prompt, without your system or global git config,
from an empty temporary folder, with a 20-second limit. It sends nothing of
yours; the repository host sees your IP address, git's version string and
the time. It contacts the repository at most once a successful check per
UTC day: a second run the same day prints the saved result.

Verdicts and exit codes:
  CURRENT           0  installed equals the newest vX.Y.Z tag, or is ahead of it
  UPDATE AVAILABLE  0  a newer vX.Y.Z tag exists; both versions and the tag are named
  UNREACHABLE       2  no answer, git missing or failing, time limit, or no vX.Y.Z tag listed
  FAIL              1  no installed version stamp, or an unusable setting or folder
  OFF               0  your setting turned the check off; nothing contacted or written
Only tags named exactly vX.Y.Z count (numbers without leading zeros, compared
as numbers, so v1.10.0 is newer than v1.9.0); peeled ^{} lines give a tag's
commit and are not tags themselves; anything else is ignored."""
import json, os, re, shutil, subprocess, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True

REPO_URL = "https://github.com/wexxwuther/anchor-muse-memory.git"
TIMEOUT = 20
STATE_NAME = "anchor-update-state.json"
SETTING_NAME = "anchor-update.json"
# Environment passed to git: only these, if set (so a proxy and its CA bundle
# still work); everything else of yours stays out.
KEEP_ENV = ("PATH", "http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "all_proxy", "ALL_PROXY",
            "no_proxy", "NO_PROXY", "GIT_SSL_CAINFO", "GIT_SSL_CAPATH", "SSL_CERT_FILE", "SSL_CERT_DIR")
NUM = r"(0|[1-9]\d*)"
VERSION_LINE = re.compile(r"^Version:\s*" + NUM + r"\." + NUM + r"\." + NUM + r"(?:-beta\." + r"([1-9]\d*))?\s*$", re.M)
TAG_LINE = re.compile(r"^([0-9a-f]{40}|[0-9a-f]{64})\trefs/tags/v" + NUM + r"\." + NUM + r"\." + NUM + r"(\^\{\})?$")
LIMITS = ("LIMITATIONS: says only whether a newer vX.Y.Z tag exists on the repository; Anchor tags are not "
          "signed, so it cannot prove who made a tag. It reads no changelog and downloads nothing; what changed "
          "is yours to read in the new tree's CHANGELOG once the update passes its checks.")


def installed_version(tree):
    readme = Path(tree) / "README.md"
    if not readme.is_file():
        return None
    m = VERSION_LINE.search(readme.read_text(errors="ignore"))
    if not m:
        return None
    beta = int(m.group(4)) if m.group(4) else None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) + ((beta,) if beta else ())


def rank(version):
    """Sort key: a release (X, Y, Z) ranks above its own betas (X, Y, Z, N)."""
    return tuple(version[:3]) + ((0, version[3]) if len(version) > 3 else (1, 0))


def vstr(version):
    return "%d.%d.%d" % tuple(version[:3]) + ("-beta.%d" % version[3] if len(version) > 3 else "")


def newest_tag(ls_remote_text):
    """Returns (version tuple, tag name, tag object sha, commit sha) for the highest exact vX.Y.Z tag, or None.
    The commit is the peeled ^{} sha for an annotated tag, else the tag's own sha."""
    tags, peeled = {}, {}
    for line in ls_remote_text.splitlines():
        m = TAG_LINE.match(line)
        if not m:
            continue
        ver = (int(m.group(2)), int(m.group(3)), int(m.group(4)))
        (peeled if m.group(5) else tags)[ver] = m.group(1)
    if not tags:
        return None
    best = max(tags)
    return best, "v%d.%d.%d" % best, tags[best], peeled.get(best, tags[best])


def verdict(installed, newest):
    """installed: version tuple; newest: newest_tag() result or None. Returns (verdict, exit code, detail)."""
    inst = vstr(installed)
    if newest is None:
        return "UNREACHABLE", 2, "the repository listed no vX.Y.Z tag"
    ver, tag, _obj, commit = newest
    if rank(installed) == rank(ver):
        return "CURRENT", 0, f"installed {inst}, newest tag {tag}"
    if rank(installed) > rank(ver):
        return "CURRENT", 0, f"installed {inst} is ahead of the newest tag {tag}"
    return "UPDATE AVAILABLE", 0, f"installed {inst}, newest tag {tag} at commit {commit[:12]}"


def ls_remote(git, timeout=TIMEOUT):
    """Runs git ls-remote --tags on REPO_URL, fenced. Returns (ok, stdout or reason)."""
    if git is None:
        return False, "no git program found on PATH"
    work = Path(tempfile.mkdtemp(prefix="anchor-update-"))
    try:
        env = {k: os.environ[k] for k in KEEP_ENV if k in os.environ}
        env.update({"GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                    "HOME": str(work), "GIT_CEILING_DIRECTORIES": str(work.parent), "LC_ALL": "C"})
        cmd = [git, "-c", "credential.helper=", "-c", "protocol.allow=never", "-c", "protocol.https.allow=always",
               "ls-remote", "--tags", "--", REPO_URL]
        try:
            r = subprocess.run(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                               timeout=timeout)
        except subprocess.TimeoutExpired:
            return False, f"no answer within {timeout} seconds"
        except OSError as e:
            return False, f"git could not be started ({type(e).__name__})"
        if r.returncode != 0:
            return False, f"git ls-remote exited {r.returncode}"
        return True, r.stdout
    finally:
        shutil.rmtree(work, ignore_errors=True)


def inside(child, parent):
    try:
        Path(child).resolve().relative_to(Path(parent).resolve())
        return True
    except ValueError:
        return False


def read_setting(folder):
    p = folder / SETTING_NAME
    if not p.exists():
        return "on", None
    try:
        cfg = json.loads(p.read_text())
    except (OSError, ValueError):
        return None, f"{SETTING_NAME} is not valid JSON"
    val = cfg.get("update_check", "on") if isinstance(cfg, dict) else None
    if val not in ("on", "off") or set(cfg) - {"update_check"}:
        return None, f'{SETTING_NAME} must be {{"update_check": "on"}} or {{"update_check": "off"}}'
    return val, None


def read_state(folder):
    p = folder / STATE_NAME
    try:
        s = json.loads(p.read_text())
        return s if isinstance(s, dict) else None
    except (OSError, ValueError):
        return None


def write_state(folder, state):
    tmp = folder / (STATE_NAME + ".tmp")
    tmp.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n")
    os.replace(tmp, folder / STATE_NAME)


def incidents_line(denylist):
    """The unfiled-incident line (beta feedback, 09-FAILURE-LOG.md), shown wherever the update check is.
    Reads the local incident queue beside the denylist config; never files anything, never changes the exit code."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        from anchor_incident import status_line
    except Exception as e:
        return f"incidents: NOT RUN (anchor_incident.py could not be loaded: {e.__class__.__name__})"
    return status_line(denylist)


def main():
    args = sys.argv[1:]
    if not args or "--denylist" not in args or args.index("--denylist") + 1 >= len(args):
        print("check_updates: FAIL (usage: check_updates.py <tree> --denylist <config.json>)")
        return 1
    tree = Path(args[0])
    denylist = args[args.index("--denylist") + 1]
    folder = Path(denylist).resolve().parent
    if not folder.is_dir():
        print("check_updates: FAIL (the folder of the denylist config you named does not exist)")
        return 1
    if inside(folder, tree):
        print("check_updates: FAIL (the denylist config's folder is inside the tree; keep it private, outside)")
        return 1
    setting, why = read_setting(folder)
    if setting is None:
        print(f"check_updates: FAIL ({why})")
        return 1
    if setting == "off":
        print(f"check_updates: OFF (your setting in {SETTING_NAME}); nothing contacted, nothing written")
        print(incidents_line(denylist))
        return 0
    inst = installed_version(tree)
    now = datetime.now(timezone.utc)
    today = now.date().isoformat()
    if inst is None:
        write_state(folder, {"schema": 1, "date": today, "checked_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                             "verdict": "FAIL", "installed": None,
                             "detail": "no Version: X.Y.Z line in the tree's README.md"})
        print("check_updates: FAIL (no Version: X.Y.Z line in the tree's README.md, so the installed version "
              "is unknown; nothing contacted)")
        print(LIMITS)
        return 1
    inst_s = vstr(inst)
    old = read_state(folder)
    if (old and old.get("date") == today and old.get("installed") == inst_s
            and old.get("verdict") in ("CURRENT", "UPDATE AVAILABLE")):
        code = 0
        print(f"check_updates: {old['verdict']} ({old.get('detail', '')}; checked earlier today at "
              f"{old.get('checked_utc', '?')}, not contacted again)")
        print(incidents_line(denylist))
        print(LIMITS)
        return code
    ok, out = ls_remote(shutil.which("git"))
    if ok:
        nt = newest_tag(out)
        v, code, detail = verdict(inst, nt)
    else:
        nt, v, code, detail = None, "UNREACHABLE", 2, out
    state = {"schema": 1, "date": today, "checked_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "verdict": v,
             "installed": inst_s, "detail": detail}
    if nt is not None:
        state.update({"newest_tag": nt[1], "tag_object": nt[2], "commit": nt[3]})
    write_state(folder, state)
    if v == "UPDATE AVAILABLE":
        print(f"check_updates: UPDATE AVAILABLE ({detail}). Nothing was downloaded or installed; "
              f"update only when you choose to, by the update steps.")
    elif v == "UNREACHABLE":
        print(f"check_updates: UNREACHABLE ({detail}). This is a result, not a pass; your other checks are "
              f"unaffected.")
    else:
        print(f"check_updates: {v} ({detail})")
    print(incidents_line(denylist))
    print(LIMITS)
    return code


if __name__ == "__main__":
    sys.exit(main())
