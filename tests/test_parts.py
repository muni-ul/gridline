from itertools import product

from gridline.circuit import Part
from gridline.parts import KINDS, compute, ports


def output(k, w=1, **i):
    p = Part(k, width=w)
    assert set(i) == set(ports(p)[0])
    return compute(p, i, None, 0, {})


def test_gates():
    for k, expected in zip(
        KINDS["Logic"], ["0001", "0111", "10", "1110", "1000", "0110", "1001"], strict=True
    ):
        assert (
            "".join(
                str(output(k, **dict(zip(ports(Part(k))[0], v, strict=True)))["Y"])
                for v in product(range(2), repeat=len(ports(Part(k))[0]))
            )
            == expected
        )


def test_arithmetic():
    for a, b, c in product(range(2), repeat=3):
        for kind, i in [("Half adder", dict(A=a, B=b)), ("Full adder", dict(A=a, B=b, Cin=c))]:
            y = output(kind, **i)
            assert 2 * y["C"] + y["Sum"] == sum(i.values())
    for a, b in product(range(16), repeat=2):
        assert output("Compare", 4, A=a, B=b) == dict(LT=a < b, EQ=a == b, GT=a > b)
    assert [output("BCD7", A=i)["Y"] for i in range(16)] == [
        126,
        48,
        109,
        121,
        51,
        91,
        95,
        112,
        127,
        123,
    ] + [0] * 6


def test_routing():
    for n in (2, 4, 8):
        for bits in product(range(2), repeat=n):
            for s in range(n):
                y = output(f"Mux{n}", S=s, **{f"D{i}": b for i, b in enumerate(bits)})["Y"]
                assert y == bits[s]
                assert list(output(f"Demux{n}", S=s, A=y).values()) == [
                    y if j == s else 0 for j in range(n)
                ]
    for n in (2, 3, 4):
        for a in range(1 << n):
            for en in range(2):
                v = output(f"Decoder{n}", A=a, EN=en)
                assert sum(v.values()) == v[f"Y{a}"] == en
    for n in (4, 8):
        for a in range(1 << n):
            assert output("Join", n, **output("Split", n, A=a))["Y"] == a
            assert output(f"Priority{n}", A=a) == {"V": bool(a), "Y": max(0, a.bit_length() - 1)}
            e = output(f"Encoder{n}", A=a)
            assert e["V"] == (a.bit_count() == 1)
            assert (e["Y"] is None) == (a.bit_count() > 1)
