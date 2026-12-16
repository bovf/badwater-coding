"""Record opt-in Badwater sessions in a private, ignored directory."""
import argparse
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

MODES = ("casual", "gestapo", "full")
PATTERNS = [
    r"(?s)-----BEGIN [^-]*PRIVATE KEY-----.*?(?:-----END [^-]*PRIVATE KEY-----|\Z)",
    r"(?i)\b(?:bearer|basic)\s+[a-z0-9._+/=-]{6,}",
    r"""(?i)["']?(?:api[_-]?key|access[_-]?token|password|passwd|secret|token|authorization|cookie)["']?\s*[:=]\s*[^\r\n]+""",
    r"\b(?:sk-[a-zA-Z0-9_-]{12,}|gh[pousr]_[a-zA-Z0-9_]{12,}|github_pat_\w+|AKIA[A-Z0-9]{16})\b",
    r"(?i)\b[a-z][a-z0-9+.-]*://[^\s/:@]+:[^\s@]+@",
]


def sanitize(text):
    for pattern in PATTERNS:
        text = re.sub(pattern, "[REDACTED]", text)
    return text


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identifier(value):
    require(re.fullmatch("[a-f0-9]{16}", value), "expected a 16-character lowercase hex ID")
    return value


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args],
                                   stderr=subprocess.DEVNULL).decode("utf-8", "replace")


def safe(path, directory=False):
    require(not path.is_symlink() and path.resolve() == path, f"unsafe symlink at {path}")
    if path.exists():
        require(path.is_dir() if directory else path.is_file() and path.stat().st_nlink == 1,
                f"unsafe file type or link at {path}")
    return path


def location():
    folder = Path(__file__).absolute().parent
    if folder.name == ".agent":
        return folder.parent, folder
    if folder.name == "badwater" and folder.parent.name == ".agent":
        return folder.parents[1], folder
    root = Path.cwd().resolve()
    home = os.environ.get("BADWATER_SESSION_HOME", ".agent")
    require(home in {".agent", ".agent/badwater"}, "invalid agent directory")
    return root, root / home


def storage(root, home, create):
    parent = safe(home / "sessions", True)
    local = safe(parent / "local", True)
    ignore = safe(parent / ".gitignore")
    if create:
        parent.mkdir(parents=True, exist_ok=True)
        if not ignore.exists():
            with ignore.open("x", encoding="utf-8") as file:
                file.write("/local/\n")
    require(ignore.exists() and "/local/" in ignore.read_text(encoding="utf-8").splitlines(),
            "private session storage needs /local/ in sessions/.gitignore, preserve existing rules")
    if any((p / ".git").exists() for p in (root, *root.parents)):
        rel = local.relative_to(root).as_posix() + "/"
        require(not git(root, "ls-files", "-z", "--", rel), "private session data is already tracked")
        git(root, "check-ignore", "--no-index", "--", rel + "probe")
    if create:
        local.mkdir(mode=0o700, exist_ok=True)
    return local


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def emit(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


@contextmanager
def locked(directory):
    lock = safe(directory / "writing")
    with lock.open("x"):
        try:
            yield
        finally:
            lock.unlink()


def verify(log, session):
    events = []
    previous = ""
    raw = log.read_bytes()
    require(raw.endswith(b"\n"), "incomplete log, inspect before continuing")
    for line in raw.splitlines():
        event = json.loads(line)
        tag = event.pop("hash")
        require(event["session"] == session and event["previous"] == previous and
                digest(encode(event)) == tag, "log chain mismatch")
        if "attachment" in event:
            filename = event["attachment"]
            require(re.fullmatch(r"[a-f0-9]{64}\.txt", filename), "invalid attachment")
            blob = safe(log.parent / filename).read_bytes()
            require(digest(blob) == filename[:-4], "attachment changed")
        event["hash"] = previous = tag
        events.append(event)
    require(events and events[0]["event"] == "start", "missing session start")
    return events


def append(log, session, events, kind, **fields):
    event = dict(session=session, event=kind, utc=datetime.now(timezone.utc).isoformat(),
                 previous=events[-1]["hash"] if events else "", **fields)
    event["hash"] = digest(encode(event))
    require(all(x["hash"][:16] != event["hash"][:16] for x in events), "entry ID collision")
    with log.open("ab" if events else "xb") as file:
        file.write(encode(event) + b"\n")
        file.flush()
        os.fsync(file.fileno())
    return event["hash"][:16]


def record(log, session, events, mode, summary_only):
    data = json.load(sys.stdin)
    require(isinstance(data, dict), "provide one JSON object on stdin")
    fields = {}
    for key in ["summary", "changes", "tests"]:
        value = data.get(key)
        require(isinstance(value, str) and value.strip(), f"missing {key}")
        fields[key] = sanitize(value)
    if mode == "full":
        require(isinstance(data.get("lines"), str) and data["lines"].strip(),
                "include lines for full mode, or explain why none apply")
        fields["lines"] = sanitize(data["lines"])
    if mode != "casual" and not summary_only:
        raw = data.get("prompt")
        require(isinstance(raw, str) and raw.strip(), "provide prompt or select --summary-only")
        prompt = sanitize(raw)
        fields["redacted"] = prompt != raw
        if len(prompt) > 4000 or prompt.count("\n") >= 40 or re.search(r"(?s)(?:\x60{3}|~~~).{1000,}", prompt):
            blob = prompt.encode()
            filename = digest(blob) + ".txt"
            path = safe(log.parent / filename)
            if path.exists():
                require(path.read_bytes() == blob, "attachment collision")
            else:
                with path.open("xb") as handle:
                    handle.write(blob)
            fields["attachment"] = filename
        else:
            fields["prompt"] = prompt
    else:
        fields["summary_only"] = True
    entry = append(log, session, events, "turn", mode=mode, **fields)
    result = {"session":session, "entry":entry, "mode":mode}
    if "attachment" in fields:
        result["attachment"] = fields["attachment"]
    if fields.get("redacted"):
        result["redacted"] = True
    if mode == "full":
        result["trailers"] = [f"Badwater-Session: {session}", f"Badwater-Entry: {entry}"]
    emit(result)


def link(root, log, session, events, entry, rev):
    identifier(entry)
    require(any(x["event"] == "turn" and x["hash"][:16] == entry and x["mode"] == "full"
                for x in events), "expected a full-mode entry in this session")
    sha = git(root, "rev-parse", "--verify", "--end-of-options", rev + "^{commit}").strip()
    require(not any(x.get("commit") == sha for x in events), "commit already linked")
    trailer_lines = git(root, "show", "-s", "--format=%(trailers:only,unfold)", sha).splitlines()
    for key, value in [("Badwater-Session", session), ("Badwater-Entry", entry)]:
        matches = [line for line in trailer_lines if line.partition(":")[0].strip().lower() == key.lower()]
        require(matches == [key + ": " + value],
                f"commit trailer missing or ambiguous for {key}")
    require(len(git(root, "rev-list", "--parents", "-n", "1", sha).split()) <= 2,
            "link each implementation commit directly, skip merges")
    options = ["show", "--format=", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames"]
    stats = git(root, *options, "--numstat", sha).splitlines()
    patch = git(root, *options, "--unified=0", sha)
    hunks = []
    for line in patch.splitlines():
        if line.startswith("diff --git "):
            hunks.append(sanitize(line))
        elif line.startswith("@@ "):
            hunks.append(line.split(" @@", 1)[0] + " @@")
    require(stats or hunks, "no changes in commit")
    append(log, session, events, "commit", entry=entry, commit=sha,
           stats=[sanitize(line) for line in stats], hunks=hunks)
    emit({"entry":entry, "commit":sha, "files":len(stats), "inspect":"git show " + sha})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ["start", "mode", "record", "link", "status", "show", "off"]:
        sub = commands.add_parser(action)
        if action != "start":
            if action == "status":
                sub.add_argument("id", nargs="?")
            else:
                sub.add_argument("id")
        if action in {"start", "mode"}:
            sub.add_argument("mode", choices=MODES)
        if action in {"start", "mode", "record"}:
            preference = sub.add_mutually_exclusive_group()
            preference.add_argument("--summary-only", action="store_true")
            if action == "mode":
                preference.add_argument("--whole-prompts", action="store_true")
        if action == "link":
            sub.add_argument("entry")
            sub.add_argument("revision", nargs="?", default="HEAD")
    args = parser.parse_args()
    action = args.action
    if action == "status" and not args.id:
        emit({"mode":"off", "note":"No session ID supplied. Supply the active ID to inspect a session; in Pi, call badwater_status instead of the standalone CLI to check live recording state."})
        return
    root, home = location()
    os.umask(0o077)
    session = digest(secrets.token_bytes(32))[:16] if action == "start" else identifier(args.id)
    directory = safe(storage(root, home, action == "start") / session, True)
    log = safe(directory / "log.jsonl")
    if action == "start":
        directory.mkdir(mode=0o700)
        append(log, session, [], "start", mode=args.mode, summary_only=args.summary_only)
        emit({"session":session, "mode":args.mode, "summary_only":args.summary_only or args.mode == "casual",
              "log":str(log.relative_to(root))})
        return
    with locked(directory):
        events = verify(log, session)
        settings = next(x for x in reversed(events) if x["event"] in {"start","mode","off"})
        mode = settings["mode"]
        if action == "show":
            for event in events:
                if event["event"] == "turn":
                    event["entry"] = event["hash"][:16]
            emit(events)
        elif action == "status" or (mode == "off" and action == "off"):
            emit({"session":session, "mode":mode, "summary_only":mode == "casual" or settings["summary_only"],
                  "turns":sum(x["event"] == "turn" for x in events),
                  "commits":sum(x["event"] == "commit" for x in events)})
        else:
            require(mode != "off", "closed session, start a new one to opt in")
            if action in {"mode", "off"}:
                new = args.mode if action == "mode" else "off"
                summary = False
                if action == "mode":
                    summary = args.summary_only or (settings["summary_only"] and not args.whole_prompts)
                append(log, session, events, action, mode=new, summary_only=summary)
                emit({"session":session, "mode":new, "summary_only":summary or new == "casual"})
            elif action == "record":
                record(log, session, events, mode, settings["summary_only"] or args.summary_only)
            elif action == "link":
                link(root, log, session, events, args.entry, args.revision)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Session operation failed · {exc}")
