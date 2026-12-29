# Codex Flow

[![CI](https://github.com/dominciyue/codex-flow/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/dominciyue/codex-flow/actions/workflows/ci.yml)

[**项目官网**](https://dominciyue.github.io/codex-flow/zh/) · [在线演示](https://dominciyue.github.io/codex-flow/zh/demo/) · [English](README.md) · [下载最新版](https://github.com/dominciyue/codex-flow/releases/latest) · [工作流模板](recipes/README.md) · [贡献指南](CONTRIBUTING.md)

**把一个仓库拆成可并行审查的任务，最后交付一份带证据的记录。** Codex Flow 根据依赖和文件范围安排批次，生成任务简报，记录阻塞与验收结果。你可以在网页、命令行或只读 MCP 客户端中查看进度。

Python 3.11 及以上 · 零第三方运行时依赖 · 中英文界面 · MIT 许可

[![Codex Flow — 让 Codex 并行审查你的代码](site/cover-zh.png)](https://dominciyue.github.io/codex-flow/zh/)

**[在浏览器里编排一次审查](https://dominciyue.github.io/codex-flow/zh/#workflow)**。同一列的任务可以并行。点选一行，查看该任务的文件范围和验收条件。让两项测试[写入同一个文件](https://dominciyue.github.io/codex-flow/zh/demo/?limit=6&shared=1&task=plan-test)，排程就会从 4 批变成 5 批。

**在本地复现这份计划**。点「下载计划」，安装后在下载目录运行 `codex-flow brief --batch --plan flow-demo.json`。全新计划的输出与网页「复制首批简报」一致。体验示例无需登录、读取仓库或调用模型。

**分享自己的排程。** 在计划编排页点 **导出排程**，或运行 `codex-flow capacity --out schedule.html --lang zh`。打开[中文示例](https://dominciyue.github.io/codex-flow/schedule.zh-CN.html)即可切换六档并行上限，并打印当前排程。转发前请核对任务编号和短标题。[查看官网部署说明](docs/deployment.md#简体中文)。

想比较自己的计划，运行 [`codex-flow capacity --lang zh`](docs/capacity.md#简体中文)，或在 **计划编排 → 排程预览** 中点选并行上限。选择只修改草稿。批次数根据完整计划计算，不能用来预测耗时。也可以[查看本地依赖图](docs/images/graph.zh-CN.png)，或将[计划检查接入 GitHub Actions](docs/github-action.md)。

## 在自己的项目里打开看板

进入项目目录，在 Python 虚拟环境中安装 [1.9.0 发行版](https://github.com/dominciyue/codex-flow/releases/tag/v1.9.0)。打开本地看板无需登录。

```sh
python -m pip install https://github.com/dominciyue/codex-flow/releases/download/v1.9.0/codex_flow_workbench-1.9.0-py3-none-any.whl
codex-flow
```

1. 点 **预览当前项目**，核对文件名和并行上限，确认后点 **创建计划**。计划保存在 `.workbench/plan.json`，下次启动会直接打开它。
2. 按 **Ctrl+K** 或 **⌘K** 直达任务或页面。点 **本批简报** 查看可同时开始的工作。网页里的“开始任务”只记录进度，不调用模型。
3. 在 **计划编排** 中用表单调整任务和依赖，排程会自动更新，也可随时切到 JSON。点 **另存计划** 会保留原有历史。在副本看板上点 **复制终端命令**，就能在终端接着查看这份计划。

[看 18 秒演示](docs/share/demo.zh-CN.gif) · [跟着三个文件试一遍](docs/share/README.md#demo-files) · [分享卡片和演示脚本](docs/share/README.md#简体中文)

想免安装体验示例，解压源码包，进入含有 `pyproject.toml` 的目录，运行下列命令。Windows 还可双击 [Start.cmd](Start.cmd)。

```sh
python -m workbench
```

要打开其他目录，可用 `codex-flow serve --root "项目目录" --port 0 --open`。终端按 Ctrl+C 停止服务。

## 把任务分出去，逐条核对回答

点 **本批简报 → 下载 ZIP**，就能得到一份索引和每项任务的独立文本简报。也可以运行 `codex-flow bundle --lang zh --out tasks.zip`。[任务包](docs/bundle.md#中文速览)不附带项目源码，分发前请检查简报中的路径和上游记录。

在 **结果复核** 页拖入 `dispatch --execute --save` 保存的原始 JSON。导入不调用模型，也不改变进度。没有回执时，可在默认演示计划里点 **试用示例**，演练到预览这一步。

核查每份回答，写下自己的总结和证据（每行一条），点 **下一份回答** 继续。点 **预览验收记录** 检查全部草稿。对于进度版本匹配的导入回执，点 **保存并标记完成** 即可[一次保存多项记录](docs/receipts.md#批量验收)。失败、超时和未填写的任务保留原状态。

[看 18 秒操作演示](docs/share/review.zh-CN.gif) · [跟着示例复核](docs/share/review.md#简体中文) · [查看复核界面](docs/images/review.zh-CN.png)

## 接着上次的工作继续做

打开已有进度的项目，看板会显示[上次操作和继续入口](docs/images/resume.zh-CN.png)。点 **继续** 回到进行中的任务，点 **下一项** 打开可以开始的任务。全部完成后，点 **查看交接记录** 就能核对结果。

- **在终端更新了进度**，切回网页后按提示点 **刷新状态**。编辑器里的草稿会保留。
- **编辑时误刷新**，在同一标签页点 **恢复草稿**。草稿由浏览器临时保存，只适用于当前服务和计划。关闭标签页或停止服务前，请另存计划或导出 JSON。
- **另存了好几份计划**，运行 [`codex-flow plans --lang zh`](docs/plans.md) 查看每份计划的进度，复制对应命令即可继续。
- **交给同事查看**，点 **交接记录 → 导出 HTML**，得到一份[可离线打开和打印的网页](docs/images/handoff.zh-CN.png)。分享前请核对备注和历史证据。[下载中文 HTML 示例](https://github.com/dominciyue/codex-flow/releases/download/v1.9.0/handoff.zh-CN.html)或查看[导出说明](docs/html-report.md#中文速览)。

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

[`next`](docs/next.md) 会推荐下一批任务，或者解释当前需要等待什么。`brief` 默认显示推荐首项的简报。`brief --batch` 会依次打印当前建议开工的所有简报，用单独一行 `---` 分隔。简报可能包含上游备注和证据，分享前请逐份核对。若需附上源码片段，请对单项任务使用 `--pack`。这些命令都不会改变进度。

如果根目录有 `README.md`、`main.py` 和 `tests/test_main.py`，首批可以并行审查配置、源码与测试。三份结果齐备后，`synthesis` 任务负责汇总。以下示例展示如何记录配置审查。录入前请核对实际行号和结论。

```sh
codex-flow brief config
codex-flow start config
codex-flow finish config --note "已检查文档中的项目入口" --evidence "README.md:1"
codex-flow report --out handoff.md
```

用 `block 任务编号 --note 原因` 记录阻塞，用 `retry 任务编号` 重新排队。若结论有变，先结束运行中的下游任务，再用 `reopen 任务编号 --note 原因` 重开。下游当前证据会失效，历史仍可追溯。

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
- uses: dominciyue/codex-flow@v1.9.0
  with:
    plan: plans/review.json
```

这一步无需 Codex 账号，会校验计划并统计任务、批次和冲突数。如何对比提交、在改动越界时让检查失败，请参考[完整配置](docs/github-action.md)。

## 数据与边界

- 计划使用 [JSON 格式](docs/plan-format.md)。两个只读任务可以同时查看同一文件，写入与读写范围重叠时会分批。调度优先处理较长的下游依赖链，不估算实际耗时。
- 默认查找项目中的 `.workbench/plan.json`。找不到时可体验示例，真实派发会拒绝隐式使用示例。可用 `--plan` 指定计划，用 `--state` 保存独立进度。
- 状态保存在计划旁边的 `*.state.json`。演示进度和网页另存的计划在工作目录的 `.workbench/` 下。建议按项目需要忽略该目录。更改已验证的计划前请先另存。
- 网页只监听 `127.0.0.1`，适合可信设备。用量和评测默认展示合成数据。仅在启动时通过 `serve --log 文件` 指定日志才会读取它。统计值仅供估算，工作台不会查询账户余额。
- 分享前检查路径、摘录和交接记录，过滤规则可能漏掉敏感内容。证据是否成立需要人工核验。

## 扩展与贡献

可参考[操作规范与技能](playbooks/README.md)、[来源与论文](library/SOURCES.md)、[离线实验](experiments/benchmarks.md)和[验证清单](VERIFICATION.md)。安装 Git 后，从源码目录运行 `python -m unittest discover -v`。开发检查见[贡献指南](CONTRIBUTING.md)，敏感问题请按[安全策略](SECURITY.md)私下报告。

Codex Flow 是独立社区项目，与 OpenAI 无隶属关系。项目采用 [MIT 许可证](LICENSE)。
