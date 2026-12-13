"""Verify the Badwater entry point, protected guidance and local doc links."""
import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

BEGIN = "<!-- badwater-coding:begin -->"
END = "<!-- badwater-coding:end -->"
CORE = ("README.md", "rules.md", "codestyle.md", "guidelines.md", "documentation.md")
INDEX = "agent/knowledgebase/index.md"
PIN = (*CORE, "sweep.py", "sweep.md", "sessions/README.md",
       "sessions/.gitignore", "check.py", "session.py")
LOCK = "policy.sha256"


def read(path):
    if path.is_symlink() or not path.is_file() or path.resolve() != path:
        raise ValueError(f"missing or unsafe file {path}")
    return path.read_text(encoding="utf-8")


def block(text):
    if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(END) < text.index(BEGIN):
        raise ValueError("AGENTS.md needs one intact Badwater block")
    return text[text.index(BEGIN):text.index(END) + len(END)]


def fingerprint(files):
    return "".join(hashlib.sha256(body.replace("\r\n", "\n").encode()).hexdigest()
                   + "  " + name + "\n" for name, body in sorted(files.items()))


def related_links(root, home):
    errors = []
    docs = [home / x for x in (*CORE, "sweep.md", "sessions/README.md")]
    kb = (root / INDEX).parent
    docs.extend(path for path in kb.rglob("*.md") if path != kb / "sweep.md")
    for path in sorted(set(docs)):
        text = read(path)
        if not text.strip():
            errors.append(f"{path.relative_to(root)} is empty")
        fence = ""
        for number, line in enumerate(text.splitlines(), 1):
            if line.lstrip().startswith(("~~~", chr(96)*3)):
                marker = line.lstrip()[:3]
                fence = "" if marker == fence else fence or marker
                continue
            if fence:
                continue
            for raw in re.findall(r"\[[^\]]*\]\((<[^>]+>|[^\s)]+)", line):
                target = urlsplit(raw.strip("<>"))
                if not target.path or target.scheme or target.netloc or target.path.startswith("/"):
                    continue
                dest = (path.parent / unquote(target.path)).resolve()
                if root not in (dest, *dest.parents) or not dest.exists():
                    errors.append(f"{path.relative_to(root)}:{number} broken local link {raw}")
    return errors


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args],
                                   stderr=subprocess.DEVNULL).decode("utf-8", "replace")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", action="store_true", help="print mandatory guidance")
    parser.add_argument("--reviewed-guidelines", action="store_true",
                        help="update only the guidelines digest after reviewing a deliberate change")
    parser.add_argument("--base", help="also guard policy and project guidance against a Git revision")
    args = parser.parse_args()
    home = Path(__file__).resolve().parent
    root = home.parent if home.name == ".agent" else home.parents[1]
    subdir = home.relative_to(root).as_posix()
    if subdir not in {".agent", ".agent/badwater"}:
        raise ValueError("Run the installed check from an onboarded project")
    entry = block(read(root / "AGENTS.md"))
    current = {"AGENTS.md": entry, **{name: read(home / name) for name in PIN}}
    expected = read(home / LOCK)
    errors = []
    actual = fingerprint(current)
    pending = False
    if ("<!-- badwater:knowledge-seed -->" in read(root / INDEX)
            and "<!-- badwater:project-seed -->" not in current["guidelines.md"]):
        errors.append("replace the knowledge seed with evidence or verified gaps")
    if "<!-- badwater:needs-evidence -->" in current["guidelines.md"]:
        errors.append("finish onboarding with verified project guidance and a knowledge index")
    if args.reviewed_guidelines and actual != expected and not errors:
        def fixed_part(data):
            return [x for x in data.splitlines() if not x.endswith("  guidelines.md")]
        if fixed_part(actual) != fixed_part(expected):
            raise ValueError("other protected files changed, cannot refresh project guidance")
        if not current["guidelines.md"].strip():
            raise ValueError("empty project guidance")
        pending = True
        expected = actual
    if actual != expected:
        change = set(actual.splitlines()) ^ set(expected.splitlines())
        names = {line.partition("  ")[2] for line in change}
        errors.append("protected content changed, review " + ", ".join(sorted(names)))
    errors.extend(related_links(root, home))
    if args.base:
        ref = git(root, "rev-parse", "--verify", "--end-of-options", args.base + "^{commit}").strip()
        for name in (LOCK, "guidelines.md"):
            path = git(root, "rev-parse", "--show-prefix").rstrip("\n") + subdir + "/" + name
            prev = git(root, "show", ref + ":" + path).replace("\r\n", "\n")
            if prev != read(home / name):
                errors.append(f"review change since {ref[:12]} in {path}")
    top = next((p for p in (root, *root.parents) if (p / ".git").exists()), None)
    if top:
        private = subdir + "/sessions/local/"
        if git(root, "ls-files", "-z", "--", private):
            errors.append("private session data is tracked, investigate before committing")
        if not git(root, "check-ignore", "--no-index", "--", private + "probe").strip():
            errors.append("session directory is not ignored")
        for path in ["AGENTS.md", INDEX, *(subdir + "/" + name for name in {*CORE, *PIN, LOCK})]:
            if subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--", path], check=False).returncode == 0:
                errors.append("required file is ignored " + path)
    if errors:
        raise ValueError("\n".join(errors))
    if pending:
        (home / LOCK).write_text(actual, encoding="utf-8")
    if args.context:
        print(entry)
        for name in CORE:
            print("\n---", name, "---\n" + read(home / name))
        print("\n---", INDEX, "---\n" + read(root / INDEX))
    print("Badwater OK · entry, protected files and local links checked. Review scoped instructions and semantics separately.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Badwater check failed · {exc}")
