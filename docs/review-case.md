# One change, three reviewers, one handoff

[Try the reopen drill](https://dominciyue.github.io/codex-flow/#case) · [中文复现](#中文复现) · [Read the original diff](https://github.com/dominciyue/codex-flow/commit/7e95c03f571b9cf2e2ad7e20a6c741f19259a37e)

Someone unpacks Codex Flow into a downloads folder and tries to preview
a project next to it. The project exists, but `init --preview --root "../../审查 project"`
exits with code 2. A check intended to reject ambiguous paths also rejected
leading parent steps.

We replayed this project's own fix. We used the same three checked findings
for both recording methods. **Six CLI invocations became one interactive
session.** The session still needs three findings, three references and one
confirmation. This comparison measures command invocations and checks the
saved records. It does not measure elapsed time, model quality or token use.

## Reproduce it locally

Run this in a trusted full Git clone of Codex Flow with Python 3.11+ and Git.
The [script](../scripts/replay_review.py) executes Python from the two pinned
commits in temporary folders. It creates a disposable repository, delivers
scripted answers to the current CLI and writes the optional HTML export to
a new file. It leaves your checkout and review progress alone. No model is called.

```sh
python scripts/replay_review.py --out replay.html
```

The wheel, release ZIP and shallow clones may lack the required history.
Omit `--out replay.html` to run only the checks.

| Question | Evidence from the fixed revision |
| --- | --- |
| Does the CLI find the right folder? | [Path handling](https://github.com/dominciyue/codex-flow/blob/7e95c03f571b9cf2e2ad7e20a6c741f19259a37e/workbench/__main__.py#L33-L45) expands the leading parent steps. The same preview exits 2 at `10ce766` and 0 at `7e95c03`. The successful preview lists exactly `main.py` and `README.md`. Neither run creates a plan. |
| What prevents the same mistake from returning? | [Two regression tests](https://github.com/dominciyue/codex-flow/blob/7e95c03f571b9cf2e2ad7e20a6c741f19259a37e/tests/test_first_run.py#L183-L224) exercise a sibling folder with a space and Chinese characters, the saved plan catalog and rejection of `../tool/..`. Both pass at the fixed commit. |
| Does the release note match? | [The entry at line 6](https://github.com/dominciyue/codex-flow/blob/7e95c03f571b9cf2e2ad7e20a6c741f19259a37e/CHANGELOG.md#L6) describes the same supported leading `..` behavior. |

## Check the handoff

The script reconstructs the three changed files, runs `init --changed` and
uses the same plan for both paths. It calls `start` and `finish` once per
task, then uses `record` on a fresh state. It compares both JSON snapshots
after removing only timestamps. The six events, notes, evidence, revision
and task states must match. Only the summary can start next.

The last step is a drill. After accepting the summary, the script reopens
the implementation review. Open `replay.html` and look for **2/4**.
The tests and release note keep their approvals. The implementation needs
review, and the summary must wait. In **History**, both old completions are
marked **Superseded**. Codex Flow follows declared dependencies. It cannot
infer from a source edit that a review needs reopening.

## 中文复现

把工具解压到下载目录后，用户想用 `--root "../../审查 project"` 预览相邻项目。修复前，即使目录存在，预览也会以退出码 2 失败。修复后只展开路径开头的 `..`，预览返回 0，准确列出目标项目的两个文件。两次预览都没有创建计划。

在可信的 Codex Flow 完整 Git 克隆中，用 Python 3.11 或更高版本运行以下命令。脚本在临时目录里执行两个固定提交中的 Python 代码，用三份预先写好的核验结果演练登记，不调用模型。请为导出的 HTML 选择新文件名。浅克隆、发行 ZIP 和 wheel 可能缺少历史提交。

```sh
python scripts/replay_review.py --out replay.html
```

1. 对照[原始改动](https://github.com/dominciyue/codex-flow/commit/7e95c03f571b9cf2e2ad7e20a6c741f19259a37e)。实现、回归测试、更新说明分别对应三项审查。两个回归测试覆盖相邻目录、中文和空格、计划列表，以及对 `../tool/..` 的拒绝。
2. 同一份计划分别走逐项登记和批量登记。前者执行 3 次 `start` 和 3 次 `finish`。后者执行 1 次 `record`，仍然需要输入 3 条结论、3 条证据和 1 次确认。除时间戳外，两个进度文件必须完全相同。这里比较的是命令调用次数，未测量耗时、模型质量或额度节省。
3. 汇总完成后，脚本模拟重开实现审查。打开 `replay.html`，确认进度从 4/4 回到 2/4。测试和更新说明仍然有效，汇总等待实现重新验收。展开历史可以看到两条已失效的完成记录。重开由人触发，工具按计划中的依赖关系处理。

[在线试一次](https://dominciyue.github.io/codex-flow/zh/#case) · [哪一步仍然麻烦？](https://github.com/dominciyue/codex-flow/discussions/1)
