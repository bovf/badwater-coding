"""Preview a policy refresh or a legacy knowledge migration."""
import argparse
import hashlib
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.dont_write_bytecode = True
import repo

# Only replace shipped templates. Preserve project guidance and the sessions tree.
ORIGINAL = {
    "AGENTS.md": "39ab2439744d25f2c7b76808a957691ecfc257b3df2debbab5d52e16e2944794",
    "README.md": "f06fe12fcc3912eaa70b7bf50fcbe0a7a2a8dba14e87ddbb0d55b71a28f33b26",
    "codestyle.md": "0c14f7fe1485eb27e69858ce864e80c1ce03b4ba0c3aaad3bef617935948a603",
    "rules.md": "4b4978a67ac2d33192dd6f9bfed8fb36f2ff9a19853390af61937644d98bc026",
    "check.py": "40120fffa03eb256272d50d863f16579cc2df429e435c8cb626f1c9a3a3deedb",
}
ADDITIONS = ("sweep.md", "sweep.py", "documentation.md")
# Update only unmodified, previously shipped helpers. Preserve custom copies.
HELPERS_040 = {
    "session.py": "71ad6e866e495ad5a82d63bf5d6cfbdb43b580a9281a2db3d8082b5977b74c97",
    "sweep.py": "f46187a9a39176c2e5d2275379bb2e1fc5d1d575ccb79c348d5a7a1ea14bda7b",
}


def helper_updates(previous):
    return {name:repo.asset(name) for name, digest in HELPERS_040.items()
            if name in previous and hashlib.sha256(previous[name].encode()).hexdigest() == digest}


def rebase_links(text, source, destination, old, new):
    def rewrite(match):
        raw = match.group(1)
        parts = urlsplit(raw)
        if not parts.path or parts.netloc or parts.scheme or parts.path.startswith("/"):
            return match.group()
        path = Path(os.path.normpath(source.parent / parts.path))
        if old in path.parents or path == old:
            path = new / path.relative_to(old)
        relative = Path(os.path.relpath(path, destination.parent)).as_posix()
        return "](" + relative + raw[len(parts.path):]

    result, fence = [], ""
    for line in text.splitlines(keepends=True):
        marker = line.lstrip()[:3]
        if marker in {"~~~", chr(96)*3}:
            fence = "" if marker == fence else fence or marker
        elif not fence:
            # Leave examples in inline code alone. A label can contain code.
            segments = re.split(r"(`+[^`]*`+)", line)
            for i in range(0, len(segments), 2):
                segments[i] = re.sub(r"\]\(([^)\s<>]+)", rewrite, segments[i])
            line = "".join(segments)
        result.append(line)
    return "".join(result)


def refresh(root, home, apply):
    base, current = repo.policy(root)
    if len(repo.IO_MODE.findall(current["codestyle.md"])) == 1:
        repo.revise(root, base, current, helper_updates(current), apply)
        print("Retained existing In/Out preference.")
        return
    shipped = {
        "codestyle.md":"54f658a84f1877673455af26499b3f08e701c0f97c4222edbc059046fae4f806",
        "sweep.md":"3ec78b5e48d21842a218fcaff4f44bb9d1c683754bf1dc8b799748190d21ba6f",
    }
    for key, digest in shipped.items():
        body = current[key].replace(home + "/", "@HOME@/") if key == "sweep.md" else current[key]
        if hashlib.sha256(body.encode()).hexdigest() != digest:
            raise ValueError(f"custom {key}, merge C13 intentionally")
    templates = repo.templates(home)
    repo.revise(root, base, current, {**helper_updates(current), **{k:templates[k] for k in shipped}}, apply)
    print("C13 In/Out · adaptive" + (" installed. Run check.py." if apply else " planned."))


def upgrade(root, apply):
    read = repo.CHECK["read"]
    entry = root / "AGENTS.md"
    text = read(entry)
    home, installed = repo.home_for(root, text)
    if not installed:
        raise ValueError("no managed root pointer, inspect before onboarding")
    base = root / home
    old = base / "knowledge"
    new = (root / repo.INDEX).parent
    if not old.exists() and (base / "documentation.md").is_file() and (new / "index.md").is_file():
        refresh(root, home, apply)
        return
    if new.exists() or new.is_symlink() or new.resolve() != new:
        raise ValueError("destination occupied or unsafe, reconcile knowledge manually")
    repo.ensure_path(root, new / "index.md")
    read(old / "index.md")
    lock = base / repo.LOCK
    previous = {name:read(base / name) for name in repo.PIN if name not in ADDITIONS}
    previous["AGENTS.md"] = repo.CHECK["block"](text)
    if repo.CHECK["fingerprint"](previous) != read(lock):
        raise ValueError("policy drift, preserve and reconcile local edits manually")
    for key, digest in ORIGINAL.items():
        content = previous[key].replace(home + "/", "@HOME@/") if key in {"README.md", "AGENTS.md"} else previous[key]
        if hashlib.sha256(content.encode()).hexdigest() != digest:
            raise ValueError(f"custom {key}, merge intentionally")
    for name in ADDITIONS:
        path = base / name
        repo.ensure_path(root, path)
        if path.exists():
            raise ValueError(f"existing file {name}, merge intentionally")
    templates = repo.templates(home)
    pointer = repo.CHECK["block"](repo.asset("entry.md").replace("@HOME@", home))
    raw = entry.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    old_block = previous["AGENTS.md"].replace("\n", nl).encode()
    if old_block not in raw:
        raise ValueError("mixed newlines in managed block, merge manually")
    changes = {entry:raw.replace(old_block, pointer.replace("\n", nl).encode(), 1).decode()}
    for key in (*ORIGINAL, *ADDITIONS):
        if key != "AGENTS.md":
            changes[base / key] = templates[key]
    changes.update({base / key: body for key, body in helper_updates(previous).items()})
    guidance = base / "guidelines.md"
    edits = {}
    for path in [guidance, *sorted(old.rglob("*"))]:
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError("symlink or special file, migrate knowledge manually")
        if path.suffix.lower() != ".md" or not path.is_file():
            continue
        dest = path if path == guidance else new / path.relative_to(old)
        content = path.read_bytes().decode("utf-8")
        updated = rebase_links(content, path, dest, old, new)
        if updated != content:
            if path == guidance:
                changes[guidance] = updated
            else:
                edits[dest] = (updated, content.encode())
    protected = {key:changes.get(base / key, previous.get(key)) for key in repo.PIN}
    changes[lock] = repo.CHECK["fingerprint"]({"AGENTS.md":pointer, **protected})
    print("Move", old.relative_to(root), "to", new.relative_to(root))
    for path in [*changes, *edits]:
        print("Review", path.relative_to(root))
    if not apply:
        print("Preview only. Check incoming links and use --apply after review.")
        return
    originals = {p:p.read_bytes() if p.exists() else None for p in changes}
    entries = [(path, body, original) for path, (body, original) in edits.items()]
    entries.extend((path, body, originals[path]) for path, body in changes.items())
    repo.write_batch(root, entries, move=(old, new))
    print("Check incoming links, examples and moved docs. Run the updated check.py.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        upgrade(Path.cwd().resolve(), args.apply)
    except (OSError, ValueError, RuntimeError) as error:
        sys.exit(f"Upgrade stopped · {error}")
