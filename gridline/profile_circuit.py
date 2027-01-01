"""Measure combinational propagation and schematic projection on the segment challenge."""

from statistics import median, quantiles
from time import perf_counter_ns
from types import SimpleNamespace

from .challenges import SEG, solution
from .circuit import Engine
from .parts import SEGMENTS
from .schematic import draw


def main():
    d = solution(SEG)
    e = Engine(d)
    view = SimpleNamespace(
        d=d,
        engine=e,
        wire=None,
        selected=set(),
        changed=set(),
        source=None,
        preview=None,
        dx=0,
        dy=0,
        zoom=1,
    )
    graph, art = [], []
    for i in range(512):
        v = i % 16
        d.nodes["U1"].value = v
        start = perf_counter_ns()
        e.settle()
        edge = perf_counter_ns()
        draw(view)
        end = perf_counter_ns()
        graph.append((edge - start) / 1e6)
        art.append((end - edge) / 1e6)
        assert e.values["U2.A"] == (SEGMENTS[v] if v < 10 else 0)
    print(len(d.nodes), "components", len(d.wires), "wires")
    for label, values in (("settle", graph), ("SVG", art)):
        print(label, f"median {median(values):.3f} ms, p95 {quantiles(values, n=20)[18]:.3f} ms")


if __name__ == "__main__":
    main()
