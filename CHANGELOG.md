# Changelog

## 1.3.0

- Run `codex-flow` to open the local board on a free port. Preview the current project's review tasks, adjust parallelism and confirm before saving the first plan. Use `serve --root PATH` for another project.
- Edit tasks, dependencies and file scopes in a form or JSON with automatic schedule previews. Keep the original plan's history, reload a saved copy and copy its CLI command.
- Press Ctrl+K or ⌘K to jump to a task, graph, brief or page in either language.
- Run [`next`](docs/next.md) to see the suggested batch. Omit the task ID in `brief` to inspect its first task. Both commands are read-only.
- Identify duplicate IDs, broken dependencies and cycles with more precise validation messages. Try the [three-file demo](docs/share/README.md) without an account.

## 1.2.0

- Search the queue by title or ID. Explore dependencies, jump between waves and open tasks from the keyboard in English or Chinese.
- Export a live plan with `graph` as Mermaid, GitHub Markdown or Graphviz DOT.
- Run `doctor` offline to check packaged assets, plan and state files. Use `--require-dispatch` to check local dispatch prerequisites.
- Save optional execution receipts with `dispatch --execute --save FILE`. Use `review FILE` to inspect the answers and detect changed revisions.
- Compare committed Git trees with `changes --base REF --head REF`. Use `--strict` or the [GitHub Action](docs/github-action.md) to flag changes with missing or ambiguous ownership.
- Reject malformed history and mismatched revisions before saving. Valid 1.1 plans and progress files keep their existing format.

## 1.1.0

- Generate a read-only project review with `init` or inspect it first with `init --preview`.
- Install the CLI and read-only MCP server from a Python wheel. Use the bundled dashboard, templates and four labs from outside the source tree.
- Switch between English and Chinese on the dashboard. The demo keeps its progress and user-authored plans keep their text.
- Preview a batch with optional model, reasoning and service-tier overrides. Explicit execution requires a selected project plan or an explicit plan path.
- Reject invalid snapshots, conflicting starts and stale updates. Reduce redundant work on broad and deeply nested task graphs.
- Add a plan schema, contribution and security guidelines, and CI checks for Python 3.11 through 3.14.

### Moving from an earlier source checkout

Commands now check the selected project for `.workbench/plan.json`. If none exists, the demo reads progress from `.workbench/demo.state.json`. To reopen an earlier demo run, pass `--plan examples/plan.json --state examples/plan.state.json` from the checkout. Keep the original plan together with its matching state. The tool never migrates old files automatically.
