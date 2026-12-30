# Try a parallel code review with Codex Flow

[English demo](https://dominciyue.github.io/codex-flow/?view=6.1.plan-test#workflow) · [中文演示](https://dominciyue.github.io/codex-flow/zh/?view=6.1.plan-test#workflow) · [Latest release](https://github.com/dominciyue/codex-flow/releases/latest)

## English

[Download the 1200 × 630 card](../../site/cover-en.png)

> Six agents, eight tasks, five waves. Can you remove a wave without adding another agent? I maintain Codex Flow, a local tool for planning code reviews and checking the evidence behind each answer.
>
> [Try the sample](https://dominciyue.github.io/codex-flow/?view=6.1.plan-test#workflow) without installing anything or connecting a repository. [What would you change in the selected brief before sending it?](https://github.com/dominciyue/codex-flow/discussions/1)

**Demo in 30 seconds**

1. Open the linked example. Two test tasks want the same file. Six slots still need five waves.
2. Turn off **Both tests edit one file**, then set the limit to three. Both limits now take four waves. This shows scheduling order only. Actual task duration varies.
3. Choose **Copy brief** and read the write scope. Ask which instruction needs clarification. For a real repository, [try `codex-flow brief --changed`](../../playbooks/changes.md#review-local-changes) to print read-only briefs for local edits.

## 简体中文

[下载 1200 × 630 分享图](../../site/cover-zh.png)

> 6 个代理做 8 项任务，要分 5 批。能不能不加代理，少排一批？我是 Codex Flow 的维护者，做这个本地工具是为了分配代码审查任务，方便大家逐条核实回答里的证据。
>
> [打开示例试一下](https://dominciyue.github.io/codex-flow/zh/?view=6.1.plan-test#workflow)，免安装，不用连接仓库。[把这份简报发给代理之前，你最想改哪句话？](https://github.com/dominciyue/codex-flow/discussions/1)

**30 秒演示**

1. 打开上面的示例。两项测试改到同一文件，6 路并行也要排 5 批。
2. 关掉 **两项测试写入同一文件**，改成 3 路并行。两种并行度都只需 4 批。批次只反映先后顺序，实际用时取决于各项任务的耗时。
3. 点 **复制简报**，核对允许修改的文件，问问试用者哪句话需要补充。想用自己的仓库试，可以[运行 `codex-flow brief --changed --lang zh`](../../playbooks/changes.md#中文速览)，给本地改动生成只读简报。
