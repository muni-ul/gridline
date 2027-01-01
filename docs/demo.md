# An 88-second walkthrough

Open City, keep the tab visible and select **Guided demo**. It starts a fresh reference run. The times below are approximate wall times from a local browser run. Use the simulation clock to locate the exact edges.

| Wall time | Edge | What to show |
| --- | ---: | --- |
| 0–15 s | 0 | Follow J-01. Point to its blue outline and the active node. The lights decode a three-bit register. |
| 15–34 s | 15 | Five vehicles join each east–west approach. Watch a stopped queue raise the detector input. A request has to wait for minimum green. |
| 34–48 s | 34 | The demo pauses on yellow and steps through clearance. Notice that the two all-red states have different codes. The register remembers which direction should go next. |
| 48–63 s | 45 | An ambulance enters from the west. Follow the highlighted route across two crossings. Priority changes the next decision while each junction enforces clearance. Playback moves to 2×. |
| 63–76 s | 75 | Compare runs a separate 300-second experiment on identical arrivals. At mixed seed 11, adaptive completes 256 trips versus 250. Check the 18 versus 24 unfinished trips, too. |
| 76–88 s | 101–125 | FSM Studio opens and the clock stops at 125. Trace D through the flip-flops to Q and the lamp decoder. A new input at the next edge can change the predicted transition. |

## Two useful follow-ups

**Can the controller fail safely?** Return to City, pause and select Fault → Conflicting greens. Step once. Open Logic Analyzer and select Raw & effective. The proposal has both greens high. The guard drives both axes red. Choose Recover in City and step through clearance.

**Does adaptive control always win?** In Compare select Rush hour, seed 11 and 300 s. Run the comparison. Adaptive completes 324 trips versus 338 for fixed timing. It leaves 33 vehicles outside versus 19. Local queue decisions can change downstream congestion. Inspect history and repeat across the other four seeds before drawing a conclusion.

Save a draft in Studio before switching workspaces. Applying a draft resets simulation time and measurements. Comparisons use the last applied definition.
