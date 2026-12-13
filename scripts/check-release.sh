#!/usr/bin/env bash
# Verify both the checkout and precisely what a user would unpack. Never publish.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
scratch=$(mktemp -d "${TMPDIR:-/tmp}/badwater-release.XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
mkdir "$scratch"/{home,tmp,packed,extracted}
clean() {
  env -i PATH="$PATH" HOME="$scratch/home" TMPDIR="$scratch/tmp" LANG=C.UTF-8 \
    PYTHONDONTWRITEBYTECODE=1 GIT_CONFIG_NOSYSTEM=1 PI_OFFLINE=1 \
    npm_config_offline=true npm_config_update_notifier=false npm_config_fund=false \
    "$@"
}
test_package() {
  clean npm test
  clean npm run test:pi
  clean bash bin/try.sh --check
}
clean node --version
clean python3 --version
clean pi --version
test_package
name=$(clean npm pack --ignore-scripts --silent --pack-destination "$scratch/packed")
archive="$scratch/packed/$name"
tar -tzf "$archive"
# npm's files list includes directories. Refuse untracked additions and links.
clean python3 - "$archive" <<'PY'
from pathlib import Path
import subprocess, sys, tarfile
tracked = set(subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0"))
seen = set()
with tarfile.open(sys.argv[1]) as archive:
    for member in archive:
        path = member.name.removeprefix("package/")
        if (not member.isfile() or not member.name.startswith("package/")
                or path not in tracked or path in seen or ".." in Path(path).parts
                or path.startswith("/") or Path(path).is_symlink()
                or archive.extractfile(member).read() != Path(path).read_bytes()):
            sys.exit(f"Unexpected package member: {member.name!r}")
        seen.add(path)
    expected = {p for p in tracked if p.startswith(("skills/", "extensions/", "bin/", "tests/", "docs/"))}
    missing = (expected | {"package.json", "README.md"}) - seen
    if missing:
        sys.exit(f"Missing package members: {sorted(missing)}")
PY
tar -xzf "$archive" -C "$scratch/extracted" --strip-components=1
(cd "$scratch/extracted" && test_package)
if [[ $# -eq 1 ]]; then
  mkdir "$1" # Existing candidates must remain untouched.
  cp "$archive" "$1/"
  cp -R "$scratch/extracted" "$1/package"
  cp scripts/try-nix.sh "$1/try.sh"
  (cd "$1" && sha256sum "$name" try.sh > SHA256SUMS)
  printf 'Verified package: %s/%s\nNix trial: %s/try.sh\n' "$1" "$name" "$1"
fi
