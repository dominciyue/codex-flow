# Codex Flow · Review / 结果复核

[English](#english) · [简体中文](#简体中文)

## English

### Try a review offline

[Watch the 18-second walkthrough](review.gif) · [Download sample briefs](https://github.com/dominciyue/codex-flow/releases/download/v1.20.0/briefs.en.zip)

You sent out three checks. Two answers came back and one timed out. Can you verify the claim that the sample used **190 tokens**?

1. With Codex Flow v1.10 or later installed, run `codex-flow` in an empty temporary directory without a project plan. Stay on the default demo plan.
2. Open **Wave briefs**, select `map` and choose **Copy this brief**. Check that the instructions cover only the scheduler review. **Download ZIP** gives you all three briefs separately. The terminal equivalent is `codex-flow bundle --lang en --out tasks.zip`.
3. Open **Review** and load the built-in example. It is available only on the default demo plan. The receipt simulates the replies and durations. Exporting the ZIP sends nothing.
4. Check each result. For `map`, compare the overlap rule with [planner.py, lines 33–49](../../workbench/planner.py#L33-L49). For `sample`, read [log lines 3–4](../../examples/usage-demo.jsonl#L3-L4). The second snapshot already includes the first, so the final count is 150 input + 40 output = **190**. Leave `sources` open because the timeout supplied no evidence.

5. Under **Your findings**, enter a summary and evidence for `map`. Choose **Preview findings** and select the omitted `sample` answer to review it. Add your second finding, then preview both together. This example has no save button. [See the review screen](../images/review.png).

For a terminal summary, run this from the repository root. Omit `--summary` to read the answers.

```sh
codex-flow review examples/receipt.en.json --plan examples/plan.json --summary --lang en
```

Both example languages use [the same default plan](../../examples/plan.json) at revision 0. Importing a receipt makes no model call and accepts no task. An `ok` means an answer arrived. For a [real run](../receipts.md), preview `codex-flow dispatch` in your project, then explicitly add `--execute` and `--save` with a new receipt filename. Review that JSON against the same project plan.

**Try a two-pass handoff with 1.14 or later.** In a fresh checkout, create an empty `.workbench` directory for this exercise or use another empty directory. Use a new state filename. These commands run no model.

```sh
codex-flow record examples/receipt.en.json --plan examples/plan.json --state .workbench/practice.json --lang en
codex-flow record examples/receipt.en.json --plan examples/plan.json --state .workbench/practice.json --lang en --handoff .workbench/practice.html
```

On the first pass, type `?4` at the `map` prompt to inspect `workbench/planner.py:33-49`. Write your finding, cite it with `@4`, press Enter to skip `sample` and type `save`. On the second pass, only `sample` needs a finding. Type `?1` to see both log lines, enter your conclusion, select `@1` and confirm. Open `.workbench/practice.html`. Both findings should be present and `sources` should still be open.

### Social post

```text
Three checks went out. Two answers came back. One timed out.

Can you verify the 190-token total in two lines of JSON? Try Codex Flow v1.10 offline. Download the briefs, open a synthetic receipt and check the evidence yourself.

https://github.com/dominciyue/codex-flow/blob/main/docs/share/review.md
```

### 30-second recording

Start with the demo board open and the sample log ready in an editor.

| Time | Show | Say |
| --- | --- | --- |
| 0–7 s | Open **Wave briefs**, select **Download ZIP** and show the three briefs. | “Each reviewer gets a task and a way to check the answer.” |
| 7–14 s | Open **Review** and load the built-in receipt. | “These are synthetic results. Two answers came back and one check timed out.” |
| 14–24 s | Point to `sample`, then highlight lines 3–4 of the log. | “Both counts are cumulative. The last one gives us 150 plus 40, or 190 tokens.” |
| 24–30 s | Return to `sources` and show the unchanged board. | “We still need the source check. Importing the receipt accepted nothing.” |

## 简体中文

### 离线体验结果复核

[查看 18 秒操作演示](review.zh-CN.gif) · [下载中文示例任务包](https://github.com/dominciyue/codex-flow/releases/download/v1.20.0/briefs.zh-CN.zip)

分出去三项核查，收到两条回答，还有一项超时。只看两行日志，能核实回答里的 **190 个 token** 吗？

1. 安装 Codex Flow v1.10 或更新版本后，在没有项目计划的空临时目录里运行 `codex-flow`，保留默认演示计划。
2. 打开 **本批简报**，选中 `map`，点 **复制本项**，检查复制的内容是否只包含调度器审查。点 **下载 ZIP** 可打包三份独立简报。也可以在空目录里运行 `codex-flow bundle --lang zh --out tasks.zip`。导出不会自动发送。
3. 打开**结果复核**，加载内置示例，模拟收回结果。内置示例只在默认演示计划下可用，回答和耗时均为合成数据。
4. 逐条核实。`map` 的路径冲突规则见 [planner.py 第 33–49 行](../../workbench/planner.py#L33-L49)。核对 `sample` 时，打开[样例日志第 3–4 行](../../examples/usage-demo.jsonl#L3-L4)。第二次累计快照已包含第一次的用量，最终是输入 150 加输出 40，共 **190**。`sources` 超时，没有证据，留待补查。

5. 为 `map` 写下总结和证据，点「预览验收记录」。在未纳入的回答中点 `sample`，回到对应任务继续核查。写好第二份记录，再一起预览。内置示例不提供保存按钮。[查看复核界面](../images/review.zh-CN.png)。

在仓库根目录运行以下命令查看摘要。去掉 `--summary` 可以逐条阅读原文。

```sh
codex-flow review examples/receipt.json --plan examples/plan.json --summary --lang zh
```

中英文回执都绑定[同一份默认计划](../../examples/plan.json)，状态版本为 0。导入不调用模型，也不自动验收，`ok` 仅表示收到了回答。[真实执行](../receipts.md)时，先在项目中运行 `codex-flow dispatch` 预览，再显式加上 `--execute`，用 `--save` 指定新的回执文件名。收回 JSON 后，按原项目计划复核。

**用 1.14 或更新版本分两次完成交接。** 在新克隆的仓库里创建空的 `.workbench` 目录，使用新的练习进度文件。以下命令不调用模型。

```sh
codex-flow record examples/receipt.json --plan examples/plan.json --state .workbench/practice-zh.json --lang zh
codex-flow record examples/receipt.json --plan examples/plan.json --state .workbench/practice-zh.json --lang zh --handoff .workbench/practice-zh.html
```

第一次只填 `map`，先输入 `?4` 核对 `workbench/planner.py:33-49`，写下结论，输入 `@4` 引用这几行。回车跳过 `sample`，输入「保存」。第二次只需核对 `sample`。输入 `?1` 阅读两行日志，写下结论，输入 `@1` 选用第一条引用并确认保存。打开 `.workbench/practice-zh.html`，检查两次的结论是否都在，`sources` 是否仍待处理。

### 社交文案

```text
分出去三项核查，两项有回答，一项超时。只看两行日志，你能核实 190 个 token 是怎么算出来的吗？

用 Codex Flow v1.10 离线试一遍。下载任务简报，打开合成回执，逐条核对证据。哪一项还得补查，一眼就能看见。

https://github.com/dominciyue/codex-flow/blob/main/docs/share/review.md#简体中文
```

### 30 秒录屏

录制前打开演示看板，在编辑器中备好样例日志。

| 时间 | 画面操作 | 旁白 |
| --- | --- | --- |
| 0–7 秒 | 进入**本批简报**，点击**下载 ZIP**，展示三份简报。 | “把三项任务分出去，每份简报都写明了怎么验收。” |
| 7–14 秒 | 切到**结果复核**，加载内置回执。 | “这份合成回执里，两项有回答，一项超时。” |
| 14–24 秒 | 指向 `sample`，切到样例日志，选中第 3–4 行。 | “两行都是累计值。看最后一行，输入 150 加输出 40，合计 190。” |
| 24–30 秒 | 回到 `sources`，展示看板进度未变。 | “来源还得补查。导入回执不会自动验收。” |
