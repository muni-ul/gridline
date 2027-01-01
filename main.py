"""Launch the local workbench or a single hosted NiceGUI server."""

import argparse
import os

from nicegui import app, ui
from starlette.responses import PlainTextResponse

from gridline.dashboard import Dashboard
from gridline.hosting import HostedRequests
from gridline.widgets import ASSETS

hosted = False
STYLES = ("base", "studio", "workbench", "lab")
PUBLIC = (
    "district.png",
    "inter.woff2",
    "plex.woff2",
    "gridline.svg",
    *(f"{s}.css" for s in STYLES),
)
for name in PUBLIC:
    app.add_static_file(local_file=ASSETS / name, url_path=f"/assets/{name}", max_cache_age=3600)


@app.api_route("/healthz", methods=["GET", "HEAD"], include_in_schema=False)
async def health():
    return PlainTextResponse("ok")


@ui.page("/")
def dashboard():
    for style in STYLES:
        ui.add_head_html(f'<link rel="stylesheet" href="/assets/{style}.css">')
    Dashboard(hosted=hosted)


if __name__ in {"__main__", "__mp_main__"}:
    parser = argparse.ArgumentParser(description="Gridline simulator")
    parser.add_argument(
        "--hosted", action="store_true", help="Listen publicly with page-local saves"
    )
    parser.add_argument("--port", type=int)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    hosted = args.hosted or bool(os.getenv("RENDER") or os.getenv("PORT"))
    if hosted:
        app.add_middleware(HostedRequests)
    ui.run(
        title="Gridline · Traffic Logic Simulator",
        favicon=ASSETS / "gridline.svg",
        host="0.0.0.0" if hosted else "127.0.0.1",
        port=int(os.environ["PORT"])
        if os.getenv("PORT")
        else args.port or (10000 if hosted else 8080),
        show=not (hosted or args.no_browser),
        reload=False,
        dark=True,
        tailwind=False,
        binding_refresh_interval=None,
        message_history_length=12 if hosted else 1000,
        reconnect_timeout=6 if hosted else 3,
    )
