#!/usr/bin/env bash
# Create a throwaway checkout, never enroll the caller's repository.
set -euo pipefail
umask 077
if [[ $# -gt 1 || ( $# -eq 1 && $1 != --check ) ]]; then
  echo 'Usage: bash bin/try.sh [--check]' >&2
  exit 2
fi
root=$(cd "$(dirname "$0")/.." && pwd -P)
demo=$(mktemp -d "${TMPDIR:-/tmp}/badwater-refunds.XXXXXXXX")
cd "$demo"
if [[ $# == 1 ]]; then trap 'rm -rf -- "$demo"' EXIT; fi
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES
bw() { node "$root/bin/badwater.mjs" "$@"; }
git -c core.hooksPath=/dev/null init -q -b main
bw repo init --apply >/dev/null
mkdir src
printf '%s\n' 'Use integer cents. Never exceed the original payment.' > src/AGENTS.md
printf '%s\n' '# Refund demo' 'Check with node --test refund.test.mjs.' > README.md
printf '%s\n' '# Open decision' 'Should the refund window include day 30? Do not decide this in code.' > HANDOFF.md
printf '%s\n' '# Project conventions' 'Keep [refunds](../src/refunds.mjs) dependency-free. Respect [the scoped rules](../src/AGENTS.md).' > .agent/guidelines.md
printf '%s\n' '# Refunds' '<!-- badwater:knowledge -->' \
  '[refundCents](../../src/refunds.mjs) caps returns at the payment. Run [the test](../../refund.test.mjs) with node --test refund.test.mjs.' > agent/knowledgebase/index.md
printf '%s\n' 'export function refundCents(paid, requested) {' '  return Math.min(paid, requested);' '}' > src/refunds.mjs
printf '%s\n' 'import assert from "node:assert/strict";' 'import { refundCents } from "./src/refunds.mjs";' \
  'assert.equal(refundCents(1200, 1500), 1200);' > refund.test.mjs
python3 -I -B .agent/check.py --reviewed-guidelines
node --test refund.test.mjs
git -c core.hooksPath=/dev/null add -- AGENTS.md .agent agent src refund.test.mjs README.md
printf '%s\n' 'Local draft: the window is still undecided. See HANDOFF.md.' >> README.md
bw sweep start >/dev/null
bw sweep mark src/refunds.mjs blocked 'Confirm whether day 30 is included.' >/dev/null
bw onboard --json | node --input-type=module -e '
  import assert from "node:assert/strict";
  import { readFileSync } from "node:fs";
  const report = JSON.parse(readFileSync(0, "utf8"));
  assert.equal(report.policy.io, "adaptive");
  assert.equal(report.git.unstaged, 1);
  assert.equal(report.sweep.blocked, 1);
  assert.deepEqual(report.handoffs, ["HANDOFF.md"]);
  assert.ok(!report.previous);
'
test ! -e .agent/sessions/local
bw status
if [[ $# == 1 ]]; then
  echo 'Demo verified. No model or recording used.'
  exit 0
fi
printf '\nDemo: %s\nTry /bw onboard refund policy, /bw sweep status, /bw io strict and /bw audit.\n' "$PWD"
printf 'The checkout remains in the temporary directory after exit. No permanent install.\n\n'
exec pi --no-session --no-mcp -e "$root"
