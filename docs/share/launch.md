# Codex Flow 1.6 launch kit

[English demo](https://dominciyue.github.io/codex-flow/demo/) · [中文演示](https://dominciyue.github.io/codex-flow/zh/demo/) · [Release](https://github.com/dominciyue/codex-flow/releases/tag/v1.6.0)

## English

[Download the 1200 × 630 card](../../site/cover-en.png)

> Would six agents finish this review in fewer waves than three? Both need four. Make two tasks edit the same file and a fifth wave appears. Try Codex Flow’s eight-task plan in your browser, then download the JSON and check it locally.
>
> https://dominciyue.github.io/codex-flow/demo/

**Demo in 30 seconds**

1. Show three slots, four waves and the four-task green chain. Select six. The wave count holds at four.
2. Enable **Write to the same file**. Follow the dashed link between the two test tasks. They now occupy different waves.
3. Choose **Download plan**. In the download directory run `codex-flow capacity --plan flow-demo.json`. The fewest waves now take just two slots. The comparison describes scheduling, independent of task duration.

## 简体中文

[下载 1200 × 630 分享图](../../site/cover-zh.png)

> 8 项代码审查任务，用 3 个代理需要 4 批，开到 6 个还是 4 批。只改一条文件路径，两项测试就得错开，变成 5 批。打开 Codex Flow，试试你会怎么排。免安装，还能下载计划在本地复核。
>
> https://dominciyue.github.io/codex-flow/zh/demo/

**30 秒演示**

1. 从 3 路并行开始，沿着绿色依赖链数出 4 项任务。改为 6 路，批次数仍然是 4。
2. 打开 **写入同一文件**，沿虚线找出两项测试任务。它们必须分批执行。
3. 点 **下载计划**，在下载目录运行 `codex-flow capacity --plan flow-demo.json --lang zh`。现在只需 2 路就能排成 5 批。实际耗时还取决于每项任务的时长。
