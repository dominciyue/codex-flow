# Codex Flow

[![CI](https://github.com/dominciyue/codex-flow/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/dominciyue/codex-flow/actions/workflows/ci.yml)

[**Website**](https://dominciyue.github.io/codex-flow/) · [Live demo](https://dominciyue.github.io/codex-flow/demo/) · [简体中文](README.zh-CN.md) · [Download](https://github.com/dominciyue/codex-flow/releases/latest) · [Templates](recipes/README.md) · [Contributing](CONTRIBUTING.md)

**Run a parallel code review with Codex and decide what to fix.** Split the change across reviewers. Group repeated findings, see where the evidence conflicts and keep a prioritized fix list. Reopening a review invalidates decisions and summaries that rely on it.

Python 3.11+ · No runtime dependencies · English and Chinese · MIT

### [Try a one-minute review in your browser →](https://dominciyue.github.io/codex-flow/#case)

Would you approve “every path containing `..` now works”? Check the code, tests and release note from [a real fix](docs/review-case.md). Choose the wording you can defend, download the handoff and reopen one finding to see which approvals survive.

No install, account or repository access. The example uses recorded test results and a simulated review. Already installed? Run `codex-flow` in a folder without a plan and choose **Try a 1-minute review**.

## Ask your agent

[Download the Codex Flow skill](https://github.com/dominciyue/codex-flow/releases/download/v1.22.0/codex-flow-skill.zip) or run `codex-flow skill install` after installing the CLI. In Codex, type `$` and choose `codex-flow`. [Project-only setup and other clients](docs/skill.md).

> $codex-flow Review my local changes in parallel. What needs fixing before merge? Cite the evidence and leave files unchanged.

**Help test v1.22.** We're looking for 3–5 developers to check one finding against their own code or tests. [Share one decision or where you got stuck](https://dominciyue.github.io/codex-flow/#trial). A sentence is enough. Leave private project details out of the public reply.

[See why a long line in Click needs no fix](docs/click-review.md)

## Review your changes

Install [1.22.0](https://github.com/dominciyue/codex-flow/releases/tag/v1.22.0) in a Python virtual environment. From the root of a trusted Git repo with uncommitted changes, run these two commands.

```sh
python -m pip install https://github.com/dominciyue/codex-flow/releases/download/v1.22.0/codex_flow_workbench-1.22.0-py3-none-any.whl
codex-flow brief --changed
```

Copy each brief to a reviewer. A change to `README.md`, `main.py` and `tests/test_main.py` produces three independent checks. The command prints paths and instructions without including source excerpts, saving a plan or calling a model. [Check which changes are covered](playbooks/changes.md#review-local-changes).

**Need a handoff?** Start with `codex-flow init --changed` and send the briefs from `codex-flow brief --batch`. Check the replies, then use `codex-flow record --triage --handoff handoff.html` to compare evidence, save the batch and export an offline handoff in one session. [Replay a three-file review](docs/review-case.md).

## Decide what needs fixing

In **Review**, select **Track an issue with this review**. If another reviewer raised the same issue, pick its title and assess the new evidence independently. Conflicting evidence goes to **Verify first**.

Choose a decision and give a reason in the preview, or leave the issue undecided. With `record --triage`, type the issue ID shown in the preview. Save once to include your decision in the first handoff. You can still decide later with **Open in handoff**. [See the rules and CLI example](docs/findings.md).

Try `codex-flow findings --example` anywhere. It replays a sample decision without opening your project.

For a **Verify first** issue, open **Recheck brief** in the handoff or run `codex-flow findings F3 --brief` with its current ID. [See what the next reviewer receives](docs/findings.md#recheck-one-finding).

[![Sample fix list with a release blocker, a missing test, conflicting evidence and a declined change](docs/images/findings.en.png)](docs/findings.md)

## Open a board in your project

Run `codex-flow` for a whole-project preview. To track just your changes on a new board, run `codex-flow init --changed` first, then `codex-flow` and start at step 2. [Watch the 18-second walkthrough](docs/share/review.gif).

1. Select **Preview project**. Check the filenames and parallel limit, then choose **Create plan**. This creates `.workbench/plan.json` once. If you already have a plan, the board opens it directly.
2. Open **Wave briefs**. Select each task and choose **Copy this brief**. Give each reviewer their instructions, then choose **Start task** on the board to mark the task in progress. This button never launches an agent.
3. Open the running task and check the answer against its acceptance criteria. Enter your summary and a file reference or test result. Confirming marks that task complete. Open **Handoff** to see what still needs work.

[![Two answers ready to review, one timeout and the evidence behind a finding](docs/images/review.png)](docs/share/review.md)

<details>
<summary>Run from the portable ZIP or point the board at another folder</summary>

Extract the [source ZIP](https://github.com/dominciyue/codex-flow/releases/latest/download/Codex-Flow.zip). With Python 3.11+ installed, run the following in the extracted directory. On Windows, double-click [Start.cmd](Start.cmd) for the demo or drop your project folder onto it.

```sh
python -m workbench
```

To open a project from the ZIP, run `python -m workbench serve --root "/path/to/project" --port 0 --open`. With the installed CLI, use `codex-flow serve --root "/path/to/project" --port 0 --open`. Press Ctrl+C to stop the server.

</details>

<details>
<summary>Update an existing installation without losing your place</summary>

Save or export unfinished plans and copy any unsaved review notes before stopping the server. Back up your project's `.workbench` folder. If you use custom `--plan` or `--state` files, keep those together too.

Install the new wheel in the same environment or extract the new ZIP to a separate folder. Reopen the original project and select your plan from the top menu. Check its progress in **Handoff** before resuming. Skip `init` for an existing plan.

</details>

## Share tasks and check replies

Open **Wave briefs → Download ZIP** for one text file per scheduled task, plus an index. The [task bundle](docs/bundle.md) contains no project source files. Check paths and prior findings before sharing individual briefs. The terminal equivalent is `codex-flow bundle --out tasks.zip`.

In **Review**, drop the original JSON saved by `dispatch --execute --save` or choose **Try an example** on the demo board. Importing a receipt never calls a model or changes progress.

Enter a summary and one piece of evidence per line. **Next answer** keeps your draft in this tab. **Add evidence** takes you to a missing field. Choose **Preview findings** to see which answers you included and jump back to any you missed. On a current imported receipt, **Save and mark complete** [records your selections together](docs/receipts.md#record-verified-findings). Failed or timed-out checks stay open. The built-in example stops at preview.

[Try the offline review](docs/share/review.md) · [Follow a three-file example](docs/share/README.md#demo-files) · [Watch the board walkthrough](docs/share/demo.gif)

## Decide what can run together

In the [online example](https://dominciyue.github.io/codex-flow/demo/?limit=6&shared=1&task=plan-test), two tests write the same file. Separate their paths and the schedule shrinks from five waves to four. Choose **Download plan** and run `codex-flow brief --batch --plan flow-demo.json` in the download folder to reproduce the first wave.

On the local board, open **Plan editor → Schedule preview** to change dependencies and compare parallel limits. **Save as new plan** keeps the original history. **Export schedule** creates a [printable offline schedule](https://dominciyue.github.io/codex-flow/schedule.en.html). Check task IDs and titles before sharing. [Compare limits in the CLI](docs/capacity.md) · [View the dependency graph](docs/images/graph.png)

## Pick up where you left off

Open a project with recorded progress to see [the last activity and a shortcut back to work](docs/images/resume.png). **Continue** opens a running task. **Next up** opens a task in the suggested batch. When the last task is done, **View handoff** takes you to the report.

- **Changed progress in a terminal?** Return to the tab and choose **Refresh status** when prompted. Your editor draft stays in place.
- **Switched projects or restarted the server?** Cancel the discard prompt and choose **Download draft** to keep your plan, even with unfinished JSON. Copy any unsaved review notes before refreshing.
- **Reloaded while editing?** Choose **Resume draft** in the same tab. Recovery uses browser session storage tied to the running server and plan. Save a copy or export JSON before closing the tab or stopping the server.
- **Several copies?** Open the plan menu at the top of the board. Saved copies start with a dot (·). Select one and choose **Copy CLI command** to see its next batch from the project folder. [`codex-flow plans`](docs/plans.md) lists all saved plans and their progress.
- **Looking for a task?** Press **Ctrl+K** or **⌘K** on the board to jump to it.
- **Sharing results?** Choose **Handoff → Export HTML** for a [printable offline page](docs/images/handoff.png). Check notes and history before sending it. [Download a sample HTML file](https://github.com/dominciyue/codex-flow/releases/download/v1.22.0/handoff.en.html) or see [what the export contains](docs/html-report.md).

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

Already have a plan or saved progress? Follow the commands printed by `init` to [find the existing review](docs/plans.md) or start a separate one without losing any evidence.

[`next`](docs/next.md) suggests a batch or explains why work is waiting. `brief` prints instructions for the first suggested task. `brief --batch` prints every currently suggested brief, separated by a line containing `---`. Review each brief before sharing it. It may include upstream notes and evidence. Use a single task for `--pack`. These commands leave progress unchanged.

For three independent reviews of docs, code and tests, give each reviewer their part of `brief --batch`. Once the replies come back, record the findings you checked in one terminal session.

```sh
codex-flow record --handoff handoff.html
```

Enter your finding and evidence for each ready read-only task. Press Enter to skip one. At the preview, type a number to revise, `save` to confirm or Enter to cancel. Choose a new HTML filename each time and inspect the history before sharing. For a task already in progress, use `codex-flow finish ID --note "..." --evidence "..."`.

**Have a [dispatch receipt](docs/receipts.md#record-in-the-terminal)?** Run `codex-flow record .workbench/review-01.json --handoff handoff.html`. Type `?1` to see the first cited lines, write your finding and use `@1` to cite them. If a file you viewed changes before confirmation, the batch stays unsaved. You can [try two passes offline](docs/share/review.md#try-a-review-offline) with the sample receipt.

The summary waits for all three reviews. If a finding changes, `codex-flow reopen config --note "Entry point changed"` invalidates downstream results and keeps the event history. Stop running downstream tasks first.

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
- uses: dominciyue/codex-flow@v1.22.0
  with:
    plan: plans/review.json
```

The action validates the plan without a Codex account. It reports task, wave and conflict counts. See the [full workflow](docs/github-action.md) for comparing commits and failing a check on changes outside the approved scope.

## How plans and data work

- A plan describes dependencies and acceptance criteria in [UTF-8 JSON](docs/plan-format.md). Two readers can share a file. A writer waits for overlapping readers or writers. The scheduler prioritizes longer dependency chains. It does not predict elapsed time.
- Commands look for `.workbench/plan.json` in the selected project. Without one, the demo is available for practice. A real dispatch cannot implicitly execute the demo. Use `--plan` to select a file and `--state` for a separate run.
- Progress is saved next to the plan in `*.state.json`. Demo state and dashboard copies live under `.workbench/` in the selected project. From another directory, repeat `--root DIR` on each command. Explicit input and output paths remain relative to your working directory. Add `.workbench/` to your project's ignore rules if progress is private.
- The dashboard listens on `127.0.0.1`. Use it on a trusted machine. Usage and experiment panels start with synthetic samples. Only logs passed with `serve --log FILE` are summarized. Counts are estimates. The workbench does not query account balances.
- Check filenames, excerpts and notes before sharing. Redaction filters can miss secrets. A nonempty evidence field never proves a claim by itself.

## Explore and contribute

[Website deployment](docs/deployment.md) · [Share cards and walkthroughs](docs/share/README.md)

See the [four-task review](examples/review.en.json), [JSON Schema](schema/plan.schema.json), [field guide sources](library/SOURCES.md) and [verification checklist](VERIFICATION.md). Run `python -m unittest discover -v` from a checkout with Git installed. See [contributing](CONTRIBUTING.md) for packaging and development checks and [security](SECURITY.md) for private reporting.

Codex Flow is an independent community project. It is not affiliated with OpenAI. Released under the [MIT License](LICENSE).
