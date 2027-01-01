# Changelog

## Unreleased

- Include changed HTML and HTM pages in `brief --changed` and `init --changed`. [Check the selected paths](playbooks/changes.md) for custom exports. Common handoff and report names are skipped.
- [Share a first review](https://dominciyue.github.io/codex-flow/#trial) from the website. The feedback summary distinguishes practice from project reviews and asks what you checked or where you stopped. Preview the text locally before deciding whether to post it.

## 1.22.0

- Turn a **Verify first** finding into a [read-only recheck brief](docs/findings.md#recheck-one-finding). Open it from the handoff or run `codex-flow findings F3 --brief` with a current ID. After triage, the terminal suggests a command pinned to the saved revision.
- [Try the real path regression](https://dominciyue.github.io/codex-flow/#case). Choose whether to keep the restriction or ask for another check, then reopen the review and compare the remaining evidence.

## 1.21.0

- [Decide during review](docs/findings.md). In the board preview or at the `record --triage` prompt, choose a decision for a merged issue and give a reason. Save once to include it in the first handoff. Leaving it undecided preserves the existing workflow.
- If progress changes in another window, the preview becomes read-only so you can copy your reasons. After an HTML export failure, the suggested `report --revision` command checks the saved revision before retrying.
- Changed-file reviews now cover stylesheets and JSON files such as translations. [Check the selected paths](playbooks/changes.md) before sharing a brief.
- Commands printed by `plans` and `record` keep the selected project, plan and language. Recording also preserves custom progress paths and guards the suggested assessment against stale revisions.
- Use the same `--lang` option when reopening work or checking progress to read why tasks are waiting.
- Initialization refuses to reuse orphaned progress. [Find a saved review or start a new one](docs/plans.md) without overwriting previous evidence.

## 1.20.0

- [Follow a single issue across replies](docs/receipts.md#record-in-the-terminal). In `record --triage`, pick another draft’s title with `@1` or a saved title with `@F3`. Assess each source separately. The save confirmation prints a command for just the issues you touched.
- On the local board, reuse a title and open its evidence directly from the saved receipt. Switching the claim or citation resets the assessment to **Uncertain**. Returning to Review preserves unfinished answers in the same tab.
- Use `codex-flow finding TASK --issue F3` with an impact and assessment to add a source. Inspect selected issues with `codex-flow findings F3 F8`. An inactive ID prevents a partial result. Existing state files need no migration.

## 1.19.0

- [Assess an issue as you review a reply](docs/findings.md). Preview matching claims together, compare counterexamples and see which prior decisions would expire. Save selected reviews and assessments in a single write.
- Run `codex-flow record --triage` with manual replies or a receipt. Add `--handoff review.html` to export that revision. Summary-only reviews and the existing `record` prompts still work.
- [Install from a direct skill folder](docs/skill.md#install-with-the-skills-cli) with the optional skills CLI. This avoids scanning similarly named documentation on Windows.

## 1.18.0

- [Get the standalone skill](https://dominciyue.github.io/codex-flow/#install) and copy a first review prompt. The ZIP includes the MIT notice. Skill checks accept Windows and Unix line endings without rewriting an existing installation.
- [Replay a real Click change](docs/click-review.md). Three review briefs cover six files and explain why splitting a long word would break the documented behavior.
- [Share a first review](https://dominciyue.github.io/codex-flow/#trial) in English or Chinese. Preview and copy a short summary locally. Publishing it to the discussion is a separate, optional step.

## 1.17.0

- [Ask Codex Flow inside your agent](docs/skill.md). The portable skill checks the diff against tests and documented behavior, then reports what to fix or verify.
- Run `codex-flow skill install` and `codex-flow skill check`. Add `--project .` for project scope. Existing edits are never replaced. The standalone ZIP works with host Git tools without a Python installation.
- Use `brief --changed --json` for read-only review prompts and explicit path counts without touching saved progress.

## 1.16.0

- [Decide which findings warrant a change](docs/findings.md). Attach multiple issues to a completed review, combine matching titles across sources and see the evidence behind each suggestion.
- Use **Handoff → Add finding**, or run `codex-flow finding`, `findings` and `decide`. Record a reason to override a suggestion. Conflicting or incomplete evidence goes to verification by default.
- Markdown, offline HTML and the read-only MCP handoff include the prioritized list and decision history. A source change or reopen retires the affected decision. Older progress files load directly. After recording new findings or decisions, use 1.16 or later for that state file.
- Run `codex-flow findings --example` or [try the browser case](https://dominciyue.github.io/codex-flow/#case) to see a no-change decision expire.

## 1.15.0

- [Review a real fix](https://dominciyue.github.io/codex-flow/#case) from the homepage or a fresh local board. Compare three checks, catch an overbroad claim and download a practice handoff without creating a project or calling a model.
- Reopen the implementation to see two approvals expire. Download the updated handoff and compare the evidence offline.
- The [local replay](docs/review-case.md) checks the cited source ranges and compares both practice outcomes with the CLI on a reconstructed three-file change.

## 1.14.0

- Type `?1` in `codex-flow record FILE` to read cited lines before writing your finding. Use `@1` to cite them. Changes to files inspected for retained findings stop the save. [Try it with the sample receipt](docs/share/review.md).
- Choose a local file in **Review** to inspect cited lines in your browser. The file stays in the tab. You decide which references to add.
- Open the [case study](https://dominciyue.github.io/codex-flow/#case) at the exact lines reviewed. Copy a reproducible example from the planner to include in feedback.

## 1.13.0

- Save one checked answer and resume the rest from the same receipt in the terminal or on the board. Unrelated progress, a reopened task or a changed answer prevents reuse.
- Select a citation you checked from the task’s declared files with `@1` or the board’s citation picker. You still supply the finding and confirm each batch.
- Export an offline handoff from the saved review with `codex-flow record FILE --handoff handoff.html` or **Export HTML** on the review page. [Try a two-pass review](docs/share/review.md#try-a-review-offline) without running a model.

## 1.12.0

- Run `codex-flow record` to check a read-only batch in one terminal session. Pass a saved receipt to review answers alongside the task criteria. Skip unfinished work, revise entries and confirm one atomic save.
- Compare each completed finding with its acceptance criteria and evidence in Markdown and offline HTML. When reviewing a summary in the terminal, see the upstream findings it depends on.
- [Replay a real three-file fix](docs/review-case.md) and compare the individual and batch histories. [Reopen the implementation review](https://dominciyue.github.io/codex-flow/#case) to see which approvals expire.

## 1.11.0

- Run `codex-flow brief --changed` in a trusted Git root to print read-only briefs for current edits. No plan, source excerpts or model calls are needed. Check the coverage count when a changed path is missing or excluded.
- Preview the same scope with `codex-flow init --changed --preview`. Omit `--preview` to keep a plan for the board, including a final synthesis when several reviewers are involved.
- When saved copies share a title, the plan menu shows the beginning of each copy's key. Match it to `codex-flow plans` or choose **Copy CLI command** to resume the selected copy.
- A leading `..` in `--root` now works from a subdirectory or an extracted ZIP. Preview, initialization, the plan menu and `plans` all use the same project.
- Check the acceptance criteria while recording a single task's evidence. The confirmation button now says when saving marks the task complete.

## 1.10.1

- Compare all six parallel limits with one dependency graph and one file conflict check. Large conflict lists now expand by task. Changing the limit keeps the inspected task open.
- Switch between form and JSON while a copy saves without submitting it twice. A damaged import leaves the draft intact. A failed write leaves no partial plan.
- Checking progress and exporting a brief or handoff now read only the selected plan. Markdown points to earlier evidence in the HTML history when a completed task reopens.

## 1.10.0

- Select a task in **Wave briefs** and copy just its instructions. Preview and ZIP export use the same scheduling rules. Returning to a changed board pauses sharing until you refresh. Overlapping write scopes now include equivalent Unicode spellings.
- Jump straight to a missing summary or piece of evidence. [Preview findings](docs/receipts.md#record-verified-findings) lists the answers you left out, so you can check them before committing a batch. Review saves validate the whole set together and avoid copying long histories once per task.
- See which previous completions were superseded when a task reopened. The board, Markdown and HTML handoffs distinguish historical decisions from current evidence. Retrying a blocked task keeps the original objective visible.
- Recover from an expired setup preview in place. When a different workspace reuses a local address, back up unsaved plan text before refreshing. A late response can no longer silently switch the target of an open review.
- Use the same [`--root`](docs/next.md) across project commands and `--lang en|zh` with `brief` and `dispatch`. Saved dashboard copies follow the selected root even with a custom plan. On Windows, drop a project folder onto `Start.cmd` in the extracted ZIP.
- [Dispatch](playbooks/dispatch.md) explains which tasks need manual assignment, checks the same Git marker as `doctor` and saves receipts before printing results. The local workflow still works without an account or runtime dependencies.

## 1.9.0

- Review several agents’ replies together in the [local dashboard](docs/receipts.md#record-verified-findings). Write your own summary and evidence per task, preview the set and confirm once to update the handoff.
- The server validates the original receipt again, checks the current plan and progress, and writes the entire selection atomically. Failed, timed-out, stale and unselected results never advance through this action.
- Try the [practice review](docs/share/review.md) without a model call. The built-in example stops at preview. Import, inspection and CLI review remain read-only.

## 1.8.0

- [Plan a review on the homepage](https://dominciyue.github.io/codex-flow/#workflow). The inline and expanded planners now share one timeline, task inspector and set of sample plans. Both preserve the selected task, file conflict and agent limit across languages.
- Copy one agent's brief or the whole first wave, including file boundaries and acceptance criteria. Download the same plan and run `codex-flow brief --batch --plan flow-demo.json` to reproduce the first wave locally.
- Use `codex-flow brief --batch` on a project to print only the tasks suggested by its current progress. It does not start agents, update progress or include source excerpts. Existing `brief` and `brief ID --pack` workflows are unchanged.

## 1.7.0

- Explore the [new website](https://dominciyue.github.io/codex-flow/) in English and Chinese, try example review briefs and toggle conflicting writes. The [full planner](https://dominciyue.github.io/codex-flow/demo/) has its own page. Previous links with a selected task, limit or file conflict still work.
- Export any valid editor draft as an [offline schedule](docs/capacity.md#share-an-offline-schedule). Use `capacity --out schedule.html` in a terminal. Compare limits with the keyboard and print the selected schedule. The file omits state, evidence and path lists.
- Build and [publish the static site](docs/deployment.md) with a dry run and an explicit push to the existing Pages branch. The Python package retains its zero-dependency runtime.

## 1.6.0

- Compare static schedules for one to six parallel tasks with [`codex-flow capacity`](docs/capacity.md). See peak batch sizes, the longest dependency chain and file conflicts. Add `--json` for the tasks in every wave.
- Choose a limit in the editor's schedule preview to update a draft. The saved plan and recorded evidence remain untouched until you explicitly save a new copy.
- [Explore an eight-task release review](https://dominciyue.github.io/codex-flow/demo/) in English or Chinese. Turn a file conflict on and off, inspect a task, then download the example plan or share a link. The demo uses the same Python scheduler as the CLI.
- Existing commands, including `compare FILE` for paired experiments, remain compatible. No plan or state migration is required.

## 1.5.0

- Export the scheduled batch as a [ZIP of individual briefs](docs/bundle.md) from the board or with `codex-flow bundle --out tasks.zip`. Repeat `--task ID` to select a subset for manual assignment.
- Open **Review** to compare a local dispatch receipt with the plan, inspect errors and timeouts, then return to the matching board task. The completion form can show the answer for reference while leaving the evidence decision to you.
- Try [three synthetic replies](docs/share/review.md) without signing in or running a model. Both languages use the same demo plan.
- Filter `review` by task, select Chinese headings with `--lang zh`, or use `--summary` to omit the fingerprint, answers and error text. Existing receipts, plans and state files remain compatible.

## 1.4.0

- Reopen a project to see the last recorded action and jump to active work, a blocker, the next task or the final handoff. Returning to a tab checks for progress made elsewhere and offers a refresh.
- Recover form edits and incomplete JSON after reloading the same tab. Recovery depends on session storage and the same running server. Use **Save as new plan** or export JSON for a durable copy.
- List the main plan and dashboard copies with [`codex-flow plans`](docs/plans.md). Each entry includes progress and the command to inspect its next batch.
- Export a [printable offline handoff](docs/html-report.md) from the dashboard or with `report --format html`. Choose English or Chinese with `--lang`. Markdown remains the default. Existing plans and progress files need no migration.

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
