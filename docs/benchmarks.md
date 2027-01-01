# Reference experiments

Each row is a 300-second paired replay with the default controller settings. Both sides use the same starting vehicles and ordered arrival trace. No warm-up or drain period is included. Values are fixed → adaptive. Wait is the mean stopped time for completed trips. Total wait includes all admitted vehicles. Unfinished includes vehicles waiting to enter.

| Scenario | Seed | Trace ID | Completed | Mean wait (s) | Total wait (s) | Unfinished | Pending | Violations |
| --- | ---: | --- | --- | --- | --- | --- | --- | --- |
| mixed | 11 | b09cfb5e517d8313 | 250 → 256 | 12.64 → 10.76 | 3439.4 → 2896.5 | 24 → 18 | 0 → 0 | 0 → 0 |
| mixed | 22 | 3e610a05affce7fb | 231 → 236 | 12.40 → 8.70 | 3067.7 → 2096.7 | 20 → 15 | 0 → 0 | 0 → 0 |
| mixed | 33 | e25af913db9aaa54 | 243 → 240 | 12.49 → 11.36 | 3370.5 → 3114.3 | 29 → 32 | 0 → 0 | 0 → 0 |
| mixed | 44 | 34afb0f93e12a8e6 | 260 → 255 | 12.74 → 13.82 | 3461.4 → 3667.0 | 17 → 22 | 0 → 0 | 0 → 0 |
| mixed | 55 | db00dc134f90ba8f | 228 → 230 | 10.87 → 8.05 | 2702.1 → 1995.5 | 25 → 23 | 0 → 0 | 0 → 0 |
| rush | 11 | 5bdcce2714e7f857 | 338 → 324 | 20.41 → 23.90 | 8303.7 → 8923.7 | 79 → 93 | 19 → 33 | 0 → 0 |
| rush | 22 | f1ac3af2e7fcc3d9 | 317 → 327 | 20.41 → 14.36 | 7722.0 → 5428.3 | 67 → 57 | 11 → 2 | 0 → 0 |
| rush | 33 | 06077787c83f739f | 323 → 307 | 20.62 → 23.18 | 7866.9 → 8246.4 | 94 → 110 | 38 → 47 | 0 → 0 |
| rush | 44 | f4fb20c8d4e51c29 | 334 → 314 | 20.16 → 23.72 | 7956.7 → 8963.2 | 71 → 91 | 19 → 30 | 0 → 0 |
| rush | 55 | e6eeedbd474f1e0c | 312 → 318 | 21.26 → 18.91 | 7935.7 → 7251.5 | 74 → 68 | 16 → 6 | 0 → 0 |
| burst | 11 | 50a397e49a9b530d | 272 → 270 | 18.92 → 19.72 | 6027.1 → 6238.1 | 59 → 61 | 18 → 18 | 0 → 0 |
| burst | 22 | 5734c729441bbf0b | 268 → 267 | 18.74 → 17.98 | 5859.9 → 5719.9 | 50 → 51 | 13 → 3 | 0 → 0 |
| burst | 33 | 8519587f904486f2 | 256 → 246 | 17.52 → 20.28 | 5297.7 → 6042.3 | 66 → 76 | 25 → 25 | 0 → 0 |
| burst | 44 | b9875a4fea0ee5b9 | 278 → 269 | 18.23 → 17.15 | 5842.6 → 5303.0 | 53 → 62 | 19 → 28 | 0 → 0 |
| burst | 55 | 586d4200c7f99855 | 264 → 266 | 18.04 → 16.12 | 5647.9 → 4987.7 | 60 → 58 | 18 → 18 | 0 → 0 |
| emergency | 11 | 201bc134713180ea | 250 → 257 | 13.30 → 10.71 | 3644.4 → 2895.2 | 25 → 18 | 0 → 0 | 0 → 0 |
| emergency | 22 | 5844e1097449ecda | 230 → 237 | 12.86 → 8.71 | 3149.5 → 2107.7 | 22 → 15 | 0 → 0 | 0 → 0 |
| emergency | 33 | bcdf4e0e5840296e | 241 → 243 | 12.40 → 12.44 | 3343.0 → 3308.3 | 32 → 30 | 0 → 0 | 0 → 0 |
| emergency | 44 | 9931598b18e6e6e6 | 258 → 256 | 13.09 → 13.86 | 3529.5 → 3691.1 | 20 → 22 | 0 → 0 | 0 → 0 |
| emergency | 55 | 3810665f53b7bb3a | 226 → 231 | 12.80 → 8.07 | 3183.0 → 2006.5 | 28 → 23 | 0 → 0 | 0 → 0 |

Reproduce with `python -m gridline.benchmark`. Full JSON and CSV include the controller definition, end states, measured time series, arrivals and metric definitions.
