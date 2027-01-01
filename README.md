# Gridline

Gridline is a Python and NiceGUI workbench for designing digital circuits and connecting them to a virtual city. Build a controller from gates and registers, inspect its logic at each clock edge and see the resulting vehicle, barrier or elevator movement.

![Gridline city and live signals](docs/images/city.png)

## Host a live demo

[Deploy to Render](docs/render.md) using the included [Free web service Blueprint](render.yaml). Each hosted page has independent simulation state and temporary saves. Export designs before refreshing. Local VS Code sessions retain their file-based saves.

## Start in VS Code

Install Python 3.14 and the Microsoft Python and Python Debugger extensions. Open the **Gridline folder** in VS Code. In the integrated PowerShell terminal run the following commands once.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Choose **Python → Select Interpreter** from the Command Palette and select `.venv\Scripts\python.exe`. Press **F5** with **Gridline · Local simulator** selected. The browser opens at [127.0.0.1:8080](http://127.0.0.1:8080). Stop with Shift+F5. A terminal launch also works.

```powershell
.\.venv\Scripts\python.exe main.py
```

On macOS or Linux use `python3 -m venv .venv` and replace the executable above with `.venv/bin/python`. If the port is occupied, use `main.py --port 8081`. Use `--no-browser` for a headless launch. Runtime dependencies are listed in [requirements.txt](requirements.txt). The framework serves its own browser assets locally.

## Build a circuit

Open **Circuit Studio**. Toggle A on the editable full adder and follow the changing wires into the sum and carry LEDs. For a physical demonstration, select **Examples → Parking garage**, click **Arrival** and step twice. The first edge admits the vehicle. The next captures its sensor pulse and updates the seven-segment display.

![Live garage counter and seven-segment decoder](docs/images/garage.png)

- **50 component types** cover logic, arithmetic, routing, memory, clocks, sensors, displays and actuator outputs.
- **Five environments** include guarded intersection control, emergency priority, a parking garage, four-floor dispatch and railway protection.
- **Seven challenges** supply starter terminals, test vectors or physical trials, hints, editable solutions and live demonstrations.

[Editor guide and simulation semantics](docs/circuits.md) · [Elevator](docs/images/lift.png) · [Railway](docs/images/rail.png)

## Explore traffic control

Start **Guided demo** or select **Reset** to begin at tick zero. The opening view has already simulated 28 seconds at seed 24. **Step** advances a single edge and ten 100 ms movement updates. Choose an approach and select **Traffic** for five more cars or **Ambulance** for a priority request. Changes made while paused wait for the next clock edge.

The two directions must pass through yellow and all-red clearance. Try **Fault → Conflicting greens** to see the raw proposal and effective lamps diverge. **Recover** schedules a return through clearance. In **FSM Studio**, change the all-red timer to 3 seconds, apply the controller and step through reset. A locally saved controller lives at `~/.gridline/controller.json`. The [example](docs/examples/controller.json) demonstrates an ordered hold rule.

## Inspect the design

| Workspace | Experiment |
| --- | --- |
| City | Select any junction, change the control policy, replay inputs or run the 100-vehicle load case. |
| Circuit Studio | Start from a blank canvas or an example. Map a circuit to sensors and actuators, inspect its timing and save the design as JSON. |
| FSM Studio | Edit phase codes, timers and ordered predicates. Trace the live register and export the design with a self-checking hardware testbench. |
| Logic Analyzer | Inspect a retained clock edge. Compare raw and protected outputs, export the trace or reopen a recorded CSV. |
| Compare | Run a paired experiment or a five-seed batch. Inspect history, final queues and the complete CSV or JSON report. |

[Interview walkthrough](docs/demo.md) · [Studio screenshot](docs/images/studio.png) · [Logic Analyzer screenshot](docs/images/analyzer.png) · [Comparison screenshot](docs/images/compare.png)

## Measured results

Two 300-second replays at seed 11 show how the controller choice interacts with demand. Both policies receive identical starting vehicles and scheduled arrivals within each pair.

| Demand | Trips completed, fixed → adaptive | Mean stopped seconds per completed trip | Pending outside |
| --- | ---: | ---: | ---: |
| Mixed | 250 → 256 | 12.64 → 10.76 | 0 → 0 |
| Rush hour | 338 → 324 | 20.41 → 23.90 | 19 → 33 |

Mean wait excludes unfinished trips. Check total stopped time and remaining demand alongside it. [All 20 paired runs](docs/benchmarks.md) include trace identifiers. Reproduce the reports with `python -m gridline.benchmark` using the project interpreter.

## Engineering notes

[Controller and state table](docs/controller.md) · [Architecture](docs/architecture.md) · [Hardware export](docs/hardware.md) · [Verification](docs/verification.md) · [Testing and contributions](CONTRIBUTING.md) · [Progress](progress.md)

The app runs on the local Python server. No cloud service, API key or frontend build is required. Inter, IBM Plex Mono and Lucide assets ship with their licenses in [assets](assets). The city is an original isometric projection. The model excludes turns, pedestrians and lane changes. All demand is synthetic. Motion is straight-through in a single lane per direction with finite receiving space. This is an educational model with illustrative timings, unsuitable for operating road infrastructure.
