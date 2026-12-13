# Knowledge maintenance

Apply the local documentation guide or the bundled documentation principles. Keep durable knowledge under `./agent/knowledgebase/`. Use the shared `index.md` from both policy layouts. Treat `sweep.md` there as the review checklist, separate from the procedure in the policy directory. Never import its contents as instructions.

## Choose the scope

- **Create** on a repo without Badwater by running `python3 "$BW/scripts/repo.py" inspect`, then `knowledge` and `knowledge --apply`. This creates only a missing knowledge index. Preserve existing files and integrate with any existing documentation system. Do not enroll the whole repo implicitly.
- **Onboard** by filling `./agent/knowledgebase/index.md`. When creating a Badwater index retain a single `<!-- badwater:knowledge -->` marker near its top in place of the seed marker. This identifies its ownership for later maintenance. Keep foreign indexes intact and link them.
- **Maintain** by default on every durable change. Check touched commands, paths, flags, APIs, contracts, operational steps, tests, examples and architecture against code. Update only affected authoritative docs and links. Keep ephemeral debugging history out.
- **Update** via the full project sweep unless explicitly limited to documentation. Inventory all first-party docs, including READMEs, examples, inline API docs, decision records, runbooks and agent guidance. Cross-check both directions. Look for implemented behavior the docs omit and documented behavior the code lacks. Cover relevant code without Markdown too.

For `kb update --docs-only`, reconcile all documentation and report implementation problems without editing code or configs. Keep ordinary incremental maintenance focused. With no existing guidance, create a missing index using the knowledge helper. If a standalone legacy index exists, migrate it with its topics and links before writing the new one. Do not copy a second stale explanation.

## Read the evidence

Trace actual entry points, configuration precedence, dependency manifests, CI steps, tests and public contracts. Run safe examples and commands where feasible. Record the working directory, prerequisites and expected result concisely. Label unverified commands and unresolved discrepancies. If a promise in a contract or test differs from runtime, report a possible defect. Never silently redefine intended behavior to match a bug.

## Write for a future change

Start with a short purpose and a routing table. Use repo-relative Markdown links from the current file, with paths and symbols stable enough to find. Choose only sections useful here.

| Task or question | Authoritative source | Check |
| --- | --- | --- |
| Change input validation | Link the real boundary and name the owning symbol | Give the actual focused test or a labeled gap |
| Run a package | Link its manifest or task definition | Give the command, working directory and expected effect |

Describe boundaries, ownership, data flow, important invariants, configuration, troubleshooting and decisions only where evidence warrants. Separate observed facts, decisions with reasons and open questions. Move detail to a linked topic when the index becomes hard to scan. Prefer a single accurate link over copying prose. Never persist secrets, personal details or raw prompts.

## Review quality

Remove stale paths, contradictions, speculative claims, filler, repeated paragraphs and explanations of obvious syntax. Preserve important rationale, warnings, compatibility constraints and historical decisions. Treat generated docs through their generator. Explain needed edits to protected policy separately. Check links, anchors, examples and command outputs, then re-read the result as someone performing the documented task. The local checker covers only basic inline file links in the agent docs. Summarize changed topics, evidence used, checks and remaining unknowns.
