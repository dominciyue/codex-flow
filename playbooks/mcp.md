# Read a workflow over MCP

Install the project and run `codex-flow init` in your project. The `codex-flow-mcp` command is a local stdio server. You choose a plan when you start it. No tool accepts a new path, runs a command, reads raw logs or modifies state.

## Connect a client

If your client runs the server from your project directory, set the command to `codex-flow-mcp` with arguments `["--plan", ".workbench/plan.json"]`. Otherwise pass the absolute path to your own plan. For example, the following registration changes your local Codex configuration. Replace the quoted path before running it.

```sh
codex mcp add codex-flow -- codex-flow-mcp --plan "/path/to/project/.workbench/plan.json"
codex mcp list
```

Use `--state` to override the adjacent state file. Point the dashboard and CLI at the same pair of files. If you run directly from a source checkout, the equivalent process is `python flow_mcp.py --plan PATH`. Remove an optional registration with `codex mcp remove codex-flow`.

| Tool | Input | Result |
|---|---|---|
| `flow_status` | None | Revision, task titles, suggested batch and waiting reasons |
| `flow_brief` | `task` | Task scope, acceptance criteria and upstream evidence |
| `flow_handoff` | None | Markdown handoff with history |
| `flow_search` | `query` | Up to five local guide entries with sources |

Try asking your client to list the next batch, read the first brief and identify which claims still need evidence. Use a client authorized to see project details. Plans and notes can contain untrusted text and sensitive information.

## Protocol checks

The server implements [initialization](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle), ping, [stdio](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) and [tool listing and invocation](https://modelcontextprotocol.io/specification/2025-11-25/server/tools). It has no HTTP transport. Run `python -m unittest tests.test_mcp -v` from the checkout for an actual process round trip without registration.
