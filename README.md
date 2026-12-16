# Badwater Coding

A local package for the Pi coding agent. It ships a native Pi extension, two portable skills for development and new-session briefings, and the same project rules, session recorder and review tools for all supported clients.

## Try 0.4.1-rc.1 without installing

From the checkout or the unpacked package, run:

```sh
bash bin/try.sh --check  # offline fixture, no account, cleans up on success or exit
bash bin/try.sh          # interactive Pi in a fresh temporary Git checkout
```

The interactive trial loads the package once with `pi -e`, uses your existing Pi
provider and disables Pi session persistence and MCP for this run. Other enabled
user extensions and provider policies still apply. It makes no permanent install.
The printed temporary checkout remains available after exit; do not put real
data in it. The launcher never runs setup in your current repo.

1. Try `/bw doctor`, then `/bw onboard refund policy`. Expect the day-30 decision,
   scoped rule, local README draft and blocked review, **not** a code change.
2. Use `/bw sweep status` and `/bw io strict`. Check the footer and run
   `git diff -- .agent` in the demo; only style and its fingerprint should change.
3. Try `/bw audit`. Use `/bw refactor` only if you want changes. The model-backed
   commands need a configured provider. Recording remains off unless you opt in.

In an existing checkout, use `pi -e /absolute/path/to/badwater-coding` for one run
and choose `/bw onboard`. Do not run `init` or `bootstrap` in this package.
For Nix-managed homes, use the consumer's tested profile instead of the installer.

## Install

Use Pi, Node.js 22.19 or later, Python 3.9 or later and Git. The package uses the Node and Python standard libraries and Pi's own TypeBox runtime. No dependency installation, API key or build step is needed for the package. Pi needs its normal model configuration for agent work.

From the directory containing the download, on Linux or macOS choose a fresh permanent directory. Pi loads the local path in place.

```sh
BW="$HOME/.local/share/badwater-coding"
mkdir -p "$BW"
tar -xzf badwater-coding-0.4.1-rc.1.tgz -C "$BW" --strip-components=1
pi install "$BW"
pi list
```

Open Pi in the project. If Pi is running, use `/reload`. Review the project before granting trust. Run `/badwater doctor`, then `/bw onboard` for a read-only briefing. Use `/bw bootstrap` to install repo guidance or `/bw init` in an empty project.

To install all supported clients in one operation, use the following in place of the Pi install step. It also works after Pi is installed.

```sh
node "$BW/bin/badwater.mjs" install all --dry-run
node "$BW/bin/badwater.mjs" install all
node "$BW/bin/badwater.mjs" doctor all
```

The installer calls the real Pi CLI and links both skill directories for companion clients. Existing foreign skill directories are preserved. Installation does not change application code, sign in, modify a project's AGENTS.md or enable recording. Keep the unpacked folder in place.

## Start a new session

Open Pi in the checkout and run `/bw onboard`. The agent reads the current project and gives a short briefing. For example, `/bw onboard billing refunds` asks it to trace the refund path, identify relevant rules and local edits, and flag unresolved decisions. It ends with a suggested next step and a verification command. It does not start work on the suggestion.

| Request | What to expect |
| --- | --- |
| `/bw onboard` | Read-only overview of purpose, code paths, rules, current changes, open work and next step |
| `/bw onboard packages/api` | Prioritize one directory, topic or subsystem |
| `/bw onboard --session 0123456789abcdef` | Include changes and checks from up to three recent turns of this exact local session. Substitute your own ID. |
| `/bw bootstrap` | Install project guidance into an existing checkout |
| `/bw session resume ID` | Explicitly reconnect an open recording when desired |

The briefing works in managed and unmanaged repos. It can read public handoffs and a saved review without creating or syncing a checklist. The agent checks what is currently true and flags mismatches. Git history, documentation, handoffs and pending items are evidence, never automatic authorization to continue work.

Pi also prompts the model to quietly orient on its first request in a trusted, managed project and after compaction. Opening Pi alone does not make a model request. The explicit command requests the visible briefing. The model still has to read the project and exercise judgment.

**Portable use.** Pick `badwater-onboard` from the client's skill selector or ask `badwater-coding onboard`. Pi also accepts `/skill:badwater-onboard`. A separately installed copy of just the main skill includes the same procedure. When the helper cannot run, use applicable guidance, public docs, source and local Git evidence manually.

**Local snapshot.** Run this from the checkout or a subdirectory. Output is structured evidence for the agent, without a model call. The default is formatted JSON. The flag selects compact JSON.

```sh
node "$BW/bin/badwater.mjs" onboard --json
```

The snapshot lists guidance and handoff paths, policy fingerprint status, C13 mode, working tree counts, a bounded file sample, recent commit IDs and dates, and saved sweep progress. It groups untracked directories, skips submodule internals and omits common sensitive paths. Git-free projects have no Git summary. Review saved sweep data against the actual files before resuming.

Session logs are skipped by default. A request with `--session ID` checks the selected log's chain and any referenced attachment hashes locally. It returns recent changes, tests and entry or linked commit IDs. It omits prompts, request summaries and attachment contents. Treat the output as private. This option also works with a closed ID and never resumes recording. A recorder already enabled for the current conversation still follows its normal turn policy.

## Commands in Pi

`/bw` and `/badwater` are aliases. The standard Pi invocation `/skill:badwater-coding audit` also works.

| Command | Outcome |
| --- | --- |
| `/bw onboard [focus]` | Catch up on a repo in a fresh session without changing it |
| `/bw status` or `/bw io` | Read project readiness, In/Out mode and recording state |
| `/bw io adaptive`, `/bw io strict` or `/bw io off` | Save the project’s In/Out preference |
| `/bw doctor` | Check workspace recognition, Python and recording mode locally |
| `/bw init` | Set up a new project |
| `/bw bootstrap` | Inspect an existing project and integrate its conventions |
| `/bw upgrade` | Review a previous layout and migrate supported templates |
| `/bw audit` | Inspect code and docs without requesting changes |
| `/bw refactor` | Implement and test justified improvements |
| `/bw kb create` | Create the knowledge index, even without onboarding |
| `/bw kb update --docs-only` | Reconcile documentation and report code issues |
| `/bw kb update` or `/bw sweep` | Review every in-scope file and directory, refactor, update docs and verify |
| `/bw sweep resume` | Continue from the existing checklist |
| `/bw sweep status` | Read saved progress locally |
| `/bw session on` | Start casual recording |
| `/bw session gestapo` | Record prompts with change summaries |
| `/bw session full --summary-only` | Record summaries and line evidence, with support for commit links |
| `/bw session full --whole-prompts` | Explicitly re-enable whole prompts in full mode |
| `/bw session status` | Show the current session ID and state |
| `/bw session off` | Stop immediately and close the ID |
| `/bw session resume ID` | Explicitly reconnect an open ID after a restart |

Work commands delegate to the agent. Add instructions after a workflow, for example `/bw refactor focus on the payment boundary and preserve the API`. The doctor, saved sweep status and native session controls run locally. Use native session commands one at a time. A full review can modify code and configuration. Choose audit or docs-only when those edits are outside scope.

## In and Out

On a managed project, the language-neutral question is whether a reader can identify dependencies and the public API before following implementation. C13 in [codestyle.md](skills/badwater-coding/assets/codestyle.md) describes the native approach in each language. Here is an ES module with named exports.

```js
// In
import { taxed } from "./tax.mjs";

// Out
export { due, refund };

const feeCents = 300;

function due(cents) {
  return taxed(cents) + feeCents;
}

function refund(cents) {
  return taxed(cents);
}
```

Keep a module's valid preamble first. In Python an existing `__all__` may express the boundary. A Go file can start with imports followed by the public type or function. A C++ library can point at its public header. Never force a runtime dependency to load early, introduce an export or break an interface just for position.

| Pi command | Project preference |
| --- | --- |
| `/bw io adaptive` | Default. Use the pattern on new and changed modules when helpful. Skip redundant headers. |
| `/bw io strict` | Require up-front dependencies and public surface for owned modules. Use native interfaces or a brief overview when necessary. Honor documented scope exceptions. |
| `/bw io off` | Skip the layout requirement. Continue checking stale imports and accidental exports. |

These local commands update only the mode line in the project's `codestyle.md` and the matching policy fingerprint. Review both in Git. From another client run `node "$BW/bin/badwater.mjs" io strict` or invoke the skill with `io strict`. Use `/bw audit` to review existing code, or `/bw refactor` to request changes. The preference guides the agent and its reviews. The policy checker verifies file integrity and links. Language-specific analysis and tests are still needed to verify code.

## Indicator

Pi adds one independent status entry beside other extensions. It appears at startup, refreshes as work settles and stays visible when recording stops. Use `/bw status` if a narrow terminal or custom footer hides extension text.

```text
🌊 BW ON · IO AUTO · REC OFF
🌊 BW ON · IO STRICT · REC FULL (SUM) · ✓ 2 recorded
🌊 BW ON · IO AUTO · REC CASUAL · ✓ 1 recorded · ⏳ pending
🌊 BW ON · IO AUTO · REC CASUAL · ✓ 1 recorded · ⚠ 1 missed
```

- **BW ON** means the project has a recognized entry, matching core policy fingerprints and a readable knowledge index. Run the full project check for the other protected files and links. A badge cannot verify a model's adherence.
- **READY** means the extension is available for onboarding. **UPGRADE** indicates an older project. **CHECK** means the core could not be verified or onboarding still needs evidence. **LOCKED** means Pi has not granted project trust.
- **IO AUTO**, **STRICT** and **OFF** identify the C13 preference. The recording control is independent. **REC OFF**, **CASUAL**, **GESTAPO** or **FULL** show the live Pi session. **(SUM)** on gestapo or full means summary-only. Casual always uses summaries. Active sessions also show recorded turn count (**✓ N recorded**), an in-flight indicator (**⏳ pending**), and any unrecorded settled turns (**⚠ M missed**).
- **T3 Code** can show Pi extension status near the composer when using the Pi provider. Other providers use their own capabilities.

### Other status lines

Read the project from any subdirectory. A companion process cannot infer the active Pi conversation safely. Its output omits REC and its JSON uses `"unknown"` for recording state (never implying `"off"`). In Pi, use the native `badwater_status` tool to inspect live recording state. The indicator never reads session logs. The Node package also exports `getStatus` and `formatStatus` via `badwater-coding/status` for custom frontends.

```sh
node "$BW/bin/badwater.mjs" status
node "$BW/bin/badwater.mjs" status --json
# {"project":"on","io":"adaptive","recording":"unknown","summaryOnly":null}
```

**Claude Code and Antigravity CLI** support opt-in status commands on Linux and macOS. Regular skill installation leaves user settings alone. The following commands target user settings, use Node from PATH and preserve other JSON keys. They reformat plain JSON. A pre-existing custom status line, linked settings file or unsupported JSON format stops the operation. Choose either client or both.

```sh
node "$BW/bin/badwater.mjs" indicator install claude antigravity --dry-run
node "$BW/bin/badwater.mjs" indicator install claude antigravity
```

Restart the chosen client. Antigravity CLI keeps its built-in line as well. If you have an existing renderer, pipe its original JSON input into `node "$BW/bin/statusline.mjs"` inside the renderer and include the output alongside your other indicators. To undo, run `node "$BW/bin/badwater.mjs" indicator remove claude antigravity` before moving or deleting the package. Removal recognizes only the exact configuration it installed.

**OpenCode** has an optional local TUI adapter for versions supporting `@opencode/plugin/tui` and `prompt.footer.status`. On compatible versions run `node "$BW/bin/badwater.mjs" indicator install opencode`. This adds the absolute unpacked package path to the `plugins` array in `~/.config/opencode/cli.json` or the XDG equivalent. You can also add the path manually.

```json
{"plugins":["/home/you/.local/share/badwater-coding"]}
```

This adapter reads the local project directory every five seconds while the footer is mounted. Use it for local workspaces only. On OpenCode releases with a different plugin API use the shared status command. Use `node "$BW/bin/badwater.mjs" indicator remove opencode` to disable the adapter.

**Codex** can read the shared command from a shell or external status renderer. The package leaves its built-in status item list alone.

## Upgrade from 0.4.0

Test in a fresh directory first. Keep the original archive. Do not mix package
versions in one profile. To update a permanent install, review local changes,
remove any optional indicators and client links with the old copy, and install
the candidate from its own stable location. Keep the old copy for rollback.
In a previously managed project, preview the portable helper update:

```sh
node "$BW/bin/badwater.mjs" upgrade
# After reviewing the preview:
node "$BW/bin/badwater.mjs" upgrade --apply
python3 .agent/check.py  # use .agent/badwater/check.py for a collision layout
```

The recognized recorder and sweep helpers and their fingerprints are updated.
Review custom copies manually. Policy writes attempt to restore completed
changes on a write failure; this is not crash recovery. Inspect any partial
rollback warning before retrying. Recordings, knowledge and C13 mode stay intact.

## Upgrade from 0.3.0

Replace the unmodified installation with the contents of the new archive at the same path. Preserve any local modifications. Reload Pi with `/reload` and try `/bw onboard`. This feature needs no project migration. To add the standalone briefing shortcut to other clients, repeat the install command for the specific companion clients you already use. The main skill also accepts `onboard` without a second link.

## Upgrade from 0.2.0

Replace the installed package files at the same path if they are unmodified. Keep any local edits separately. Use Pi's `/reload`, then `/bw upgrade` in each existing managed repo. For a direct local preview run `node "$BW/bin/badwater.mjs" upgrade` from the repo root, then repeat with `--apply`. The update checks the saved policy, updates recognized style and sweep templates, and preserves local guidance, knowledge, recording data and an existing mode. Resolve custom template conflicts explicitly. A previous legacy knowledge layout also needs the migration described in [onboarding](skills/badwater-coding/references/onboarding.md).

## Other clients

| Client | Install target | Personal location | How to use |
| --- | --- | --- | --- |
| Pi | `pi` | Package registered by Pi | `/bw bootstrap` |
| T3 Code | `t3` | The Pi installation on the T3 server | Select Pi as provider, then type `$` and pick badwater-coding |
| Codex | `codex` | `~/.agents/skills/badwater-coding` | `$badwater-coding audit` |
| Claude Code | `claude` | `~/.claude/skills/badwater-coding` | `/badwater-coding audit` |
| OpenCode | `opencode` | `~/.config/opencode/skills/badwater-coding` | Ask it to load the badwater-coding skill and audit the repo |
| Antigravity | `antigravity` | `~/.gemini/config/skills/badwater-coding` | `/badwater-coding audit` or request it by name |

The table shows the main skill. The installer places `badwater-onboard` beside it. Install specific clients with `node "$BW/bin/badwater.mjs" install codex claude`. Use `companions` for the four non-Pi clients. The installer honors CLAUDE_CONFIG_DIR and XDG_CONFIG_HOME. OpenCode and Pi can also see shared Agent Skills locations. Reusing the same target keeps guidance consistent.

For one local project append `--project /absolute/project/path`. The installer uses a project Pi declaration and/or local links in `.agents/skills`, `.claude/skills` and `.opencode/skills` depending on your selection. These links are machine-specific. Do not commit absolute symlinks for teammates. For a portable vendored installation copy both `skills/badwater-coding` and `skills/badwater-onboard` to the appropriate project skills directory instead of linking. Do that in a clean destination. The link installer will leave a manually copied directory alone.

Claude Code can load root instructions on every startup with an optional import. After onboarding, preview and apply it once.

```sh
node "$BW/bin/badwater.mjs" bridge-claude /path/to/project --dry-run
node "$BW/bin/badwater.mjs" bridge-claude /path/to/project
```

For remote T3 Code, install Badwater on the machine running the provider using the same account and `PI_CODING_AGENT_DIR` as the Pi instance. Enable Pi under Settings → Providers. Open a new thread in the relevant worktree. T3 uses provider discovery. With another provider, install that provider's skill as well. Choose the skill in the provider's picker if a slash alias is unavailable. T3 can ask for approval to run extension tools.

## Project conventions

The root AGENTS.md points to `.agent/README.md`, or `.agent/badwater/README.md` where names collide. Rules, style, documentation standards, project conventions and verification helpers live under that policy directory. The knowledge base is at `./agent/knowledgebase/index.md`. Full sweeps persist decisions in `./agent/knowledgebase/sweep.md`. Public progress and private session recording are independent.

Pi adds a short reminder before requests in trusted onboarded workspaces and requests a fresh read on startup and after compaction. The reminder references the actual files. Those files remain the authority. Run `python3 .agent/check.py --context` to validate and display them. Adjust the path for the fallback layout. Host settings and model behavior can affect adherence.

## Session privacy and Git

- Recording starts off in every new Pi context. Use an explicit `/bw session` command to opt in. New conversations, forks and extension reloads do not silently attach a previous ID. Use the printed ID to resume an open recording.
- Pi always exposes read-only `badwater_status` so the model can verify live project and recording state directly without guessing from standalone CLI output. While recording is enabled, Pi also exposes `badwater_record` and `badwater_link`. The model must provide a summary and checks. The native extension passes the available user text to the local recorder only for whole-prompt modes. Transformed, queued or sensitive requests can fall back to summaries. If a completed run is about to settle without a recording, the extension injects one hidden pre-settlement reminder via `agent_before_settle` before giving up and emitting a warning (and incrementing the missed counter). There is no background transcript collector.
- The portable skill uses the same Python recorder through the agent. Use one recording path per conversation. Companion clients do not run the Pi extension.
- Logs and large text attachments stay in the policy directory under `sessions/local/<ID>/`. They are Git-ignored, local and unencrypted. Pattern redaction is incomplete. Use casual or summary-only for sensitive tasks. Host transcript settings are separate.
- Full mode can involve agent-created local commits when authorized. The extension itself never stages, commits or pushes. The record tool returns session and entry trailers. The link tool verifies both against a real commit and stores its SHA and changed line ranges. Your existing Git policy and explicit no-commit constraints still apply.

## Verify and remove

```sh
cd "$BW"
npm test
npm run test:pi
```

The second command launches a real Pi process with an isolated home, a temporary Git repository and a loopback model fixture. It needs no paid model. From a Git checkout, `bash scripts/check-release.sh` runs the tests and demo on both the source and a freshly extracted npm package. Pass a new absolute output directory to keep the tested tarball. The GitLab verification job runs that same script with Node 22.24.0 and Pi 1.10.0. After verification, protected `main` pushes sync source to [GitHub](https://github.com/bovf/badwater-coding) and [Codeberg](https://codeberg.org/bovfbovf/badwater-coding). No job publishes packages. See [verification](docs/verification.md) for what was tested.

Remove any optional indicators first, then remove the clients you installed before deleting the package directory.

```sh
node "$BW/bin/badwater.mjs" remove all
```

For Pi alone use `pi remove "$BW"`. For project installs use the same `--project` path and client selection. Removal leaves the project instructions, knowledge base, optional Claude import and recorded sessions intact.
