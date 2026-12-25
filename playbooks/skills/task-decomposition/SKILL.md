---
name: task-decomposition
description: 将复杂工作拆成可并行、可验收且路径隔离的 Codex 任务，并生成 plan.json。
---

# 任务拆分

复杂、跨文件或需要独立核验时使用；小文件不拆分。主代理先完整阅读架构、设计和交接文档，再按依赖分组。`role` 只能是 `explore|build|verify|research`；只有 `build` 可以写且必须声明 `writes`。路径必须是项目相对文件或目录，不含通配符。

```json
{"title":"功能交付","goal":"一句话目标","max_parallel":3,"tasks":[{"id":"scan","title":"现状检索","role":"explore","objective":"定位入口与约束","depends_on":[],"reads":["src"],"writes":[],"acceptance":["返回 file:line 证据"]},{"id":"impl","title":"实现","role":"build","objective":"按已确认接口修改","depends_on":["scan"],"reads":["src/api.ts"],"writes":["src/feature"],"acceptance":["相关测试通过"]}]}
```
