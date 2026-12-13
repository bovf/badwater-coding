# Codestyle

Optimize for the next person making a change. Favor simplicity, performance, consistency, clarity and readability. Use the project's idioms. Record justified exceptions in the project guidelines.

## C1 · Reduce cognitive load first

Pick a real task someone new might perform. Trace it from entry to outcome. Identify which facts belong to the problem and which the implementation forces the reader to remember. Remove needless translations, distant flags, ordering assumptions, repetition of policy and jumps between files. Prefer a direct, boring sequence over clever syntax. Favor familiar language features. A useful simplification makes a change easier to predict, debug, test or undo.

Compare the path before and after the edit. What can a reader now safely ignore? Which other modules could still change the result? Never grade a design by a universal line, file or working-memory limit. See [Artem Zakirullin's cognitive-load guide](https://github.com/zakirullin/cognitive-load) for background.

## C2 · Design data and ownership first

State valid states, units, ownership, initialization, lifetime and access patterns. Represent absence deliberately. Prefer native optional results for a missing lookup and an explicit inactive state when it belongs in the state machine. Avoid invented sentinel numbers. Handle new variants exhaustively. Default to immutable bindings. Keep mutation with its owner.

Initialize every value before exposing it. Use defaults intentionally. Scratch buffers can expose only their initialized region. Avoid clearing unused capacity merely to overwrite it. For shared resources name acquisition, cleanup, concurrency, limits and failure behavior.

## C3 · Make costs visible

Check repeated I/O, allocation, unbounded growth, round trips and contention. Measure representative paths before claiming speedups. Keep related fields together when consumed together. Favor compact field-wise layouts when a hot loop scans a subset. Consider batching, precomputation, pools and fixed capacity where the workload warrants them. Set an overflow policy. Allocate large storage at a documented lifecycle boundary. Use unordered removal only when order is irrelevant and repair every reference to a moved item.

## C4 · Distinguish outcomes

- A valid empty result or no-work condition gets a clear return.
- Invalid input or an expected operational failure gets an explicit, safe error at the right boundary. Never present a failed save as success or silently supply missing required data.
- A broken programmer invariant gets an actionable assertion or internal error. Fail visibly during development. Protect callers from recoverable failures.

Keep recovery intentional, bounded and observable. Preserve useful context without secrets. Give the domain outcome a name so callers need no private dictionary of transport codes.

## C5 · Follow accepted design

Use the approved decision and known consumers as evidence. Separate intended changes awaiting implementation from current behavior and speculative plans. Give each behavior one canonical owner. Remove replaced private code, stale wiring and obsolete settings in the same patch once callers are accounted for. Preserve supported external contracts, data and rollback requirements until a cutover is authorized. Give any required transition an owner or removal condition.

## C6 · Choose boundaries by what they hide

For each large or tangled file identify its responsibilities, state and reasons to change. **Split** when distinct policies or lifecycles can each expose a smaller coherent API. **Merge or inline** when a reader must open a chain of thin forwarding layers to follow one decision. **Keep** a substantial linear implementation together when its interface already hides the complexity. Explain the decision during a sweep.

Trace imports and consumers both ways. Respect nested module boundaries even under a shared parent. Keep private dependencies private. Curate exports. A facade should coordinate real work or shield a stable boundary. Remove obsolete imports, aliases, re-exports, registry entries and callers together. Preserve required entry points, generated contracts and extensions.

## C7 · Keep infrastructure proportional

Prefer composition when inheritance spreads behavior across ancestors. Keep core decisions testable without booting a framework. Add layers and dependencies for a concrete benefit. A little local duplication is reasonable when two policies can evolve independently. Trace changes across services before introducing network hops. Keep tooling, test fixtures and generators out of production paths. Change generated artifacts at their source.

## C8 · Name the intent

Use descriptive domain terms, local casing, verbs for actions and predicates for booleans. Prefer full words to ambiguous abbreviations. Show ownership without decorative nesting. Qualify units, variants and conversions where confusion is possible. Name policy thresholds and unusual constants. Leave obvious arithmetic readable.

## C9 · Flatten decisions

Use guard clauses for real edge cases. Keep valid no-work paths distinct from broken preconditions. Name meaningful compound conditions, preserving short-circuit evaluation, side effects and error order. Avoid hidden mutation and booleans whose meaning depends on memorizing argument positions.

## C10 · Explain the non-obvious

Make ownership and purpose apparent. Use native module docs or a concise file header when useful or required. Explain constraints, unusual decisions and external quirks. Remove commentary that narrates obvious operations. Refresh docs when ownership, public behavior or important assumptions change.

## C11 · Show the behavior

Use focused deterministic tests for contracts, edges, failures and regressions. Establish observable behavior before structural changes. Cover implicit dependencies such as ordering and retry behavior. Use native formatters and analyzers. Keep batches reviewable and compare results after each one.

## C12 · Make configuration describe the domain

Define the meaning, unit, source and validation of a tunable. Group a true interval under one quantity with lower and upper bounds. Keep independent thresholds separate. Use the precision the domain needs. For randomness, distinguish the seed, a shared sample and derived scales or offsets. Reuse a sample only for intentional correlation. Preserve it across snapshots or reconstruct from stable identity when reproducibility matters. Document independent sampling where ambiguity would change behavior.

## C13 · In and Out at the top

In/Out mode: adaptive

A reader opening a module should be able to answer two questions before reading implementation. **In** — which dependencies does it use? **Out** — what may a caller use? Keep required preambles first, including licenses, build tags, directives, package declarations, docstrings and future imports. Then group native imports, show the smallest accurate public surface, and put implementation below. Native declarations count. Literal labels are optional.

- **adaptive** is the default. Do this for new and meaningfully changed modules when it makes the boundary easier to find. Skip redundant lists on obvious tiny modules, tests, scripts or private files. Leave unrelated files alone.
- **strict** requires both answers at the start of each in-scope first-party module. When syntax ties visibility to definitions, put the public definition first, use a real companion interface, or add one short header naming the API and where it lives. State “none” only where an empty side would be ambiguous. Record genuine language, toolchain or scoped exceptions in project guidelines.
- **off** skips this layout rule and its audit findings. C6 dependency hygiene and local language rules still apply. Change the project mode only on explicit request.

### Write the boundary once

| Language or boundary | In | Out |
| --- | --- | --- |
| JavaScript or TypeScript ES modules | Static imports in evaluation order | Group named exports and type exports above definitions where supported. Preserve default exports and live bindings. |
| Python | Module docstring, future imports, grouped imports | Put an intentional `__all__` near the imports if it fits the package. Check wildcard consumers before introducing it. Otherwise lead with public definitions or a short module docstring. |
| Zig | Private `const In` for dependencies when idiomatic in the repo | Curated `pub const Out` before private implementation. Preserve existing import paths and public names. |
| Go, Java, C# | Native package and imports or using directives | Lead with the exported type, interface or function. Where visibility is distributed, use a short module overview naming the entry points. Preserve package-level visibility. |
| Rust, C, C++ | Native uses, modules or includes | Use an existing `pub use` surface, interface or public header. Keep linkage and visibility unchanged. |
| Nix, Terraform and declarative systems | Function arguments or the module's actual input schema | Prefer the returned attributes or output definitions. Refer to the real interface when it spans files. Skip pure data. |

```js
// In
import { cents } from "./money.js";

// Out
export { invoiceTotal };

function invoiceTotal(items) {
  return items.reduce((sum, item) => sum + cents(item.price), 0);
}
```

Never move lazy, platform-specific, cyclic or side-effecting dependencies just for position. Explain a consequential deferred dependency briefly near the top. Do not invent wrappers, duplicate declarations in comments, change initialization order, expose private helpers or manufacture a new public API to fit the format. Respect native formatters. Exclude generated and vendor files.

During audits and sweeps, compare the opening section with actual dependencies, public declarations, re-exports and consumers. Repair stale links in both directions. Check importability, public names and initialization behavior before and after refactoring. Report strict omissions with evidence. Treat adaptive suggestions as optional when the boundary is already clear. Keep the header and relevant knowledge current in the same patch.
