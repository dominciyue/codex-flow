# Codex Flow demos

[Website](https://dominciyue.github.io/codex-flow/) · [中文官网](https://dominciyue.github.io/codex-flow/zh/) · [Offline schedule / 离线排程](../capacity.md)

[Try a file conflict](https://dominciyue.github.io/codex-flow/?view=6.1.plan-test#workflow) · [试排文件冲突](https://dominciyue.github.io/codex-flow/zh/?view=6.1.plan-test#workflow) · [Share cards and script / 双语分享图与演示脚本](launch.md)

[Review saved results / 复核派发回执](review.md) · [Give feedback / 试用反馈](https://github.com/dominciyue/codex-flow/discussions/1)

## First project / 首次上手

[English](#english) · [简体中文](#简体中文) · [Share card / 分享卡片](card.png) · [GitHub](https://github.com/dominciyue/codex-flow)

![Codex Flow brings three parallel reviews into one Markdown handoff](card.png)

## English

### Can the next reviewer pick up where you left off?

[Watch the 18-second walkthrough](demo.gif)

The README says `python main.py` prints `ready`. Does the code do that? Would a test catch a change? Put those questions on a local **Codex Flow** board. One reviewer can check the docs while others trace the entry point and inspect the test. The final synthesis waits for all three reviews.

Run `codex-flow` in the project directory. Preview the plan built from filenames and metadata, confirm it, then adjust the tasks in the form. Use quick find to jump to a task or run `codex-flow next` in a terminal. When you stop for the day, export a Markdown handoff. Your teammate can see the exact line you checked and which questions are still open.

Python 3.11+ · No third-party runtime dependencies · MIT · [Get started](../../README.md)

### Social post

```text
The README says it works. Does the code agree? Would a test catch a change?

With Codex Flow, split those checks across reviewers and hand off one Markdown file with line references and open questions.

https://github.com/dominciyue/codex-flow
```

### 45-second demo

Use the [sample files below](#demo-files) with Codex Flow installed. Open two terminals in the sample directory. Keep the first running, use the second for commands and have the README open in your editor.

| Time | On screen | Voiceover |
| --- | --- | --- |
| 0–5 s | Show the first line of the README. Run `codex-flow` in the first terminal. | “Our README promises one word on startup. Who’s checked that claim?” |
| 5–13 s | Preview the project plan, point to the three files and confirm creation. | “Codex Flow uses filenames and metadata to suggest a plan. I check the scope before saving.” |
| 13–20 s | Open the dependency graph. Follow the three branches into `synthesis`. | “We can review docs, source and tests in parallel. The summary waits for all three.” |
| 20–32 s | Find `config`, start it and compare the README. Finish with the note `README documents python main.py` and evidence `README.md:1`. | “I checked the documented command. I’ll cite line one so the next reviewer can verify exactly what I saw.” |
| 32–38 s | Run `codex-flow next` in the second terminal. | “The implementation and test still need a look.” |
| 38–45 s | Run `codex-flow report --out handoff.md`. Open the file and highlight the citation and outstanding work. | “Here’s the handoff. My teammate can see what I checked and where to start.” |

The demo makes no model calls. Only `codex-flow dispatch --execute` starts real model work. Press Ctrl+C in the first terminal to stop the board.

**Card alt text** — Codex Flow brings parallel reviews of README.md, main.py and tests/test_main.py together in one Markdown handoff.

## 简体中文

### 审查做到一半，同事怎么接手？

[看 18 秒中文版操作演示](demo.zh-CN.gif)

README 写着，运行 `python main.py` 会输出 `ready`。代码真的这么做吗？以后改了输出，测试能发现吗？在 **Codex Flow** 本地看板里，三个人可以同时核对文档、追踪入口、检查测试。等三项审查都有了结果，再汇总结论。

进入项目目录运行 `codex-flow`，先预览根据文件名和元数据生成的计划，确认后再创建。你可以用表单调整任务，用快速查找定位其中一项，也可以在终端运行 `codex-flow next` 查看下一步。即使只核对了文档，也能导出 Markdown 交接记录，让接手的人知道你看过哪一行、还有哪些问题没查完。

Python 3.11 及以上 · 无第三方运行时依赖 · MIT 许可 · [上手指南](../../README.zh-CN.md)

### 社交短文

```text
README 里写的启动命令，代码真的支持吗？改了输出，测试能发现吗？

用 Codex Flow 把文档、源码和测试分给不同的人并行审查。交接时导出一份 Markdown，查过哪一行、还差哪一步，接手的人一看就知道。

https://github.com/dominciyue/codex-flow
```

### 45 秒演示

安装 Codex Flow，按下方的[示例文件](#demo-files)准备一个新目录。在该目录打开两个终端，第一个保持运行，第二个用于执行后续命令。提前在编辑器里打开 README。

| 时间 | 画面操作 | 旁白 |
| --- | --- | --- |
| 0–5 秒 | 展示 README 首行。在第一个终端运行 `codex-flow`。 | “文档说，启动后会输出 ready。谁核对过这件事？” |
| 5–13 秒 | 预览项目计划，指向三个文件，确认创建。 | “看板根据文件名和元数据拟好计划。我先检查审查范围，再确认创建。” |
| 13–20 秒 | 打开依赖图，沿三条分支指向 `synthesis`。 | “文档、源码和测试能同时查。三项都有了结果，才能汇总。” |
| 20–32 秒 | 查找 `config` 并开始任务。对照 README，完成时填写“文档中的启动命令是 python main.py”，证据填写 `README.md:1`。 | “我核对了文档里的启动命令，把第一行记作证据。同事可以直接回到原文复核。” |
| 32–38 秒 | 在第二个终端运行 `codex-flow next`。 | “接下来，还要检查实际代码和测试。” |
| 38–45 秒 | 运行 `codex-flow report --out handoff.md`，打开文件，指向证据和待办。 | “这份交接记录里，已查的依据和没查完的问题都在。” |

演示全程不调用模型。只有运行 `codex-flow dispatch --execute` 才会触发真实模型执行。结束后在第一个终端按 Ctrl+C 停止看板。

**卡片替代文字** — Codex Flow 将 README.md、main.py 和 tests/test_main.py 的三项并行审查汇入一份 Markdown 交接记录。

## Demo files

Create these three files in a fresh directory. The demo only inspects them.

在新目录里创建以下三个文件。演示只需查看文件，无需执行示例代码。

For a shorter demo in this fresh sample directory, run `git init`, then `codex-flow brief --changed`. The three untracked files become three read-only briefs. No commit is required.

想直接看简报，可以在这个新建的示例目录里运行 `git init`，再运行 `codex-flow brief --changed --lang zh`。三个未跟踪文件会生成三份只读简报，无需提交。

`README.md`

```markdown
Run `python main.py` to print `ready`.
```

`main.py`

```python
print("ready")
```

`tests/test_main.py`

```python
import subprocess
import sys


def test_startup():
    output = subprocess.check_output([sys.executable, "main.py"], text=True)
    assert output.strip() == "ready"
```

## Share card / 分享卡片

Open [card.html](card.html) locally at 100% zoom. Capture a 1280 × 640 viewport at 1× pixel density. The logo and diagram are embedded.

在本地打开 [card.html](card.html)，以 100% 缩放、1 倍像素密度截取 1280 × 640 的视口。标志和示意图均已内嵌。
