"""Inspect a project, prepare Badwater guidance, or inventory a code and docs audit."""
import argparse
import collections
import json
import os
import re
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"
CHECK = runpy.run_path(str(ASSETS / "check.py"))
BEGIN, END = CHECK["BEGIN"], CHECK["END"]
LOCK, PIN, INDEX = CHECK["LOCK"], CHECK["PIN"], CHECK["INDEX"]
VENDORS = {".agent", ".agents", ".claude", ".cursor", ".windsurf", ".github", ".gemini",
           ".codex", ".pi", ".aider", ".clinerules", ".roo", ".opencode", ".continue",
           ".kiro", ".augment", ".zed", ".junie", ".trae", ".amazonq", ".kilocode"}
RULES = {"agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md",
         "contributing.md", ".cursorrules", ".windsurfrules", ".clinerules", ".aider.conf.yml",
         "copilot-instructions.md", ".goosehints", "opencode.json", "codeowners", "agent.md",
         "architecture.md", "instructions.md", "styleguide.md", "codestyle.md", "documentation.md", "readme.md"}
TOOLS = {"dockerfile", "makefile", "justfile", "taskfile.yml", "taskfile.yaml", "build.zig",
         "flake.nix", "package.json", "deno.json", "cargo.toml", "go.mod", "go.work", "pom.xml",
         "pyproject.toml", "setup.py", "requirements.txt", "gemfile", ".editorconfig",
         "cmakelists.txt", "composer.json", "pubspec.yaml", "build.gradle", "build.gradle.kts",
         "mix.exs", "workspace", ".pre-commit-config.yaml", "global.json", ".gitlab-ci.yml"}
SKIP = {".git", ".hg", ".svn", ".venv", "venv", "__pycache__", "node_modules", ".terraform",
        "vendor", ".cache", ".next", ".tox", "target", "dist", "coverage", ".gradle",
        ".mypy_cache", ".pytest_cache", "zig-out", ".zig-cache", ".direnv"}
SOURCE = {"py", "go", "js", "jsx", "ts", "tsx", "mjs", "java", "kt", "rs", "c", "cpp", "cc", "h",
          "hpp", "zig", "cs", "swift", "php", "rb", "lua", "sh", "bash", "dart", "scala", "ex", "exs",
          "pl", "m", "fs", "fsx", "sql", "vue", "svelte", "nix", "tf", "yaml", "yml", "json", "toml",
          "css", "html", "r", "jl", "hs", "clj", "groovy", "gradle"}
DOCS = {"md", "mdx", "rst", "adoc", "txt"}
SKELETON = {"README.md":"guide.md", "rules.md":"rules.md", "codestyle.md":"codestyle.md",
            "guidelines.md":"project.md", "documentation.md":"documentation.md",
            "sweep.md":"sweep.md", "sweep.py":"sweep.py",
            "sessions/README.md":"sessions.md", "check.py":"check.py", "session.py":"session.py"}
HINTS = [
    ("C4", re.compile(r"^\s*except\b[^:\n]*:\s*pass\b|\bcatch\s*(?:\([^)]*\))?\s*\{\s*\}|\bexcept\s*:\s*$")),
    ("C10", re.compile(r"\b(?:FIXME|HACK|XXX)\b")),
    ("R5", re.compile(r"\b(?:TODO|TBD|FIXME|Lorem ipsum)\b", re.IGNORECASE)),
]


def asset(name):
    return (ASSETS / name).read_text(encoding="utf-8")


def private(path):
    name = path.name.lower()
    return (name.startswith((".env", ".netrc", ".npmrc", ".pypirc", "id_rsa", "id_ed25519"))
            or re.search(r"(^|[._-])(creds?|credentials?|tokens?|passwords?|secrets?)([._-]|$)", name)
            or path.suffix.lower() in {".pem", ".key", ".p12", ".pfx", ".jks", ".tfstate"}
            or any(part.lower() in {"secrets", ".secrets", ".ssh", ".aws", ".gnupg", ".kube",
                                    "kubeconfig", "credentials"} for part in path.parts)
            or "sessions/local/" in path.as_posix())


def available(root, path):
    return path.resolve() == path and (path == root or root in path.parents) and not path.is_symlink()


def candidates(root, excluded):
    if (root / ".git").exists():
        data = subprocess.check_output(["git", "-C", str(root), "ls-files", "-z", "--cached",
                                        "--others", "--exclude-standard", "--", "."])
        items = {os.fsdecode(value) for value in data.split(b"\0") if value}
        # Ignored local guidance can still affect an agent. Inspect its presence only.
        for name in VENDORS | {"AGENTS.md", "AGENTS.override.md", "CLAUDE.md", "GEMINI.md"}:
            if (root / name).exists():
                items.add(name)
        return sorted(items)
    items = []
    def fail(error):
        raise error
    for parent, dirs, names in os.walk(root, onerror=fail):
        base = Path(parent)
        for name in dirs[:]:
            path = base / name
            rel = path.relative_to(root)
            if name in SKIP or private(rel) or path.is_symlink() or (path / ".git").exists():
                dirs.remove(name)
                excluded[rel.as_posix() + "/"] = "excluded tree, symlink or separate repository"
            elif name in VENDORS:
                items.append(rel.as_posix())
        items.extend(str((base / name).relative_to(root)) for name in names)
    return sorted(items)


def inventory(root, audit):
    excluded, guidance, tools, files, hints = {}, [], [], [], []
    counts = collections.Counter()
    for item in candidates(root, excluded):
        path, rel = root / item, Path(item)
        name = path.name.lower()
        ext = path.suffix.lower().lstrip(".")
        skip = next((i for i, part in enumerate(rel.parts) if part in SKIP), None)
        if skip is not None:
            excluded["/".join(rel.parts[:skip + 1]) + "/"] = "build, dependency or metadata tree"
            continue
        if private(rel):
            counts["private paths excluded"] += 1
            continue
        if not available(root, path):
            excluded[item] = "symlink or external"
            continue
        if not path.is_file():
            if name in VENDORS and path.is_dir():
                guidance.append(item + "/")
            else:
                excluded[item] = "missing, non-regular or submodule"
            continue
        vendor = next((i for i, part in enumerate(rel.parts[:-1]) if part in VENDORS), None)
        if vendor is not None:
            guidance.append("/".join(rel.parts[:vendor + 1]) + "/")
        if (name in RULES or name.endswith((".instructions.md", ".mdc")) or
                (vendor is not None and ext in {"md", "mdc"} and "sessions" not in rel.parts)):
            guidance.append(item)
        if (name in TOOLS or name.endswith((".csproj", ".sln", ".lock", ".cabal"))
                or ".github/workflows/" in item or "lint" in name or "prettier" in name):
            tools.append(item)
        counts[ext or "no extension"] += 1
        if not audit:
            continue
        if (path.stat().st_size > 1024 * 1024 or name.endswith((".min.js", ".min.css", ".lock"))
                or name in {"package-lock.json", "yarn.lock", "pnpm-lock.yaml"}):
            excluded[item] = "over 1 MiB, minified or lockfile"
            continue
        if ext not in SOURCE | DOCS and item not in tools:
            files.append([item, "other", None])
            continue
        try:
            content = path.read_text(encoding="utf-8")
            if "\0" in content:
                raise ValueError()
        except ValueError:
            excluded[item] = "binary or non-UTF-8"
            continue
        lines = content.splitlines()
        kind = "doc" if ext in DOCS else "source"
        files.append([item, kind, len(lines)])
        if kind == "doc" and not content.strip():
            hints.append([item, 1, "R5", "empty document"])
        if any("generated" in line.lower() and "do not edit" in line.lower() for line in lines[:6]):
            hints.append([item, 1, "C7", "generated, locate source"])
            continue
        handler = None
        for line_no, line in enumerate(lines, 1):
            if ext == "py" and line.strip() and not line.lstrip().startswith("#"):
                if handler and re.match(r"^\s*pass\s*(?:#.*)?$", line):
                    hints.append([item, handler, "C4", "inspect empty error handler against the contract"])
                handler = line_no if re.match(r"^\s*except\s+[^:]+:\s*(?:#.*)?$", line[:4096]) else None
            for rule, pattern in HINTS:
                if (kind == "doc") == (rule == "R5") and pattern.search(line[:4096]):
                    hints.append([item, line_no, rule, "inspect manually"])
    report = {"guidance":sorted(set(guidance)), "tooling":tools, "counts":dict(counts),
              "excluded":excluded, "selection":"Git tracked and non-ignored untracked at repo root, otherwise filesystem walk"}
    if audit:
        report.update(files=files, hints=hints, note="Triage only. Review all file kinds and exclusions for semantic coverage.")
    print(json.dumps(report, indent=None if audit else 2, ensure_ascii=True))


def ensure_path(root, path):
    if not available(root, path):
        raise ValueError(f"unsafe or symlinked destination {path}")
    for parent in path.parents:
        if parent == root:
            break
        if parent.exists() and not parent.is_dir():
            raise ValueError(f"expected a directory at {parent}")
    if path.exists() and not path.is_file():
        raise ValueError(f"expected a regular file at {path}")


def home_for(root, text):
    if BEGIN in text or END in text:
        block = CHECK["block"](text)
        for home in [".agent/badwater", ".agent"]:
            if f"(./{home}/README.md)" in block:
                return home, True
        raise ValueError("unrecognized Badwater entry, review manually")
    for home in [".agent", ".agent/badwater"]:
        base = root / home
        if (base / LOCK).exists():
            raise ValueError("existing Badwater policy without its pointer, recover from history")
        occupied = False
        for key in (*SKELETON, "sessions/.gitignore"):
            path = base / key
            if (key == "sessions/.gitignore" and path.is_file() and available(root, path)
                    and path.read_bytes() == b"/local/\n"):
                continue
            if path.exists() or path.is_symlink():
                occupied = True
                break
        if not occupied:
            return home, False
    raise ValueError("both agent directories contain conflicting files, review before integrating")


def put(root, path, body, original=None):
    ensure_path(root, path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
    try:
        temp.write_bytes(body.encode("utf-8"))
        if original is None:
            # Publish only a complete file and never replace a concurrent creation.
            os.link(temp, path)
        else:
            if path.read_bytes() != original:
                raise ValueError(f"{path} changed during planning")
            temp.chmod(path.stat().st_mode & 0o777)
            temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def write_batch(root, entries, move=None):
    """Undo completed writes on failure without clobbering concurrent edits."""
    made, done = [], []
    moved = False

    def parents(path):
        ensure_path(root, path)
        for folder in reversed(path.relative_to(root).parents):
            target = root / folder
            if not target.exists():
                target.mkdir()
                made.append(target)

    try:
        if move:
            old, new = move
            parents(new)
            if new.exists():
                raise ValueError("knowledge destination changed during planning")
            old.rename(new)
            moved = True
        for path, body, original in entries:
            parents(path)
            put(root, path, body, original)
            done.append((path, body, original))
    except BaseException as error:
        conflicts = []
        for path, body, original in reversed(done):
            try:
                ensure_path(root, path)
                if original is None:
                    if path.read_bytes() != body.encode("utf-8"):
                        raise ValueError("concurrent change")
                    path.unlink()
                else:
                    put(root, path, original.decode("utf-8"), body.encode("utf-8"))
            except (OSError, ValueError, RuntimeError):
                conflicts.append(str(path.relative_to(root)))
        if moved:
            if old.exists() or old.is_symlink() or not available(root, new):
                conflicts.append(str(old.relative_to(root)))
            else:
                new.rename(old)
        for folder in reversed(made):
            try:
                folder.rmdir()
            except OSError:
                # A nonempty directory may contain somebody else's work.
                if folder.exists():
                    conflicts.append(str(folder.relative_to(root)))
        if conflicts:
            raise ValueError("Partial rollback; inspect " + ", ".join(conflicts)) from error
        raise


def templates(home):
    prefix = "../" * len(Path(home).parts)
    return {key:asset(name).replace("@HOME@", home).replace("@INDEX@", prefix + INDEX)
            for key, name in SKELETON.items()}


def setup(root, task, apply):
    package = ASSETS.parents[2]
    if root == package or package in root.parents:
        raise ValueError("choose a project outside the Badwater package")
    target = root / "AGENTS.md"
    ensure_path(root, target)
    before = target.read_bytes() if target.exists() else None
    text = before.decode("utf-8") if before is not None else ""
    if "\0" in text:
        raise ValueError("AGENTS.md is not plain text")
    if task == "knowledge" and BEGIN not in text and END not in text:
        home, installed = ".agent", False
    else:
        home, installed = home_for(root, text)
    base = root / home
    legacy = root / ".agent/knowledge/index.md"
    if not installed and legacy.is_file() and available(root, legacy):
        with legacy.open("rb") as file:
            if b"<!-- badwater:knowledge" in file.read(512):
                raise ValueError("standalone legacy knowledge found, reconcile topics and inbound links first")
    if installed and not (base / "documentation.md").exists():
        print(f"Previous Badwater layout at {home}. Follow the upgrade procedure before writing a second index.")
        return
    if task != "knowledge" and installed:
        print(f"Already onboarded at {home}. No files changed. Run the existing check and inspect drift.")
        return
    if task == "init" and any(p.name != ".git" for p in root.iterdir()):
        raise ValueError("nonempty directory, inspect it and use bootstrap")
    index = root / INDEX
    ensure_path(root, index)
    planned = []
    if not index.exists():
        planned.append((index, asset("knowledge.md")))
    else:
        print("Preserve", INDEX)
    files = {}
    if task != "knowledge":
        files = templates(home)
        if task == "bootstrap":
            files["guidelines.md"] += "\n<!-- badwater:needs-evidence -->\n"
        files["sessions/.gitignore"] = "/local/\n"
        entry = asset("entry.md").replace("@HOME@", home)
        files[LOCK] = CHECK["fingerprint"]({"AGENTS.md":CHECK["block"](entry),
                                             **{key:files[key] for key in PIN}})
        newline = "\r\n" if "\r\n" in text else "\n"
        final = text + (newline * 2 if text else "") + entry.replace("\n", newline)
    for key, body in files.items():
        path = base / key
        ensure_path(root, path)
        if path.exists():
            if key == "sessions/.gitignore":
                print("Preserve", path.relative_to(root))
                continue
            raise ValueError(f"collision at {path}")
        planned.append((path, body))
    if task != "knowledge":
        planned.append((target, final))
    for path, _ in planned:
        print("Append to" if path == target and before is not None else "Create", path.relative_to(root))
    if apply:
        write_batch(root, [(path, body, before if path == target else None) for path, body in planned])
        print(f"Knowledge index {INDEX}. Review generated files and ground the content in evidence.")
    else:
        print("Preview only. Use --apply to write.")


IO_MODE = re.compile(r"^In/Out mode: (adaptive|strict|off)$", re.MULTILINE)


def policy(root):
    read = CHECK["read"]
    text = read(root / "AGENTS.md")
    home, installed = home_for(root, text)
    if not installed:
        raise ValueError("onboard this project first")
    base = root / home
    current = {"AGENTS.md": CHECK["block"](text), **{key:read(base / key) for key in PIN}}
    if CHECK["fingerprint"](current) != read(base / LOCK):
        raise ValueError("policy drift, preserve and reconcile local edits manually")
    return base, current


def revise(root, base, current, changes, apply):
    changed = {base / name: body for name, body in changes.items() if current[name] != body}
    if not changed:
        return
    lock = base / LOCK
    changed[lock] = CHECK["fingerprint"]({**current, **changes})
    for path in changed:
        ensure_path(root, path)
        if not apply:
            print("Review", path.relative_to(root))
    if not apply:
        print("Preview only. Use --apply after review.")
        return
    originals = {path:path.read_bytes() for path in changed}
    if policy(root) != (base, current):
        raise ValueError("policy changed during planning")
    write_batch(root, [(path, body, originals[path]) for path, body in changed.items()])


def configure_io(root, mode, apply):
    base, current = policy(root)
    style = current["codestyle.md"]
    found = IO_MODE.findall(style)
    if len(found) != 1:
        raise ValueError("missing or ambiguous In/Out mode, inspect the policy and run upgrade")
    if mode:
        revise(root, base, current, {"codestyle.md":IO_MODE.sub("In/Out mode: " + mode, style)}, apply)
    print(json.dumps({"io":mode if mode and apply else found[0]}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=["inspect", "init", "bootstrap", "audit", "knowledge", "io"])
    parser.add_argument("mode", nargs="?", choices=["adaptive", "strict", "off"])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--apply", action="store_true", help="write onboarding files")
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("choose a project directory")
    if args.task == "io":
        configure_io(root, args.mode, args.apply)
    elif args.mode:
        parser.error("mode applies only to io")
    elif args.task in {"inspect", "audit"}:
        inventory(root, args.task == "audit")
    else:
        setup(root, args.task, args.apply)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Badwater · {exc}")
