# Codex Flow

[![CI](https://github.com/dominciyue/codex-flow/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/dominciyue/codex-flow/actions/workflows/ci.yml)

[简体中文](README.zh-CN.md) · [Download](https://github.com/dominciyue/codex-flow/releases/latest) · [Plan format](docs/plan-format.md) · [Templates](recipes/README.md) · [Contributing](CONTRIBUTING.md)

**Turn a repository into a parallel code review with a verifiable handoff.** Codex Flow groups independent tasks, flags overlapping file changes and keeps each finding tied to its evidence. Use the local dashboard, the CLI or a read-only MCP connection.

Python 3.11+ · No runtime dependencies · English and Chinese · MIT

![A release review with three parallel starting tasks, four waves and a highlighted critical path](docs/images/graph.png)

Open **Dependency graph** to see why a task is waiting. Follow an arrow or use the arrow keys, then press Enter to inspect its brief. [See the searchable task queue](docs/images/dashboard.png) or [add a plan check to GitHub Actions](docs/github-action.md).

## Try it without an account

Install the [1.2.0 release](https://github.com/dominciyue/codex-flow/releases/tag/v1.2.0) in a Python virtual environment and start the local demo.

```sh
python -m pip install https://github.com/dominciyue/codex-flow/releases/download/v1.2.0/codex_flow_workbench-1.2.0-py3-none-any.whl
codex-flow serve --port 0 --open
```

Or run it directly from the extracted source directory without installing anything.

```sh
python -m workbench serve --port 0 --open
```

Choose **Wave briefs** to inspect three independent tasks. Open **Verify usage totals** and compare its acceptance criteria with the sample data under **Usage**. The board records progress locally. Starting a task on the board makes no model call. Press Ctrl+C in the terminal to stop the server.

## Use it in your own repository

From this source directory, install the command in a virtual environment with `python -m pip install .` or use `pipx install .`. To install a downloaded wheel offline, pass its file path to `python -m pip install --no-index`. Python may be named `python3` on your system.

Then change to your project's root and run these commands.

```sh
codex-flow init --preview
codex-flow init
codex-flow doctor
codex-flow status
codex-flow serve --port 0 --open
```

The preview inspects filenames and metadata, writes nothing and runs no project code. Initialization creates `.workbench/plan.json` once. It samples configuration, tests and up to four source areas. It skips hidden entries, common dependencies, links and likely credential names. Check what it found before sharing anything. Use `--lang zh` to generate a Chinese plan or `--max-parallel 2` to lower the default limit of three.

A project with `README.md`, `main.py` and `tests/test_main.py` gets three initial tasks. A fourth task, `synthesis`, waits for all three. The following example records the documentation review. Use it only after verifying the referenced line yourself.

```sh
codex-flow brief config
codex-flow start config
codex-flow finish config --note "Checked the documented entry point" --evidence "README.md:1"
codex-flow report --out handoff.md
```

The report includes open questions, waiting tasks, completed work and evidence. If a finding changes, `codex-flow reopen config --note "Entry point changed"` invalidates downstream results and keeps the event history. Stop running downstream tasks first.

## Choose how much to automate

| Goal | Command |
|---|---|
| Validate dependencies and see file conflicts | `codex-flow check` |
| [Check local setup](docs/doctor.md) without signing in | `codex-flow doctor --json` |
| [Export a diagram for GitHub](docs/graph.md) | `codex-flow graph --format markdown --out plan.md` |
| Include a bounded excerpt with line numbers | `codex-flow brief config --pack --budget 2400` |
| Inspect the next read-only prompts and commands | `codex-flow dispatch` |
| [Check committed changes against declared writes](playbooks/changes.md) | `codex-flow changes --base origin/main --strict` |
| [Review a saved batch](docs/receipts.md) without another model call | `codex-flow review .workbench/review-01.json` |
| Search the field guide or run a local experiment | `codex-flow search RAG` · `codex-flow lab planning` |
| Connect a read-only MCP client | [MCP setup](playbooks/mcp.md) |

**Real dispatch is opt-in.** Review the preview before adding `--execute`. Execution requires a trusted Git root, a reviewed plan and an authenticated, compatible Codex CLI. It can use the network and consume account usage. Windows execution needs a native `codex.exe`. The runner launches only eligible read-only tasks, up to six at a time. Review the answers before recording completion. Dispatch leaves task state unchanged.

`--model`, `--effort` and `--speed fast` apply to one batch. Omit them to inherit your CLI settings. Read the [dispatch guide](playbooks/dispatch.md) for limits and platform requirements. For implementation work, use a [template](recipes/README.md), declare each writer's scope, and have an authorized developer or agent apply changes. File scopes coordinate work and do not enforce access control.

To keep a result for later review, add `--save .workbench/review-01.json` to an explicit `dispatch --execute` command. The parent directory must exist. Each receipt uses a new filename and may contain private answers. `review` flags changes in workflow revision but cannot detect edits to the source tree.

## Check a plan in a pull request

After checkout and Python setup, add this step to a read-only GitHub Actions job. Replace the path with a plan committed to your repository.

```yaml
- uses: dominciyue/codex-flow@v1.2.0
  with:
    plan: plans/review.json
```

The action validates the plan without a Codex account. It reports task, wave and conflict counts. See the [full workflow](docs/github-action.md) for comparing commits and failing a check on changes outside the approved scope.

## How plans and data work

- A plan describes dependencies and acceptance criteria in [UTF-8 JSON](docs/plan-format.md). Two readers can share a file. A writer waits for overlapping readers or writers. The scheduler prioritizes longer dependency chains. It does not predict elapsed time.
- Commands look for `.workbench/plan.json` in the selected project. Without one, the demo is available for practice. A real dispatch cannot implicitly execute the demo. Use `--plan` to select a file and `--state` for a separate run.
- Progress is saved next to the plan in `*.state.json`. Demo state and new dashboard plans live under `.workbench/` in the working directory. Add that directory to your project's ignore rules if progress is private. Save a new copy before editing a plan with existing evidence.
- The dashboard listens on `127.0.0.1`. Use it on a trusted machine. Usage and experiment panels start with synthetic samples. Only logs passed with `serve --log FILE` are summarized. Counts are estimates. The workbench does not query account balances.
- Check filenames, excerpts and notes before sharing. Redaction filters can miss secrets. A nonempty evidence field never proves a claim by itself.

## Explore and contribute

See the [four-task review](examples/review.en.json), [JSON Schema](schema/plan.schema.json), [field guide sources](library/SOURCES.md) and [verification checklist](VERIFICATION.md). Run `python -m unittest discover -v` from a checkout with Git installed. See [contributing](CONTRIBUTING.md) for packaging and development checks and [security](SECURITY.md) for private reporting.

Codex Flow is an independent community project. It is not affiliated with OpenAI. Released under the [MIT License](LICENSE).
