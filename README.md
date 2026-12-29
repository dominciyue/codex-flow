# Codex Flow

[![CI](https://github.com/dominciyue/codex-flow/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/dominciyue/codex-flow/actions/workflows/ci.yml)

[**Website**](https://dominciyue.github.io/codex-flow/) · [Live demo](https://dominciyue.github.io/codex-flow/demo/) · [简体中文](README.zh-CN.md) · [Download](https://github.com/dominciyue/codex-flow/releases/latest) · [Templates](recipes/README.md) · [Contributing](CONTRIBUTING.md)

**Turn a repository into a parallel code review with a verifiable handoff.** Codex Flow groups independent tasks, flags overlapping file changes and keeps each finding tied to its evidence. Use the local dashboard, the CLI or a read-only MCP connection.

Python 3.11+ · No runtime dependencies · English and Chinese · MIT

[![Codex Flow — Parallel code review with Codex](site/cover-en.png)](https://dominciyue.github.io/codex-flow/)

**[Plan a review in your browser](https://dominciyue.github.io/codex-flow/#workflow).** Each column shows tasks that can run together. Select a row to see the files and acceptance criteria. Make the two tests [write to the same file](https://dominciyue.github.io/codex-flow/demo/?limit=6&shared=1&task=plan-test) and the schedule grows from four waves to five.

**Take the example with you.** Choose **Download plan** and, after installation, run `codex-flow brief --batch --plan flow-demo.json` in the download folder. A fresh plan prints the same briefs as **Copy first wave briefs** on the website. No account, repository access or model call is needed to try the example.

**Share your own schedule.** Choose **Export schedule** in the editor or run `codex-flow capacity --out schedule.html`. Open the [example](https://dominciyue.github.io/codex-flow/schedule.en.html) to switch limits and print the selected schedule. Check task IDs and short titles before sharing. [How the website is deployed](docs/deployment.md).

On your own plan, run [`codex-flow capacity`](docs/capacity.md) or open **Plan editor → Schedule preview**. Select a parallel limit to update the draft. Wave counts describe the full plan and do not predict runtime. [See the local dependency graph](docs/images/graph.png) or [add a plan check to GitHub Actions](docs/github-action.md).

## Open a board in your project

In your project's directory, install [1.9.0](https://github.com/dominciyue/codex-flow/releases/tag/v1.9.0) in a Python virtual environment. No account is needed.

```sh
python -m pip install https://github.com/dominciyue/codex-flow/releases/download/v1.9.0/codex_flow_workbench-1.9.0-py3-none-any.whl
codex-flow
```

1. Select **Preview project**. Check the filenames and parallel limit, then choose **Create plan**. This creates `.workbench/plan.json` once. If you already have a plan, the board opens it directly.
2. Press **Ctrl+K** or **⌘K** to find a task or view. Open **Wave briefs** to get instructions for the next batch. Starting a task on the board only records progress.
3. Open **Plan editor** to adjust tasks and dependencies in a form. The schedule updates as you type. Switch to JSON at any time. **Save as new plan** keeps the original history. On the saved copy, **Copy CLI command** gives you the corresponding `next --plan` command.

[Watch the 18-second demo](docs/share/demo.gif) · [Try the three-file example](docs/share/README.md#demo-files) · [Share card and walkthrough](docs/share/README.md)

To explore the bundled example, run this from the extracted source directory. Windows users can also double-click [Start.cmd](Start.cmd).

```sh
python -m workbench
```

To choose a different folder, run `codex-flow serve --root "/path/to/project" --port 0 --open`. Press Ctrl+C in the terminal to stop the server.

## Share tasks and check replies

Open **Wave briefs → Download ZIP** for one text file per scheduled task, plus an index. The [task bundle](docs/bundle.md) contains no project source files. Check paths and prior findings before sharing individual briefs. The terminal equivalent is `codex-flow bundle --out tasks.zip`.

In **Review**, drop the original JSON saved by `dispatch --execute --save` or choose **Try an example** on the demo board. Importing a receipt never calls a model or changes progress.

For each answer you verified, enter a summary and one piece of evidence per line. Choose **Next answer** to keep going, then **Preview findings**. On an imported, current receipt, **Save and mark complete** [records the selected tasks together](docs/receipts.md#record-verified-findings). Failed or timed-out checks stay open. The built-in example stops at preview.

[Watch an 18-second walkthrough](docs/share/review.gif) · [Try the offline example](docs/share/review.md) · [See the review screen](docs/images/review.png)

## Pick up where you left off

Open a project with recorded progress to see [the last activity and a shortcut back to work](docs/images/resume.png). **Continue** opens a running task. **Next up** opens a task in the suggested batch. When the last task is done, **View handoff** takes you to the report.

- **Changed progress in a terminal?** Return to the tab and choose **Refresh status** when prompted. Your editor draft stays in place.
- **Reloaded while editing?** Choose **Resume draft** in the same tab. Recovery uses browser session storage tied to the running server and plan. Save a copy or export JSON before closing the tab or stopping the server.
- **Several copies?** Run [`codex-flow plans`](docs/plans.md) to see progress and copy the command for the right plan.
- **Sharing results?** Choose **Handoff → Export HTML** for a [printable offline page](docs/images/handoff.png). Check notes and history before sending it. [Download a sample HTML file](https://github.com/dominciyue/codex-flow/releases/download/v1.9.0/handoff.en.html) or see [what the export contains](docs/html-report.md).

## Work from the terminal

From this source directory, install the command in a virtual environment with `python -m pip install .` or use `pipx install .`. To install a downloaded wheel offline, pass its file path to `python -m pip install --no-index`. Python may be named `python3` on your system.

From your project's root, skip the two `init` commands if you already created a plan in the browser.

```sh
codex-flow init --preview
codex-flow init
codex-flow next
codex-flow brief
```

The preview inspects filenames and metadata, writes nothing and runs no project code. Initialization creates `.workbench/plan.json` once. It samples configuration, tests and up to four source areas. It skips hidden entries, common dependencies, links and likely credential names. Check what it found before sharing anything. Use `--lang zh` to generate a Chinese plan or `--max-parallel 2` to lower the default limit of three.

[`next`](docs/next.md) suggests a batch or explains why work is waiting. `brief` prints instructions for the first suggested task. `brief --batch` prints every currently suggested brief, separated by a line containing `---`. Review each brief before sharing it. It may include upstream notes and evidence. Use a single task for `--pack`. These commands leave progress unchanged.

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
| Find saved plans and their progress | `codex-flow plans` |
| Compare all six parallel limits, including each wave’s tasks | `codex-flow capacity --json` |
| Export the current batch for manual assignment | `codex-flow bundle --out tasks.zip` |
| See dispatch outcomes without the answer text | `codex-flow review .workbench/review-01.json --summary` |
| [Create a standalone handoff](docs/html-report.md) | `codex-flow report --format html --out handoff.html` |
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
- uses: dominciyue/codex-flow@v1.9.0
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
