# Implementation and verification log

## M0 · Reproducible baseline

- Added the Vite + React shell, strict TypeScript, npm lockfile, lint/format rules, Chromium harness and CI. Recorded decisions and contribution guidelines.
- Implemented the headless register fixture in `src/engine/controllers` and shared data model in `src/engine/types.ts`. T01/T05 cover the initial fixed cycle and D → Q transfer under steady inputs.
- Node 24.24.0 LTS, npm 11.6.2. `npm run check` passed typecheck, lint, 1 unit test and production build. `npm run test:e2e` passed 1 Chromium test.
- No known fixture defects. Next, connect a single junction to live controls, motion, traces and safety logic.

## M1 · One live intersection

- SIM-01, CTRL-01/02, ENG-01 and the live preview of ENG-02. Added motion, scenarios and controller interlocks in `src/engine` and `src/scenarios`. Added the isometric Canvas renderer, clock controls, state graph, metrics and trace in `src/render`, `src/ui` and `src/views`. The shared network code can already be exercised with four nodes in unit tests.
- `npm run check` passed strict compilation, lint, 23 tests and the production build. `npm run test:e2e` passed 4 Chromium checks. T01–T11 cover replay, timing, lamp behavior, fault injection, priority, receiving capacity, count conservation and waiting. Reviewed desktop and phone screenshots and corrected trace and zoom overlap.
- [Single intersection](docs/images/single.png). Next, activate and verify the four-junction city, including the guided tour. Straight routes only.
