# Publish the Gridline demo on Render

Gridline uses one Python web service with a persistent WebSocket connection while a visitor is online. It needs no database, persistent disk, API credentials or separate frontend build. The [Blueprint](../render.yaml) selects the Free instance type and the same Python runtime as the Ubuntu workflow.

## Connect the repository

1. Sign in to the [Render Dashboard](https://dashboard.render.com/) and choose the workspace for the demo. Review the [Free plan limits](https://render.com/docs/free) before deploying. For a strictly no-charge demo, use a free workspace without a payment method.
2. Select **New → Blueprint**. Choose GitHub and authorize the Render GitHub app if prompted. Grant repository access to **muni-ul/gridline** only. If the repository is absent, check the [Git provider permissions](https://render.com/docs/git-provider) for its owner.
3. Click **Connect** beside **muni-ul/gridline**. Enter **gridline-demo** for the Blueprint name. Choose **main** and leave the Blueprint path at **render.yaml** in the repository root.
4. Review the proposed resources. Expect one **Free** web service named **gridline** with no disks or databases. Check the plan before continuing. Choose **Deploy Blueprint**. See the [Render setup instructions](https://render.com/docs/infrastructure-as-code) for the current form.
5. Open the web service, follow the build and start logs and wait for **Live**. Copy the assigned HTTPS origin from the service dashboard. Its hostname may include a suffix. Use the verified origin for the public demo link.

## Verify the link

Open the address in a fresh private window. Append `/healthz` to the origin and check for `ok`, then return to the root. The clock should advance. Confirm these behaviors before publishing the address.

- In City, pause and step. In a second private browser context, check that its clock moves independently.
- In Circuit Studio, load Parking garage, press Arrival and step twice. The counter should show one. Test the lift, railway, traffic and emergency examples using the [circuit guide](circuits.md).
- Save a circuit, clear the sheet and load the circuit again within the same page. Export a portable copy before reloading. A second visitor starts with empty save slots.
- Test the FSM editor, inspect signal samples, run a comparison and download a report. A responding health endpoint alone does not test the WebSocket.

## Runtime and privacy

The service builds with `python -m pip install --no-cache-dir -r requirements.txt` and starts with `python main.py --hosted`. Render assigns [PORT](https://render.com/docs/web-services). Gridline binds to `0.0.0.0` in hosted mode and keeps one worker. The [health check](https://render.com/docs/health-checks) serves a lightweight response without opening a dashboard. The [Blueprint](https://render.com/docs/blueprint-spec) requests automatic deployments on successful CI checks. A failed deploy can be investigated in the service Events and Logs tabs.

Each opened page gets a new simulation, recorder and pair of in-memory save slots. The browser receives an HttpOnly session cookie for transport and upload ownership. No private design directory is published. Only the named visual assets are served under `/assets`. Exported files are delivered to the requesting client. Use synthetic data in the demo. It is a public workbench without accounts or durable storage.

Refresh, session expiry, a deploy or an instance restart can clear the session. **Export** in Circuit Studio and **JSON** in FSM Studio provide portable copies. The desktop launch keeps its original local files. To test hosted settings locally, run `python main.py --hosted --port 10000` on a trusted network. This binds all interfaces. A supplied `PORT` environment variable takes precedence.

Hosted playback pauses after five minutes without pointer, keyboard or wheel activity. Select Run to resume. Gridline sends reusable vehicle artwork once per page, limits reconnect history and serializes heavy experiment pairs. The Free service can [sleep after 15 minutes without inbound traffic](https://render.com/docs/free) and may take about a minute to wake. Monthly compute, bandwidth and build quotas apply. With a payment method attached, overages can incur charges. Use the assigned HTTPS address directly so the browser can establish a [secure WebSocket](https://render.com/docs/websocket).

## Reproduce verification

Use the development setup in [CONTRIBUTING.md](../CONTRIBUTING.md). In PowerShell, run the following in the activated environment.

```powershell
$env:GRIDLINE_TEST_HOSTED = "1"
python -m pytest -q
Remove-Item Env:GRIDLINE_TEST_HOSTED
```

On Linux run `GRIDLINE_TEST_HOSTED=1 python -m pytest -q`. The [Ubuntu workflow](../.github/workflows/ci.yml) also checks local saves separately. Validate future Blueprint edits against the [Render schema](https://render.com/schema/render.yaml.json).
