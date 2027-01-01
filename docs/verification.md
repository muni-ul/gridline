# Verification record

Local environment used Python 3.14.2 on Windows, NiceGUI 4.2.0, Playwright Chromium and Icarus Verilog. See [test setup](../CONTRIBUTING.md) and [hardware instructions](hardware.md). All browser measurements below are headless local observations. Hardware, display refresh, background load and browser version affect the results.

## Regression coverage

| Check | Evidence |
| --- | --- |
| Deterministic time, reset, replay and speed | [Session](../tests/test_session.py), [network](../tests/test_network.py) and [browser](../tests/test_browser.py) |
| State decoding, priority, deadlines, fault latch and clearance | [Controller](../tests/test_controller.py) |
| Long replay, substep spacing, entry permissions, occupancy, conservation, queue spillback and hand-counted wait | [Network](../tests/test_network.py) |
| Paired traces and exported measurements | [Experiment tests](../tests/test_experiment.py) and [reference runs](benchmarks.md) |
| Editor validation, junction selection, clock controls, rendered motion, waveform inspection and reports | [Chromium tests](../tests/test_browser.py) at 1440×900, 1024×768 and 390×844 for layout |
| Register equivalence and lamp safety | [Hardware tests](../tests/test_hdl.py) on reference and modified designs |

A separate browser walkthrough followed the guided sequence through the queue, clearance pause, emergency, comparison and Studio. It stopped at edge 125 after 88.2 wall seconds. The four [screenshots](images) show the local application with the city paused at edge 29. Compare has an independent 300-second horizon.

## Browser measurements

Run the simulator on its default port and use the same virtual environment in a second terminal.

```sh
python scripts/profile_city.py --seconds 600
python scripts/profile_city.py --scenario "100 vehicles" --seconds 12
```

The profiler selects 4× at 1440×900. It counts distinct Chromium DrawFrame timestamps during the first eight seconds, then samples browser heap after garbage collection. The counts refer to vehicle elements in the city overlay. Viewport cropping and occlusion can affect how many are visible.

| Scenario | First sample | Draws | Mean frames/s | Median interval | 95th percentile |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Rush hour](rush.jsonl) | 10 | 464 | 57.9 | 16.8 ms | 30.6 ms |
| [100 vehicles](stress.jsonl) | 104 | 351 | 43.6 | 17.2 ms | 49.8 ms |

The heavy scenario starts with 100 stopped cars and receives a seeded surge for 40 simulation seconds. Its first browser sample was one tick after reset. Frame intervals were more variable under load.

The rush run advanced 2,400 ticks over 600.13 wall seconds. Eleven heap samples ranged from 4.85 to 5.38 MB and ended at 5.11 MB with 75 vehicle elements. The samples fluctuated without continuous growth. This check covers browser heap during one session. It does not measure server memory or rule out all leaks.

In a separate 300-tick run of `step` starting from `reset("stress")`, Python's performance counter measured 8.41 ms median, 18.57 ms at the 95th percentile and 29.67 ms maximum. The 4× budget is 250 ms per tick. This measurement excludes serialization, rendering and network transfer.

To repeat the engine timing from a Python shell in the project directory, use the following sampling loop.

```python
from statistics import median, quantiles
from time import perf_counter
from gridline.network import reset, step

world = reset("stress")
times = []
for _ in range(300):
    start = perf_counter()
    world, _ = step(world)
    times.append((perf_counter() - start) * 1000)

print(median(times), quantiles(times, n=20)[18], max(times))
```
