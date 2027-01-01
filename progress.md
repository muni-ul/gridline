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

## Python migration · Local interactive application

- Replaced the former frontend and toolchain after 48 Python checks passed. This includes six Chromium cases for interaction, three layouts, valid and invalid editor changes and real between-edge displacement. The initial input test exposed a pressed-state label offset. The motion test exposed inconsistent SVG animation startup on repeated navigation. Native CSS now uses every sampled position and has a reduced-motion fallback.
- Added the NiceGUI entry point, Python session clock, studio and circuit, static artwork generator, animated overlay, controls, local profile script, VS Code launch settings and Python CI. Ruff and dependency checks passed. Setup is in README.md. No external data or credentials are required.
- Next, expand the trace preview into a full analyzer and add paired measurement reports.

## Python · Logic analyzer

- ENG-02 and trace CSV in `gridline/analyzer.py`. Added register, priority, raw/effective lamp and guard channels. The keyboard-accessible cursor follows or inspects any retained edge. Imported files are limited to one contiguous junction trace and never change the active world.
- `python -m pytest -q` passed 50 tests including seven Chromium cases, CSV round trips, malformed data and conflicting raw outputs. Ruff passed. Next, compare controllers on shared traces.

## Python · Paired benchmarks

- Compare runs fixed and adaptive modes on identical arrivals. Added shared-trace checks, per-seed results, final maps and CSV/JSON exports. Reproduced 20 pairs with `python -m gridline.benchmark` in docs/benchmarks.md. Seed 11 improved mixed throughput by six but lost 14 trips under rush demand.
- 58 tests passed, followed by eight focused experiment and browser checks after mobile table adjustments. Ruff passed. A timed Chromium walkthrough completed in 88.2 s at simulation tick 125. Next, verify hardware export and publish the demo guide.

## Python · Controller hardware export

- Added a validated SystemVerilog download and Python-generated self-checking bench in FSM Studio. Documented interface and limitations in docs/hardware.md.
- `python -m pytest -q -m "not browser"` passed 53 cases with Icarus Verilog on PATH. The default design passed 220 edges and a remapped design with alternative reset, timers and ordered predicates passed 236. The Studio browser case verified the archive download. An invalid five-second test fixture was rejected as designed and changed to seven. Ruff passed.

## Python · Portfolio release and high-load verification

- Added the 100-vehicle scenario and continued active interpolation at the current fraction of the clock cycle when changing selection or playback speed. Profiled the live overlay and the engine separately. See docs/verification.md for load, timing, memory samples and scope.
- Ran `python -m pytest -q --tb=short --durations=5` with Icarus Verilog on PATH. All 63 cases passed in 94.10 s, including eight Chromium cases. A previous run filled the Studio form before the reference reload completed. The test now waits for the visible confirmation and checks the draft table before saving. Ruff check, format check and pip check passed.
- Captured the four workspaces from the running app and reviewed desktop and phone layouts. Checked local Markdown links, parsed both profile logs and verified 20 pairs in each benchmark export. Added the timed demo script and linked the engineering evidence from the README. Launch locally with VS Code or Python. No static hosting step is needed.

## Guard paused time and junction selection across workspaces

Audited the loopback NiceGUI shell, per-tab session, immutable network steps and analyzer. Baseline 899624a. Added a workspace regression before introducing a second clock. Ruff, pip check and python -m pytest -q passed with 64 cases including nine Chromium checks.

## Compile typed pin graphs and propagate unknown signals

Added a rendering-independent engine with validated JSON, explicit unknown words, graph ordering and diagnostics. Three engine cases including a reverse-ordered 121-part chain plus the Chromium workspace regression passed. Ruff passed.

## Implement gates, routing, arithmetic and display decoding

Exercised binary gates, adder inputs, comparator pairs, all select and data combinations through 8-way multiplexing, decoders, encoders and bus round trips. Seven checks passed across the graph, library and Chromium workspace regression.

## Add Circuit Studio with editable schematics and portable designs

Chromium verified library drag, zoomed terminal hit tests, manual switching, grouped duplication, rotation, keyboard deletion, undo and redo, local storage and downloaded JSON reimport. Graph and workspace regressions passed alongside the editor test (five checks). Reviewed the full adder and a disconnected inverter at 1440 × 900.

## Simulate synchronous storage, latches and triggered probes

Implemented clocked state snapshots, bounded settling, live Q and next state, trigger and modulus properties and a decade counter. Twelve circuit, library and browser tests passed including simultaneous capture, both edges, clock controls and probe edits.

## Inspect circuit samples and truth tables in Logic Analyzer

Both signal views use the same bounded event history. Added binary and bus traces, cursor, sample CSV, combinational truth tables, gate expressions and active-edge tables. Fifteen focused checks passed including four circuit and traffic analyzer browser flows plus workspace continuity.

## Map circuit grants and ambulance requests into guarded city traffic

The lab uses an isolated instance of the four-junction network. Registered outputs are sampled once per rising edge at J-01. Verified clearance timing, conflict latching, invalid mappings, ambulance release and split view. Renamed the view toggle to avoid a collision with the Split bus component. All 17 selected checks passed including browser regressions.

## Drive a parking garage, lift and railway with editable circuits

Implemented physical limits, pulse-based capacity accounting, four-floor request storage, priority dispatch and crossing protection. The width checker caught a one-bit comparator wired to a two-bit floor word. Fixed the example and verified all 21 focused checks. Eight additional checks passed after the menu and garage animation review.

## Grade seven circuit challenges against simulated reference behavior

Verified all starter, solution and disconnected variants, including a T flip-flop decade, decoder tree, seven-segment gate network and machinery trials. Fixed initial challenge panel ordering discovered during browser testing. All 16 focused checks passed, including the live multiplexer walkthrough.

## Polish interactive wiring and document verified circuit workflows

Completed the ten-stage Circuit Studio expansion. Reviewed desktop and narrow layouts, separated long wire runs, added drag-to-connect previews and pin explanations, and hardened file validation. Chromium constructed a physical railway override from a blank design and verified the closed-gate sensor. The final local run passed 97 tests in 82.73 s including 17 Chromium cases and both hardware simulations. Ruff check, format check and pip check passed. See docs/circuits.md and docs/verification.md for operating limits, measured 47-component timings and reproduction steps.

## Prepare isolated Gridline sessions for a free Render web service

Added the Render Blueprint, health route, explicit asset list, browser ownership checks and temporary per-page online saves. Local disk persistence remains available in desktop mode. Reused 8,794 bytes of vehicle definitions per overlay update, reduced reconnect history, limited idle playback and queued benchmark work. The Render schema validated. Hosted pytest passed 98 cases including 18 browser checks, followed by the separate middleware policy test and two desktop save checks. Ruff and pip check passed. Visually reviewed the hosted app at 1440 × 900. See docs/render.md for initial setup and the public URL checklist.

## Align Render and Ubuntu with the supported Python 3.14 patch

The Ubuntu 26.04 runner lacked the original desktop patch release. Verified Python 3.14.11 for Linux x64 against the runner manifest and synchronized the two configuration files. Verified both v6 action tags and revalidated render.yaml against the Render schema. Application and dependency files are unchanged.
