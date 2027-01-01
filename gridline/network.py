"""Immutable tick boundary and ten front-to-back motion updates per edge."""

from dataclasses import dataclass, field, replace
from functools import lru_cache
from math import inf, sqrt

from .controller import REFERENCE, Decision, Inputs, evaluate_controller, initial

XS = (280, 720)
YS = (180, 520)
NODES = tuple((x, y) for y in YS for x in XS)
LENGTH, GAP, STOP, SPEED, STEPS = 22, 30, 38, 56, 10
PRESETS = {
    "mixed": "Mixed traffic",
    "rush": "Rush hour",
    "emergency": "Emergency",
    "fault": "Safety fault",
    "burst": "Traffic bursts",
    "empty": "Empty roads",
    "stress": "100 vehicles",
}
DIRECTIONS = {"N": "North", "E": "East", "S": "South", "W": "West"}


@dataclass(frozen=True, slots=True)
class Event:
    tick: int
    kind: str
    junction: int = 0
    value: str = ""
    count: int = 1
    sequence: int = 0


def stream(seed, tick):
    """Counter-seeded Mulberry32, preserving the original 32-bit demand stream."""
    mask = 0xFFFFFFFF
    x = (seed ^ (tick * 0x9E3779B1)) & mask
    while True:
        x = (x + 0x6D2B79F5) & mask
        z = ((x ^ (x >> 15)) * (x | 1)) & mask
        z ^= (z + ((z ^ (z >> 7)) * (z | 61))) & mask
        yield (z ^ (z >> 14)) / 4294967296


def arrivals(preset, seed, tick):
    if preset == "empty":
        return ()
    rng = stream(seed, tick)
    ns, ew = (0.1, 0.1) if preset == "burst" else (0.11, 0.22 if preset == "rush" else 0.11)
    if preset == "stress" and tick <= 40:
        ns = ew = 0.35
    events = []
    for i in range(2):
        for d, j, rate in (("N", i, ns), ("S", 2 + i, ns), ("W", 2 * i, ew), ("E", 2 * i + 1, ew)):
            if next(rng) < rate:
                events.append(Event(tick, "arrival", j, d, 1, len(events)))
    if preset == "emergency" and tick == 4:
        events.append(Event(tick, "ambulance", 0, "W", 1, len(events)))
    if preset == "fault" and tick == 6:
        events.append(Event(tick, "fault", 0, "conflict", 1, len(events)))
    if preset == "burst" and tick >= 12 and (tick - 12) % 45 == 0:
        for j in (0, 2):
            events.append(Event(tick, "arrival", j, "W", 6, len(events)))
    return tuple(events)


@dataclass(frozen=True, slots=True)
class Gate:
    id: int
    line: float
    release: float
    boundary: float


@dataclass(frozen=True, slots=True)
class Lane:
    direction: str
    track: int
    axis: int
    length: int
    gates: tuple[Gate, ...]


def track(j, d):
    return j % 2 if d in "NS" else j // 2


@lru_cache(maxsize=8)
def lane(d, t):
    axis = int(d in "EW")
    length = 1000 if axis else 700
    gates = []
    for j, point in enumerate(NODES):
        if track(j, d) != t:
            continue
        coord = point[1 - axis]
        center = coord if d in "NW" else length - coord
        gates.append(Gate(j, center - STOP, center + STOP + LENGTH, length + LENGTH))
    gates.sort(key=lambda g: g.line)
    gates[0] = replace(gates[0], boundary=gates[1].line)
    return Lane(d, t, axis, length, tuple(gates))


LANES = tuple(lane(d, t) for d in "NSEW" for t in range(2))


@dataclass(slots=True)
class Car:
    id: int
    route: Lane
    spawn: int
    ambulance: bool = False
    pos: float = 0
    speed: float = SPEED
    stopped: int = 0
    path: tuple[float, ...] = ()


@dataclass(frozen=True, slots=True)
class Batch:
    first: int
    count: int
    route: Lane
    tick: int
    ambulance: bool


@dataclass(frozen=True, slots=True)
class Junction:
    id: int
    c: Decision
    inputs: Inputs = field(default_factory=Inputs)
    detector: str = "normal"
    requests: tuple[tuple[int, str], ...] = ()


@dataclass(slots=True)
class Metrics:
    arrivals: int = 0
    admitted: int = 0
    completed: int = 0
    queued: int = 0
    peak: int = 0
    queue_sum: int = 0
    completed_stops: int = 0
    total_stops: int = 0
    attempts: int = 0
    violations: int = 0
    emergencies: tuple[tuple[int, int, int | None], ...] = ()


@dataclass(frozen=True, slots=True)
class World:
    tick: int
    preset: str
    seed: int
    mode: str
    junctions: tuple[Junction, ...]
    vehicles: tuple[Car, ...]
    pending: tuple[Batch, ...]
    metrics: Metrics
    exited: tuple[Car, ...] = ()


def sample(cars, junctions, tick, injections):
    counts = [[0, 0] for _ in junctions]
    clear = [True] * len(junctions)
    for car in cars:
        for g in car.route.gates:
            if car.pos <= g.line:
                if car.speed == 0:
                    counts[g.id][car.route.axis] += 1
                break
            if car.pos <= g.release:
                clear[g.id] = False
    for j in junctions:
        ns, ew = counts[j.id]
        ns_sensor = ns > 0 if j.detector == "normal" else j.detector == "on"
        yield Inputs(
            ns,
            ew,
            ns_sensor,
            ew > 0,
            any(d in "NS" for _, d in j.requests),
            any(d in "EW" for _, d in j.requests),
            clear[j.id],
            tick,
            injections.get(j.id, ""),
        )


def reset(preset="mixed", seed=24, mode="adaptive", program=REFERENCE):
    if preset not in PRESETS or mode not in ("adaptive", "fixed"):
        raise ValueError("Unknown configuration")
    rng = stream(seed, 0)
    cars = []
    if preset == "stress":
        # Begin with 56 east/west and 44 north/south vehicles, clear of all gates.
        for route in LANES:
            counts = (6, 8) if route.axis else (4, 7)
            for g, count in zip(route.gates, counts, strict=True):
                for k in range(count):
                    pos = g.line - k * GAP
                    cars.append(Car(len(cars) + 1, route, 0, pos=pos, speed=0, path=(pos,) * 11))
    elif preset != "empty":
        for route in LANES:
            for g in route.gates:
                if next(rng) < 0.23:
                    continue
                gap = 0 if next(rng) < 0.35 else 32 + int(next(rng) * 84)
                pos = g.line - gap
                cars.append(
                    Car(
                        len(cars) + 1,
                        route,
                        0,
                        pos=pos,
                        speed=min(SPEED, sqrt(72 * gap)),
                        path=(pos,) * 11,
                    )
                )
    js = [Junction(k, initial(program, mode)) for k in range(len(NODES))]
    junctions = tuple(
        replace(j, inputs=i) for j, i in zip(js, sample(cars, js, 0, {}), strict=True)
    )
    m = Metrics(len(cars), len(cars), queued=sum(not v.speed for v in cars))
    return World(0, preset, seed, mode, junctions, tuple(cars), (), m)


def motion(groups, js, m):
    """Cars are private copies. Each admitted front reserves a receiving slot."""
    for _ in range(STEPS):
        zones = {}
        for route, cars in groups.items():
            left, right = route.gates
            remaining = {left.id: left.boundary, right.id: right.boundary}
            leader = None
            for car in cars:
                old = car.pos
                gate = left if old <= left.line else right if old <= right.line else None
                limit = inf
                if gate and (
                    js[gate.id].c.lamps[route.axis] != "G" or remaining[gate.id] <= gate.release
                ):
                    limit = gate.line - old
                gap = inf if leader is None else max(0.0, leader.pos - GAP - old)
                speed = min(66 if car.ambulance else SPEED, car.speed + 2)
                if limit != inf:
                    speed = min(speed, sqrt(72 * limit))
                if leader:
                    speed = (
                        0
                        if car.speed == 0 and gap < 3
                        else min(speed, sqrt(leader.speed**2 + 72 * gap))
                    )
                dx = min(speed / STEPS, gap, limit)
                car.pos += dx
                car.speed = dx * STEPS
                car.path += (car.pos,)
                if dx == 0:
                    car.stopped += 1
                    m.total_stops += 1
                if leader and leader.pos - car.pos < GAP - 1e-8:
                    m.violations += 1
                if gate and car.pos > gate.line and js[gate.id].c.lamps[route.axis] != "G":
                    m.violations += 1
                for g in route.gates:
                    if car.pos <= g.line:
                        break
                    if car.pos <= g.release:
                        if zones.setdefault(g.id, route.axis) != route.axis:
                            m.violations += 1
                        remaining[g.id] -= GAP
                    else:
                        remaining[g.id] = min(remaining[g.id], car.pos - GAP)
                leader = car


def step(before: World, events=(), program=REFERENCE, *, automatic=True, control=None):
    tick = before.tick + 1
    m = replace(before.metrics)
    js = list(before.junctions)
    pending = list(before.pending)
    mode = before.mode
    log = []
    injections = {}
    demand = arrivals(before.preset, before.seed, tick) if automatic else ()
    manual = sorted((e for e in events if e.tick == tick), key=lambda e: e.sequence)
    for e in (*demand, *manual):
        idx, v = e.junction, e.value
        if e.kind == "mode":
            if v not in ("fixed", "adaptive"):
                raise ValueError("Unknown mode")
            mode = v
        elif e.kind == "cancel":
            for j in js:
                req = tuple(r for r in j.requests if r[0] != int(v))
                if req != j.requests:
                    log.append((tick, j.id, f"Priority #{v} cancelled"))
                    js[j.id] = replace(j, requests=req)
        elif e.kind == "detector":
            if v not in ("normal", "on", "off"):
                raise ValueError("Unknown detector")
            js[idx] = replace(js[idx], detector=v)
            log.append(
                (tick, idx, "NS detector " + ("restored" if v == "normal" else "stuck " + v))
            )
        elif e.kind == "fault":
            if v not in ("recover", "illegal", "conflict", "occupied"):
                raise ValueError("Unknown fault")
            if injections.get(idx, "recover") == "recover":
                injections[idx] = v
        elif e.kind in ("arrival", "ambulance"):
            emergency = e.kind == "ambulance"
            if not 1 <= e.count <= 64 or v not in DIRECTIONS or (emergency and e.count != 1):
                raise ValueError("Invalid arrival batch")
            route = lane(v, track(idx, v))
            ident = m.arrivals + 1
            pending.append(Batch(ident, e.count, route, tick, emergency))
            m.arrivals += e.count
            if emergency:
                m.emergencies += ((ident, tick, None),)
                for gate in route.gates:
                    j = js[gate.id]
                    js[j.id] = replace(j, requests=j.requests + ((ident, v),))
                    log.append((tick, j.id, f"Ambulance #{ident} from {v}"))
            elif e.count > 1 or e in manual:
                log.append((tick, idx, f"+{e.count} from {v}"))
        else:
            raise ValueError("Unknown event")

    groups = {road: [] for road in LANES}
    for car in before.vehicles:
        groups[car.route].append(replace(car, path=(car.pos,)))
    for cars in groups.values():
        cars.sort(key=lambda c: -c.pos)
    waiting = []
    for batch in pending:
        cars = groups[batch.route]
        tail = cars[-1] if cars else None
        if tail and tail.pos < GAP:
            waiting.append(batch)
            continue
        speed = SPEED if not tail else min(SPEED, sqrt(tail.speed**2 + 72 * (tail.pos - GAP)))
        cars.append(
            Car(batch.first, batch.route, batch.tick, batch.ambulance, speed=speed, path=(0.0,))
        )
        m.admitted += 1
        if batch.count > 1:
            waiting.append(replace(batch, first=batch.first + 1, count=batch.count - 1))
    active = [car for group in groups.values() for car in group]
    for j, i in zip(js, sample(active, js, tick, injections), strict=True):
        c = (control if control and j.id == 0 else evaluate_controller)(program, j.c, i, mode)
        js[j.id] = replace(j, c=c, inputs=i)
        m.attempts += int(c.raw == "GG" and not j.c.fault)
        m.violations += int(c.lamps == "GG")
        if c.fault != j.c.fault:
            log.append((tick, j.id, c.reason))
        elif j.c.phase != c.phase:
            log.append((tick, j.id, f"{program.names[c.phase]} · {c.reason}"))
    motion(groups, js, m)
    vehicles = []
    exited = []
    m.queued = 0
    for car in active:
        if car.ambulance:
            for gate in car.route.gates:
                j = js[gate.id]
                req = (car.id, car.route.direction)
                if car.pos > gate.release and req in j.requests:
                    js[j.id] = replace(j, requests=tuple(r for r in j.requests if r != req))
                    log.append((tick, j.id, f"Ambulance #{car.id} cleared"))
        if car.pos >= car.route.length + LENGTH:
            exited.append(car)
            m.completed += 1
            m.completed_stops += car.stopped
            if car.ambulance:
                m.emergencies = tuple(
                    (vid, t, tick if vid == car.id else end) for vid, t, end in m.emergencies
                )
        else:
            vehicles.append(car)
            m.queued += int(not car.speed)
    m.queue_sum += m.queued
    m.peak = max(m.peak, m.queued)
    return World(
        tick,
        before.preset,
        before.seed,
        mode,
        tuple(js),
        tuple(vehicles),
        tuple(waiting),
        m,
        tuple(exited),
    ), tuple(log)


def stats(w):
    m = w.metrics
    return dict(
        tick=w.tick,
        queued=m.queued,
        completed=m.completed,
        arrivals=m.arrivals,
        admitted=m.admitted,
        throughput=m.completed * 60 / w.tick if w.tick else 0,
        mean_wait=m.completed_stops / (STEPS * m.completed) if m.completed else None,
        mean_queue=m.queue_sum / w.tick if w.tick else 0,
        peak=m.peak,
        completed_wait=m.completed_stops / STEPS,
        total_wait=m.total_stops / STEPS,
        unfinished=m.arrivals - m.completed,
        pending=m.arrivals - m.admitted,
        attempts=m.attempts,
        violations=m.violations,
        emergencies=[
            (vid, None if end is None else end - start) for vid, start, end in m.emergencies
        ],
    )
