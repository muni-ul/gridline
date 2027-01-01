# How a crossing makes a decision

Each junction has its own state register, timer, queue measurements and emergency requests. A vehicle entering a second junction needs permission from that junction too. The road model can refuse entry even on green when the receiving lane has no room.

## Read the six states

Q is the current state code. D predicts the next ordinary state if the sampled inputs stay unchanged. Each row specifies a Moore output, meaning the lamps follow the registered state. Three bits are enough for six states because `ceil(log2(6)) = 3`. The reference reset is S5 with elapsed time zero.

| State | Q | NS R/Y/G | EW R/Y/G | Normal successor | Earliest transition |
| --- | --- | --- | --- | --- | --- |
| S0 · NS green | 000 | 001 | 100 | S1 | Green policy after 6 s |
| S1 · NS yellow | 001 | 010 | 100 | S2 | 2 s |
| S2 · All red | 010 | 100 | 100 | S3 | 1 s and zone clear |
| S3 · EW green | 011 | 100 | 001 | S4 | Green policy after 6 s |
| S4 · EW yellow | 100 | 100 | 010 | S5 | 2 s |
| S5 · All red | 101 | 100 | 100 | S0 | 1 s and zone clear |
| Illegal | 110, 111 | 100 | 100 | Explicit recovery | Fault latch |

The two all-red states look identical from the street. Their distinct codes store which direction should receive the next green. One-hot means exactly one of red, yellow and green is asserted for each axis.

## Follow a clock edge

1. The network applies ordered events, latches requests by vehicle ID and samples both approaches. A normal sensor reports whether its stopped queue is nonempty. A stuck-on detector reports at least one perceived vehicle. A stuck-off detector reports zero perceived vehicles. The inspector retains the measured count separately.
2. The controller evaluates the rules with `elapsed + 1`. A transition resets the timer to zero. A hold retains the incremented timer.
3. The registered code selects the raw lamp outputs. A separate interlock checks the candidate and can force both directions red before any motion.
4. Ten 100 ms motion updates use the effective lamps. Vehicles already in the crossing can finish. New entries require green and downstream capacity.
5. The published sample combines pre-motion sensor values with post-edge Q, the new timer, effective lamps and post-motion network metrics. Recomputing D from the updated register and the same input sample explains why D can change when the next sample arrives.

### Worked trace

Start from the reference reset. Hold an EW ambulance request high from edge 4. Give the controller a busy conflict zone on edges 9 and 10, then return it to clear. Use empty ordinary queues. The same trace occurs in either reference mode.

| Edge | State | Q | D | Elapsed (s) | Moore handoff | Mealy handoff | Interpretation |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | S5 | 101 | 000 | 0 | 0 | 0 | Reset in clearance |
| 1 | S0 | 000 | 000 | 0 | 0 | 0 | Begin NS service |
| 4 | S0 | 000 | 000 | 3 | 0 | 1 | Request visible, minimum still active |
| 6 | S0 | 000 | 001 | 5 | 0 | 1 | Next edge can end green |
| 7 | S1 | 001 | 001 | 0 | 1 | 1 | Start yellow |
| 8 | S1 | 001 | 010 | 1 | 1 | 1 | One more yellow interval |
| 9 | S2 | 010 | 010 | 0 | 0 | 0 | All-red, zone busy |
| 10 | S2 | 010 | 010 | 1 | 0 | 0 | Occupancy extends clearance |
| 11 | S3 | 011 | 011 | 0 | 0 | 0 | New clear sample permits EW |

The indicator is a teaching signal. The Moore version asserts during yellow. The Mealy version also responds to a conflicting emergency during green. It uses the current sampled input combinationally, with no extra register delay. Neither indicator drives the lamps. The trace stores one synchronous sample per second and cannot resolve sub-tick glitches.

## Choose a policy

In both modes a conflicting ambulance can end green only after the 6 s minimum. A request stays latched at each junction on its route until the rear of that vehicle leaves that crossing or priority is explicitly cancelled. Requests never remove the yellow or all-red interval. Continuous conflicting requests still give each axis its minimum green when the zone can clear.

**Fixed timer.** With no opposing emergency, each green ends at 10 s. A complete reference cycle lasts 26 s when clearance is always available.

**Adaptive.** The following priorities apply after the minimum green.

1. A conflicting ambulance requests yellow.
2. Without competing detected demand, stay green.
3. With competing demand, end green at 12 s or on the first qualifying sample if that age has already passed.
4. Evaluate the ordered green rules. The reference switches when opposing demand is at least as large as the current queue. This includes an empty current approach.
5. Hold if no rule matches.

The maximum refers to the age of green. It does not restart whenever a vehicle arrives. A stuck-off detector can conceal ordinary demand, so the service bound assumes working detection and available clearance.

## Inspect the circuit

```text
 sampled queues, detector bits, requests, timer and zone
                       |
                       v
 Q feedback ---> next-state logic ---> D[2:0]
      ^                                  |
      |                            rising edge
      |                                  v
      +---------------------------- Q[2:0] register
                                         |
                                         v
                                   output decoder
                                         |
                                         v
 faults and invalid codes --------> interlock ---> effective R/Y/G
```

For the reference encoding, the following equations decode the four permissive lamps. Here `!` means NOT, `&&` means AND and `||` means OR.

```text
NS_G = !Q2 && !Q1 && !Q0
NS_Y = !Q2 && !Q1 &&  Q0
EW_G = !Q2 &&  Q1 &&  Q0
EW_Y =  Q2 && !Q1 && !Q0
NS_R = !(NS_G || NS_Y)
EW_R = !(EW_G || EW_Y)
```

A custom encoding changes these equations. The controller uses the validated code-to-output table. The model illustrates synchronous digital logic without modeling propagation delay, analog behavior or physical sensor circuitry.

### Interlock and recovery

A conflicting pair of proposed greens is preserved in the diagnostic record while effective outputs become all-red. An illegal register code, malformed definition or occupancy timeout also latches a fault. A timeout occurs after eight consecutive occupied samples in an all-red phase. The timeout injection exercises the latch immediately. A degraded detector alone changes demand sensing and leaves the normal safety sequence in force.

The first fault retains its reason, tick, code and raw outputs. **Recover** enters the configured all-red state with elapsed time zero. It then waits for the full clearance interval and a clear zone. A recovery signal on a healthy controller has no effect on its ordinary progression.

## Edit a controller

The editor supports the six-state ring above. It rejects output assignments that violate each phase's role, illegal codes, duplicate IDs or codes, invalid reset targets, missing successor edges and unsafe jumps. A state ID starts with a letter and uses up to 12 letters, digits or underscores. State names allow up to 40 characters. Assign all six legal three-bit codes once each. Either all-red phase may be reset.

Use whole seconds. The minimum green is 6–60 s. Fixed and maximum green must each be at least the minimum and at most 60 s. Yellow is 2–10 s and all-red is 1–10 s. The clearance transitions keep their fixed predicates and use the chosen timers.

Each adaptive green state accepts 1–8 ordered rules. Each rule targets the same state or its yellow successor. At least one successor edge is required. Earlier matches have priority over later ones. Duplicate conditions and rules following unconditional `true` are rejected. An explicit hold can delay another rule. The minimum, mandatory emergency response, no-demand hold and competing-demand cap still take precedence.

| Symbol | Value during a green phase |
| --- | --- |
| `demand` | Opposing detector reports demand |
| `emergency` | An opposing emergency request is present |
| `clear` | The conflict zone is empty |
| `current`, `opposing` | Detected queue counts relative to the green axis |
| `elapsed` | State age including the edge under evaluation |
| `min`, `max` | Configured minimum and maximum green durations |

```text
condition  = term { "||" term }
term       = factor { "&&" factor }
factor     = "!" factor | "(" condition ")" | bit | integer comparison integer
bit        = "demand" | "emergency" | "clear" | "true" | "false"
integer    = "current" | "opposing" | "elapsed" | "min" | "max" | 0..999
comparison = "<" | "<=" | "==" | "!=" | ">=" | ">"
```

Conditions are limited to 160 characters and 64 tokens. The [parser](../src/engine/controllers/grammar.ts) builds an expression tree. It accepts no function calls, assignments or executable script.

The [example definition](examples/controller.json) uses a first rule `elapsed < 8 && !emergency` that holds S0, followed by `demand && opposing >= current` targeting S1. With equal detected queues and no emergency, NS stays green two seconds longer than the reference minimum. Swap the two rules to see how first-match priority changes that outcome.

## Questions for an interview

- Why would merging S2 and S5 lose information? Identify the extra bit of history a merged state would need.
- Why might D at one edge differ from Q at the next? Follow the zone-clear input on edges 10 and 11 of the worked trace.
- What can be inferred from a low mean completed-trip wait when many vehicles remain pending? Check completions, total waiting and unfinished demand together.
- What would need to change before adding turns? Enumerate the additional conflicting movements and downstream receiving lanes, then revisit the interlock and tests.

The [controller tests](../tests/controller.test.ts) exercise the reference sequence, safety faults, priority, rule validation and edited definitions.
