"""Measure an active local Gridline tab via the browser's performance protocol."""

import argparse
import json
import statistics
import time

from playwright.sync_api import expect, sync_playwright


def measure(url, seconds, scenario):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(url)
        clock = page.get_by_label("Simulation clock")
        expect(clock).not_to_have_text("00:00:28", timeout=12000)
        page.get_by_role("button", name="Scenario", exact=True).click()
        page.locator(".q-menu").get_by_text(scenario, exact=True).click()
        page.get_by_role("button", name="4×", exact=True).click()
        cdp = page.context.new_cdp_session(page)
        cdp.send("Performance.enable")
        samples = []
        frames = []

        def trace(data):
            frames.extend(event["ts"] for event in data["value"] if event["name"] == "DrawFrame")

        cdp.on("Tracing.dataCollected", trace)
        start = time.monotonic()

        def checkpoint():
            cdp.send("HeapProfiler.collectGarbage")
            metrics = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
            item = dict(
                seconds=round(time.monotonic() - start, 2),
                clock=clock.text_content(),
                rendered=page.locator(".traffic .car").count(),
                nodes=metrics["Nodes"],
                js_heap_bytes=metrics["JSHeapUsedSize"],
                documents=metrics["Documents"],
            )
            samples.append(item)
            print(json.dumps(item), flush=True)

        checkpoint()
        cdp.send(
            "Tracing.start",
            {
                "categories": "cc,benchmark,disabled-by-default-devtools.timeline.frame",
                "transferMode": "ReportEvents",
            },
        )
        page.wait_for_timeout(min(8000, seconds * 1000))
        finished = []
        cdp.once("Tracing.tracingComplete", finished.append)
        cdp.send("Tracing.end")
        for _ in range(200):
            if finished:
                break
            page.wait_for_timeout(100)
        times = sorted(set(frames))
        intervals = [(b - a) / 1000 for a, b in zip(times, times[1:], strict=False)]
        if len(intervals) > 10:
            print(
                json.dumps(
                    dict(
                        draws=len(times),
                        mean_fps=round(1000 / statistics.mean(intervals), 1),
                        median_ms=round(statistics.median(intervals), 1),
                        p95_ms=round(statistics.quantiles(intervals, n=20)[18], 1),
                    )
                ),
                flush=True,
            )
        while time.monotonic() - start < seconds:
            delay = max(0, min(60, seconds - (time.monotonic() - start)))
            page.wait_for_timeout(1000 * delay)
            checkpoint()
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--seconds", type=int, default=600)
    parser.add_argument("--scenario", default="Rush hour")
    args = parser.parse_args()
    measure(args.url, args.seconds, args.scenario)
