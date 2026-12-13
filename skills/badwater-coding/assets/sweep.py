"""Track a whole-project review. Run from the project root."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

TRACKER = Path("agent/knowledgebase/sweep.md")
LOCK = TRACKER.with_name(".sweep.lock")
MAGIC = "# Badwater project sweep\n\n"
CLOSED = {"keep", "split", "merge", "simplify", "repair", "remove", "boundary"}
OPEN = {"pending", "blocked", "revisit"}
ROW = re.compile(r"- \[([ x])\] (\w+) " + r"\x60([^\x60]+)\x60 \*\*(\w+)\*\* \x60([^\x60]+)\x60 <!-- ([0-9a-f]{24}) -->")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def quoted(value):
    return json.dumps(value, ensure_ascii=True).replace(chr(96), r"\u0060").replace("<", r"\u003c")


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()[:24]


def file_hash(path):
    digest = hashlib.sha256()
    digest.update(str(path.stat().st_mode & 0o111).encode())
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()[:24]


def git_paths(*options):
    output = subprocess.check_output(["git", "ls-files", "-z", "--exclude-standard", *options])
    return {os.fsdecode(item).rstrip("/") for item in output.split(b"\0") if item}


def private(path):
    name = path.name.lower()
    return (name in {".ssh", ".aws", ".gnupg", ".kube", ".netrc", ".pypirc", ".npmrc", ".secrets",
                     "secrets", "credentials", "id_ed25519", "id_rsa", "kubeconfig"}
            or name.startswith(".env") and name not in {".env.example", ".env.template", ".env.sample"}
            or path.suffix.lower() in {".pem", ".key", ".p12", ".pfx", ".jks", ".tfstate"}
            or re.match(r"^(secrets?|credentials?|passwords?|tokens?)([._-]|$)", name)
               and path.suffix.lower() not in {".go", ".py", ".ts", ".rs", ".js", ".zig", ".java", ".md"})


def inventory():
    rows = {}
    tracked, ignored = set(), set()
    if Path(".git").exists():
        tracked = git_paths("--cached")
        ignored = git_paths("--others", "--ignored", "--directory")
    parents = {p.as_posix() for name in tracked for p in Path(name).parents}
    private_roots = {".agent/sessions/local", ".agent/badwater/sessions/local"}
    excluded = set()

    def visit(folder):
        children = hashlib.sha256()
        for path in sorted(folder.iterdir(), key=lambda p: p.name):
            key = path.as_posix()
            if path in {TRACKER, LOCK} or path.name in {".git", ".hg", ".svn"}:
                continue
            if key in private_roots:
                excluded.add(key)
                continue
            if path.is_symlink():
                kind, stamp = "link", fingerprint(os.fsencode(os.readlink(path)))
            elif private(path):
                kind, stamp = "private", fingerprint(b"contents withheld")
                excluded.add(key)
            elif (key in ignored and key not in parents and key not in tracked
                  and path not in TRACKER.parents):
                kind, stamp = "ignored", fingerprint(b"ignored")
                excluded.add(key)
            elif path.is_dir() and (path / ".git").exists():
                kind, stamp = "repository", fingerprint(b"separate worktree")
                excluded.add(key)
            elif path.is_dir():
                kind, stamp = "directory", visit(path)
            elif path.is_file():
                kind, stamp = "file", file_hash(path)
            else:
                kind, stamp = "special", fingerprint(b"special")
            rows[key] = (kind, stamp)
            children.update(quoted([path.name, kind, stamp]).encode())
        return children.hexdigest()[:24]

    rows["."] = ("directory", visit(Path(".")))
    for missing in tracked - rows.keys() - {TRACKER.as_posix(), LOCK.as_posix()}:
        if not any(p.as_posix() in excluded for p in Path(missing).parents):
            rows[missing] = ("absent", fingerprint(b"absent from checkout"))
    return rows


def reconcile(previous):
    current = inventory()
    for path in previous.keys() - current.keys():
        # Staging a verified deletion changes the index, not the reviewed outcome.
        if previous[path][0] == "absent" and previous[path][2] == "remove":
            current[path] = previous[path][:2]
        else:
            current[path] = ("removed", fingerprint(b"removed"))
    result = {}
    for path, (kind, stamp) in sorted(current.items()):
        prior = previous.get(path)
        if prior and prior[:2] == (kind, stamp):
            result[path] = prior
        else:
            note = "Recheck after change" if prior else ""
            result[path] = (kind, stamp, "pending", note)
    return result


def read_tracker(path=TRACKER):
    text = path.read_text(encoding="utf-8")
    require(text.startswith(MAGIC), "unrecognized checklist, preserve it and resolve the collision")
    header, separator, body = text[len(MAGIC):].partition("\n\n")
    require(separator and header.startswith("Review "), "invalid checklist header")
    state = json.loads(header[7:])
    rows = {}
    for line in body.splitlines():
        match = ROW.fullmatch(line)
        if not match:
            raise ValueError("unexpected checklist edit, recover it before resuming")
        checked, kind, key, decision, reason, stamp = match.groups()
        path, evidence = json.loads(key), json.loads(reason)
        require(path not in rows and decision in (OPEN | CLOSED), "duplicate path or invalid decision")
        require((checked == "x") == (decision in CLOSED), "use mark to record evidence")
        require(isinstance(path, str) and path and isinstance(evidence, str), "invalid checklist row")
        rows[path] = (kind, stamp, decision, evidence)
        if decision != "pending":
            # A saved decision must pass the same checks as a newly marked one.
            mark(rows, [{"path":path, "decision":decision, "evidence":evidence}])
    require("." in rows and isinstance(state, dict) and isinstance(state.get("finished"), bool),
            "incomplete checklist")
    if state["finished"]:
        require(all(r[2] in CLOSED for r in rows.values()), "closed checklist contains open items")
        require(all(isinstance(state.get(key), str) and state[key].strip()
                    for key in ("architecture", "relationships", "docs", "checks")), "missing final evidence")
    return state, rows


def write_tracker(state, rows):
    with tempfile.NamedTemporaryFile("w", dir=TRACKER.parent, encoding="utf-8", delete=False) as out:
        temp = Path(out.name)
        out.write(MAGIC + "Review " + quoted(state) + "\n\n")
        for path, (kind, stamp, decision, evidence) in sorted(rows.items()):
            flag = "x" if decision in CLOSED else " "
            key, reason = quoted(path), quoted(evidence)
            out.write(f"- [{flag}] {kind} \x60{key}\x60 **{decision}** \x60{reason}\x60 <!-- {stamp} -->\n")
    try:
        temp.replace(TRACKER)
    finally:
        temp.unlink(missing_ok=True)


def mark(rows, updates):
    require(isinstance(updates, list) and updates, "provide a JSON array of reviews")
    seen = set()
    for item in updates:
        path, action, note = item["path"], item["decision"], item["evidence"]
        require(path in rows and path not in seen, "unknown or duplicate path, sync first")
        seen.add(path)
        kind, stamp, _, _ = rows[path]
        require(isinstance(note, str) and note.strip() and len(note) <= 600, "supply concise review evidence")
        require(action in (CLOSED | {"blocked", "revisit"}), "invalid decision")
        if action in CLOSED:
            if kind in {"removed", "absent"}:
                require(action == "remove", "verify the deletion or mark blocked")
            elif kind in {"ignored", "private", "repository", "special", "link"}:
                require(action == "boundary", "record excluded boundary or mark blocked")
            else:
                require(action not in {"remove", "boundary"}, "review live files and directories individually")
        rows[path] = (kind, stamp, action, note.strip())


def report(state, rows, limit):
    left = [p for p, r in rows.items() if r[2] in OPEN]
    print(json.dumps({"state":state, "total":len(rows), "remaining":len(left),
                      "decisions":dict(Counter(r[2] for r in rows.values())),
                      "kinds":dict(Counter(r[0] for r in rows.values())),
                      "next":left[:limit],
                      "follow_up":{p:rows[p][3] for p in left[:limit] if rows[p][2] in {"blocked", "revisit"}}}, ensure_ascii=True))
    return len(left)


def update(args):
    if args.command == "start":
        if TRACKER.exists():
            old, _ = read_tracker()
            require(args.fresh and old.get("finished"), "checklist exists, use sync to resume")
        rows, state = reconcile({}), {"finished":False}
    else:
        state, rows = read_tracker()
        if args.command == "mark":
            require(not state.get("finished"), "review closed, sync or start --fresh")
            updates = json.load(sys.stdin) if args.path is None else [
                {"path":args.path, "decision":args.decision, "evidence":args.evidence}]
            mark(rows, updates)
        else:
            refreshed = reconcile(rows)
            if refreshed != rows:
                state = {"finished":False}
            rows = refreshed
    if args.command == "finish" and all(row[2] in CLOSED for row in rows.values()):
        summary = {k:getattr(args, k) for k in ("architecture", "relationships", "docs", "checks")}
        require(all(value.strip() for value in summary.values()), "provide all final evidence")
        state = {"finished":True, **summary}
    write_tracker(state, rows)
    left = report(state, rows, args.limit)
    if args.command == "finish" and left:
        raise ValueError("review incomplete, synced changes and kept remaining work open")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=15)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("start").add_argument("--fresh", action="store_true")
    commands.add_parser("sync")
    commands.add_parser("status")
    edit = commands.add_parser("mark")
    edit.add_argument("path", nargs="?")
    edit.add_argument("decision", nargs="?")
    edit.add_argument("evidence", nargs="?")
    finish = commands.add_parser("finish")
    for flag in ("architecture", "relationships", "docs", "checks"):
        finish.add_argument("--" + flag, required=True)
    args = parser.parse_args()
    require(TRACKER.absolute() == TRACKER.resolve() and not TRACKER.is_symlink(), "unsafe checklist path")
    require(not TRACKER.exists() or TRACKER.is_file(), "checklist path is not a regular file")
    if args.command == "status":
        report(*read_tracker(), args.limit)
        return
    if args.command == "start":
        TRACKER.parent.mkdir(parents=True, exist_ok=True)
    with LOCK.open("x"):
        try:
            update(args)
        finally:
            LOCK.unlink()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Badwater sweep · {exc}")
