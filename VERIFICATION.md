# Verifying a release

Use a clean checkout with Python 3.11 or later and Git. The application and the default test suite run without a Codex account. For the optional schema validator, formatting checks and package build, install the development dependencies in a virtual environment.

```sh
python -m pip install -e ".[dev]"
python -m unittest discover -v
ruff check .
ruff format --check .
node --check web/app.js
node --check web/plan-form.js
node --check web/quick.js
node --check web/resume.js
node --check web/review.js
node --check web/findings.js
python -m workbench findings --example
node --check site/demo.js
python scripts/build_site.py
node tests/browser_drafts.js
python experiments/benchmark.py
python -m build
python scripts/smoke_install.py
```

The build command creates a source distribution and builds the wheel from that distribution. If `dist/` contains multiple wheels, pass the intended wheel path to `scripts/smoke_install.py`. The script installs it in an empty temporary virtual environment with package indexes disabled. It runs in a different project directory and checks the console scripts, packaged templates, four labs, HTTP assets, state persistence and MCP results.

## Prepare the GitHub downloads

From a trusted checkout of the release commit, run `python scripts/build_release.py --out build/release`. Choose a new directory each time. The script prints the commit it archives and builds from tracked files at `HEAD`. Commit any changes you want to include first. The default build may download build tools. With `build` and the required version of `hatchling` already installed, add `--no-isolation` to use them offline.

The output contains the portable source ZIP, [standalone skill](docs/skill.md), source distribution, tested wheel, four examples in each language and `SHA256SUMS.txt`. The handoffs use the checked-in synthetic receipts and the commit timestamp. Check that `map` and `sample` have evidence and `sources` still needs review. The script never publishes files, creates tags or runs Codex.

## What to look for

| Area | Reproducible check |
|---|---|
| First run | `init --preview` must leave no project state. A second `init` must refuse to overwrite an existing plan. |
| Scheduling | Independent reads can run together. Overlapping writes and unmet dependencies prevent a start. `tests/test_capacity.py` compares the indexed conflict list with pairwise checks on shuffled graphs, compares all six schedules and verifies that the dependency graph is built once. |
| Evidence | Finish requires a summary and evidence. Reopening upstream work invalidates current downstream results while preserving event history. |
| Decisions | [Compare contrary evidence](docs/findings.md) and confirm that a reopened source removes its old decision from the active list. The release example declines a duplicate regression test, citing the existing assertion. |
| Local storage | Stale revisions and mismatched plan fingerprints are rejected. Simultaneous plan creation has a single winner. |
| Localization | Language changes preserve the demo's state. Translated notes share source URLs. Custom plans retain their original text. |
| Dispatch | Preview starts no subprocess. Tests simulate success, missing executables, empty answers and timeouts. They never spend model usage. |
| Git | Temporary repositories exercise staged, unstaged, renamed, untracked and deleted paths. |
| Interfaces | A real loopback HTTP server and a separate MCP stdio process exercise the request paths. |
| Usage | The synthetic sample totals 190 tokens. Cached and reasoning subtotals are already included. |
| Documentation | JSON examples, sample plans, template pairs and local README links are checked. |

## Browser checks

Run the dashboard checks together in a temporary workspace with Node.js, Playwright and Chrome. From a checkout, use the following commands if Playwright is not already installed. The browser tooling is only needed for development.

```sh
npm install --no-save --no-package-lock --ignore-scripts playwright@1.66.1
python scripts/check_browser.py --channel chrome
```

Omit `--channel chrome` to use a Playwright-managed Chromium installation. The runner starts two loopback servers on available ports. It saves two synthetic review records, reopens one task and checks the state on disk. It also tests the public site under its deployment path, including language switches, offline schedules and plan downloads. The project and system clipboard stay untouched. No Codex login or model call is needed.

The plan copy check imports a UTF-8 file, rejects damaged input and retries a failed save. It holds the server response while switching editor modes and changing the parallel limit. After reload the saved copy should contain the submitted limit, and the later edit should have stayed in the original tab until the test explicitly discarded it.

### Individual checks

Start `python -m workbench serve --port 0 --open` in a disposable checkout. Switch between English and Chinese, inspect a wave brief, validate a template, and try a narrow viewport. Record one task with evidence, refresh and check that the handoff contains it. Confirm that the console is free of runtime errors. Use only example data in screenshots.

With Playwright CLI available, open the fresh demo in a test session and run `playwright-cli run-code --filename=scripts/check_dashboard.js`. It checks the board at desktop and mobile widths, quick find, keyboard focus, form and JSON draft preservation, templates, guide search and the usage sample. It does not save progress.

The automated first-run flow uses a temporary [three-file project](docs/share/README.md#demo-files). It cancels a preview, retries a lost connection, opens a second preview in another tab, and creates a plan with a limit of two. It checks that the new project, demo and saved copy keep separate progress. For a manual check, record the README review and verify that `next` shows the remaining two independent tasks and `brief` selects the first.

With a ready task in the main plan and a saved copy available, run `playwright-cli run-code --filename=scripts/check_plan_switch.js` from a fresh board. It delays plan loads, a simulated status update and a brief. Check that the latest selection wins, new edits survive and a late brief leaves the editor open. The simulated update only reads plan data.

Use `playwright-cli run-code --filename=scripts/check_recovery.js` on the fresh board to exercise reload, language changes, discarding a draft and downloading incomplete JSON before switching workspaces. Test a running task, update its state in a terminal, then return to the board and refresh when prompted. The updated shortcut should open the next task and the editor should retain any new input.

Export HTML from the dashboard and from `codex-flow report --format html --lang en --out handoff.html` at the same revision and language. Compare the two files. Open the downloaded page offline to check progress, internal navigation, expanded history and print layout. The file can contain private notes and historical evidence.

On the default demo at revision zero, run `playwright-cli run-code --filename=scripts/check_review.js`. It checks the ZIP download, synthetic replies, per-task drafts, preview, timeout details, navigation and clearing the review at three viewport widths. It also switches languages and simulates late plan responses, a progress update and a server restart. A new revision should leave notes readable. Cancelling a workspace change should let you copy them before refreshing. Confirm that no task starts or completes. Compare a browser download with `codex-flow bundle --lang en --out tasks.zip` using the same language, current plan and revision.

To test a real save without a model, copy `examples/plan.json` and `examples/receipt.en.json` into an empty temporary folder. From that folder run `codex-flow serve --plan plan.json --port 0 --open`. Import the copied receipt, fill separate notes and evidence for `map` and `sample`, preview and cancel. There should be no state file. Confirm a second preview, check both results in Handoff and verify that `sources` remains open. The new `plan.state.json` should have revision 4 and contain only your notes and evidence. Reimport the original receipt to check the stale warning.

On the default demo, run `playwright-cli run-code --filename=scripts/check_capacity.js`. Check the six choices, form/JSON synchronization, conflicting writes and invalid drafts. A dense draft with 200 writers should show 19,900 conflicts in 200 expandable rows. Switching the limit should keep the inspected row open.

### Public demo

Run `python scripts/build_site.py` in the repository root, then serve the generated directory with `python -m http.server 8000 --bind 127.0.0.1 --directory build/site`. Open the English root in Playwright CLI and run `playwright-cli run-code --filename=scripts/check_home.js`. It checks mobile layouts, copying, language and theme switches, legacy URLs and offline schedules. Open `/demo/` and run `playwright-cli run-code --filename=scripts/check_site.js`. Download a plan and check it with `codex-flow capacity --plan flow-demo.json`.

To refresh the two link previews, run `playwright-cli run-code --filename=scripts/capture_cards.js` on the English root, inspect the images in `site/`, then rebuild. Only the generated files in a clean output directory belong on the Pages branch. The site uses tracked examples and needs no server-side application.

## Scope of the local release check

The release checks cover Python 3.11 through 3.14. Platform-specific tests may be skipped. [GitHub Actions](https://github.com/dominciyue/codex-flow/actions/workflows/ci.yml) records the results on Windows, Linux and macOS, including a test of the composite action and an isolated wheel install on each operating system.

For a fresh checkout, run `python -m workbench doctor` and `python -m workbench graph --plan examples/review.en.json --format markdown`. Check the generated Mermaid block in a diagram renderer. The graph should show two initial tasks, one verification task and one handoff, with three directed edges.

The [offline benchmark](experiments/benchmarks.md) counts schedule waves and source lines retained under a fixed character budget. These checks do not measure model quality, paid usage or wall-clock speedup.
