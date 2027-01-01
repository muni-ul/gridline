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

## M2 · Four connected intersections

- CITY-01/02, EVT-01, SAFE-01, MET-01, UX-01 and the city portion of DEMO-01 in `src/ui`, with tests in `tests/session.test.ts` and `e2e/city.spec.ts`. Four independent controllers share receiving lanes. A dispatched ambulance requests each gate on its straight corridor. Its rear bumper releases each request independently. Manual cancellation removes priority without deleting the vehicle.
- The demonstration uses seed 24. A failing replay with seed 22 exposed a tour window with no yellow. The test now requires real clearance, actual ambulance exit and no violations. `npm run check` passed with 24 tests and `npm run test:e2e` passed 5 browser tests. Inspected 1440 and 390 px captures.
- Remaining work includes the detailed analyzer, controller authoring, paired report and tour handoff to those screens. A frame at a tick boundary can briefly replay the previous motion path. The next renderer change will guard against this.

## Python migration · Simulation parity

- Preserved the previous interface and in-progress studio in the backup/typescript-react branch. The Python core in `gridline/controller.py` and `gridline/network.py` coexists with the original application until the replacement passes browser checks.
- Reproduced the original demand stream, six-state register, queued batches, guarded motion, priority corridor and measurements. `python -m pytest -q` passed 37 tests and Ruff passed. In two 600-second replays, every substep was checked for overlap, signal permission and conflicting occupancy. The 300-second seed 11 results matched for both modes in mixed and rush demand, including waits, pending demand and completions.
- Next, port and verify the interactive views before changing the entry point.
