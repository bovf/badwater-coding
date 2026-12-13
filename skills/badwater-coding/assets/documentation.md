# Documentation principles

Treat docs as a public interface to the project. Give each durable fact an authoritative home. Maintain it in the same patch as its implementation and tests. Session recording is independent.

## Write for a task

- Start the knowledge index with what the project does and where a change begins. Route common questions to an owner, a source path or symbol and a verification step. Keep detail in linked topics.
- Describe the system where it crosses boundaries. Follow input, decisions, state, side effects and failure paths. Explain lifecycle, constraints and the reason a boundary exists. Link to the actual contract, test or configuration.
- Distinguish current behavior, accepted changes awaiting implementation, proposals and historical decisions. Preserve the reason for past decisions. Flag a contract discrepancy as a possible bug until resolved.
- For commands, give the working directory, prerequisites, invocation and expected result. Identify anything unverified. Keep one working example for each meaningful case.
- Prefer the shortest explanation that removes uncertainty. Cut duplicated tutorials, file-by-file paraphrases, obsolete steps and implementation trivia. Keep necessary warnings and tradeoffs. Use the project's vocabulary and documentation conventions.

## Review both directions

1. Walk from each documented claim to its implementation, configuration and test. Check links, anchors, commands and examples.
2. Walk back from changed behavior, public contracts, operational requirements and accepted decisions to their documentation. Find missing knowledge and stale references across the whole repo.
3. Try a real maintenance task using the index. Fix missing steps and unnecessary jumps. Verify any examples that are safe to run. Keep private prompts, credentials, personal data and temporary work notes out of durable guidance.
4. For a full sweep follow [the review procedure](sweep.md). The checklist tracks coverage separately from permanent documentation.
