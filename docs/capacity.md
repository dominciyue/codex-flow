# How many parallel tasks do you need?

[Interactive demo](https://dominciyue.github.io/codex-flow/demo/) · [简体中文](#简体中文) · [Plan format](plan-format.md)

Open the [eight-task review](https://dominciyue.github.io/codex-flow/demo/) and change the limit from three to six. The scheduler still needs four waves. The chain `map → plan-test → recheck → release` puts a lower bound of four on the number of waves.

Turn on **Write to the same file**. Both test tasks now write `tests/test_local_meter.py`. They have separate prerequisites but need different waves. The minimum is now five, achievable with two slots.

| Parallel limit | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|
| Separate files | 8 | 5 | 4 | 4 | 4 | 4 |
| Shared test file | 8 | 5 | 5 | 5 | 5 | 5 |

Select a task to see prerequisites and write scope. **Copy link** preserves language, limit, conflict switch and task. **Download plan** saves the chosen example with that limit. Run the following command in the download directory.

```sh
codex-flow capacity --plan flow-demo.json
```

## On your own repository

In **Plan editor → Schedule preview**, each button pairs a limit with the number of waves. Selecting one updates the draft in the form and JSON views. Export JSON or save a new plan to keep it. Check your actual staffing and cost constraints before using the setting.

```sh
codex-flow capacity
codex-flow capacity --plan plans/review.json --json
```

- The default is the current project's `.workbench/plan.json`, falling back to the bundled demo. The output identifies the demo. Use `--lang zh` for Chinese.
- Each row shows a limit, the number of waves, and the largest number of tasks scheduled together. The suggestion is the smallest limit attaining the fewest waves across the six deterministic schedules. A different scheduling algorithm could produce a different result.
- JSON includes `current_limit`, `best_limit`, `min_waves`, `critical_path`, `conflicts`, `task_count`, `demo` and `scenarios`. Each scenario has `limit`, `wave_count`, `peak` and ordered `waves` of task IDs. Check IDs before sharing.
- The comparison includes every task in the plan, even completed or blocked ones. It ignores state, task durations, token costs and model availability. Use [`next`](next.md) for the current batch. Neither command starts work.
- `compare FILE` continues to compare paired experiment results. `capacity` does not need an experiment or model access.

## Share an offline schedule

In **Plan editor → Schedule preview**, choose **Export schedule**. The HTML file reflects the current valid draft, including any unsaved limit change. The same export is available from a saved plan.

```sh
codex-flow capacity --plan plans/review.json --out schedule.html
codex-flow capacity --format json --out schedules.json
```

With `--out`, the default format is HTML. Without it the default is terminal text. Choose `--format text|json|html` explicitly or use the existing `--json` shortcut. An existing output file is never overwritten.

Open the [sample schedule](https://dominciyue.github.io/codex-flow/schedule.en.html) and select a limit with a click or arrow keys. Print the selected result. The standalone file uses CSS without JavaScript, fonts or network access. It includes task IDs, shortened titles, waves, conflict pairs and a longest chain. It omits objectives, declared paths, notes, progress and evidence. Check titles and IDs for private data before sending.

## 简体中文

打开[在线演示](https://dominciyue.github.io/codex-flow/zh/demo/)，先把并行上限从 3 调到 6。示例中有四项任务必须依次完成，所以仍需 4 批。打开 **写入同一文件**，两项测试都要写入 `tests/test_local_meter.py`，它们必须错开。此时 2 路并行已经能达到最少的 5 批。

点选任务可以查看前置任务和写入范围。**复制链接** 会保留语言、并行上限、冲突开关和所选任务。点 **下载计划** 后，在下载目录中运行以下命令复核。

```sh
codex-flow capacity --plan flow-demo.json --lang zh
```

在自己的项目中运行 `codex-flow capacity --lang zh`，或在 **计划编排 → 排程预览** 点选上限。表单和 JSON 会同步更新，导出或另存后才会得到新计划。未找到项目计划时会明确标为示例。

每一档显示并行上限、批次数和单批最多任务数。建议值是当前调度器排出最少批次时可以使用的最低上限。加上 `--json` 可查看每档的具体分组。结果可能包含私有任务编号，转发前请检查。

这项比较只看完整计划，不读取进度，不调用模型，不预测实际耗时或费用。已经完成、正在执行和受阻的任务也会参与排程。要看当前能做什么，请运行 `codex-flow next --lang zh`。

在 **计划编排 → 排程预览** 点 **导出排程**，可直接导出尚未另存的有效草稿。也可以运行 `codex-flow capacity --out schedule.html --lang zh`。打开[离线排程示例](https://dominciyue.github.io/codex-flow/schedule.zh-CN.html)，点击数字或按方向键切换上限。打印时只保留选中档位。文件不含脚本、读写范围、目标、进度和证据。分享前仍要检查任务编号和短标题。
