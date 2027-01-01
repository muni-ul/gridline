"""Synchronous Moore controller. No wall clock or rendering dependencies."""

import operator
import re
from dataclasses import dataclass, replace
from functools import lru_cache

LAMPS = ("GR", "YR", "RR", "RG", "RY", "RR")
NAMES = ("NS green", "NS yellow", "All red", "EW green", "EW yellow", "All red")
CLEARANCE = ("", "elapsed >= yellow", "clear && elapsed >= red")
COMPARISONS = {
    "<": operator.lt,
    "<=": operator.le,
    "==": operator.eq,
    "!=": operator.ne,
    ">": operator.gt,
    ">=": operator.ge,
}
COUNTS = ("elapsed", "opposing", "current", "min", "max")


def reference():
    return dict(
        reset="S5",
        min=6,
        max=12,
        fixed=10,
        yellow=2,
        red=1,
        states=[
            dict(
                id=f"S{i}",
                name=name,
                bits=f"{i:03b}",
                outputs=dict(ns=LAMPS[i][0], ew=LAMPS[i][1]),
                rules=[
                    dict(when=expr, to=f"S{(i + 1) % 6}")
                    for expr in (
                        ["emergency", "demand && opposing >= current"]
                        if i % 3 == 0
                        else [CLEARANCE[i % 3]]
                    )
                ],
            )
            for i, name in enumerate(NAMES)
        ],
    )


@lru_cache(maxsize=256)
def parse(source: str):
    """Build a small predicate tree. The parser never executes user text."""
    words = re.findall(r"[A-Za-z_]\w*|\d+|&&|\|\||>=|<=|==|!=|\S", source)
    if not 1 <= len(words) <= 64 or len(source) > 160:
        raise ValueError("Use 1–64 tokens and at most 160 characters.")
    tokens = iter(words)
    word = next(tokens)

    def take():
        nonlocal word
        old = word
        word = next(tokens, "")
        return old

    def count():
        v = take()
        if v in COUNTS:
            return v
        if re.fullmatch(r"0|[1-9][0-9]{0,2}", v):
            return int(v)
        raise ValueError("Expected a count, timer or integer from 0 to 999.")

    def factor():
        if word == "!":
            take()
            return ("!", factor())
        if word == "(":
            take()
            node = expression()
            if take() != ")":
                raise ValueError("Missing closing parenthesis.")
            return node
        if word in ("demand", "emergency", "clear", "true", "false"):
            return (take(),)
        left = count()
        op = take()
        if op not in COMPARISONS:
            raise ValueError("Expected a comparison.")
        return (op, left, count())

    def term():
        node = factor()
        while word == "&&":
            node = (take(), node, factor())
        return node

    def expression():
        node = term()
        while word == "||":
            node = (take(), node, term())
        return node

    result = expression()
    if word:
        raise ValueError("Unexpected token.")
    return result


def check(node, env):
    op = node[0]
    if len(node) == 1:
        return env[op]
    if op == "!":
        return not check(node[1], env)
    if op == "&&":
        return check(node[1], env) and check(node[2], env)
    if op == "||":
        return check(node[1], env) or check(node[2], env)
    return COMPARISONS[op](env.get(node[1], node[1]), env.get(node[2], node[2]))


def validate_controller(d) -> list[tuple[int, str]]:
    """Errors are indexed by state. Index -1 is a controller-wide error."""
    if (
        not isinstance(d, dict)
        or not isinstance(d.get("states"), list)
        or len(d["states"]) != 6
        or not all(isinstance(s, dict) for s in d["states"])
    ):
        return [(-1, "Expected six states.")]
    errors = []
    if any(type(d.get(k)) is not int for k in ("min", "max", "fixed", "yellow", "red")):
        errors.append((-1, "Timers must be whole seconds."))
    elif not (
        6 <= d["min"] <= d["max"] <= 60
        and d["min"] <= d["fixed"] <= 60
        and 2 <= d["yellow"] <= 10
        and 1 <= d["red"] <= 10
    ):
        errors.append(
            (-1, "Green 6–60 s, maximum and fixed ≥ minimum, yellow 2–10 s, all red 1–10 s.")
        )
    states = d["states"]
    ids = [s.get("id") for s in states]
    codes = [s.get("bits") for s in states]
    if not isinstance(d.get("reset"), str) or d["reset"] not in (ids[2], ids[5]):
        errors.append((-1, "Reset must select an all-red phase."))
    for i, s in enumerate(states):

        def fail(message, i=i):
            errors.append((i, message))

        if (
            not isinstance(ids[i], str)
            or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,11}", ids[i])
            or ids.count(ids[i]) != 1
        ):
            fail(
                "Choose a unique ID of 1–12 letters, digits or underscores starting with a letter."
            )
        if not isinstance(s.get("name"), str) or not s["name"].strip() or len(s["name"]) > 40:
            fail("Name the phase in 1–40 characters.")
        if codes[i] not in ("000", "001", "010", "011", "100", "101") or codes.count(codes[i]) != 1:
            fail("Use a unique three-bit code from 000 to 101.")
        ns, ew = LAMPS[i]
        if s.get("outputs") != {"ns": ns, "ew": ew}:
            fail(
                "Conflicting greens."
                if s.get("outputs") == {"ns": "G", "ew": "G"}
                else f"Unsafe phase. Expected NS {ns} and EW {ew}."
            )
        rules = s.get("rules")
        target = ids[(i + 1) % 6]
        if i % 3:
            if rules != [dict(when=CLEARANCE[i % 3], to=target)]:
                fail("Clearance transition must follow the physical cycle.")
            continue
        if not isinstance(rules, list) or not 1 <= len(rules) <= 8:
            fail("Specify 1–8 rules.")
            continue
        seen = set()
        reachable = False
        for n, r in enumerate(rules, 1):
            if (
                not isinstance(r, dict)
                or not isinstance(r.get("when"), str)
                or r.get("to") not in (ids[i], target)
            ):
                fail(f"Rule {n} must hold or advance to yellow.")
                continue
            try:
                tree = parse(r["when"])
                if tree in seen or ("true",) in seen:
                    fail(f"Rule {n} is shadowed by an earlier rule.")
                seen.add(tree)
                reachable |= tree != ("false",) and r["to"] == target
            except ValueError as error:
                fail(f"Rule {n} · {error}")
        if not reachable:
            fail("Missing reachable transition to yellow.")
    return errors


@dataclass(frozen=True, slots=True)
class Program:
    names: tuple
    ids: tuple
    bits: tuple
    branches: tuple
    reset: int
    minimum: int
    maximum: int
    fixed: int
    yellow: int
    red: int


def compile_controller(definition):
    errors = validate_controller(definition)
    if errors:
        raise ValueError(errors[0][1])
    states = definition["states"]
    ids = tuple(s["id"] for s in states)
    return Program(
        tuple(s["name"] for s in states),
        ids,
        tuple(s["bits"] for s in states),
        tuple(
            tuple((parse(r["when"]), ids.index(r["to"])) for r in s["rules"]) if i % 3 == 0 else ()
            for i, s in enumerate(states)
        ),
        ids.index(definition["reset"]),
        *(definition[k] for k in ("min", "max", "fixed", "yellow", "red")),
    )


REFERENCE = compile_controller(reference())


@dataclass(frozen=True, slots=True)
class Inputs:
    ns: int = 0
    ew: int = 0
    ns_sensor: bool = False
    ew_sensor: bool = False
    ns_emergency: bool = False
    ew_emergency: bool = False
    clear: bool = True
    tick: int = 0
    injection: str = ""


@dataclass(frozen=True, slots=True)
class Decision:
    phase: int = 5
    elapsed: int = 0
    q: str = "101"
    d: str = "000"
    lamps: str = "RR"
    raw: str = "RR"
    reason: str = "Reset clearance"
    fault_tick: int | None = None
    blocked: int = 0
    moore: bool = False
    mealy: bool = False

    @property
    def fault(self):
        return self.fault_tick is not None


def transition(p: Program, phase, elapsed, i: Inputs, mode):
    time = elapsed + 1
    nxt = (phase + 1) % 6
    if phase % 3 == 1:
        return (nxt, "Yellow complete") if time >= p.yellow else (phase, "Yellow clearance")
    if phase % 3 == 2:
        if not i.clear:
            return phase, "Zone occupied"
        return (nxt, "Clearance complete") if time >= p.red else (phase, "All-red clearance")
    if time < p.minimum:
        return phase, "Minimum green"
    emergency = i.ew_emergency if phase == 0 else i.ns_emergency
    if emergency:
        return nxt, "Ambulance priority"
    if mode == "fixed":
        return (nxt, "Fixed timer expired") if time >= p.fixed else (phase, "Fixed green")
    ns = max(1, i.ns) if i.ns_sensor else 0
    ew = max(1, i.ew) if i.ew_sensor else 0
    current, opposing = (ns, ew) if phase == 0 else (ew, ns)
    if not opposing:
        return phase, "No opposing demand"
    if time >= p.maximum:
        return nxt, "Maximum green"
    env = dict(
        demand=True,
        emergency=emergency,
        clear=i.clear,
        elapsed=time,
        current=current,
        opposing=opposing,
        min=p.minimum,
        max=p.maximum,
        true=True,
        false=False,
    )
    for n, (rule, target) in enumerate(p.branches[phase], 1):
        if check(rule, env):
            return target, ("Opposing demand" if p == REFERENCE else f"Matched rule {n}")
    return phase, ("Serving larger queue" if current > opposing else "Default hold")


def decode(p, phase, elapsed, i, mode, reason, blocked=0):
    lamps = LAMPS[phase]
    d = transition(p, phase, elapsed, i, mode)[0]
    yellow = phase % 3 == 1
    priority = phase == 0 and i.ew_emergency or phase == 3 and i.ns_emergency
    return Decision(
        phase,
        elapsed,
        p.bits[phase],
        p.bits[d],
        lamps,
        lamps,
        reason,
        None,
        blocked,
        yellow,
        yellow or priority,
    )


def initial(p=REFERENCE, mode="adaptive"):
    return decode(p, p.reset, 0, Inputs(), mode, "Reset clearance")


def evaluate_controller(p: Program | dict, c: Decision, i: Inputs, mode="adaptive"):
    def fault(reason, bits="110", raw="RR"):
        return replace(
            c,
            phase=c.phase if c.phase in range(6) else 5,
            q=bits,
            d=bits,
            raw=raw,
            lamps="RR",
            fault_tick=i.tick,
            reason=reason,
            moore=False,
            mealy=False,
        )

    if c.fault and i.injection != "recover":
        return c
    if not isinstance(p, Program):
        try:
            p = compile_controller(p)
        except ValueError as error:
            return fault(str(error), raw="GG" if str(error) == "Conflicting greens." else "RR")
    if c.fault:
        return decode(p, p.reset, 0, i, mode, "Recovery clearance")
    if i.injection == "illegal" or c.phase not in range(6) or c.q != p.bits[c.phase]:
        return fault("Illegal register", "111" if c.phase == 7 or c.q == "111" else "110")
    if i.injection == "conflict":
        return fault("Conflicting greens", c.q, "GG")
    blocked = c.blocked + 1 if c.phase % 3 == 2 and not i.clear else 0
    if i.injection == "occupied" or blocked >= 8:
        return fault("Occupancy timeout", c.q, c.raw)
    phase, reason = transition(p, c.phase, c.elapsed, i, mode)
    return decode(p, phase, 0 if phase != c.phase else c.elapsed + 1, i, mode, reason, blocked)
