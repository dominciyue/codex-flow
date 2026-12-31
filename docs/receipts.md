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
2. At the finding or evidence prompt, type `?1` to inspect the first citation under `--root`. The prompt returns after each lookup. Write your finding, then type `@1` to cite those lines or enter your own evidence. Leave either field blank to skip. Viewing lines never fills in a finding.
3. Check the preview. Type a row number to replace that entry or clear it with Enter. Type `save` to mark the selected tasks complete together. Enter at confirmation cancels the batch.

Add `--triage` to assess one issue alongside each note. Choose **1** for confirming evidence, **2** for uncertainty or **3** for a counterexample. Press Enter at that prompt for a summary only. Pick the impact if true and give the issue a title, or press Enter to use the summary. The terminal uses the one evidence entry from this review. Matching titles merge across tasks. Check the suggestion and any decision that will expire before typing `save`. Without the flag the original prompts are unchanged.

**One claim, two replies.** Suppose the first review says a retry charged twice. Another reviewer finds only one charge. At the second **issue title** prompt, type the displayed `@1` to reuse the first draft’s title. If you saved it on an earlier pass as F3, use `@F3`. Only the title is copied. You still supply each source’s evidence, impact and assessment. The preview should show both sources under **Verify first**.

The title prompt lists up to six choices. Type `@?` to see all of them, or `@@1` for a literal title of `@1`. The **evidence** prompt still uses `@1` for the first citation. After saving, run the printed `codex-flow findings` command in the same working directory. It keeps your project, plan and state selection and shows just those issues.

**Decide in the preview.** At the confirmation prompt, type a displayed issue ID such as `F5` to choose a decision for the merged evidence. For example, enter `3` for **Verify first**, then give a reason such as “Check whether the requests share one payment ID.” Re-enter `F5` to revise the decision or choose `0` to remove its draft. Revising a review row clears all draft decisions because the same ID could now refer to different evidence.

Type `save` once to commit the reviews and your explicit decisions together. With `--handoff`, the first HTML file includes those reasons. An issue left undecided keeps its suggestion. A new source still retires the old decision. Pressing Enter at the batch confirmation cancels everything.

Only an explicit `?` lookup reads source. Choose a trusted project root. The preview accepts individual files on the task’s read list, including explicitly cited JSONL files. It skips links, hidden paths, common credential names and binary data. Use your editor for files larger than 1 MB, non-UTF-8 text or excerpts over 80 lines or 12,000 characters. Terminal output may contain sensitive text. An unavailable suggestion cannot be selected with `@` after a failed lookup. You can still enter your own evidence.

Before saving, the terminal rechecks the plan, receipt and contents of files previewed for the entries you kept. A changed or missing file stops the batch. Replacing an entry starts a fresh check for that task. These comparisons cover the time between preview and the final read. They cannot detect changes since dispatch or later edits. Source excerpts and file hashes stay out of history. Progress is compared under the write lock. For work you already started, use `finish`. For write tasks, use `start` and `finish`.

To export the exact revision you save, add `--handoff handoff.html`. Choose a new `.html` filename in an existing directory without links or `..`. Cancelling writes nothing. If export fails **after** the review was saved, keep the progress and run the printed `report` command with a new filename. Its `--revision` check stops the export if progress has moved on. Check the current decisions before exporting a newer revision. Review [prior evidence](html-report.md) before sharing.

The command exits with 0 after saving, 1 for cancellation, end of input or no eligible findings, and 2 on invalid input or a failed write. Keep your notes until the save succeeds. The [three-file replay](review-case.md) compares the resulting events with individual commands.

## 在终端登记

使用 `codex-flow record --triage --lang zh`，每项复核可以顺便登记一个问题。填写证据后，输入 1 表示证据确认问题，2 表示待证实，3 表示反驳，直接回车只保存复核记录。接着选影响程度，输入标题或回车沿用总结。同名问题将合并。先查看处理建议及可能失效的旧决定，再确认保存。

**同一问题，两份回答。** 第一份说重试导致重复扣款，第二份却只查到一笔。在第二份的**问题标题**栏输入列表中的 `@1`，沿用第一份草稿的标题。如果上次已经保存为 F3，则输入 `@F3`。每条来源的证据、影响和判断仍要独立填写。预览时，两条相反的证据会归入同一问题，建议「继续验证」。

标题栏最多先列六项，输入 `@?` 查看全部。要把 `@1` 当作标题原文，请输入 `@@1`。**证据**栏里的 `@1` 仍表示第一条引用。保存后，在当前目录直接运行提示中的 `codex-flow findings` 命令。命令保留所选项目、计划和进度，只显示本次涉及的问题。

**在预览里做决定。** 到最后的确认提示时，输入实际显示的问题编号，例如 `F5`。选 `3` 表示「继续验证」，再填写理由，例如「核对两次请求是否对应同一笔扣款」。再次输入 `F5` 可以改判，选 `0` 可清除这条决定草稿。重填任何复核条目会清除本批决定草稿，避免编号相同却引用了不同证据。

输入「保存」即可一次写入复核、证据判断和你填写的决定。加上 `--handoff` 后，首份交接页就包含这些理由。未做决定的问题只显示建议。新增来源仍会使原决定失效。在整批确认时直接回车会取消全部改动。

手动分发后运行 `codex-flow record --lang zh`，已有回执则运行 `codex-flow record .workbench/review-01.json --lang zh`。请沿用原来的计划、项目目录和进度参数。核对显示的文件与验收条件，逐项输入自己的结论和一行证据，留空跳过。超时、错误和写入任务不会被批量验收。预览时输入序号可重填，输入「保存」统一确认，直接回车取消。

在结论或证据栏输入 `?1` 查看第一条引用对应的本地原文。核实后，在证据栏输入 `@1` 选用该行号，或手填测试结果。预览失败后不能用编号添加该引用。只有主动查询才会读取 `--root` 下任务明确列出的文件。请选择可信目录，注意终端可能显示敏感内容。

预览支持不超过 1 MB 的 UTF-8 文本，单次最多 80 行、12,000 个字符。明确引用的 JSONL 也可查看。链接、隐藏路径、常见敏感文件和二进制文件会跳过。保存前会复查计划、回执、进度，以及本批保留条目中预览过的文件。文件改变或消失时整批停止。重填条目会重新开始该项检查。原文片段和文件摘要不会写入进度。这项检查仅覆盖从预览到保存前复读的时间段。已开始的任务请用 `finish`。

加上 `--handoff handoff.html` 可直接导出本次保存的版本。请在已有目录使用新的 `.html` 文件名，路径不要含链接或 `..`。成功退出码为 0，取消、输入结束或没有可登记项为 1，输入无效或写入失败为 2。如果审查已保存但导出失败，使用提示中的 `report` 命令并换用新文件名即可。命令中的 `--revision` 会检查进度版本。如版本已变，导出将停止，请先核对最新决定。分享前检查历史证据。

## Resume a partial review

Save the findings you have checked. Reopen the original receipt with `record FILE` or import it on the board. Either interface skips saved answers. A timeout stays open. You can switch between interfaces as long as they use the same plan and state.

Since 1.13, a receipt-backed finish stores a SHA-256 fingerprint of the parsed receipt in local history. JSON indentation and object key order can change. Results, their order and all receipt fields must match. Every intervening task transition must belong to a start and finish pair for this receipt, and every remaining answer must still be in the suggested batch. You can [assess findings and record decisions](findings.md) between saves. A manual task change, a reopen or an older save without a fingerprint leaves the earlier receipt read-only. Check the current files again before recording any finding manually.

The receipt fingerprint lets the tool compare inputs. It cannot authenticate the agent or detect source edits. Suggestions show up to six literal `path:line` or `path:start-end` references matching individual entries in the task’s read list. You decide whether the lines support the answer.

**分次复核**　保存一部分后，在终端或看板用同一计划和进度重新打开原回执，即可跳过已登记项。自 1.13 起，工具会在对应的完成事件中记录回执内容指纹。回执字段和结果顺序必须一致，期间的进度变化只能来自这份回执，余下有回答的任务也必须仍在建议批次内。中途手动更改进度、重开任务或遇到没有指纹的旧记录，原回执都只能查看。指纹无法证明回答来源，也无法检测源码变化。

分次验收之间可以[登记发现、记录决定](findings.md#中文指南)。这两种操作只改变判断，不改变任务进度。

## Review in the dashboard

Open the original plan, choose **Review**, then drop the JSON receipt onto the page or select **Choose JSON file**. On the default demo, **Try an example** loads [three synthetic results](share/review.md). The ZIP from [Wave briefs](bundle.md) contains instructions for people. Only a saved dispatch receipt can be loaded here.

Select an answer or error to inspect its acceptance criteria. **View on board** takes you to that task. When recording a blocker or completing a task individually, expand the returned text for reference.

The browser sends the original bytes to the local server for validation. The board keeps one receipt in memory. **Clear**, a page reload, a plan switch or a server restart followed by refresh removes it from the board. The original file stays on disk. The board does not put answers in browser storage or copy them into task history. A changed revision outside the same review displays a warning. Verify even matching results independently.

## Record verified findings

1. Open **Check cited lines** on an **Answered** result. Choose a file or drop it on the citation row to read the range locally in your tab. Only the filename can be matched. Check the directory and version yourself, and reselect after edits. The browser never sends this preview to the server. Click the reference to add it to your evidence or enter a test result. Write your own summary.
2. Select **Next answer** or choose another task. Drafts stay in this tab across views and languages until you reload. For a partial draft, select **Add summary** or **Add evidence** to jump to the missing field. Leave both fields empty to skip an answer.
3. Optionally select **Track an issue with this review** and choose the evidence, impact and assessment. Select **Preview findings** to check task IDs, notes, evidence and merged suggestions. Select an omitted answer’s ID to review it before saving. **Back to editing** changes nothing. The built-in practice example stops here.
4. Optionally choose a decision for each merged issue and give a reason. Leaving the preview clears these decisions and keeps the underlying review drafts. The save button shows how many decisions will be recorded.
5. Save to record the selected tasks and decisions together. Select **Open in handoff** next to a related issue to check its sources. You can also continue with the next answer or **Export HTML**. Unselected tasks, errors and timeouts retain their previous status.

Saving records a start and finish event for each selected task. Their timestamps indicate when the review was recorded. No agent runs. The server checks the original receipt, plan fingerprint and revision again and writes the state once. A validation error, competing write or failed file replacement leaves the batch unapplied. If progress changed, refresh the board and recheck your findings.

## 批量验收

1. 在本地看板打开「结果复核」，导入派发时保存的原始 JSON。导入只供查看，不改变进度。点「试用示例」可以演练到预览这一步。
2. 展开「核对引用行」，选择文件或拖到对应的引用行上，即可在当前标签页查看原文，不会将片段发往服务器。浏览器只能匹配文件名，请自行核对目录和版本，文件改变后需重新选择。点击行号才会添加证据。写下自己的结论，点「下一份回答」继续。暂不验收的任务请将两栏都留空。
3. 如果需要跟进，勾选「同时登记一个问题」。选用已有标题或填写新标题，再选证据、影响程度和证据判断。点「预览验收记录」，检查即将保存的任务、总结、证据和合并后的建议。点未纳入验收的任务 ID 可回到对应回答。
4. 可为每个合并后的问题选择处理方式并填写理由。默认「暂不决定」。退出预览会清除决定草稿，保留复核内容。保存按钮会显示将写入的决定数量。
5. 确认保存后，在相关问题旁点「在交接中查看」，直接核对该问题的所有来源。也可以继续复核下一份回答，或直接「导出 HTML」。失败、超时和留空的任务维持原状。

切换任务、页面或语言时，草稿保留在当前标签页内存中。重新加载网页会清除草稿，可以重新导入原回执继续。保存会重新校验原始回执、计划和进度版本，每项留下开始与完成两条事件，时间表示登记时间。所有记录一次写入，校验失败或出现并发写入冲突时整批不生效。

## Filter results and share a summary

For a receipt containing tasks `map` and `sample`, you can display Simplified Chinese headings or inspect just the execution details.

```sh
codex-flow review .workbench/review-01.json --task sample --task map --lang zh
codex-flow review .workbench/review-01.json --task map --summary
codex-flow review .workbench/review-01.json --summary --json
```

Repeat `--task` once per ID. Review validates the entire receipt before filtering, keeps the original dispatch order and rejects duplicate IDs or IDs absent from the receipt. Omit `--task` to include every result. `--lang` changes the Markdown labels and warnings. English is the default. Answers, errors and JSON values stay in their original language.

Use `--summary` to omit the plan fingerprint, answers and error messages from both formats. Summary JSON contains `version`, `revision`, `stale` and `results`. Each result contains only `id`, `status` and `seconds`. When history matches, both JSON views also include `recorded` with the already recorded IDs in the selection. In that case `stale` remains true because revisions differ. Check whether IDs reveal sensitive information before sharing. Keep the original receipt for future reviews.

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
