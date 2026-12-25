# Workflow templates · 工作流模板

Choose a plan in the editor, replace example paths and acceptance criteria, then validate the schedule before saving a copy. Use `codex-flow init --preview` to start from your own project's filenames instead.

| Task | English | 中文 |
|---|---|---|
| Add an export feature | [CSV export](en/feature.json) | [CSV 导出](feature.json) |
| Reproduce a race condition | [Concurrency fix](en/bugfix.json) | [并发故障修复](bugfix.json) |
| Inspect code without edits | [Code review](en/review.json) | [只读审查](review.json) |
| Evaluate research claims | [Evidence review](en/research.json) | [文献证据综述](research.json) |

Each pair shares a task graph. Only `build` tasks declare writes. Change the relative paths and review all prompts before use. The research example assumes that the maintainer has made the relevant sources available. See the [plan format](../docs/plan-format.md).

每对中英文模板共用一套依赖关系。请按项目修改路径和验收条件，核对简报后再派发。研究模板需要使用者准备实际来源，性能与并发结论也需要在目标项目中验证。
