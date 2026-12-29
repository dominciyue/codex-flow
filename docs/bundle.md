# Download task briefs for offline handoff

Open **Wave briefs** on the dashboard. Choose a task and select **Copy this brief** to share just that task. The dialog stays open so you can move to the next recipient. If the browser blocks clipboard access, copy the selected text manually.

![Selecting one task from the current batch](images/briefs.png)

**Download ZIP** saves one file per task. **Export all** and **Copy all** include the whole batch. You can also export from the terminal.

```sh
codex-flow bundle --out briefs.zip
codex-flow bundle --plan examples/review.en.json --task inspect-planner --task inspect-tests --lang en --out review.zip
```

```text
codex-flow bundle --out FILE [--root DIR] [--plan PATH] [--state PATH] [--task ID ...] [--lang en|zh]
```

Use [`codex-flow next`](next.md) with the same plan and state to check eligibility. Without `--task`, the ZIP includes the whole current batch. Repeat `--task` to limit the export. The selected briefs keep scheduler order. A duplicate, unknown or ineligible ID fails the entire export. An empty batch has nothing to export.

The scheduler considers dependencies, conflicting file scopes and available parallel slots. A task marked ready may still have to wait. Eligible `build` tasks are included because the ZIP is for manual distribution. Exporting never starts a task, calls a model, changes progress or grants permission to edit files.

## Review before sharing

1. Open `README.md` to check the revision, task IDs, roles and filenames. Export again if progress has changed.
2. Read each numbered UTF-8 text file, such as `01-inspect-planner.txt`. It contains the goal, task instructions, file scopes, acceptance criteria and any direct upstream results. **Paths, notes and evidence can contain private information.** The ZIP has no encryption or automatic redaction. It includes no project source files, plan or state files.
3. Share only the brief each recipient needs. Confirm authorization and write boundaries separately for development work. Check returned evidence before recording progress.

The language option changes the fixed instructions and headings. Text from custom plans and upstream records keeps its original language.

## Python

```python
from workbench import bundle, core, state

plan = core.read_plan(core.DEFAULT)
snapshot = state.initial(plan)
english = core.read_plan(core.DEMO_EN)
data = bundle.build(plan, snapshot, language="en", display=english, tasks=["map"])
```

`bundle.build(plan, snapshot, *, language=None, display=None, tasks=None) -> bytes` returns the ZIP in memory. Pass the original plan that matches the snapshot. An optional translated display plan must preserve task IDs, roles, dependencies and file scopes. Supply a nonempty list of unique IDs for a subset, or omit `tasks` for the full batch.

The archive uses fixed metadata and stores entries without compression for reproducible output. Each brief is limited to 1 MiB of UTF-8 data. The entire ZIP, including the index and ZIP metadata, is limited to 4 MiB. An invalid selection or size violation raises `ValueError` without returning a partial archive.

## 中文速览

打开看板的「本批简报」，选中一项任务，点击「复制本项」。窗口会保持打开，方便继续分发下一项。浏览器拒绝剪贴板权限时，可手动复制已选中的文本。「复制全部」和「导出全部」包含整批内容。

![从当前批次选中一项简报](images/briefs.zh-CN.png)

要让每项简报单独成文件，可在看板下载 ZIP，或运行 `codex-flow bundle --lang zh --out briefs.zip`。默认导出当前可同时开始的全部任务。可重复使用 `--task ID` 限选，简报按调度顺序排列。空批次、重复编号、未知编号和当前无法调度的任务都会导致导出失败。

任务包仅供人工分发，包含 `README.md` 索引和每项任务的 UTF-8 纯文本简报。导出不会启动任务、调用模型或更改进度。开发任务需要另行授权。包内没有项目源文件，但路径、上游记录和证据可能包含私密信息。请先核对状态版本，逐份检查后再分发。每份简报上限为 1 MiB，整个 ZIP 上限为 4 MiB。
