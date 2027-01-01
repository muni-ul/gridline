"""Run Gridline on the loopback interface."""

import argparse

from nicegui import app, ui

from gridline.dashboard import Dashboard
from gridline.widgets import ASSETS

app.add_static_files("/assets", ASSETS)


@ui.page("/")
def dashboard():
    for file in ("base", "studio", "workbench", "lab"):
        ui.add_head_html(f'<link rel="stylesheet" href="/assets/{file}.css">')
    Dashboard()


if __name__ in {"__main__", "__mp_main__"}:
    parser = argparse.ArgumentParser(description="Gridline local simulator")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    ui.run(
        title="Gridline · Traffic Logic Simulator",
        favicon=ASSETS / "gridline.svg",
        host="127.0.0.1",
        port=args.port,
        show=not args.no_browser,
        reload=False,
        dark=True,
        tailwind=False,
        binding_refresh_interval=None,
    )
