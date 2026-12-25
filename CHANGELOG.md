# Changelog

## 1.1.0

- Generate a read-only project review with `init` or inspect it first with `init --preview`.
- Install the CLI and read-only MCP server from a Python wheel. Use the bundled dashboard, templates and four labs from outside the source tree.
- Switch between English and Chinese on the dashboard. The demo keeps its progress and user-authored plans keep their text.
- Preview a batch with optional model, reasoning and service-tier overrides. Explicit execution requires a selected project plan or an explicit plan path.
- Reject invalid snapshots, conflicting starts and stale updates. Reduce redundant work on broad and deeply nested task graphs.
- Add a plan schema, contribution and security guidelines, and CI checks for Python 3.11 through 3.14.

### Moving from an earlier source checkout

Commands now check the selected project for `.workbench/plan.json`. If none exists, the demo reads progress from `.workbench/demo.state.json`. To reopen an earlier demo run, pass `--plan examples/plan.json --state examples/plan.state.json` from the checkout. Keep the original plan together with its matching state. The tool never migrates old files automatically.
