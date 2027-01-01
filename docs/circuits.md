# Circuit Studio field guide

## A first circuit in one minute

1. Open **Circuit Studio** and switch A on the preloaded full adder. Read Sum and Carry out, then open **Truth table**. Each row evaluates a copy of the circuit.
2. Click **Clear**. Drag Switch, NOT and LED from the library. Connect Y on the switch to A on the inverter, then Y on the inverter to A on the LED. Drag between circles or click the two ends. An open input shows amber X.
3. Click the switch. The inverter output and LED change immediately. Select a wire and choose **Probe**. Toggle twice, open **Inspect signals**, then move the cursor and export the recorded CSV.
4. Load **Decade counter** from Examples. Step through 9 → 0. Select the counter to inspect Q, its predicted next value, the active edge and the modulus. The reset switch is synchronous. Assert it across an active edge.

![Editable full adder](images/circuit.png)

## Operations

| Intent | Control |
| --- | --- |
| Place | Drag from the library or click a part to add it near the centre. Search by part or category. |
| Select | Click a body or wire. Shift-click or Ctrl-click additional bodies. Escape clears selection and cancels a wire. |
| Transform | Drag the selection, press R to rotate, D to duplicate with internal wires or Delete to remove. Snap uses 20 drawing units. |
| Navigate | Drag empty space to pan. Scroll for zoom or click the percentage to fit. Use Z and Y for undo and redo. |
| Store | Hosted saves last for the page session. Desktop Save and Load use one local slot at `~/.gridline/circuit.json`. Export and Import support independent portable designs. Clear can be undone. |
| Connect a plant | Select an environment. In Edit, add Sensor or Actuator, then choose **Map terminal** in the inspector. The mapping sets the word width. Use Split view to watch the plant. |
| Inspect | The inspector explains each selected function. Pin and state tables cover up to nine variable bits. Circuit truth tables accept up to eight variable switch, button or bus bits. Equations cover direct gate networks. |

A design file stores topology, placement, pin mappings, input settings, frequency and probes. Loading or changing topology restarts registers and the plant. Save separate design files for important revisions. Runtime memories, time, waveform history and challenge scores are transient. Moving or rotating a part preserves its connections. Reducing a splitter or joiner width removes pins outside the new range.

## What one edge means

The [engine](../gridline/circuit.py) orders combinational dependencies and cuts feedback at stored outputs. Each pass samples the same pre-edge values for every sequential element before committing any update. Derived clocks and transparent latches settle in bounded additional passes. Unstable feedback receives a diagnostic. A floating required pin, conflicting drivers or incompatible widths are errors. Unknown words propagate as X. A selector can still resolve a known selected path, and a disabled decoder drives zeros.

- Words are unsigned, one through sixteen bits. B0 is least significant. Ordinary encoders expect one-hot input. V is low on zero or invalid input. Priority encoders select the highest asserted bit.
- Clock parts share one 50% duty-cycle source. A full Step advances two half-cycles. The rate menu spans 0.25 to 10 Hz. Switches may also drive clock pins. State powers up at zero. Synchronous reset overrides enable. SR with both inputs high is invalid. Shift inserts the serial bit at B0.
- Waveform columns are settled events, including manual changes. The analyzer retains the last 512 samples. Wide buses use hexadecimal in the plot and binary at the cursor. Imported traffic traces are separate. Wire pulses indicate a sampled change and do not model physical propagation delay.
- Each design is limited to 160 parts, 1,024 wires and 32 pinned terminals plus placed probes. The router draws orthogonal paths. Dense layouts may have crossings. Only terminal connections create electrical junctions.

## Five live experiments

The laboratory owns an isolated network and clock. Returning to City preserves the original traffic session. Circuit actuators are sampled after a rising edge. Sensors update when the plant advances. One actuator must drive each required channel. Read the pending command bits beside the applied physical state.

| Example | Try it | What enforces the behavior |
| --- | --- | --- |
| Traffic sequencer | Run for 18 edges. Change the threshold bus or deliberately wire both grants high. | A modulo-18 counter and comparator request NS or EW at J-01. The [traffic controller](controller.md) enforces minimum green, yellow, clearance and occupancy. Conflicting or missing grants latch red. Correct the design and reset. |
| Emergency selector | Queue ambulances from N and W. | The selector grants NS precedence. Only actual vehicle requests receive priority. The normal controller retains clearance and controls downstream intersections. |
| Parking garage | Queue nine arrivals and then a departure. | Entry and exit pulses drive an up/down counter on the following edge. The comparator permits entry below eight. A BCD decoder drives the seven segments. The physical limit still applies if the circuit is modified. |
| Elevator dispatch | Press L2 and L4 before stepping. | A four-bit register retains calls. A priority encoder selects the highest floor. Direction and door commands drive the interlocked four-floor mechanism. It serves L4, closes, then returns to L2. |
| Railway gate | Dispatch a train while a car is crossing. Disconnect Warning and repeat. | The detection inputs drive the gate and warning. The model holds an approaching train until the gate is down, the road clears and protection is active. |

![Circuit-controlled garage](images/garage.png)

## Challenges

Select **Challenges** for seven tasks. **Requirements** shows the expected terminals, allowed components and applicable output vectors. Keep the starter labels and map all physical channels. **Check design** evaluates a separate copy. On a pass, **Try live** applies real input vectors or runs the controller. **Worked example** replaces the draft with an editable solution. Undo restores the previous design.

The combinational tasks test all binary inputs. The decade test observes 31 states. Physical trials check an 18-edge grant schedule over 37 cycles, two parking demand patterns and two pairs of elevator requests. These bounded tests demonstrate the specified cases. They cannot prove correctness for every possible input stream.

This is an educational digital model. It omits electrical loading, analog timing, metastability and physical hardware interfaces. The city gateway commands one guarded junction. FSM Studio continues to edit the six-phase traffic definition independently.
