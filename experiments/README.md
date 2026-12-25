# 工作流对照评估

`workbench.experiments.compare(rows)` 是 Python 3.11+ 标准库模块，输入每个用例的 baseline/candidate 配对记录，返回合计与 `candidate-baseline` 差值。`passed` 是通过样本数；耗时、token、重试越少越好，成功数越多越好。字段、类型、非负值、重复和缺组均严格校验，错误为中文 `ValueError`。

## 可复现实测流程

冻结同一组用例、提示词、模型/温度、工具权限、超时、并发上限和验收规则；记录每次完整 wall-clock 秒数、总 token、是否通过、重试次数。随机化或交替运行单代理与多代理，每个条件每个 case 做相同次数重复；失败样本也必须记录。清理会改变结果的缓存，或采用等价冷启动/预热；不要把子任务 token 和汇总 token 重复计入，明确计数边界。盲化 case/variant 标签后评分，保留原始记录和环境元数据；运行 `python -m unittest discover -v` 后将记录传给 `compare`。

结果是这组实验的工程指标，不等于账户额度、账单价格或平台配额；token 口径与计费口径可能不同。`example.json` 是合成示例，不是真实日志，也不调用模型。
