# Which findings need a change?

[中文指南](#中文指南) · [Try the browser example](https://dominciyue.github.io/codex-flow/#case)

Finishing a review records what you checked. A finding describes a specific problem. One review may raise several problems or none. The same problem may have several reviewers.

Run `codex-flow findings --example` to see a decision before and after a reopen. This uses a replayed test result and illustrative judgments. It leaves your workspace untouched.

![A sample order queue review with two proposed fixes, disputed evidence and a no-change decision](images/findings.en.png)

## On the board

When reviewing a receipt, select **Track an issue with this review** to attach one issue before saving. Pick a title from another draft or saved issue, or write your own. Choose a line of evidence and assess it. **Preview findings** shows the combined suggestion and warns if a previous decision will be retired. Back out to edit, or save the batch once. The practice example has no save button.

In the preview, **Leave undecided** keeps the suggestion. You can choose a decision and give a reason for each merged issue. Only a confirmed source enables **Fix now** or **Plan a fix**. Closing the preview clears the decision fields. Save to record all selected reviews and decisions in one write.

After saving, **Issues from this receipt** shows each related issue once. **Open in handoff** takes you to its sources and decision. Return to **Review** to continue an unfinished answer in the same tab. Changing the claim or citation resets the assessment to **Uncertain** so you can check it again.

![Preview with a test citation that refutes a missing-test claim](images/triage.en.png)

One real example is in the [sample handoff](https://github.com/dominciyue/codex-flow/releases/download/v1.21.0/handoff.en.html). A simulated reviewer spotted missing coverage in [one test file](../tests/test_planner.py#L49-L65). A check of the [wider suite](../tests/test_plan_format.py#L103) found the exact assertion elsewhere. The handoff explains why adding a duplicate test would do little good.

1. [Save a review](receipts.md#record-verified-findings) or finish a task with evidence. In **Review** or **Handoff**, choose **Add finding**.
2. Pick the completed review, one piece of evidence and a short issue title. Include the location when two symptoms look alike. Choose the impact if the claim is true, then assess whether the citation confirms or refutes it. Leave it uncertain if the check is incomplete.
3. Use **Assess source** to add another review of the same issue or correct a source. The board shows each source and its completion revision. A repeated title with different spacing joins the same group. Case and punctuation matter. The tool does no semantic matching.
4. Read the suggestion, then **Record decision** with your reason. **Revise decision** keeps the previous reason in history. Export a new handoff to share the result. A task can be complete while an issue still needs verification.

## How ranking works

| Current sources | Default suggestion |
| --- | --- |
| Both confirmed and refuted | Verify first · conflicting evidence |
| Any remaining uncertainty | Verify first · incomplete evidence |
| All refuted | No change |
| All confirmed, at least one high impact | Fix now |
| All confirmed, medium or low impact | Plan a fix |

A human decision overrides the suggestion. A fix requires at least one confirmed source, including when reviewers disagree. Explain how you resolved the discrepancy. If no source confirms the issue, you can keep investigating or decline the change. Only **Fix now** and **Plan a fix** enter the fix list. Each group sorts by highest reported impact, then the order the issue was first recorded.

These rules use your assessments. No agent response is auto-approved. Codex Flow does not infer truth from a citation, run a model, or edit code during triage.

## Try conflicting evidence in a checkout

Run the following from a Codex Flow source checkout with the CLI installed. Use a fresh directory for the state file or a fresh filename instead of `trial.state.json`. This example writes synthetic progress. The sample reports disagree about whether a retry can duplicate a charge.

```sh
codex-flow start map --plan examples/plan.json --state trial.state.json
codex-flow finish map --note "Retry may charge twice" --evidence "Trace A shows two charges" --plan examples/plan.json --state trial.state.json
codex-flow finding map --impact high --signal confirmed --plan examples/plan.json --state trial.state.json --lang en
codex-flow start sample --plan examples/plan.json --state trial.state.json
codex-flow finish sample --note "Retry may charge twice" --evidence "Trace B shows one charge" --plan examples/plan.json --state trial.state.json
codex-flow finding sample --issue F3 --impact high --signal refuted --plan examples/plan.json --state trial.state.json --lang en
codex-flow findings F3 --plan examples/plan.json --state trial.state.json --lang en
codex-flow decide F3 verify --reason "Replay both request keys before changing retries" --revision 6 --plan examples/plan.json --state trial.state.json
codex-flow findings --json --plan examples/plan.json --state trial.state.json
codex-flow report --format html --out trial.html --lang en --plan examples/plan.json --state trial.state.json
```

Expect one issue, two sources, `basis: conflict`, and a human decision of `verify`. Use the IDs printed by your own commands in an existing project. With the default project plan and state, omit `--plan` and `--state`.

## Recheck one finding

In a source checkout, choose **Recheck brief** on a **Verify first** issue in the handoff. For the example above, run this from the repository root.

```sh
python -m workbench findings F3 --brief --revision 7 --plan examples/plan.json --state trial.state.json --lang en
```

The next reviewer gets the claim, your reason if recorded, and only the current citations. Here they need to explain why one trace shows two charges and the other shows one. For incomplete evidence, the brief asks for a minimal example instead. Check the text for sensitive details before sharing. Generating the brief starts no agent and leaves progress untouched.

After saving a review, `record --triage` suggests a command for the first issue needing verification. Its revision guard rejects stale progress. If a source changes, list current IDs and review the remaining evidence before sharing a new brief. The text-only `--brief` option requires one active **Verify first** ID and cannot be combined with `--json` or `--example`.

## CLI reference

For new reviews, start with `codex-flow record --triage`. To check saved answers and export the same revision, use `codex-flow record review.json --triage --handoff review.html`. Type an issue ID such as `F5` during preview to include a decision and its reason before saving. [See prompt choices and cancellation](receipts.md#record-in-the-terminal). For additional issues on an already completed review, use the commands below.

```text
codex-flow finding TASK --impact high|medium|low --signal confirmed|uncertain|refuted [--title TEXT | --issue ID] [--citation N] [--revision R]
codex-flow decide ID now|later|verify|skip --reason TEXT [--revision R]
codex-flow findings [ID ...] [--revision R]
codex-flow findings ID --brief [--revision R]
codex-flow findings --example
```

All three commands support `--lang en|zh` and `--json`. The first two append one event. The last reads current findings only. Use `--revision` to reject a change since your last read. A finding defaults to the completed review note and evidence number 1. Specify `--title` for a distinct issue or `--issue F3` to use the current title of F3. Use `--citation 2` for the second evidence entry. Titles and decision reasons must fit on one line, with limits of 240 and 500 characters respectively.

`codex-flow findings F3 F8` shows just those issues in priority order. An unknown or retired ID stops the command so a missing issue cannot slip through. Run `codex-flow findings` to see current IDs. IDs belong to a specific plan and state. Pass the same project options each time.

One task contributes one current assessment per issue. Updating it or adding a source invalidates any earlier human decision on that issue. Reopening a task retires its assessments and those from reset downstream tasks. Independent sources remain. A new completion needs a fresh assessment. Source edits outside Codex Flow do not trigger a reopen automatically.

Markdown, HTML and the read-only MCP handoff include decisions and reasons. Inspect the history before sharing. Older state files open without migration. Once a `finding` or `decide` event is saved, use 1.16 or newer to open that file.

## 中文指南

导入回执后，在「结果复核」勾选「同时登记一个问题」。同一问题可从其他草稿或已存问题中选用标题。选择证据、影响和判断，点「预览验收记录」，先看合并建议和哪些旧决定会失效。每个合并问题默认「暂不决定」。也可以直接选择处理方式，写明理由，随复核记录一起保存。离开预览会清除决定草稿。试用示例只允许预览。

保存后，「这份回执涉及的问题」会列出关联问题。点「在交接中查看」直接定位到对应证据和决定，切回「结果复核」可以继续处理同一标签页里的草稿。更换问题或证据时，判断会重置为「待证实」，需要重新核对。

**源码版** · 如果问题需要「继续验证」，点「复核简报」即可复制或导出纯文本。也可以运行 `python -m workbench findings F3 --brief --lang zh`，将 F3 换成当前问题编号。简报只带上问题、已记录的复核理由和当前引用。遇到矛盾时要求对照复现条件，证据不足时要求给出最小用例。生成简报不会启动代理或写入进度，分享前请检查是否含有敏感信息。

`record --triage` 保存后会给出第一项待验证问题的复核命令，其中的 `--revision` 会检查进度是否仍是刚保存的版本。若版本已变，请重新查看问题清单。每次只可选择一个待验证问题，不可与 `--json` 或 `--example` 合用。

![验收预览，另一份测试里的断言反驳了缺少测试的说法](images/triage.zh-CN.png)

终端可运行 `codex-flow record --triage --lang zh`。如果有回执，还可用 `codex-flow record review.json --triage --lang zh --handoff review.html` 完成复核并导出同一版本。[查看交互命令说明](receipts.md#在终端登记)。

[示例交接页](https://github.com/dominciyue/codex-flow/releases/download/v1.21.0/handoff.zh-CN.html)里有一个本项目的例子。模拟审查者指出[一个测试文件](../tests/test_planner.py#L49-L65)没有覆盖两个相似目录名。[另一份测试](../tests/test_plan_format.py#L103)已经包含相同断言，维护者据此决定不再重复添加。

[在线体验](https://dominciyue.github.io/codex-flow/zh/#case) 或运行 `codex-flow findings --example --lang zh`，对比重开前后的样例。案例使用真实回归测试结果和模拟的审查判断。

![模拟订单队列审查，两项建议修复，一项证据冲突，一项无需修改](images/findings.zh-CN.png)

在「结果复核」保存回答，或手动完成一项任务。进入「交接记录」，点击「登记发现」，选取一条验收证据，填写具体的问题标题。影响程度按问题属实时的后果填写。证据判断由你选择，默认是待证实。

- 一项任务可以登记多个不同标题的问题。相同标题会合并空白后匹配，区分大小写和标点。不同位置的相似问题请在标题里写明位置。措辞不同的同一问题可以通过「补充或更新来源」归入原问题。
- 不同来源既有确认也有反驳时，标为证据冲突。存在待证实来源时也优先验证。全部反驳时建议无需修改。全部确认时，高影响建议立即修复，中低影响建议安排修复。
- 人工决定需要理由。即使意见有分歧，也可以在有确认来源的前提下决定修复。只有「立即修复」和「建议修复」进入修复清单，按优先级、影响程度和首次登记顺序排列。
- 同一问题每个任务保留一条当前判断。增加或更新来源会使原决定失效。重开任务后，相关来源和下游判断会退出当前清单，历史仍可查。项目文件改动后请主动重开受影响的审查。

在已完成验收的项目里，下面第一条命令以 `tests` 为示例任务。默认使用第一条证据，选择其他证据可加 `--citation 2`。最后一条命令请把 `F3` 换成清单里的实际编号。

```sh
codex-flow finding tests --title "中断写入缺少回归测试" --impact medium --signal confirmed --lang zh
codex-flow findings --lang zh
codex-flow decide F3 later --reason "下一版补上中断写入测试" --lang zh
```

给已有问题补充来源时，可用 `--issue F3` 代替 `--title`。运行 `codex-flow findings F3 F8` 可按优先级只看指定问题。编号只在对应的计划和进度中有效。任一编号不存在或已失效，命令都会停止，请先运行 `codex-flow findings` 查看当前编号。

判断只依据人工标记的证据和影响，不调用模型，也不修改源码。分享前请核对报告和历史中的私有信息。已有进度可以直接打开，写入新类型事件后请用 1.16 或更高版本继续处理。
