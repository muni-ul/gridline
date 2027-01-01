# Architecture

## Local runtime

VS Code launches [main.py](../main.py), which binds NiceGUI to the loopback interface. Each browser connection owns a [session](../gridline/session.py). The simulator uses Python callbacks and declarative markup. Fonts, icons and scenery are local. No account or external data service is required.

## Hosted runtime

The [Render deployment](render.md) uses the same dashboard, simulation and presentation code. The hosted request guard binds browser connections and uploads to the page owner, limits upload bodies and marks HTML as private and non-cacheable. Each dashboard owns its clock, editors and temporary saves. No server-side preset file is consulted in hosted mode. The comparison queue controls access to CPU time without sharing results. See [hosting tests](../tests/test_hosting.py) and the two-visitor browser trial in [test_browser.py](../tests/test_browser.py).

## Time and state

The scheduler converts monotonic nanoseconds into one-second edges using an integer accumulator. Speed changes the wall time per edge. Simulation functions never read the clock. Each published world carries the registered lamps, the sampled inputs and ten positions plus the starting position for every moving car. SVG interpolates only between those positions. Pausing shows the authoritative end-of-step state.

Reset creates new measurements, vehicles, controls and history. Replay starts from the initial mode and queues recorded manual events in sequence order. A time-indexed Mulberry32 stream generates the same background arrivals even if a different number of vehicles is admitted. The demand seed is independent of the random stream used by the scenery generator.

## Geometry and capacity

The [network](../gridline/network.py) defines eight one-way lanes on a 1000 × 700 coordinate plane. Two gates per lane connect four crossings. A vehicle travels from one edge of the network to its destination on the opposite edge. Its position is the front bumper distance from its origin. Cars are 22 units long and require a 30-unit front-to-front gap. The stop line sits 38 units before the centre. A crossing clears after the rear bumper passes the far line.

On each substep a lane advances from front to back. Its leader, braking envelope, speed limit and the next blocked stop line limit each displacement. A driver needs a green lamp and receiving space for the entire vehicle. Each vehicle inside a gate reserves one downstream slot. Arrivals unable to enter stay in FIFO batches outside the network. A batch stores a count and the first reserved ID. It never silently loses vehicles.

An ambulance raises separate requests at both gates on its lane. Each request releases when the vehicle clears that gate. Cancelling priority leaves the vehicle on the road. Queue and emergency inputs are sampled before motion, while network totals use post-motion values.

## Display and history

[City art](../gridline/city.py) and physics share road centres. Python projects buildings, sidewalks, trees, a fountain and road markings into an orthographic view. The static cache is a PNG rendered from that SVG. The live overlay includes the selected junction, lamps and vehicle paths. The event log retains 150 entries and each controller retains 600 samples. Traffic counters accumulate over the session.

[Controller semantics, safety, timing, logic equations and rule grammar](controller.md)

## Circuit workspace

The [editor](../gridline/desk.py) belongs to the local dashboard session. It retains the design when leaving the workspace and stops the circuit clock. NiceGUI handles pointer, drag, resize and keyboard events. [Schematic geometry](../gridline/schematic.py) determines both SVG placement and hit testing. The animation layers consume actual before and after states.

[Design and Engine](../gridline/circuit.py) compile typed connections into an evaluation order. [Part definitions](../gridline/parts.py) implement bit functions and state transitions. [Inspection tools](../gridline/scope.py) read bounded history or evaluate a copy. The [challenge checker](../gridline/challenges.py) runs on independent fixtures and leaves the live design untouched.

[Plant](../gridline/plant.py) binds named sensors and actuators to the same graph. Each physical update follows a rising edge and feeds its new measurements back to the circuit. Road experiments instantiate the existing network with a guarded J-01 control callback. Other intersections continue their ordinary controller steps. The other [physical models](../gridline/machines.py) implement discrete counts, travel limits and crossing interlocks independently of the [drawings](../gridline/scenes.py).
