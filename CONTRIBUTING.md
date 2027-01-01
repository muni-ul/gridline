# Contributing to Gridline

Use Node 24 LTS and `npm ci`. Keep the npm lockfile in sync with dependency changes. Format TypeScript and CSS with `npm run format`.

- Keep the simulation pure, serializable and deterministic. Derive display state from snapshots. Browser timers must never enter the controller or alter demand.
- Cover each change with a fixture or browser assertion. Include a failing case for safety changes. Reproduce experiments with the same input trace on both sides.
- Keep the reference cycle, register codes and clearance constraints documented. Record observable behavior changes and remaining limitations in progress.md.
- Run `npm run check`, then `npm run test:e2e` against the resulting build. Check keyboard access, reduced motion, a phone viewport and a wide desktop for UI changes.
- Submit cohesive commits. Exclude generated output, private briefs, credentials and local configuration. Do not publish a deployment or change repository visibility as part of a code change.
