"""Read local evidence for a new conversation without modifying the project."""
import argparse
import json
import os
import re
import runpy
import subprocess
import sys
from pathlib import Path

__all__ = ["snapshot"]

# Resolve only packaged helpers. Never import code from the checkout being inspected.
HERE = Path(__file__).resolve().parent
REPO = runpy.run_path(str(HERE / "repo.py"))
ASSETS = HERE.parent / "assets"
SESSION = runpy.run_path(str(ASSETS / "session.py"))
SWEEP = runpy.run_path(str(ASSETS / "sweep.py"))
SAMPLE = 8
LIMIT = 1024 * 1024
GUIDES = ("AGENTS.md", "AGENTS.override.md", "CLAUDE.md", "GEMINI.md", ".github/copilot-instructions.md")
HANDOFFS = ("HANDOFF.md", "handoff.md", "TODO.md", "ROADMAP.md", "agent/knowledgebase/handoff.md")


def regular(path):
    return not path.is_symlink() and path.resolve() == path and path.is_file()


def bounded(path, limit=LIMIT):
    if not regular(path) or path.stat().st_size > limit:
        raise ValueError("unavailable, linked or oversized input")
    return path.read_text(encoding="utf-8")


def clip(value, limit=160):
    return SESSION["sanitize"](" ".join(value.split()))[:limit]


def discover(start):
    for folder in (start, *start.parents):
        entry = folder / "AGENTS.md"
        if regular(entry):
            try:
                text = bounded(entry)
                if REPO["BEGIN"] in text or REPO["END"] in text:
                    return folder, REPO["home_for"](folder, text)[0], None
            except (OSError, ValueError):
                return folder, None, "Inspect the root instructions manually."
        if (folder / ".git").exists():
            return folder, None, None
    return start, None, None


def policy_info(root, home, warnings):
    if not home:
        return None
    try:
        # Compare the marked block and all protected files without running local check.py.
        for key in (*REPO["PIN"], REPO["LOCK"]):
            path = root / home / key
            if not regular(path) or path.stat().st_size > LIMIT:
                raise ValueError()
        _, current = REPO["policy"](root)
        mode = REPO["IO_MODE"].findall(current["codestyle.md"])
        if "<!-- badwater:needs-evidence -->" in current["guidelines.md"]:
            warnings.append("Project guidance still needs evidence.")
        if len(mode) != 1:
            warnings.append("Check the installed codestyle for an older or custom In/Out policy.")
        return {"home":home, "fingerprints":"match", "io":mode[0] if len(mode) == 1 else None}
    except (OSError, ValueError, RuntimeError):
        warnings.append("Policy missing, changed or legacy. Review before editing.")
        return {"home":home, "fingerprints":"unverified", "io":None}


def git(root, *args):
    env = {**os.environ, "GIT_OPTIONAL_LOCKS":"0", "GIT_TERMINAL_PROMPT":"0", "GIT_NO_LAZY_FETCH":"1"}
    result = subprocess.run(["git", "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false",
                             "--no-pager", *args], cwd=root, env=env, stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=5, check=True)
    return result.stdout.decode("utf-8", "replace")


def visible(name):
    path = Path(name)
    return (not path.is_absolute() and ".." not in path.parts
            and not REPO["private"](path) and "sessions/local" not in path.as_posix().lower())


def git_info(root, warnings):
    if not (root / ".git").exists():
        if any((p / ".git").exists() for p in root.parents):
            warnings.append("Managed project nested inside a Git worktree. Check Git changes in scope separately.")
        return None
    try:
        rows = git(root, "status", "--porcelain=v1", "--branch", "-z", "--no-renames",
                   "--untracked-files=normal", "--ignore-submodules=all").rstrip("\0").split("\0")
        branch = clip(rows[0].removeprefix("## "))
        counts = {"staged":0, "unstaged":0, "untracked":0, "conflicts":0}
        files = []
        for row in rows[1:]:
            status, name = row[:2], row[3:]
            if status == "??":
                counts["untracked"] += 1
            elif "U" in status or status in ("AA", "DD"):
                counts["conflicts"] += 1
            else:
                counts["staged"] += int(status[0] != " ")
                counts["unstaged"] += int(status[1] != " ")
            if len(files) < SAMPLE and visible(name):
                files.append([status, clip(name)])
        commits = []
        try:
            # Hashes and dates only. Commit messages can contain sensitive text.
            commits = git(root, "log", "-3", "--no-show-signature", "--format=%h %cs").splitlines()
        except subprocess.CalledProcessError:
            warnings.append("No readable commits. This may be a new branch.")
        return {"branch":branch, **counts, "sample":files, "recent":commits}
    except (OSError, subprocess.SubprocessError):
        warnings.append("Git unavailable or timed out. Working tree state unknown.")
        return None


def review_info(root, warnings):
    path = root / SWEEP["TRACKER"]
    if not path.exists() and not path.is_symlink():
        return None
    try:
        if not regular(path) or path.stat().st_size > 16 * LIMIT:
            raise ValueError()
        # The packaged parser only reads this path. Never sync or take a tracker lock.
        state, rows = SWEEP["read_tracker"](path)
        open_paths = [p for p, r in rows.items() if r[2] in SWEEP["OPEN"]]
        sample = []
        for decision in ("blocked", "revisit", "pending"):
            for name in open_paths:
                kind, _, action, _ = rows[name]
                if action == decision and kind not in {"private","ignored"} and visible(name):
                    sample.append(clip(name))
                    if len(sample) == 4:
                        break
            if len(sample) == 4:
                break
        return {"finished":state.get("finished") is True, "total":len(rows), "remaining":len(open_paths),
                "blocked":sum(r[2] == "blocked" for r in rows.values()), "next":sample}
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        warnings.append("Saved sweep unreadable. Inspect the checklist without changing it.")
        return None


def prior_turns(root, home, selected):
    session = SESSION["identifier"](selected)
    path = root / (home or ".agent") / "sessions/local" / session / "log.jsonl"
    if not regular(path) or path.stat().st_size > 16 * LIMIT:
        raise ValueError("requested log missing, unsafe or too large")
    SESSION["safe"](path)
    events = SESSION["verify"](path, session)
    turns = [e for e in events if e["event"] == "turn"]
    result = []
    for turn in turns[-3:]:
        item = {key:clip(turn[key], 280) for key in ("changes","tests")}
        item["entry"] = turn["hash"][:16]
        item["commits"] = [e["commit"][:12] for e in events if e["event"] == "commit"
                           and e["entry"] == item["entry"] and re.fullmatch(r"[a-f0-9]{40,64}",e["commit"])]
        result.append(item)
    return result


def snapshot(start, selected=None):
    start = start.resolve(strict=True)
    if not start.is_dir():
        raise ValueError("expected a project directory")
    root, home, issue = discover(start)
    warnings = [issue] if issue else []
    scope = start.relative_to(root)
    folders = [root]
    for part in scope.parts:
        folders.append(folders[-1] / part)
    guidance = [(d / n).relative_to(root).as_posix() for d in folders for n in GUIDES if regular(d / n)]
    if home:
        guidance += [home + "/" + key for key in REPO["CHECK"]["CORE"] if regular(root / home / key)]
    index = REPO["INDEX"]
    if not regular(root / index) and home and regular(root / home / "knowledge/index.md"):
        index = home + "/knowledge/index.md"
        warnings.append("Legacy knowledge layout. Preserve it.")
    if not regular(root / index):
        index = None
        if home:
            warnings.append("Knowledge index missing or linked.")
    else:
        try:
            if "badwater:knowledge-seed" in bounded(root / index):
                warnings.append("Knowledge index is still a seed. Verify facts in source.")
        except (OSError, ValueError):
            warnings.append("Inspect the knowledge index manually.")
    with os.scandir(root) as entries:
        anchors = sorted(e.name for e in entries if e.name.lower() in REPO["TOOLS"] | {"readme.md","contributing.md"}
                         and e.is_file(follow_symlinks=False))
    result = {"scope":scope.as_posix(), "policy":policy_info(root, home, warnings), "read":guidance,
              "index":index, "anchors":anchors[:12], "handoffs":[p for p in HANDOFFS if regular(root / p)],
              "git":git_info(root, warnings), "sweep":review_info(root, warnings), "warnings":warnings}
    if selected is not None:
        if issue:
            raise ValueError("ambiguous policy home")
        result["previous"] = prior_turns(root, home, selected)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--session", metavar="ID", help="include the last three changes and checks for this exact ID")
    parser.add_argument("--json", action="store_true", help="emit compact JSON")
    args = parser.parse_args()
    print(json.dumps(snapshot(args.root, args.session), ensure_ascii=True, indent=None if args.json else 2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, TypeError, KeyError, AttributeError):
        sys.exit("Cannot read the project or selected session safely. Check the directory, ID and log integrity.")
