# Check a controller in SystemVerilog

In **FSM Studio**, edit the draft and choose **HDL**. Extract the downloaded archive. Only validated six-phase designs can be exported. The application and the exporter run entirely in Python. To independently simulate the generated text, put Icarus Verilog and its runtime on PATH, then run these commands inside the extracted folder.

```sh
iverilog -g2012 -s gridline_tb -o sim.vvp gridline.sv gridline_tb.sv
vvp sim.vvp
```

The reference design prints `Passed 220 edges`. The testbench packs 42 input bits and checks 57 result bits after each rising edge. It stops on the first mismatch and separately rejects simultaneous non-red axes. Expected words come from the Python transition and decode functions. The sequence covers fixed and adaptive timing, changing counts, priority, occupancy, fault injection, hold and recovery. The number of edges varies with timing settings.

## Interface

- Assert synchronous reset on the first rising edge. Drive inputs before each edge and hold through sampling. One edge models one second. Each 16-bit unsigned count is gated by its sensor. A high sensor with zero count implies one waiting vehicle.
- Phase indices S0 through S5 refer to table order. Register encodings, reset clearance, timers and ordered green predicates follow the exported draft. Display names do not become HDL identifiers.
- `q` is the registered state. `d` predicts the ordinary next edge under the current inputs. Lamp words are ordered red, yellow, green. Compare raw proposals with the interlocked outputs. The handoff pins illustrate Moore and Mealy logic without bypassing clearance.
- Injection codes 00, 01, 10 and 11 select normal operation, illegal register, conflicting proposal and occupancy timeout. A fault freezes the counters and forces both directions red until recovery. The blocked counter reports the seven completed blocked intervals before the eighth edge trips the watchdog.

This export models one controller. The vehicle plant and detector generation stay in Python. Simulation checks a finite set of input sequences. FPGA synthesis, clock division, physical sensor synchronization, board assignments and hardware safety certification are outside this experiment.
