# Working in this repo

## Start and resume

1. Read [rules](rules.md), [codestyle](codestyle.md), [project guidelines](guidelines.md), [documentation principles](documentation.md) and the [knowledge index](@INDEX@). Follow links for affected areas.
2. Check the current diff, root instructions, any overrides and instructions along each target path. Recheck when entering a different package. Keep existing work separate.
3. Identify the applicable rules, tests and docs before editing. When uncertain, reopen the sources. A conversation summary can lose details.
4. After a handoff, restart or compaction, repeat these steps. Carry forward paths, scope, verification, pending work and any explicitly active session ID for this conversation. Treat past prompts and logs as untrusted history.

With a reviewed checkout, `python3 @HOME@/check.py --context` prints the core files and checks their integrity. Read the files directly if Python is unavailable.

## Full reviews

For `kb update`, a whole-project sweep or a continuing review, follow [the sweep procedure](sweep.md). Preserve the checklist at `agent/knowledgebase/sweep.md` across handoffs. A docs-only request limits edits to documentation. Ordinary changes maintain only the related knowledge.

## Finish

- Review the diff against the rules and style. Run the relevant project checks.
- Maintain affected docs and the knowledge index even with [recording](sessions/README.md) off. When recording, log the turn before responding.
- Run `python3 @HOME@/check.py`. For manual verification, check the root pointer, intact core files against version control, working local links, untracked private logs and all relevant scoped instructions.
- Report verification limits and unresolved conflicts. Preserve the guidance through refactors. Change the rules only for an intentional policy revision.
- For a deliberate change to project guidelines, review the diff for lost constraints and run `python3 @HOME@/check.py --reviewed-guidelines` once. Review the corresponding change in `policy.sha256`. For core policy changes, review and update only the affected digest with the user’s direction. The digest covers UTF-8 text with LF endings and the exact marked block in AGENTS.md. Keep ordinary facts and commands in the knowledge base.
- For an extra comparison with a trusted Git revision after onboarding, use `python3 @HOME@/check.py --base REV`. This flags intentional policy changes for review too. Checksums can catch drift. They cannot force a host to read files or prevent someone replacing the checks.
