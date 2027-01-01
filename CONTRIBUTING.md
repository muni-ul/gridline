# Development and verification

Use Python 3.14 and a virtual environment. Run these commands with that interpreter.

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install chromium --only-shell
python -m ruff check .
python -m ruff format --check .
python -m pytest -q
```

Use `python -m pytest -q -m "not browser"` for the fast suite. Browser tests start an isolated loopback instance with a temporary preset directory. They exercise the same entry point as F5. Linux hosts may also need browser libraries, installed by `python -m playwright install --with-deps chromium --only-shell`.

Keep application logic in Python. Use NiceGUI events, native SVG and CSS. Keep demand, motion and controller decisions independent of wall time. Add deterministic regression tests for behavior changes, including safety failures. Preserve parity cases unless a documented model change explains the difference.

Run `python -m gridline.artwork` to regenerate the backdrop after editing geometry. Check responsive layouts and keyboard access after interface changes. Record limitations and test evidence in progress.md. Keep private documents, local environments, credentials, test outputs and machine settings out of commits. Include licenses for third-party art and typography.

Install Icarus Verilog with `iverilog` and `vvp` on PATH to include both hardware simulations. They are marked skipped when these executables are missing. The CI job installs them explicitly.

For a manual acceptance run, follow [the demo guide](docs/demo.md) and compare the resulting phase, request and measurement behavior. Regenerate the [benchmark table](docs/benchmarks.md) with `python -m gridline.benchmark`. Inspect the differences before copying the new Markdown report from `gridline-results` to `docs`. Raw reports are local by default.
