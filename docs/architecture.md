# Architecture decisions

## ADR 01 · Pure synchronous core

The clock boundary lives in TypeScript. The UI consumes serializable samples. Inputs are sampled once per rising edge. The elapsed counter increments before evaluation and resets to zero on transition. Q holds the new code. D projects one edge ahead under the same sampled conditions. A change in input before that edge can change D.

## ADR 02 · Registered lamps

One of six legal states determines the raw R/Y/G outputs. Both axes pass through clearance before a change of right of way. A separate safety interlock can veto an output. Numeric encodings are data so a graph, circuit and register can all use a single mapping.

## ADR 03 · Local delivery

Vite produces a relative-path static bundle. No application service, account or API key is needed. CI runs the same type, lint, unit, production and browser checks as development.
