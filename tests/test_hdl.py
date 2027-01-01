import subprocess
from io import BytesIO
from shutil import which
from zipfile import ZipFile

import pytest

from gridline.controller import reference
from gridline.hdl import archive


def test_invalid():
    definition = reference()
    definition["states"][1]["bits"] = "000"
    with pytest.raises(ValueError):
        archive(definition)


@pytest.mark.parametrize("custom", [False, True])
def test_rtl(custom, tmp_path):
    definition = reference()
    if custom:
        definition.update(reset="S2", red=3, min=7)
        states = definition["states"]
        states[0]["bits"], states[4]["bits"] = "100", "000"
        states[0]["rules"].insert(0, dict(when="!clear || (elapsed < 8 && current >= 2)", to="S0"))
    with ZipFile(BytesIO(archive(definition))) as z:
        assert "@" not in z.read("gridline.sv").decode().replace("@(posedge clk)", "")
        z.extractall(tmp_path)
    if not which("iverilog") or not which("vvp"):
        pytest.skip("Icarus Verilog unavailable")
    subprocess.run(
        [
            "iverilog",
            "-g2012",
            "-s",
            "gridline_tb",
            "-o",
            "sim.vvp",
            "gridline.sv",
            "gridline_tb.sv",
        ],
        cwd=tmp_path,
        check=True,
        timeout=20,
    )
    result = subprocess.run(
        ["vvp", "sim.vvp"], cwd=tmp_path, check=True, capture_output=True, text=True, timeout=20
    )
    assert "Passed" in result.stdout
