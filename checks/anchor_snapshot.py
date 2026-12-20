#!/usr/bin/env python3
"""anchor_snapshot (v1.4.0 Increment 3 draft, 2026-12-16): Stage 0, the
snapshot every later stage stands on.

Nothing in the remediation runs against a memory folder until a snapshot of
it exists off the folder, has been checked byte for byte, and has been
restored once into a scratch folder that matched it exactly. This script
does those steps and gives later stages one gate to call.

Commands
  take <memory folder> --dest <new folder>
      Copies the whole memory folder (every file, folder, hidden file, .git
      and symbolic link) into <dest>/files and writes
      <dest>/SNAPSHOT-MANIFEST.json. The copy is read back and checked
      against the source, and the source is hashed a second time; if any
      file changed while the copy ran, no manifest is written and it fails.
      <dest> must not exist yet (or be an empty folder) and may not be
      inside the memory folder or the Anchor tree.
  verify <snapshot folder>
      Hashes every file in the snapshot again and compares the whole folder
      with its manifest: a missing, extra or changed file, a changed mode
      or link fails.
  drill <snapshot folder> --scratch <new folder>
      The restore drill. Verifies the snapshot, restores it into <scratch>,
      then reads the restored folder back on its own and compares it with
      the manifest, including the memory hash diagnose uses. On PASS it
      writes <snapshot>/DRILL-RECEIPT.json and prints the three Stage 0
      lines for the remediation record. A snapshot is drilled once; the
      receipt is never overwritten. The scratch folder is left in place.
  restore <snapshot folder> --into <new folder>
      The real restore: the same copy and check as the drill, into a folder
      you name, with no receipt. It never writes into an existing memory
      folder; you swap the folders yourself, so nothing is lost.
  stamp <snapshot folder>
      Prints the Stage 0 record lines again for a drilled snapshot.
  gate --record <remediation record> --memory <memory folder>
      The check every stage after Stage 0 runs first. PASS only if the
      record's Stage 0 cites this snapshot's manifest and drill receipt by
      sha256, says restore_drill: PASS, the receipt is a PASS for exactly
      that manifest, the snapshot is of this memory folder, and the
      snapshot verifies now. Files changed in the memory folder since the
      snapshot are reported by count; they do not fail the gate, but a
      restore would undo them.
  Exit 0 PASS, 1 FAIL, 2 refused or could not run (nothing written).

The manifest (schema "snapshot/1"), JSON, keys sorted:
  schema, tool, source (the memory folder's absolute path), files[]
  {path, sha256, size, mode}, links[] {path, target}, dirs[] (every folder,
  so empty ones come back), file_count, link_count, total_bytes,
  memory_hash (anchor_diagnose's dir_hash of the source, the same value a
  findings list made from this folder carries), content_hash (sha256 over
  every entry above). No timestamps: two snapshots of an unchanged folder
  at the same path are byte-identical.
"""
import hashlib
import json
import os
import stat
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anchor_diagnose import dir_hash  # noqa: E402

SNAPSHOT_VERSION = "anchor_snapshot 0.1 2026-12-16"
SCHEMA = "snapshot/1"
RECEIPT_SCHEMA = "drill/1"
MANIFEST = "SNAPSHOT-MANIFEST.json"
RECEIPT = "DRILL-RECEIPT.json"
ANCHOR_TREE = Path(__file__).resolve().parent.parent
CHUNK = 1 << 20
LIMITS = ("LIMITATIONS: copies contents, paths, empty folders, file permission bits and link targets; not folder permissions, owners, "
          "times or extended attributes. A link is kept as a link: what it points to outside the folder is "
          "not copied. It proves the copy matches the folder as it was when taken, not that the folder was right.")


class Refused(Exception):
    pass


def dump(doc):
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()


def sha_file(path):
    d = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            d.update(block)
    return d.hexdigest()


def inside(child, parent):
    try:
        Path(child).resolve().relative_to(Path(parent).resolve())
        return True
    except ValueError:
        return False


def scan(root):
    """Walk root without following links. Returns files {rel: mode}, links {rel: target}, dirs [rel], specials [rel]."""
    root = Path(root)
    files, links, dirs, specials = {}, {}, [], []

    def walk(d, rel):
        with os.scandir(d) as it:
            entries = sorted(it, key=lambda e: e.name)
        for e in entries:
            r = f"{rel}/{e.name}" if rel else e.name
            st = os.lstat(e.path)
            if stat.S_ISLNK(st.st_mode):
                links[r] = os.readlink(e.path)
            elif stat.S_ISDIR(st.st_mode):
                dirs.append(r)
                walk(e.path, r)
            elif stat.S_ISREG(st.st_mode):
                files[r] = stat.S_IMODE(st.st_mode)
            else:
                specials.append(r)
    walk(root, "")
    return files, links, dirs, specials


def content_hash(doc):
    body = {k: doc[k] for k in ("files", "links", "dirs")}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def new_folder(p, what):
    p = Path(p).absolute()
    if p.exists() and (not p.is_dir() or any(p.iterdir())):
        raise Refused(f"the {what} {p} already exists and is not an empty folder")
    return p


def take(memory, dest):
    """Returns (exit code, lines)."""
    memory = Path(memory)
    if not memory.is_dir():
        return 2, [f"anchor_snapshot: COULD NOT RUN (no memory folder at {memory})"]
    memory = memory.resolve()
    try:
        dest = new_folder(dest, "snapshot folder")
    except Refused as e:
        return 2, [f"anchor_snapshot: REFUSED ({e})"]
    for name, root in (("memory folder", memory), ("Anchor tree", ANCHOR_TREE)):
        if inside(dest, root):
            return 2, [f"anchor_snapshot: REFUSED (the snapshot may not be inside the {name})"]
    if inside(memory, dest):
        return 2, ["anchor_snapshot: REFUSED (the memory folder may not be inside the snapshot folder)"]
    try:
        files, links, dirs, specials = scan(memory)
    except OSError as e:
        return 2, [f"anchor_snapshot: COULD NOT RUN (cannot read the memory folder: {e})"]
    if specials:
        return 2, [f"anchor_snapshot: COULD NOT RUN ({len(specials)} entries are neither files, folders nor links, "
                   f"first {specials[0]}; a snapshot cannot hold them)"]
    out = dest / "files"
    first = {}
    try:
        out.mkdir(parents=True)
        for r in dirs:
            (out / r).mkdir()
        for r, mode in files.items():
            d = hashlib.sha256()
            size = 0
            with open(memory / r, "rb") as src, open(out / r, "xb") as dst:
                for block in iter(lambda: src.read(CHUNK), b""):
                    d.update(block)
                    dst.write(block)
                    size += len(block)
            os.chmod(out / r, mode)
            first[r] = (d.hexdigest(), size, mode)
        for r, target in links.items():
            os.symlink(target, out / r)
        mhash = dir_hash(memory)
        f2, l2, d2, s2 = scan(memory)
        second = {r: sha_file(memory / r) for r in f2}
    except OSError as e:
        return 2, [f"anchor_snapshot: COULD NOT RUN ({type(e).__name__}: {e}); no manifest written, "
                   f"so {dest} is not a snapshot"]
    changed = sorted(set(f2) ^ set(files) | {r for r in f2 if r in first and (second[r] != first[r][0]
                                                                              or f2[r] != first[r][2])})
    if changed or l2 != links or d2 != dirs or s2:
        n = len(changed) + len(set(l2.items()) ^ set(links.items())) + len(set(d2) ^ set(dirs)) + len(s2)
        return 1, [f"anchor_snapshot: FAIL (SOURCE CHANGED: {n} entries changed while the copy ran; no manifest "
                   f"written, so {dest} is not a snapshot; take a new one when nothing is writing to the folder)"]
    bad = [r for r, (s, _n, _m) in first.items() if sha_file(out / r) != s]
    if bad:
        return 1, [f"anchor_snapshot: FAIL (READBACK: {len(bad)} copied files do not match the source, first {bad[0]}; "
                   f"no manifest written)"]
    doc = {"schema": SCHEMA, "tool": SNAPSHOT_VERSION, "source": str(memory),
           "files": [{"path": r, "sha256": s, "size": n, "mode": m} for r, (s, n, m) in sorted(first.items())],
           "links": [{"path": r, "target": t} for r, t in sorted(links.items())],
           "dirs": sorted(dirs), "file_count": len(first), "link_count": len(links),
           "total_bytes": sum(n for _s, n, _m in first.values()), "memory_hash": mhash}
    doc["content_hash"] = content_hash(doc)
    data = dump(doc)
    try:
        with open(dest / MANIFEST, "xb") as f:
            f.write(data)
    except OSError as e:
        return 2, [f"anchor_snapshot: COULD NOT RUN (manifest not written: {e})"]
    return 0, [f"{SNAPSHOT_VERSION}: took {doc['file_count']} files ({doc['total_bytes']} bytes), "
               f"{doc['link_count']} links, {len(dirs)} folders",
               f"  manifest {dest / MANIFEST} sha256:{hashlib.sha256(data).hexdigest()}",
               f"  next: anchor_snapshot.py drill {dest} --scratch <a new folder>"]


def load_manifest(snap):
    p = Path(snap) / MANIFEST
    if not p.is_file():
        raise Refused(f"no {MANIFEST} in {snap}; it is not a snapshot")
    doc = json.loads(p.read_text())
    keys = {"schema", "tool", "source", "files", "links", "dirs", "file_count", "link_count", "total_bytes",
            "memory_hash", "content_hash"}
    if not isinstance(doc, dict) or set(doc) != keys or doc["schema"] != SCHEMA:
        raise Refused(f"{MANIFEST} is not a {SCHEMA} manifest")
    if content_hash(doc) != doc["content_hash"] or doc["file_count"] != len(doc["files"]) \
            or doc["link_count"] != len(doc["links"]) or doc["total_bytes"] != sum(f["size"] for f in doc["files"]):
        raise Refused(f"{MANIFEST} does not agree with itself (content_hash or counts)")
    return doc, hashlib.sha256(p.read_bytes()).hexdigest()


def compare(root, doc):
    """Problems between a folder and a manifest, each 'CODE path'."""
    problems = []
    files, links, dirs, specials = scan(root)
    want = {f["path"]: f for f in doc["files"]}
    for r in sorted(set(want) - set(files)):
        problems.append(f"MISSING {r}")
    for r in sorted(set(files) - set(want)):
        problems.append(f"EXTRA {r}")
    for r in sorted(set(want) & set(files)):
        p = Path(root) / r
        if p.stat().st_size != want[r]["size"] or sha_file(p) != want[r]["sha256"]:
            problems.append(f"CHANGED {r}")
        elif files[r] != want[r]["mode"] and os.name != "nt":
            problems.append(f"MODE CHANGED {r}")
    wl = {x["path"]: x["target"] for x in doc["links"]}
    for r in sorted(set(wl) | set(links)):
        if wl.get(r) != links.get(r):
            problems.append(("MISSING LINK " if r not in links else "EXTRA LINK " if r not in wl else "LINK CHANGED ") + r)
    for r in sorted(set(doc["dirs"]) ^ set(dirs)):
        problems.append(("MISSING FOLDER " if r in doc["dirs"] else "EXTRA FOLDER ") + r)
    for r in specials:
        problems.append(f"EXTRA {r}")
    return problems


def verify(snap):
    """Returns (exit code, lines, manifest doc or None, manifest sha or None)."""
    try:
        doc, msha = load_manifest(snap)
        if not (Path(snap) / "files").is_dir():
            raise Refused("the snapshot has no files folder")
        problems = compare(Path(snap) / "files", doc)
    except Refused as e:
        return 2, [f"anchor_snapshot: REFUSED ({e})"], None, None
    except (OSError, ValueError) as e:
        return 2, [f"anchor_snapshot: COULD NOT RUN ({type(e).__name__}: {e})"], None, None
    head = f"{SNAPSHOT_VERSION}: snapshot of {doc['file_count']} files, manifest sha256:{msha}"
    if problems:
        return 1, [head] + [f"  FAIL {p}" for p in problems[:50]] + \
            ([f"  ... and {len(problems) - 50} more"] if len(problems) > 50 else []), doc, msha
    return 0, [head, "  every file, link and folder matches the manifest"], doc, msha


def restore_into(snap, into, doc):
    """Copy snap/files into a new folder. Raises OSError."""
    src = Path(snap) / "files"
    into.mkdir(parents=True, exist_ok=True)
    for r in doc["dirs"]:
        (into / r).mkdir()
    for f in doc["files"]:
        with open(src / f["path"], "rb") as s, open(into / f["path"], "xb") as d:
            for block in iter(lambda: s.read(CHUNK), b""):
                d.write(block)
        os.chmod(into / f["path"], f["mode"])
    for x in doc["links"]:
        os.symlink(x["target"], into / x["path"])


def restore(snap, into, drill):
    code, lines, doc, msha = verify(snap)
    if code:
        return code if code == 2 else 1, lines + ["anchor_snapshot: " + ("FAIL" if code == 1 else "REFUSED") +
                                                  " (the snapshot does not verify; nothing restored)"]
    word = "scratch folder" if drill else "restore folder"
    try:
        into = new_folder(into, word)
    except Refused as e:
        return 2, lines + [f"anchor_snapshot: REFUSED ({e})"]
    for name, root in (("snapshot", snap), ("memory folder the snapshot was taken from", doc["source"]),
                       ("Anchor tree", ANCHOR_TREE)):
        if Path(root).exists() and inside(into, root):
            return 2, lines + [f"anchor_snapshot: REFUSED (the {word} may not be inside the {name})"]
    if drill and (Path(snap) / RECEIPT).exists():
        return 2, lines + [f"anchor_snapshot: REFUSED (this snapshot already has a {RECEIPT}; it is never "
                           f"overwritten. Take a new snapshot to drill again)"]
    try:
        restore_into(snap, into, doc)
        problems = compare(into, doc)
        mh = dir_hash(into)
    except OSError as e:
        return 2, lines + [f"anchor_snapshot: COULD NOT RUN ({type(e).__name__}: {e}); {into} is incomplete"]
    if mh != doc["memory_hash"]:
        problems.append("MEMORY HASH the restored folder's memory hash differs from the manifest's")
    if problems:
        return 1, lines + [f"  FAIL {p}" for p in problems[:50]] + \
            [f"anchor_snapshot: FAIL (the restored {word} {into} does not match the snapshot; no receipt written)"]
    lines.append(f"  restored into {into}: {doc['file_count']} files, {doc['link_count']} links, "
                 f"{len(doc['dirs'])} folders, all match; memory hash matches")
    if not drill:
        lines.append(f"anchor_snapshot: PASS (restored; {into} is a new folder, the memory folder was not touched)")
        return 0, lines
    receipt = {"schema": RECEIPT_SCHEMA, "tool": SNAPSHOT_VERSION, "manifest_sha256": msha, "result": "PASS",
               "files_checked": doc["file_count"], "links_checked": doc["link_count"],
               "folders_checked": len(doc["dirs"]), "restored_memory_hash": mh}
    try:
        with open(Path(snap) / RECEIPT, "xb") as f:
            f.write(dump(receipt))
    except OSError as e:
        return 2, lines + [f"anchor_snapshot: COULD NOT RUN (receipt not written: {e})"]
    lines += stamp_lines(snap)[1]
    lines.append(f"anchor_snapshot: PASS (drill passed; the scratch folder {into} is left for you to remove)")
    return 0, lines


def stamp_lines(snap):
    snap = Path(snap).absolute()
    m, r = snap / MANIFEST, snap / RECEIPT
    if not m.is_file() or not r.is_file():
        return 2, ["anchor_snapshot: REFUSED (stamp needs a snapshot that has passed its drill)"]
    return 0, ["  Stage 0 lines for the remediation record:",
               f"- snapshot_manifest: {m} sha256:{sha_file(m)}",
               "- restore_drill: PASS",
               f"- drill_receipt: {r} sha256:{sha_file(r)}"]


def gate(record, memory):
    """The Stage 0 gate. Returns (ok, lines, manifest doc or None)."""
    import re
    from check_disjoint import refs, sections, placeholder
    bad = []
    record, memory = Path(record), Path(memory)
    try:
        lines = record.read_text().splitlines()
    except (OSError, UnicodeDecodeError) as e:
        return False, [f"  FAIL record: cannot read it ({type(e).__name__})"], None
    sec = sections(lines)
    stage0 = [l if sec[i].startswith("Stage 0") else "" for i, l in enumerate(lines, 1)]
    r = refs(stage0)
    drill = [l for l in stage0 if re.match(r"^- restore_drill: ", l)]
    if not drill or drill[-1].split(": ", 1)[1].strip() != "PASS":
        bad.append("record: Stage 0 does not say restore_drill: PASS")
    got = {}
    for key, name in (("snapshot_manifest", MANIFEST), ("drill_receipt", RECEIPT)):
        if key not in r or placeholder(r[key][1]) or placeholder(r[key][2]):
            bad.append(f"record: Stage 0 has no filled {key} line")
            continue
        i, path, sha = r[key]
        p = Path(path) if Path(path).is_absolute() else record.parent / path
        if not p.is_file():
            bad.append(f"record:{i} {key}: the cited file does not exist")
        elif sha_file(p) != sha:
            bad.append(f"record:{i} {key}: the cited file's sha256 no longer matches")
        elif p.name != name:
            bad.append(f"record:{i} {key}: cites {p.name}, expected a {name}")
        else:
            got[key] = (p, sha)
    if bad:
        return False, [f"  FAIL {b}" for b in bad], None
    snap = got["snapshot_manifest"][0].parent
    if got["drill_receipt"][0].parent.resolve() != snap.resolve():
        return False, ["  FAIL the drill receipt is not in the cited snapshot's folder"], None
    try:
        receipt = json.loads(got["drill_receipt"][0].read_text())
    except (OSError, ValueError):
        return False, ["  FAIL the drill receipt cannot be read"], None
    if receipt.get("schema") != RECEIPT_SCHEMA or receipt.get("result") != "PASS" \
            or receipt.get("manifest_sha256") != got["snapshot_manifest"][1]:
        return False, ["  FAIL the drill receipt is not a PASS for this manifest"], None
    code, vlines, doc, _ = verify(snap)
    if code:
        return False, vlines + ["  FAIL the snapshot does not verify now"], None
    if not memory.is_dir():
        return False, [f"  FAIL no memory folder at {memory}"], doc
    now = dir_hash(memory)
    if Path(doc["source"]) != memory.resolve() and now != doc["memory_hash"]:
        return False, [f"  FAIL the snapshot was taken of another folder ({doc['source']}) and this folder's "
                       f"content differs from it"], doc
    if inside(snap, memory):
        return False, ["  FAIL the snapshot is inside the memory folder"], doc
    out = [f"  snapshot {snap}: {doc['file_count']} files, verified now; drilled PASS"]
    if now == doc["memory_hash"]:
        out.append("  memory folder: unchanged since the snapshot")
    else:
        files, _l, _d, _s = scan(memory)
        want = {f["path"]: f["sha256"] for f in doc["files"]}
        diff = sum(1 for r in set(want) | set(files) if r not in files or r not in want or sha_file(memory / r) != want[r])
        out.append(f"  CHANGED SINCE SNAPSHOT: {diff} files differ from the snapshot; a restore would undo them")
    return True, out, doc


def arg(args, flag):
    return args[args.index(flag) + 1] if flag in args and args.index(flag) + 1 < len(args) else None


def main():
    a = sys.argv[1:]
    cmds = {"take", "verify", "drill", "restore", "stamp", "gate"}
    if not a or a[0] not in cmds:
        print(__doc__.split("Commands", 1)[1].split("The manifest", 1)[0].rstrip())
        return 2
    cmd, rest = a[0], a[1:]
    pos = rest[0] if rest and not rest[0].startswith("--") else None
    if cmd == "gate":
        rec, mem = arg(rest, "--record"), arg(rest, "--memory")
        if rec is None or mem is None:
            print("anchor_snapshot: COULD NOT RUN (gate needs --record and --memory)")
            return 2
        ok, lines, _ = gate(rec, mem)
        code = 0 if ok else 1
        lines = [f"{SNAPSHOT_VERSION}: Stage 0 gate"] + lines + ["anchor_snapshot: " + ("PASS" if ok else "FAIL")]
    elif pos is None:
        print(f"anchor_snapshot: COULD NOT RUN ({cmd} needs a folder first)")
        return 2
    elif cmd == "take":
        if arg(rest, "--dest") is None:
            print("anchor_snapshot: COULD NOT RUN (take needs --dest)")
            return 2
        code, lines = take(pos, arg(rest, "--dest"))
        if code == 0:
            lines.append("anchor_snapshot: PASS")
    elif cmd == "verify":
        code, lines, _d, _s = verify(pos)
        if code != 2:
            lines.append("anchor_snapshot: " + ("PASS" if code == 0 else "FAIL"))
    elif cmd in ("drill", "restore"):
        flag = "--scratch" if cmd == "drill" else "--into"
        if arg(rest, flag) is None:
            print(f"anchor_snapshot: COULD NOT RUN ({cmd} needs {flag})")
            return 2
        code, lines = restore(pos, arg(rest, flag), cmd == "drill")
    else:
        code, lines = stamp_lines(pos)
    for line in lines:
        print(line)
    print(LIMITS)
    return code


if __name__ == "__main__":
    sys.exit(main())
