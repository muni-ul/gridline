"""Exercise the real loopback application using Chromium and Python only."""

import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

import pytest
from playwright.sync_api import expect, sync_playwright

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def site(tmp_path_factory, request):
    root = Path(__file__).resolve().parents[1]
    tmp = tmp_path_factory.mktemp("gridline")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    logfile = tmp / "server.log"
    hosted = getattr(request, "param", os.getenv("GRIDLINE_TEST_HOSTED") == "1")
    args = ["--hosted"] if hosted else ["--no-browser", "--port", str(port)]
    with logfile.open("w", encoding="utf-8") as output:
        proc = subprocess.Popen(
            [sys.executable, "main.py", *args],
            cwd=root,
            env={
                **os.environ,
                "PORT": str(port) if hosted else "",
                "NICEGUI_SCREEN_TEST_PORT": str(port),
                "GRIDLINE_HOME": str(tmp),
                "PYTHONUTF8": "1",
            },
            stdout=output,
            stderr=output,
        )
        try:
            for _ in range(150):
                try:
                    with urlopen(url + "/healthz", timeout=1) as response:
                        assert response.read() == b"ok"
                        break
                except OSError:
                    if proc.poll() is not None:
                        raise RuntimeError(logfile.read_text()) from None
                    time.sleep(0.25)
            with sync_playwright() as p:
                browser = p.chromium.launch()
                yield browser, url
                browser.close()
        finally:
            proc.terminate()
            proc.wait(timeout=15)
    if hosted:
        assert not list(tmp.glob("*.json"))
    log = logfile.read_text(encoding="utf-8")
    # Windows may report socket shutdown twice when a test browser closes.
    for trace in log.split("Traceback (most recent call last):")[1:]:
        assert (
            "_call_connection_lost" in trace and "ConnectionResetError: [WinError 10054]" in trace
        ), trace


@pytest.fixture
def page(site):
    browser, url = site
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.set_default_timeout(9000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    expect(btn(page, "Pause")).to_be_visible()
    yield page
    page.goto("about:blank")
    page.close()
    assert not errors


def btn(page, name):
    return page.get_by_role("button", name=name, exact=True)


def click(page, name):
    btn(page, name).click()


def option(page, control, name):
    click(page, control)
    page.locator(".q-menu").get_by_text(name, exact=True).click()


def test_time_and_actions(page):
    clock = page.get_by_label("Simulation clock")
    click(page, "Reset")
    expect(clock).to_have_text("00:00:00")
    page.wait_for_timeout(1150)
    expect(clock).to_have_text("00:00:00")
    btn(page, "Step").press("Enter")
    expect(clock).to_have_text("00:00:01")
    option(page, "Approach from", "North")
    click(page, "Traffic")
    btn(page, "Ambulance").press("Space")
    click(page, "Step")
    expect(clock).to_have_text("00:00:02")
    expect(page.locator(".priority")).to_contain_text("Cancel priority")
    click(page, "Fault")
    click(page, "Conflicting greens")
    click(page, "Step")
    expect(page.locator(".fault-strip")).to_contain_text("raw NS/EW G/G")
    click(page, "Recover")
    click(page, "Step")
    expect(page.locator(".reason")).to_contain_text("Recovery clearance")
    click(page, "4×")
    click(page, "Run")
    expect(clock).not_to_have_text("00:00:04")
    click(page, "Pause")
    click(page, "Reset")
    option(page, "Scenario", "Emergency")
    expect(btn(page, "Pause")).to_be_visible()
    expect(page.locator(".priority")).to_be_visible()


@pytest.mark.parametrize("width,height", [(1440, 900), (1024, 768), (390, 844)])
def test_layout(page, width, height):
    page.set_viewport_size({"width": width, "height": height})
    click(page, "Pause")
    expect(btn(page, "Run")).to_be_visible()
    for i in [2, 3, 4, 1]:
        tag = f"J-0{i}"
        click(page, "Select junction " + tag)
        expect(page.get_by_label("Controller " + tag)).to_be_visible()
        expect(page.get_by_label("Live trace " + tag)).to_be_visible()
    for name in [
        "Run",
        "Step",
        "Reset",
        "Approach from",
        "4×",
        "Scenario",
        "Zoom in",
        "Traffic",
        "Fault",
    ]:
        box = btn(page, name).bounding_box()
        assert box and 0 <= box["x"] and box["x"] + box["width"] <= width + 1, (name, box)
    if width == 1440:
        assert page.locator(".app").bounding_box()["height"] <= height + 1
    click(page, "Zoom in")
    click(page, "Fit city")
    click(page, "Guided demo")
    expect(page.locator(".guide")).to_contain_text("Follow J-01")
    click(page, "Reset")
    expect(page.locator(".guide")).to_be_hidden()


def test_studio(page):
    click(page, "Reset")
    click(page, "FSM Studio")
    option(page, "EW lamp", "Green")
    expect(page.get_by_role("alert")).to_contain_text("Conflicting greens")
    expect(btn(page, "Apply controller")).to_be_disabled()
    click(page, "Reference")
    expect(page.locator(".studio-info")).to_contain_text("Reference restored")
    page.get_by_label("Phase name", exact=True).fill("North test")
    page.get_by_label("All red", exact=True).fill("3")
    expect(page.locator("table")).to_contain_text("North test")
    click(page, "Save")
    expect(page.locator(".studio-info")).to_contain_text("Saved")
    click(page, "Reference")
    expect(page.locator(".studio-info")).to_contain_text("Reference restored")
    expect(page.get_by_label("Phase name", exact=True)).to_have_value("NS green")
    click(page, "Load")
    expect(page.get_by_label("Phase name", exact=True)).to_have_value("North test")
    with page.expect_download() as download:
        click(page, "HDL")
    assert download.value.suggested_filename == "gridline-hdl.zip"
    click(page, "Apply controller")
    click(page, "City")
    click(page, "Step")
    expect(page.locator(".phase")).to_contain_text("All red")
    click(page, "Step")
    click(page, "Step")
    expect(page.locator(".phase")).to_contain_text("North test")


def test_interpolation(page):
    expect(page.get_by_label("Simulation clock")).not_to_have_text("00:00:28")
    click(page, "0.5×")
    click(page, "Reset")
    click(page, "Run")
    expect(page.get_by_label("Simulation clock")).to_have_text("00:00:01")
    car = page.locator(".car[style]").first
    start = car.bounding_box()
    for _ in range(10):
        page.wait_for_timeout(100)
        after = car.bounding_box()
        if abs(start["x"] - after["x"]) + abs(start["y"] - after["y"]) > 1:
            break
    else:
        pytest.fail("Vehicle did not advance between clock edges")
    expect(page.get_by_label("Simulation clock")).to_have_text("00:00:01")


def test_analyzer(page, tmp_path):
    click(page, "Pause")
    click(page, "Expand")
    expect(page.locator(".readout")).to_contain_text("Q")
    click(page, "Previous sample")
    expect(page.locator(".recorder")).to_contain_text("Inspecting history")
    with page.expect_download() as downloaded:
        click(page, "Export CSV")
    path = tmp_path / "trace.csv"
    downloaded.value.save_as(path)
    click(page, "Import CSV")
    page.locator("input[type=file]").set_input_files(path)
    expect(page.locator(".recorder")).to_contain_text("Imported")
    click(page, "Return to live")
    option(page, "Intersection", "J-03")
    expect(page.locator(".recorder h2")).to_contain_text("J-03")
    option(page, "Channels", "Raw & effective")
    expect(page.locator(".recorder")).to_contain_text("RAW_EW_G")
    click(page, "Reset")
    expect(page.locator(".readout")).to_contain_text("00:00:00")


def test_compare(page, tmp_path):
    click(page, "Pause")
    click(page, "Compare")
    expect(page.locator(".comparison-table")).to_contain_text("250", timeout=20000)
    expect(page.locator(".comparison-table")).to_contain_text("256")
    expect(page.locator(".mini .traffic")).to_have_count(2)
    option(page, "Demand", "Rush hour")
    option(page, "Seed", "All 5 seeds")
    option(page, "Horizon", "60 s")
    click(page, "Run comparison")
    expect(page.locator(".report-status")).to_contain_text("5 paired runs", timeout=25000)
    page.locator(".result-tabs").get_by_text("Seed 55").click()
    expect(page.locator(".protocol")).to_contain_text("Seed 55")
    with page.expect_download() as download:
        click(page, "CSV")
    download.value.save_as(tmp_path / "data.csv")
    assert "trace_hash" in (tmp_path / "data.csv").read_text(encoding="utf-8")


def test_workspace_continuity(page):
    click(page, "Reset")
    click(page, "Select junction J-03")
    click(page, "Step")
    for workspace in ("FSM Studio", "Logic Analyzer", "City"):
        click(page, workspace)
        expect(btn(page, workspace)).to_have_attribute("aria-current", "page")
        expect(page.get_by_label("Simulation clock")).to_have_text("00:00:01")
    expect(page.get_by_label("Controller J-03")).to_be_visible()
    click(page, "Step")
    expect(page.get_by_label("Simulation clock")).to_have_text("00:00:02")


def hit(page, attr, name, shift=False):
    box = page.locator(f'[data-{attr}="{name}"]').bounding_box()
    if shift:
        page.keyboard.down("Shift")
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    if shift:
        page.keyboard.up("Shift")


def test_schematic(page, tmp_path):
    click(page, "Circuit Studio")
    sheet = page.locator(".sheet")
    title = page.locator(".drawing h2")
    expect(title).to_contain_text("10 parts")
    click(page, "Clear")
    expect(title).to_contain_text("0 parts")
    btn(page, "Switch").drag_to(sheet, target_position={"x": 150, "y": 180})
    expect(title).to_contain_text("1 parts")
    click(page, "NOT")
    expect(title).to_contain_text("2 parts")
    click(page, "Zoom in")
    page.wait_for_timeout(300)
    hit(page, "pin", "U1.Y")
    expect(page.locator(".lab-status")).to_contain_text("choose an input")
    hit(page, "pin", "U2.A")
    expect(title).to_contain_text("1 wires")
    expect(page.locator(".pin-list")).to_contain_text("U2.Y1")
    hit(page, "part", "U1")
    expect(page.locator(".pin-list")).to_contain_text("U1.Y1")
    hit(page, "part", "U2", True)
    expect(page.locator(".attributes")).to_contain_text("2 selected")
    click(page, "Duplicate")
    expect(title).to_contain_text("4 parts")
    click(page, "Rotate")
    page.keyboard.press("Delete")
    expect(title).to_contain_text("2 parts")
    click(page, "Undo")
    expect(title).to_contain_text("4 parts")
    click(page, "Redo")
    expect(title).to_contain_text("2 parts")
    click(page, "Save")
    expect(page.get_by_text("Circuit saved")).to_be_visible()
    with page.expect_download() as downloaded:
        click(page, "Export")
    path = tmp_path / "circuit.json"
    downloaded.value.save_as(path)
    click(page, "Clear")
    expect(title).to_contain_text("0 parts")
    click(page, "Load")
    expect(title).to_contain_text("2 parts")
    click(page, "Clear")
    click(page, "Import")
    page.locator("input[type=file]").set_input_files(path)
    expect(title).to_contain_text("1 wires")


def test_cycle(page):
    click(page, "Circuit Studio")
    option(page, "Examples", "Decade counter")
    expect(page.locator(".lab-status")).to_contain_text("Circuit valid")
    click(page, "Step")
    expect(page.locator(".cycle-time")).to_contain_text("Cycle 1")
    hit(page, "part", "U4")
    expect(page.locator(".prediction")).to_contain_text("0001")
    click(page, "Unpin U4.Q")
    click(page, "Probe U4.Q")
    click(page, "Run")
    expect(page.locator(".cycle-time")).to_contain_text("Cycle 2")
    click(page, "Pause")
    click(page, "Reset circuit")
    expect(page.locator(".cycle-time")).to_contain_text("Cycle 0")


def test_scope(page):
    click(page, "Circuit Studio")
    option(page, "Examples", "Decade counter")
    expect(page.locator(".scope")).to_contain_text("U4.Q")
    click(page, "Step")
    click(page, "Inspect signals")
    expect(page.locator(".trace-view")).to_contain_text("Cycle 1")
    with page.expect_download() as file:
        click(page, "Export samples")
    assert file.value.suggested_filename == "signals.csv"
    click(page, "Traffic signals")
    expect(page.locator(".recorder")).to_be_visible()
    click(page, "Circuit signals")
    click(page, "Back to editor")
    expect(page.locator(".cycle-time")).to_contain_text("Cycle 1")


def test_road_lab(page):
    click(page, "Circuit Studio")
    option(page, "Examples", "Traffic sequencer")
    expect(page.locator(".road-info")).to_contain_text("NS R")
    click(page, "Step")
    expect(page.locator(".road-info")).to_contain_text("NS G")
    click(page, "Edit")
    expect(page.locator(".attributes")).to_be_visible()
    click(page, "Split view")
    option(page, "Examples", "Emergency selector")
    click(page, "Amb W")
    click(page, "Step")
    expect(page.locator(".io-read")).to_contain_text("Priority EW 1")


def test_machines(page):
    click(page, "Circuit Studio")
    for name, action, status in [
        ("Parking garage", "Arrival", "Entry detected"),
        ("Elevator dispatch", "L4", "Ascending"),
        ("Railway gate", "Dispatch train", "Protected crossing"),
    ]:
        option(page, "Examples", name)
        click(page, action)
        click(page, "Step")
        expect(page.locator(".io-read")).to_contain_text(status)
        expect(page.locator(".plant-art")).to_be_visible()


def test_challenge(page):
    click(page, "Circuit Studio")
    click(page, "Challenges")
    click(page, "Gate multiplexer")
    click(page, "Check design")
    expect(page.locator(".grade")).to_contain_text("FAIL")
    click(page, "Worked example")
    expect(page.locator(".lab-status")).to_contain_text("Circuit valid")
    click(page, "Check design")
    expect(page.locator(".grade")).to_contain_text("8 vectors passed")
    click(page, "Try live")
    click(page, "Next vector")
    click(page, "End challenge")
    expect(page.locator(".challenge")).not_to_be_visible()


def test_schematic_drag_and_layout(page):
    click(page, "Circuit Studio")
    for width, height in [(1440, 900), (1280, 720), (1024, 768), (390, 844)]:
        page.set_viewport_size({"width": width, "height": height})
        page.wait_for_timeout(450)
        for selector in (".sheet", ".attributes", ".lab-bottom", ".library", ".lab-tools"):
            box = page.locator(selector).bounding_box()
            assert box and box["x"] >= 0 and box["x"] + box["width"] <= width + 1
    page.set_viewport_size({"width": 1440, "height": 900})
    click(page, "Clear")
    expect(page.locator(".drawing h2")).to_contain_text("0 parts")
    click(page, "Switch")
    click(page, "LED")
    page.wait_for_timeout(400)

    def position(pin):
        box = page.locator(f'[data-pin="{pin}"]').bounding_box()
        return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2

    a = position("U1.Y")
    b = position("U2.A")
    page.mouse.move(*a)
    page.mouse.down()
    page.mouse.move(*b, steps=5)
    page.mouse.up()
    expect(page.locator(".lab-status")).to_contain_text("Circuit valid")
    page.mouse.move(a[0] - 70, a[1])
    page.mouse.down()
    page.mouse.move(a[0] - 110, a[1] + 70, steps=5)
    page.mouse.up()
    page.wait_for_timeout(350)
    after = position("U1.Y")
    assert after[1] - a[1] > 45
    sheet = page.locator(".sheet").bounding_box()
    page.mouse.move(sheet["x"] + 40, sheet["y"] + 40)
    page.mouse.down()
    page.mouse.move(sheet["x"] + 95, sheet["y"] + 40, steps=4)
    page.mouse.up()
    page.wait_for_timeout(350)
    assert position("U1.Y")[0] - after[0] > 40
    click(page, "Truth table")
    expect(page.locator(".dialog-content table")).to_contain_text("U2.A")


def test_build_mapped_gate(page):
    click(page, "Circuit Studio")
    click(page, "Clear")
    option(page, "Environment", "Railway")
    click(page, "Edit")
    click(page, "Switch")
    for j, name in enumerate(("Lower", "Warning"), 2):
        click(page, "Actuator")
        expect(page.locator(".attributes")).to_contain_text(f"U{j}")
        option(page, "Map terminal", name + " · 1b")
        expect(btn(page, "Map terminal")).to_contain_text(name)
        page.wait_for_timeout(300)
        hit(page, "pin", "U1.Y")
        expect(page.locator(".lab-status")).to_contain_text("choose an input")
        hit(page, "pin", f"U{j}.A")
        expect(page.locator(".drawing h2")).to_contain_text(f"{j - 1} wires")
    click(page, "Split view")
    click(page, "Dispatch train")
    click(page, "Step")
    expect(page.locator(".io-read")).to_contain_text("Unsafe command")
    page.wait_for_timeout(350)
    hit(page, "part", "U1")
    expect(page.locator(".io-read")).to_contain_text("Lower 1")
    click(page, "Step")
    click(page, "Step")
    expect(page.locator(".io-read")).to_contain_text("Gate down 1")


@pytest.mark.parametrize("site", [True], indirect=True)
def test_hosted_sessions(site):
    browser, url = site
    first = browser.new_page()
    second = browser.new_page()
    errors = []
    for visitor in (first, second):
        visitor.set_default_timeout(10000)
        visitor.on("pageerror", lambda e: errors.append(str(e)))
        result = visitor.goto(url)
        assert "no-store" in result.headers["cache-control"]
        click(visitor, "Reset")
    click(first, "Step")
    expect(first.get_by_label("Simulation clock")).to_have_text("00:00:01")
    expect(second.get_by_label("Simulation clock")).to_have_text("00:00:00")
    for visitor in (first, second):
        click(visitor, "Circuit Studio")
    click(first, "Clear")
    click(first, "Switch")
    click(first, "Save")
    expect(first.get_by_text("Circuit saved", exact=False)).to_be_visible()
    click(second, "Load")
    expect(second.get_by_text("No valid saved circuit")).to_be_visible()
    expect(second.locator(".drawing h2")).to_contain_text("10 parts")
    click(second, "Save")
    expect(second.get_by_text("Circuit saved", exact=False)).to_be_visible()
    click(first, "Clear")
    click(first, "Load")
    expect(first.locator(".drawing h2")).to_contain_text("1 parts")
    for visitor in (first, second):
        click(visitor, "FSM Studio")
    first.get_by_label("Phase name", exact=True).fill("Visitor one")
    expect(first.locator("table")).to_contain_text("Visitor one")
    click(first, "Save")
    expect(first.locator(".studio-info")).to_contain_text("Saved for this page")
    click(second, "Load")
    expect(second.locator(".studio-info")).to_contain_text("No saved controller")
    click(second, "Save")
    click(first, "Reference")
    expect(first.locator(".studio-info")).to_contain_text("Reference restored")
    click(first, "Load")
    expect(first.get_by_label("Phase name", exact=True)).to_have_value("Visitor one")
    first.reload()
    click(first, "Circuit Studio")
    click(first, "Load")
    expect(first.get_by_text("No valid saved circuit")).to_be_visible()
    for path in (
        "/main.py",
        "/assets/controller.json",
        "/assets/other.txt",
        "/circuit.json",
        "/render.yaml",
        "/assets/icons.json",
    ):
        assert first.request.get(url + path).status == 404
    for visitor in (first, second):
        visitor.context.close()
    assert not errors
