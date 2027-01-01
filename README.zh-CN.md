# Codex Flow

[![CI](https://github.com/dominciyue/codex-flow/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/dominciyue/codex-flow/actions/workflows/ci.yml)

[**项目官网**](https://dominciyue.github.io/codex-flow/zh/) · [在线演示](https://dominciyue.github.io/codex-flow/zh/demo/) · [English](README.md) · [下载最新版](https://github.com/dominciyue/codex-flow/releases/latest) · [工作流模板](recipes/README.md) · [贡献指南](CONTRIBUTING.md)

**用 Codex 并行审查代码，决定哪些问题值得改。** 把一次改动分给多位审查者，合并重复发现，对照有分歧的证据，按优先级列出修复清单。重开一项审查后，依赖它的决定和汇总会失效。

Python 3.11 及以上 · 零第三方运行时依赖 · 中英文界面 · MIT 许可

### [用一分钟，亲手复核一次真实修复 →](https://dominciyue.github.io/codex-flow/zh/#case)

“修复后，所有包含 `..` 的路径都能用。”这句结论能直接交接吗？对照[一次真实修复](docs/review-case.md#中文复现)的实现、回归测试和更新说明，选择证据支持的说法，下载交接页。再重开一项审查，看看哪些结论仍有效。

无需安装、登录或连接仓库。测试结果来自实际复现，审查过程为模拟演练。已安装的用户可以在没有计划的目录运行 `codex-flow`，点击 **一分钟复核**。

## 直接在代理里使用

[下载独立 Skill](https://github.com/dominciyue/codex-flow/releases/download/v1.22.0/codex-flow-skill.zip)，或安装 CLI 后运行 `codex-flow skill install`。在 Codex 输入 `$` 并选择 `codex-flow`。[项目内安装和其他客户端](docs/skill.md#中文指南)。

> $codex-flow 请并行审查当前改动。哪些问题值得在合并前修复？列出依据，保持文件不变。

**招募 3–5 位开发者试用 v1.22。** 挑一次实际改动，用代码或测试核对一条建议。[告诉我们你的决定或卡住的步骤](https://dominciyue.github.io/codex-flow/zh/#trial)。一句话就够，公开回复请隐去项目细节。

[为什么 Click 的一行超宽却无需修复？](docs/click-review.md#中文复现)

## 先审查手头的改动

进入有未提交改动的可信 Git 仓库根目录，激活 Python 虚拟环境。运行下面两条命令，安装 [1.22.0 发行版](https://github.com/dominciyue/codex-flow/releases/tag/v1.22.0) 并生成简报。

```sh
python -m pip install https://github.com/dominciyue/codex-flow/releases/download/v1.22.0/codex_flow_workbench-1.22.0-py3-none-any.whl
codex-flow brief --changed --lang zh
```

如果你改了 `README.md`、`main.py` 和 `tests/test_main.py`，会得到三份可分别交给审查者的简报。命令只输出路径和审查要求，不附源码、不保存计划，也不调用模型。[查看范围和限制](playbooks/changes.md#中文速览)。

**需要交接？** 先运行 `codex-flow init --changed --lang zh`，按 `codex-flow brief --batch` 分发简报。核实回答后，运行 `codex-flow record --triage --lang zh --handoff handoff.html`，对照证据、一次保存并生成离线交接页。[复现三文件审查案例](docs/review-case.md#中文复现)。

## 决定哪些问题值得改

在 **结果复核** 勾选 **同时登记一个问题**。如果另一份回答提过同一问题，选用它的标题，再独立判断新证据。证据冲突时，预览会建议 **继续验证**。

在预览里直接选择处理方式、填写理由。使用 `record --triage` 时，输入预览中的问题编号即可。确认保存后，第一份交接页就包含你的决定。暂时拿不准，可以保留 **暂不决定**，稍后点 **在交接中查看** 再判断。[查看规则与命令行示例](docs/findings.md#中文指南)。

在任意目录运行 `codex-flow findings --example --lang zh` 即可演练，不会读取项目内容。

对于需要继续验证的问题，在交接记录中点 **复核简报**，或将 `codex-flow findings F3 --brief --lang zh` 中的 F3 换成当前问题编号。[了解简报包含哪些证据](docs/findings.md#中文指南)。

[![模拟审查示例，涵盖发版前必须修复的问题、缺失测试、冲突证据和无需修改的决定](docs/images/findings.zh-CN.png)](docs/findings.md#中文指南)

## 在自己的项目里打开看板

运行 `codex-flow` 可以预览整个项目。想用新看板只跟进这次改动，先运行 `codex-flow init --changed --lang zh`，再运行 `codex-flow`，直接从第 2 步开始。[看 18 秒复核演示](docs/share/review.zh-CN.gif)。

1. 点 **预览当前项目**，核对文件名和并行上限，确认后点 **创建计划**。计划保存在 `.workbench/plan.json`，下次启动会直接打开它。
2. 打开 **本批简报**，逐项选择任务并点 **复制本项**。把简报交给对应的人或代理，再到看板点 **开始任务**。这个按钮只记录进度。
3. 打开进行中的任务，对照验收条件检查回答，写下结论和文件行号或测试结果。确认后该项会标记为完成。打开 **交接记录** 查看还有哪些问题要跟进。

[![两份回答待确认，一项核查超时，右侧是本次结论和证据](docs/images/review.zh-CN.png)](docs/share/review.md#简体中文)

<details>
<summary>从 ZIP 运行，或打开其他项目目录</summary>

准备好 Python 3.11 或更高版本，解压[源码包](https://github.com/dominciyue/codex-flow/releases/latest/download/Codex-Flow.zip)，在解压目录运行下方命令。Windows 用户可双击 [Start.cmd](Start.cmd) 体验示例，也可以把项目文件夹拖到它上面。

```sh
python -m workbench
```

从解压目录打开自己的项目，运行 `python -m workbench serve --root "项目目录" --port 0 --open`。已安装命令行工具时，可运行 `codex-flow serve --root "项目目录" --port 0 --open`。终端按 Ctrl+C 停止服务。

</details>

<details>
<summary>升级后继续已有任务</summary>

停止服务前，先另存或导出计划草稿，复制尚未提交的复核笔记。备份项目里的 `.workbench` 文件夹。如果用过 `--plan` 或 `--state`，也请保留对应的计划和进度文件。

在原虚拟环境中安装新版 wheel，或把新版 ZIP 解压到单独的目录。重新打开原来的项目，在顶部菜单选回计划，先到 **交接记录** 核对进度。已有计划无需再执行 `init`。

</details>

## 把任务分出去，逐条核对回答

点 **本批简报 → 下载 ZIP**，就能得到一份索引和每项任务的独立文本简报。也可以运行 `codex-flow bundle --lang zh --out tasks.zip`。[任务包](docs/bundle.md#中文速览)不附带项目源码，分发前请检查简报中的路径和上游记录。

在 **结果复核** 页拖入 `dispatch --execute --save` 保存的原始 JSON。导入不调用模型，也不改变进度。没有回执时，可在默认演示计划里点 **试用示例**，演练到预览这一步。

写下总结和证据，每条证据占一行。点 **下一份回答** 会保留当前草稿。漏填时点 **补充证据**，就能跳到对应字段。点 **预览验收记录** 检查本次要提交的内容，也能点回遗漏的回答。对于进度版本匹配的导入回执，点 **保存并标记完成** 即可[一次保存多项记录](docs/receipts.md#批量验收)。失败、超时和留空的任务保留原状态。

[跟着示例复核](docs/share/review.md#简体中文) · [用三个文件试一遍](docs/share/README.md#demo-files) · [看 18 秒看板演示](docs/share/demo.zh-CN.gif)

## 判断哪些任务能同时开始

[在线示例](https://dominciyue.github.io/codex-flow/zh/demo/?limit=6&shared=1&task=plan-test)中，两项测试要写入同一个文件。把它们的写入路径分开，排程会从 5 批缩短到 4 批。点「下载计划」，安装后在下载目录运行 `codex-flow brief --batch --plan flow-demo.json`，即可复现首批简报。

在本地看板打开 **计划编排 → 排程预览**，修改任务依赖，比较不同的并行上限。点 **另存计划** 可保留原有历史。点 **导出排程** 可生成一份[可打印的离线网页](https://dominciyue.github.io/codex-flow/schedule.zh-CN.html)。转发前请核对任务编号和标题。[在终端比较排程](docs/capacity.md#简体中文) · [查看依赖图](docs/images/graph.zh-CN.png)

## 接着上次的工作继续做

打开已有进度的项目，看板会显示[上次操作和继续入口](docs/images/resume.zh-CN.png)。点 **继续** 回到进行中的任务，点 **下一项** 打开可以开始的任务。全部完成后，点 **查看交接记录** 就能核对结果。

- **在终端更新了进度**，切回网页后按提示点 **刷新状态**。编辑器里的草稿会保留。
- **项目已更换或服务已重启**，先取消放弃草稿的提示，点 **下载草稿** 备份计划。没写完的 JSON 也能原样保存。复核笔记请在刷新前另行复制。
- **编辑时误刷新**，在同一标签页点 **恢复草稿**。草稿由浏览器临时保存，只适用于当前服务和计划。关闭标签页或停止服务前，请另存计划或导出 JSON。
- **另存了好几份计划**，点看板顶部的计划名，选前面带「·」的副本。点 **复制终端命令**，在项目根目录运行即可查看这份副本的下一批任务。[`codex-flow plans --lang zh`](docs/plans.md) 可以列出所有计划及其进度。
- **想快速找到任务**，在看板按 **Ctrl+K** 或 **⌘K**，输入任务名或编号。
- **交给同事查看**，点 **交接记录 → 导出 HTML**，得到一份[可离线打开和打印的网页](docs/images/handoff.zh-CN.png)。分享前请核对备注和历史证据。[下载中文 HTML 示例](https://github.com/dominciyue/codex-flow/releases/download/v1.22.0/handoff.zh-CN.html)或查看[导出说明](docs/html-report.md#中文速览)。

## 在终端里工作

在源码目录的虚拟环境里运行 `python -m pip install .`，也可用 `pipx install .`。如果已经下载 wheel，可使用 `python -m pip install --no-index 文件路径` 离线安装。

在**要审查的项目根目录**运行以下命令。如果已在网页创建计划，跳过前两条 `init` 命令。

```sh
codex-flow init --lang zh --preview
codex-flow init --lang zh
codex-flow next
codex-flow brief
```

预览只检查文件名和元数据，不写文件，也不执行项目代码。初始化会创建 `.workbench/plan.json`，已有计划不会被覆盖。扫描会选取配置、测试和最多四个源码区域，跳过隐藏项、常见依赖、链接与疑似凭据文件。请先检查所选范围。默认并行上限是 3，可在创建时用 `--max-parallel 2` 调整。

如果已有计划或进度，按 `init` 的提示[查找已有审查](docs/plans.md)或另开一次审查，原来的证据会保留。

[`next`](docs/next.md) 会推荐下一批任务，或者解释当前需要等待什么。`brief` 默认显示推荐首项的简报。`brief --batch` 会依次打印当前建议开工的所有简报，用单独一行 `---` 分隔。简报可能包含上游备注和证据，分享前请逐份核对。若需附上源码片段，请对单项任务使用 `--pack`。这些命令都不会改变进度。

假设文档、实现和测试分给三位审查者，把 `brief --batch` 中对应的简报交给每个人。收到回答后，在一次终端会话里记录核实过的结论。

```sh
codex-flow record --lang zh --handoff handoff.html
```

依次填写本批只读任务的结论和证据，回车可跳过。预览时输入序号重填，输入「保存」统一确认，回车取消。每次导出请使用新文件名，分享前检查历史记录。已标记为进行中的任务仍用 `codex-flow finish 任务编号 --note 结论 --evidence 证据`。

**已有[派发回执](docs/receipts.md#在终端登记)？** 运行 `codex-flow record .workbench/review-01.json --lang zh --handoff handoff.html`。输入 `?1` 查看第一条引用对应的本地原文，写下结论，再用 `@1` 添加这条证据。如果查看的文件在确认前有变，本批不会保存。[用示例回执离线试一次分批复核](docs/share/review.md#简体中文)。

三份结果都确认后，才能开始汇总。若结论有变，先结束运行中的下游任务，再用 `codex-flow reopen config --note "项目入口有变"` 重开。下游当前证据会失效，历史仍可追溯。

## 按需使用自动化

| 目标 | 命令 |
|---|---|
| 列出本地计划和进度 | `codex-flow plans --lang zh` |
| 比较六档并行上限，列出每个批次的任务 | `codex-flow capacity --json` |
| 导出本批任务简报 | `codex-flow bundle --lang zh --out tasks.zip` |
| 只看派发状态和耗时，隐藏回答和错误正文 | `codex-flow review .workbench/review-01.json --summary --lang zh` |
| [导出离线交接页](docs/html-report.md#中文速览) | `codex-flow report --format html --lang zh --out handoff.html` |
| 查看静态批次、依赖最长链和文件冲突 | `codex-flow check` |
| [离线检查运行环境](docs/doctor.md) | `codex-flow doctor --json` |
| [导出可在 GitHub 上渲染的依赖图](docs/graph.md) | `codex-flow graph --format markdown --out plan.md` |
| 在简报中加入带行号的源码摘录 | `codex-flow brief config --pack --budget 2400` |
| 预览本批只读任务的命令和提示词 | `codex-flow dispatch` |
| [检查已提交的改动是否在声明范围内](playbooks/changes.md) | `codex-flow changes --base origin/main --strict` |
| [复核已保存结果](docs/receipts.md)，无需再次调用模型 | `codex-flow review .workbench/review-01.json` |
| 查询手册或运行离线实验 | `codex-flow search 上下文` · `codex-flow lab planning` |
| 接入只读 MCP | [配置说明](playbooks/mcp.md) |

**只有明确加入 `--execute` 才会启动真实派发。** 请在可信 Git 仓库中先检查计划和预览。执行需要已登录且兼容的 Codex CLI，可能使用网络、消耗账户额度或产生费用。Windows 需要原生 `codex.exe`。可用 `--task` 限定任务，单批最多六项。派发不会替你更改进度或确认结论。

`--model`、`--effort` 和 `--speed fast` 只对当批生效，省略时沿用使用者的配置。详见[派发指南](playbooks/dispatch.md)。开发任务可参考[四套模板](recipes/README.md)。为每个 build 任务声明写入路径，再由获授权的人或代理实施。路径约定用于协调工作，不能隔离系统权限。

要保留结果，可在明确执行的 `dispatch --execute` 命令后加 `--save .workbench/review-01.json`。目录须已存在，每批使用一个新文件名。回答可能包含项目私密内容。`review` 能提示工作流版本变化，无法判断源文件是否已变更。

## 在 Pull Request 中检查计划

检出仓库并配置 Python 后，将下面的步骤加入只读 GitHub Actions 作业，替换成仓库中已提交的计划路径。

```yaml
- uses: dominciyue/codex-flow@v1.22.0
  with:
    plan: plans/review.json
```

这一步无需 Codex 账号，会校验计划并统计任务、批次和冲突数。如何对比提交、在改动越界时让检查失败，请参考[完整配置](docs/github-action.md)。

## 数据与边界

- 计划使用 [JSON 格式](docs/plan-format.md)。两个只读任务可以同时查看同一文件，写入与读写范围重叠时会分批。调度优先处理较长的下游依赖链，不估算实际耗时。
- 默认查找项目中的 `.workbench/plan.json`。找不到时可体验示例，真实派发会拒绝隐式使用示例。可用 `--plan` 指定计划，用 `--state` 保存独立进度。
- 状态保存在计划旁边的 `*.state.json`。演示进度和另存的计划在所选项目的 `.workbench/` 下。从其他目录操作时，每条命令沿用相同的 `--root 目录`。明确给出的输入和输出文件路径仍相对于当前工作目录。建议按项目需要忽略 `.workbench/`。
- 网页只监听 `127.0.0.1`，适合可信设备。用量和评测默认展示合成数据。仅在启动时通过 `serve --log 文件` 指定日志才会读取它。统计值仅供估算，工作台不会查询账户余额。
- 分享前检查路径、摘录和交接记录，过滤规则可能漏掉敏感内容。证据是否成立需要人工核验。

## 扩展与贡献

[官网部署说明](docs/deployment.md#简体中文) · [分享卡片和演示脚本](docs/share/README.md#简体中文)

可参考[操作规范与技能](playbooks/README.md)、[来源与论文](library/SOURCES.md)、[离线实验](experiments/benchmarks.md)和[验证清单](VERIFICATION.md)。安装 Git 后，从源码目录运行 `python -m unittest discover -v`。开发检查见[贡献指南](CONTRIBUTING.md)，敏感问题请按[安全策略](SECURITY.md)私下报告。

Codex Flow 是独立社区项目，与 OpenAI 无隶属关系。项目采用 [MIT 许可证](LICENSE)。
