# Codex 并行工作流套件

在目标仓库中按需采用 [AGENTS 示例](AGENTS.example.md)。若已存在指令文件，只合并相关约定。四份技能目录可按需复制到目标项目的 `.agents/skills/` 下，并保留各自的目录名。这里提供的是可移植模板，工作台不会安装技能。

| 场景 | 技能 |
|---|---|
| 把需求拆成任务与依赖 | [task-decomposition](skills/task-decomposition/SKILL.md) |
| 为并行实现分配文件并核对集成范围 | [isolated-integration](skills/isolated-integration/SKILL.md) |
| 独立验收上游产物 | [independent-verification](skills/independent-verification/SKILL.md) |
| 换会话时恢复进度 | [context-handoff](skills/context-handoff/SKILL.md) |

适用于共享工作区中的并行探索、实现和独立验证。默认子代理只读；仅明确授权时 `build` 可写，且必须拥有独占 `writes`。主代理负责基础文档、取舍、集成和最终验证。

## 一次完整实例

目标：为 `src/report/` 增加 CSV 导出并保持 API 兼容。

```json
{"title":"CSV 导出","goal":"增加导出能力并验证兼容性","max_parallel":3,"tasks":[{"id":"explore","title":"定位入口","role":"explore","objective":"找数据模型、调用方和测试","depends_on":[],"reads":["src","tests"],"writes":[],"acceptance":["返回 file:line 证据"]},{"id":"build","title":"实现 CSV","role":"build","objective":"新增模块，不改公共契约","depends_on":["explore"],"reads":["src/report"],"writes":["src/report/csv_export.ts"],"acceptance":["覆盖转义与空值"]},{"id":"verify","title":"独立回归","role":"verify","objective":"核验实现和兼容性","depends_on":["build"],"reads":["src/report","tests"],"writes":[],"acceptance":["给出命令、输出和未覆盖项"]}]}
```

先读架构与导出测试，再让 explore 定位入口。审核证据后，由获授权的开发者按 build 的范围实现。检查差异，再交给 verify 独立复核。最后由负责人集成并运行相关测试。并发数和超时按团队预算与实际工具能力设定。

## 手动执行评测清单

- [ ] 已读基础文档并记录约束
- [ ] 任务角色、依赖、目标和验收项清晰
- [ ] `max_parallel` 不超过 6，且同批互不依赖
- [ ] 路径为相对路径、无通配符
- [ ] 非 build 的 `writes` 为空；build 写入彼此独占
- [ ] 简报包含独立执行所需的背景与停止条件
- [ ] 没有账号、额外 CLI、安装或设置假设
- [ ] 结果带 file:line、命令或原文证据
- [ ] 有独立 verify 覆盖边界和回归
- [ ] 主代理检查 diff、冲突并运行最终测试
- [ ] 记录未覆盖项、存疑推断和下一步交接
