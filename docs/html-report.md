# Export an offline handoff

Create a single HTML file that a teammate can open without Codex Flow, a server, or a network connection.

```sh
codex-flow report --format html --out handoff.html
```

In the dashboard, choose **Export HTML** on **Handoff** or directly after saving a review. Each export captures the current revision. Export again after the work changes.

To [review and export in one session](receipts.md#record-in-the-terminal), run `codex-flow record .workbench/review-01.json --handoff handoff.html`. Omit the receipt for manual findings. The page captures the revision you confirm, even if another reviewer subsequently saves more work. Use a new filename.

## Command

```text
codex-flow report --format html [--plan PATH] [--state PATH] [--out PATH] [--lang en|zh] [--revision N]
```

Use `--plan` to select a [plan](plan-format.md) and `--state` for its saved state. Omit `--out` to write HTML to standard output. The usual `codex-flow report` command still produces Markdown.

```sh
codex-flow report --plan examples/review.en.json --format html --lang en --out review.html
codex-flow report --format html --lang zh --out handoff.zh.html
```

The language option controls report headings and scheduling messages. Custom plan text, notes, and evidence keep their original language.

Use `--revision 7` to export only when the loaded progress is still at revision 7. This check works with Markdown and HTML. It cannot restore older revisions or detect edits to source files.

## Reading and printing

- Check the revision, completed task count, and parallel limit at the top. Select a task in **Suggested next batch** to jump to its acceptance criteria.
- Review **Blocked and in progress** for issues and current work. After a retry or reopen, **Previous note** preserves the earlier reason beneath the task objective. **To do** explains waits for dependencies, conflicting files, or a free parallel slot.
- Compare the reviewer's conclusion with the original acceptance criteria and cited evidence under **Completed work and evidence**. Expand **History** to see earlier evidence, reopened tasks, and downstream resets. A **Superseded** result lost its approval when that task or a dependency reopened. Select its task ID to check the current entry. Markdown lists current evidence and gives a count for earlier evidence you can inspect in HTML.
- Use the browser's print command to print or save a PDF. Expand **History** first for browsers that omit collapsed content. Disable browser headers and footers to keep the local file location off the printed pages.

## Before sharing

The page uses embedded styles, local section links, and a native history disclosure. It has no scripts or external resources. The renderer escapes user text and leaves out file scopes, state fingerprints, and extension fields.

Use relative references such as `workbench/core.py:42` for evidence. When the renderer recognizes an absolute path or HTTP URL, it replaces the rest of that line with `[…]` to cover paths containing spaces. Put an important result on its own line. Check the full export, including collapsed history, for sensitive content. This filter cannot identify every secret or every way of writing a path.

## Python

```python
from pathlib import Path
from workbench import core, htmlreport, state

path = Path("examples/review.en.json")
plan = core.read_plan(path)
snapshot = state.load(core.default_state(path), plan)
page = htmlreport.render(plan, snapshot, "en")
Path("review.html").write_text(page, encoding="utf-8")
```

`render(plan, snapshot, language=None, *, display=None) -> str` returns a newline-terminated HTML document without writing files or changing the inputs. Pass the original plan matching the snapshot. An optional translated demo plan in `display` supplies the project title and goal, plus task titles, objectives, and acceptance criteria matched by ID. The original plan determines task order, dependencies, file conflicts, and capacity.

## 中文速览

在交接页选择 **导出 HTML**，或运行 `codex-flow report --format html --lang zh --out handoff.html`。直接用浏览器打开文件即可离线查看。点击“建议下一批”中的任务可跳至验收条件，展开“事件记录”可查看此前的证据及下游重置记录。

在「结果复核」保存后也能直接导出。终端可运行 `codex-flow record .workbench/review-01.json --lang zh --handoff handoff.html`。手动登记时省略回执路径。请使用新文件名，交接页会保留本次确认的进度版本。

在「已完成与证据」里，可以直接对照结论、原始验收条件和实际证据。任务或上游依赖重开后，原来的验收记录会标为「已失效」。点击任务编号可查看当前状态。Markdown 列出当前有效的证据，失效记录只显示此前的证据条数。需要核对原文时，请展开 HTML 中的事件记录。

分享前请检查正文和折叠的历史记录，移除敏感内容。证据建议使用项目相对路径，重要结果另起一行。识别到绝对路径或 HTTP 网址时，该行从匹配处起会替换为 `[…]`。打印前可展开事件记录，并关闭浏览器页眉和页脚，避免打印出本地文件位置。
