# 工作树改动归属核对器

`workbench.changes.inspect_changes(root, plan, task_ids=None)` 读取仓库根目录的
`git status --porcelain=v1 -z -uall` 快照，返回 `files`、`outside`、`ambiguous` 和
`warnings`。计划任务的 `writes` 按大小写不敏感的字面路径或目录前缀匹配；重命名会
同时列出新旧路径。`task_ids=None` 检查全部任务；空列表或未知任务 id 会报错。

此接口只读，不会暂存、提交或清理；结果仅描述本次观察到的工作树快照，不对旧改动
归责。
