# Review from your agent

[中文指南](#中文指南) · [Read the skill](../skills/codex-flow/SKILL.md) · [Download the ZIP](https://github.com/dominciyue/codex-flow/releases/download/v1.17.0/codex-flow-skill.zip)

## Codex

After [installing the CLI](../README.md#review-your-changes), run the following in a trusted project to add the skill for this project only.

```sh
codex-flow skill install --project .
codex-flow skill check --project .
```

Choose one scope. Omit `--project .` from both commands to install in your home directory instead. Neither command edits your agent config. The project installation adds three files which Git may show as untracked. For a clean review of another project use the home installation.

In [Codex CLI or the IDE](https://developers.openai.com/codex/skills/), open the project, type `$` and select `codex-flow`. If it does not appear, restart the client. Try this request.

> $codex-flow Review my uncommitted changes in parallel. What should I fix before merging? Cite the evidence and leave the files unchanged.

Look for affected behavior, source locations, actionable changes and missing checks. The host controls tool access and parallelism. When delegation is unavailable, the skill reviews each scope in the current session. Your agent may use its normal model allowance. The skill does not authorize a separate paid dispatch.

## Install without Python

Inspect the ZIP, then extract it into a **new** folder named `codex-flow` under the appropriate skills directory. The entry point should be `codex-flow/SKILL.md`, with `agents/` and `references/` next to it. The same files are available in [the repository](../skills/codex-flow). No installer script runs. With Git and file tools the host can review changes directly. Persistent plans, tracked decisions and offline exports require the CLI.

| Host | CLI flag | Project folder |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/skills/) | `--target codex` (default) | `.agents/skills/codex-flow` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `--target claude` | `.claude/skills/codex-flow` |
| [Cursor](https://cursor.com/docs/context/skills) | `--target cursor` | `.cursor/skills/codex-flow` |

The other two targets use the same portable instructions. Installation layout tests cover all three targets. Client discovery, allowed tools and behavior depend on your host. Avoid duplicate installations where a client reads more than one directory.

## What is checked

`codex-flow skill check --json` compares the three bundled files and reports `installed` (exit 0), `missing` or `different` (exit 1). A check never installs anything. Use the same scope and target as installation. An identical install is safe to repeat. If files differ, save your changes and move the old skill folder outside the discovery directory before reinstalling. To uninstall, move only that folder out of the directory. A file check cannot prove host activation.

`codex-flow brief --changed --json` returns version 1, language, counts in `coverage.included` and `coverage.total`, and an array of `briefs` with `id`, `reads` and `prompt`. The counts refer to changed paths outside `.workbench`. The briefs contain eligible paths and instructions only. Compare with Git status for omitted changes, including removed or filtered files. A clean tree or no eligible paths produces a diagnostic and exit 2. This preview ignores saved plans and never calls a model. [Read the scope limits](../playbooks/changes.md#review-local-changes).

Treat the host's review as a proposal. [Record decisions](findings.md) only after checking the evidence. Review your agent provider's data handling before opening private files.

## 中文指南

[安装 CLI](../README.zh-CN.md#先审查手头的改动) 后，在可信项目根目录运行 `codex-flow skill install --project .`，再用 `codex-flow skill check --project .` 核对文件。只想安装一次供所有项目使用，两条命令都去掉 `--project .`。项目内安装会新增三个文件，Git 可能将其列为未跟踪文件。

在 Codex 输入 `$`，选择 `codex-flow`，然后说：

> $codex-flow 请并行审查当前未提交的改动。哪些问题值得在合并前修复？列出依据，保持文件不变。

也可以[下载独立 Skill](https://github.com/dominciyue/codex-flow/releases/download/v1.17.0/codex-flow-skill.zip)，检查内容后解压到全新的 `.agents/skills/codex-flow/`，确保目录内直接包含 `SKILL.md`。没有安装 CLI 时，可使用宿主提供的 Git 和文件工具进行审查。需要保存计划、记录决定和导出报告时再安装 CLI。宿主控制并行能力与模型用量。

`skill check` 只核对文件，无法确认客户端是否已经加载。若内容有变动，安装器会拒绝覆盖。先备份并将旧目录移出扫描路径再安装。卸载时也只需移走这一目录。Claude Code 和 Cursor 可分别添加 `--target claude` 或 `--target cursor`，具体目录见上表。

`codex-flow brief --changed --json --lang zh` 提供可供代理使用的只读简报和覆盖数量，不读取已有计划、不保存进度。请用 Git 状态核对被过滤或删除的文件。审查意见仍需人工核验。
