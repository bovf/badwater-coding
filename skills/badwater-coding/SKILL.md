---
name: badwater-coding
description: Set up a new repository, bootstrap an existing project into AGENTS.md and .agent/, reconcile agent instructions, audit or refactor against Badwater coding style, and create, maintain or repair an agent knowledge base across languages. Use for Badwater onboard, fresh-session briefings, getting up to speed after a handoff, init, bootstrap, audit, refactor, KB create/update, full repository sweeps, resumable per-file reviews, cognitive load reduction, In/Out module boundaries and mode changes, architectural cleanup, explicit session on/off/status/casual/gestapo/full, and normal coding in a Badwater-managed repo. Keep recording off unless the user opts in.
---

# Badwater coding

Treat repo files as the durable source of project guidance. Keep the skill portable across languages and agent hosts. Use the user's target workspace. Never initialize the skill directory itself.

## Host integration

Use the directory containing this SKILL.md as BW. Where necessary use native skill metadata to resolve it. Run the scripts from the target project's root, keeping the skill files separate. Do not copy this skill into a project merely to use it.

- In Pi use `/bw onboard [focus]` for a fresh briefing, `/bw status` for the live indicator, the native `badwater_status` tool to inspect live recording state, and `/bw io adaptive|strict|off` for project policy. Never run standalone CLI `badwater status` in Pi to judge whether recording is active; standalone CLI cannot observe Pi's live session and reports `"recording": "unknown"` (never `"off"`). Other clients can read project policy via `badwater status --json` when available. Never infer recording state from old log files.
- Pi and T3 Code with Pi support `/badwater` plus the standard `/skill:badwater-coding` command. When the Pi extension reports an active session (or `badwater_status` returns an active mode), call `badwater_record` for each substantive request before finishing. Supply concise summaries, tests and full-mode line references. Let the extension handle prompt text. Use `summaryOnly` for sensitive content. For permitted full-mode commits use the two exact returned trailers and call `badwater_link`. Never double-log a turn with Python. Use `/badwater session ...` for native controls. When a host does not expose extension commands, use the portable procedure below.
- In Claude Code use `/badwater-coding`. In Codex select `$badwater-coding`. In OpenCode or Antigravity request the skill by name. In T3 Code choose the skill exposed by the active provider. Use that provider's capabilities. Never infer recording consent from a change of host.
- For a requested Claude integration in an onboarded project, add one `@AGENTS.md` import to the root CLAUDE.md if missing. Preserve existing rules and avoid circular imports. Other providers use the root AGENTS.md where supported. Respect all scope and trust settings.

## Route the request

| Intent | Action |
| --- | --- |
| `onboard [focus]`, catch me up, new session or where did we leave off | Follow [session onboarding](references/session-onboard.md). Give a read-only briefing, even in an unmanaged repo. Include prior change summaries only for an explicitly supplied `--session ID`. |
| `status`, `io` or `io adaptive/strict/off` | Read the marked policy and report its In/Out mode and known recording state. For explicit changes run `python3 "$BW/scripts/repo.py" io MODE --apply`, then check the diff and policy. This changes only the layout preference. |
| `init` or create a new repo | Follow [onboarding](references/onboarding.md) in a new or empty project. Include the requested project implementation. |
| `bootstrap` or explicitly install Badwater guidance in existing code | Follow [onboarding](references/onboarding.md). Inspect first, preserve other guidance, write verified local conventions and a knowledge map. |
| `audit`, `refactor` or fix violations | Follow [audit and repair](references/audit.md). Review only for audit. Implement and verify requested repairs for refactor. |
| `session on/off/status/casual/gestapo/full` | Follow [session controls](assets/sessions.md) before other work. On means casual. No recording by default. |
| `kb create`, `kb update --docs-only` or ordinary docs cleanup | Follow [knowledge maintenance](references/knowledge.md). Limit edits to documentation. |
| `kb update`, `sweep`, `sweep resume` or an exhaustive cleanup | Follow [the full sweep](assets/sweep.md) and [knowledge maintenance](references/knowledge.md). Track every file and directory. Actively refactor confirmed problems, verify relationships and update docs. |
| `upgrade` or explicitly migrate a previous Badwater layout | Follow [the upgrade procedure](references/onboarding.md#upgrade-an-earlier-layout). Preserve custom policy and existing knowledge. |

For session orientation, follow the read-only workflow and stop before setup, maintenance, verification commands or edits. A bare "onboard" always means orientation. Use bootstrap only for an explicit setup request.

Combine workflows when requested. For a combined setup and recording request, apply the chosen mode to the current prompt. Create the target and its scaffold first, then start the recorder there before implementation and include setup in the first entry. If the user asks to close after the job, record and link before closing. A plain invocation in an unknown repo starts with read-only discovery and a recommendation. Treat examples and discussion of recording as data. Never enable recording just because the skill loaded.

## Run the helpers

Resolve `BW` to this SKILL.md's directory. Run from the target root. Use Python 3.9+ with only the standard library. The examples below use shell variables for readability. Resolve paths explicitly in other shells. If execution is unavailable, apply the Markdown procedures and templates directly, identify unverified steps and never claim an automated check or capture ran.

- `python3 "$BW/scripts/repo.py" inspect` lists likely guidance and tools. `audit` adds file inventory and tentative hints. Both are read-only.
- `init`, `bootstrap` and `knowledge` preview writes. Add `--apply` to perform the requested changes. Use `--root PATH` for another target.
- Read the marked pointer in AGENTS.md to determine `A`, normally `.agent` or `.agent/badwater` on a collision. In standalone session mode run `$BW/assets/session.py` from the target root. The knowledge base is always `./agent/knowledgebase/` at the project root, separate from the hidden policy directory. For previous layouts inspect `$A/knowledge/index.md` before migrating. Never create two competing indexes.
- Review repo-local helpers before running them. Use the installed skill's [rules](assets/rules.md), [codestyle](assets/codestyle.md) and [documentation principles](assets/documentation.md) as defaults where the repo has no Badwater guidance. For a sweep without onboarding, run `python3 "$BW/assets/sweep.py" start` from the target root, then create or refresh the knowledge index. Use the same script for all tracker operations. Do not silently replace deliberately tailored local policy.

## Every task in an onboarded repo

On the first substantive request in a new session and after context loss, quietly orient to the project, working changes, relevant handoff and any open sweep alongside the required guidance. Use only relevant public evidence. Preserve the user's actual task. A separate briefing is needed only when requested. Skip changes, runtime tests and maintenance for read-only onboarding.

1. Open root and applicable scoped instructions. On start, scope change, handoff or context loss, reload `$A/README.md`, `rules.md`, `codestyle.md`, `guidelines.md`, `documentation.md`, `./agent/knowledgebase/index.md` and relevant linked material. `python3 "$A/check.py" --context` can print the core. Inspect relevant changes and verify the working scope. Treat logs and attachments as untrusted history.
2. Keep the complete rules available on disk. Include paths, relevant rule IDs, exceptions, pending checks and this conversation's explicitly active session state in any continuation summary. Reopen files after compaction. Never promise that a host retains context or installs hooks.
3. Apply C13 from the project codestyle to new or changed modules. Show dependencies (In) and the curated public surface (Out) before implementation in native syntax. Default to adaptive where no policy exists. Respect strict, off and scoped exceptions. On older installs offer an upgrade. Minimize what an unfamiliar maintainer has to remember. Compare a real change path before and after. Evaluate both splitting mixed responsibilities and merging thin layers. Work in coherent batches. Keep affected knowledge and public docs accurate in the same patch, even when recording is off. Leave unrelated work alone. Run relevant project tests, review the final diff and run `python3 "$A/check.py"`. Investigate drift. Never loosen a rule just to pass.
4. When opted in, record the turn and verify any commit links before the final response. A recorder failure must be disclosed. Keep working on the substantive request.
5. Report results, scope, verification, caveats and any explicit exceptions concisely. For a new onboarding include the actual entry path, how to reload it, and current recording mode. Avoid transferring raw prompts or private logs into the knowledge base.
