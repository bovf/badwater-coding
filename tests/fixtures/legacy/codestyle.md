# Codestyle

Optimize for simplicity, performance, consistency, clarity, low cognitive load and readability. Use the project's idioms and tooling. State any scoped exception and its reason in the project guidelines.

## C1 · Write boring code

Choose the smallest design that expresses the real problem. Prefer a direct data flow that a maintainer can inspect, test, debug and delete. Extract a helper when it names a concept or removes repeated policy. Avoid speculative abstractions, surprising side effects and clever syntax.

## C2 · Design the data first

Describe valid states, ownership, lifetime, units and access patterns before choosing a representation. Make invalid combinations difficult to express. Prefer plain values, records, collections and variants. Model absence explicitly using the language's idioms. Initialize meaningful state before use. Default to immutable bindings. Keep mutability local.

## C3 · Make costs visible

Consider time, memory, I/O, network round trips and contention. Eliminate redundant work, unbounded growth and repeated queries. Set justified limits and define overflow behavior. For hot paths, measure representative workloads before and after. Consider compact layouts, batching, precomputation, dense arrays, pools or fixed capacity when evidence supports the tradeoff. Preserve ordering, correctness and clarity.

## C4 · Make failures actionable

Validate external input at the boundary. Return useful, safe errors for expected failures. Assert programmer invariants with enough context to diagnose the defect. Avoid silent catches, impossible fallbacks and secret-bearing diagnostics. Document intentional recovery, bound retries and release resources even on failure. Keep recoverable bad input from crashing a service.

## C5 · Move forward deliberately

Choose one canonical implementation. Delete superseded private paths and unused scaffolding in the same change once callers have moved. Avoid carrying an old design solely because it existed. Respect supported APIs, persisted data, deployed versions and rollback requirements. Give any necessary transition an owner or removal condition and verify the cutover.

## C6 · Keep boundaries small

Group related behavior under one owner. Start with one file when practical. Split at real concept boundaries. Expose a deliberate public surface and keep internals private. Use the ecosystem's normal module boundary. Make dependencies visible and avoid circular imports, automatic re-exports, needless wrappers and long chains that leak internal state.

## C7 · Separate tools from runtime

Keep development tools, generators, fixtures and test dependencies out of production artifacts and startup paths. Keep generated sources reproducible. Change the generator and regenerate through the documented workflow. Verify the shipped result when changing dependency boundaries.

## C8 · Name the intent

Use descriptive domain terms and consistent casing from local conventions. Use verbs for actions and predicates for booleans. Prefer names such as `isReady`, `hasAccess` or their idiomatic equivalents. Prefer full words to ambiguous abbreviations. Use conventional short names in tiny scopes when clearer. Include units or type distinctions where confusion is possible. Name unexplained thresholds and policy constants. Leave obvious arithmetic readable.

## C9 · Keep control flow flat

Handle invalid and edge cases early. Keep the main path easy to follow. Name compound conditions when the name explains the decision. Prefer exhaustive handling of variants. Limit nesting, flag arguments and hidden mutation. Use explicit conversions when precision or units change.

## C10 · Explain the non-obvious

Make purpose and ownership apparent through names and the public boundary. Use native module docs or a short purpose comment when useful or required locally. Explain constraints, surprising decisions, invariants and external quirks. Remove commentary that restates the code. Update module docs when ownership or durable behavior changes.

## C11 · Show the behavior

Use focused deterministic tests for contracts, boundaries, error cases and regressions. Put the smallest reproducible failing case beside a fix when practical. Test public outcomes. Use the project's formatter, compiler and lint rules for mechanical details. Keep diffs focused and reviewable.
