# 核验说明

11 条基础笔记与 8 个专题实验共用一套检索入口。每个专题的来源随正文收录在 `library/labs/*.json`，小型实验只复现文中所述的本地行为。

## 专题实验的原始资料

- [LLMCompiler](https://proceedings.mlr.press/v235/kim24y.html) 与 [Concurrent Control with Readers and Writers](https://doi.org/10.1145/362759.362813) 支持规划和读写协作的背景说明。
- [Generative Agents](https://arxiv.org/abs/2304.03442) 与 [Lost in the Middle](https://arxiv.org/abs/2307.03172) 分别讨论记忆取回和长上下文。
- [RAG](https://arxiv.org/abs/2005.11401) 和下方 RAGChecker 用于检索及评测专题。
- [SWE-bench](https://arxiv.org/abs/2310.06770) 与 [Optimal Self-Consistency](https://arxiv.org/abs/2511.12309) 分别提供可执行验收和预算分配的研究背景。

本库11条笔记保留原有id与字段结构。官方页面用于产品事实，论文用于研究证据；流程、预算、权限与隔离表述均是工程建议，不是产品承诺。

## 来源索引

- [Subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents)：并行代理的适用性与额外token成本。
- [Customization](https://learn.chatgpt.com/docs/customization/overview)：AGENTS.md、Skills与MCP定位。
- [Best practices](https://learn.chatgpt.com/guides/best-practices)：AGENTS.md分层与规则实践。
- [Build skills](https://developers.openai.com/plugins/build/skills)：Skill构成。
- [Harness engineering](https://openai.com/index/harness-engineering/)：上下文管理与worktree工程案例。
- [Codex Prompting Guide](https://developers.openai.com/cookbook/examples/gpt-5/codex_prompting_guide)：提示、检查和diff实践。
- [About ChatGPT Pro tiers](https://help.openai.com/en/articles/9793128-about-chatgpt-pro-tiers)：Pro层级、共享限制和credits。
- [Pricing](https://learn.chatgpt.com/docs/pricing)：方案、计费和worktree可用性。
- [RAGChecker](https://proceedings.neurips.cc/paper_files/paper/2024/hash/27245589131d17368cccdfa990cbf16e-Abstract-Datasets_and_Benchmarks_Track.html)：RAG检索与生成诊断指标。
- [Evaluation of RAG: A Survey](https://arxiv.org/abs/2405.07437)：RAG评估指标综述。
- [Reflexion](https://arxiv.org/abs/2303.11366)：反馈文字化与记忆研究。
- [ReAct](https://arxiv.org/abs/2210.03629)：推理、行动、观察交替研究。

## 限制

产品名称、价格、额度和功能会更新，使用前应再次打开链接。论文结果来自特定实验设置，不能直接推出某个仓库、模型或RAG系统的效果。笔记中的适用范围、失败分支、预算与权限建议需要按实际环境验证；没有来源支持的固定默认值和安全保证已删除。
