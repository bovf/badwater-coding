# Audit and repair

Use the full sweep procedure for exhaustive cleanup. For a read-only audit keep the equivalent coverage record outside the working tree. Apply the local documentation guide and any applicable project style rules.

## Establish coverage

1. Load active guidance and exceptions. Without onboarding use the bundled rules and style as a proposed baseline. An audit alone must leave the working tree unchanged. Do not install scaffolding, run formatters in write mode or log without opt-in.
2. Run `python3 "$BW/scripts/repo.py" audit`. For large repos redirect JSON outside the repo to a private temporary file, aggregate by subtree and process bounded batches. Inspect `files` as [path, kind, line count], `hints` as [path, line, rule, reason], plus tooling, guidance and exclusions. This is triage, never a proof of compliance.
3. Reconcile with workspace manifests and tracked paths. Check custom extensions, other files, ignored sources, large files and directories named like build outputs that may contain first-party code. Inspect first-party sources omitted by heuristics manually. Avoid secrets, raw sessions, generated and vendored internals. Audit generators instead. Separate submodules and unrelated working trees. Track reviewed versus remaining packages/files and justified exclusions. If incomplete, report precise gaps rather than a clean bill of health.
4. Traverse first-party code, tests, configs, docs and build paths. Inspect entry points through data transformations to side effects, errors and consumers. Use existing read-only analyzers when safe. Confirm each hint against actual behavior, scoped language idioms and tests. A regex hit or a long file alone is insufficient.

## Review by rule

| Group | Questions |
| --- | --- |
| C1, C6, C8–C10 | Can you follow the primary path, identify ownership, understand names and change one policy in one place? Are public boundaries, exception comments and native conventions clear? |
| C2–C4 | Are states, defaults, units, validation, failure paths and resource lifetimes explicit? Are repeated I/O and allocations material for this workload? Require measurements for speed claims. |
| C5, C7, R1–R3 | Are obsolete branches truly unused? Identify supported consumers before removal. Does the runtime include dev-only tools? Does the implementation honor path-specific constraints? |
| C13 | Read the project’s In/Out mode. Can a reader see dependencies and the intended public surface up front? Verify imports, consumers and initialization. Honor scoped exceptions and skip layout checks when off. |
| C12 | Verify units, defaults, ranges, limits, randomness and configuration readers against accepted design and tests. |
| C11, R4–R7 | Check regression coverage, guidance drift, KB accuracy, public examples, private session exclusion and verification gaps. |

For large or tangled files require an explicit split, merge or keep decision and evidence. Trace a representative change through its callers before and after. Include old exports, alias chains, abandoned config and registry wiring in cleanup. A preserved public boundary must have a reason. Check that the design now requires fewer unrelated facts to modify safely.

## Report or repair

- Present actionable findings ordered by impact. For each give severity, `path:line` or symbol, rule/source, concrete evidence, consequence, smallest coherent fix and verification. Group duplicates. Separate confirmed defects from hypotheses and optional preferences. Include totals, excluded scope and checks. For an audit, stop here.
- For refactoring, establish the baseline, isolate pre-existing failures and add a focused characterization test when needed. Work in small batches by ownership. Preserve observable behavior, unrelated edits and user decisions. Do not make mechanical rewrites that fight local conventions. Escalate only consequential unresolved changes such as breaking contracts.
- Run relevant format, lint, test, build and performance checks as appropriate. Verify with a second traversal of affected paths, callers and docs. Update knowledge and record evidence of what was fixed, what remains, and why. Never claim completion solely from a clean helper run.
