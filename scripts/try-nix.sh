#!/usr/bin/env bash
# Keep the user's Pi provider, but supply the demo's tools for this process only.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd -P)
trial="$here/package/bin/try.sh"
if [[ ! -f $trial ]]; then trial="$here/../bin/try.sh"; fi
pkgs=github:nixos/nixpkgs/5845f98838c97f955775009bea141c8e442b692c
exec nix --extra-experimental-features 'nix-command flakes' shell \
  --offline --no-write-lock-file --builders "" \
  "$pkgs#nodejs_22" "$pkgs#python3" "$pkgs#git" \
  -c bash "$trial" "$@"
