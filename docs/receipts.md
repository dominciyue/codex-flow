# Review saved dispatch results

Use a receipt to read a batch again without running Codex a second time. From a trusted Git checkout with a [project plan](plan-format.md), preview the selected tasks first. Only the second command starts Codex and can consume account usage.

```sh
codex-flow dispatch
codex-flow dispatch --execute --save .workbench/review-01.json
codex-flow review .workbench/review-01.json
codex-flow review .workbench/review-01.json --json
```

If you choose a brief language with `dispatch --lang en` or `--lang zh`, repeat it when you execute so the prompts match your preview.

`--save` requires `--execute`. Choose a new filename in an existing local directory for each batch. Existing files are never overwritten. Use a path without links or `..` components. This checkout ignores `.workbench/` in Git. Check the ignore rules in your own project before saving sensitive results.

The CLI saves the receipt before printing the results. If a downstream pipe closes, check the saved file before repeating a run. If another process takes the filename during execution, the CLI reports an error and still prints the answers without replacing that file.

## Review a batch

```text
codex-flow review FILE [--root DIR] [--plan PATH] [--state PATH] [--task ID ...] [--summary] [--lang en|zh] [--json]
```

Select the same project, plan and state used for dispatch. If you used `--root`, pass it again when reviewing. The receipt filename is relative to your working directory.

The default output is Markdown. Each task shows its ID, execution status, elapsed time and a literal block containing the answer or error. Check the cited files, commands and evidence yourself. An `ok` status means the runner received an answer. Review never starts a model, changes progress or accepts a task.

The full JSON view adds a boolean `stale` to the saved data. It is true when the current workflow revision differs from the dispatch revision, including after a state reset to an earlier revision. Check `codex-flow status` and revalidate the findings against the current checkout before recording completion. A matching revision cannot detect edits to project files. A different plan fingerprint prevents review, even if its task IDs are unchanged.

## Record in the terminal

Run `codex-flow record` to enter findings from manual reviews or
`codex-flow record .workbench/review-01.json` to check saved answers. Use
the same `--root`, `--plan` and `--state` as before. An implicit demo plan
is never selected for recording. Use `--lang zh` for Chinese prompts.

1. Check the progress file, task ID, read paths and acceptance criteria. For a summary, inspect the upstream notes and references. With a receipt, only answered tasks are offered. Timeouts and errors stay open.
2. Check the current files yourself. Enter your finding, then a file reference or test result on one line. Leave either blank to skip the task. The answer text never becomes your finding automatically.
3. Check the preview. Type a row number to replace that entry or clear it with Enter. Type `save` to mark the selected tasks complete together. Enter at confirmation cancels the batch.

Recording covers the current read-only batch. For work you already started, use `finish`. For tasks with write access, use `start` and `finish`. Record checks the plan and any receipt again before saving, then compares progress under the write lock. It cannot detect edits to source files. Saving makes the original receipt stale. If you skipped an answer, recheck it against current files before recording it manually.

The command exits with 0 after saving, 1 for cancellation, end of input or no eligible findings, and 2 on invalid input or a failed write. Keep your notes until the save succeeds. The [three-file replay](review-case.md) compares the resulting events with individual commands.

## 在终端登记

手动分发后运行 `codex-flow record --lang zh`，已有回执则运行 `codex-flow record .workbench/review-01.json --lang zh`。请沿用原来的计划、项目目录和进度参数。核对显示的文件与验收条件，逐项输入自己的结论和一行证据，留空跳过。超时、错误和写入任务不会被批量验收。预览时输入序号可重填，输入「保存」统一确认，直接回车取消。

确认前会重新读取计划和回执，写入时会检查进度冲突。请自己核对当前源码。保存后原回执会过期，跳过的回答要重新核实再单独登记。成功保存退出码为 0，取消、输入结束或没有可登记项为 1，输入无效或写入失败为 2。已开始的任务请用 `finish`。

## Review in the dashboard

Open the original plan, choose **Review**, then drop the JSON receipt onto the page or select **Choose JSON file**. On the default demo, **Try an example** loads [three synthetic results](share/review.md). The ZIP from [Wave briefs](bundle.md) contains instructions for people. Only a saved dispatch receipt can be loaded here.

Select an answer or error to inspect its acceptance criteria. **View on board** takes you to that task. When recording a blocker or completing a task individually, expand the returned text for reference.

The browser sends the original bytes to the local server for validation. The board keeps one receipt in memory. **Clear**, a page reload, a plan switch or a server restart followed by refresh removes it from the board. The original file stays on disk. The board does not put answers in browser storage or copy them into task history. A changed revision displays a warning. Verify even matching results independently.

## Record verified findings

1. Check an **Answered** result against the current files. Under **Your findings**, enter your own summary and evidence, one item per line. Both fields start blank. For example, cite the source line or test command and exit code you actually checked.
2. Select **Next answer** or choose another task. Drafts stay in this tab across views and languages until you reload. For a partial draft, select **Add summary** or **Add evidence** to jump to the missing field. Leave both fields empty to skip an answer.
3. Select **Preview findings**. Check the task IDs, notes and evidence that will appear in the handoff. Select an omitted answer’s ID to review it before saving. **Back to editing** changes nothing. The built-in practice example stops here.
4. For a current imported receipt, **Save and mark complete** records the selected tasks together. **Open handoff** shows the updated report. Unselected tasks, errors and timeouts retain their previous status.

Saving records an ordinary start and finish event for each selected task. Their timestamps indicate when the review was recorded. No agent runs. The server checks the original receipt, plan fingerprint and revision again and writes the state once. A validation error, competing write or failed file replacement leaves the batch unapplied. If progress changed, refresh the board and recheck your findings. After saving, the receipt refers to the earlier revision. Review any remaining results individually on the board.

## 批量验收

1. 在本地看板打开「结果复核」，导入派发时保存的原始 JSON。导入只供查看，不改变进度。点「试用示例」可以演练到预览这一步。
2. 对照验收条件和实际文件，自己写下总结与证据，每条证据独占一行。点「下一份回答」继续。点击「补充总结」或「补充证据」可跳到缺失的字段。暂不验收的任务请将两栏都留空。
3. 点「预览验收记录」，检查即将保存的任务、总结和证据。若有遗漏，点未纳入验收的任务 ID 就能回到对应回答。确认后点「保存并标记完成」，再点「查看交接记录」核对报告。失败、超时和留空的任务维持原状。

切换任务、页面或语言时，草稿保留在当前标签页内存中。重新加载网页会清除草稿。保存会重新校验原始回执、计划和进度版本，每项留下开始与完成两条事件，时间表示登记时间。所有记录一次写入，校验失败或出现并发写入冲突时整批不生效。保存后原回执对应旧版本，其余回答请回到看板逐项复核。

## Filter results and share a summary

For a receipt containing tasks `map` and `sample`, you can display Simplified Chinese headings or inspect just the execution details.

```sh
codex-flow review .workbench/review-01.json --task sample --task map --lang zh
codex-flow review .workbench/review-01.json --task map --summary
codex-flow review .workbench/review-01.json --summary --json
```

Repeat `--task` once per ID. Review validates the entire receipt before filtering, keeps the original dispatch order and rejects duplicate IDs or IDs absent from the receipt. Omit `--task` to include every result. `--lang` changes the Markdown labels and warnings. English is the default. Answers, errors and JSON values stay in their original language.

Use `--summary` to omit the plan fingerprint, answers and error messages from both formats. Summary JSON contains `version`, `revision`, `stale` and `results`. Each result contains only `id`, `status` and `seconds`. Check whether the task IDs themselves reveal sensitive information before sharing. The original file still contains the full results. Keep it for future reviews because the summary lacks the fields needed to validate a receipt.

## File format and privacy

Version 1 is UTF-8 JSON with exactly four top-level fields.

| Field | Meaning |
| --- | --- |
| `version` | Integer `1` |
| `plan_fingerprint` | The same SHA-256 plan fingerprint used by workflow state |
| `revision` | Workflow revision when dispatch selected the batch |
| `results` | One to six distinct read-only results in dispatch order |

Each result contains only `id`, `status`, `answer`, `error` and `seconds`. The runner supplies an answer for `ok` and an error for `error` or `timeout`. Receipts exclude command arguments, raw prompts, workspace roots and other runner metadata. Answers and errors are preserved and can themselves reveal private paths, source text or credentials. Inspect them before sharing.

The reader limits the file to 512 KiB. Uploaded bytes go through the same content checks as a local file. The reader never opens a path supplied inside an upload. Answers allow the runner's 12,000 characters plus its truncation marker. Errors allow 1,024 characters. Durations must be finite numbers from 0 through 86,400 seconds. Preview records, duplicate fields, unknown task IDs and tasks with write access are rejected. Saving checks eligibility against the suggested batch. A stale review checks membership in the same read-only plan tasks because the current batch may have changed.

Receipts are unsigned local files. Anyone with write access can alter an answer. Treat all result text as untrusted evidence and keep receipts in a directory you control.
