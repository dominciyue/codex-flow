"""Presentation-layer translations for planner, state and usage diagnostics."""

import re

_EN = {
    "计划必须是对象": "The plan must be a JSON object.",
    "字段 depends_on 非法（存在依赖环）": "Dependency cycle. Check depends_on for circular references.",
    "计划结构无效": "Invalid plan structure.",
    "计划任务无效": "Invalid task in plan.",
    "计划依赖无效": "Invalid dependency in plan.",
    "计划读写范围无效": "Invalid read or write scope.",
    "任务状态或证据无效": "Invalid task state or evidence.",
    "状态文件无效": "Cannot read the state file. Check its encoding and JSON syntax.",
    "任务状态无效": "Invalid task state.",
    "状态版本或事件记录无效": "Invalid revision or event history.",
    "事件记录无效": "Invalid history entry.",
    "计划指纹不匹配": "This state belongs to a different plan. Restore the original plan or select a new --state file.",
    "状态任务与计划不匹配": "The task IDs in the state and plan differ.",
    "状态版本冲突": "The state has changed. Refresh and retry.",
    "该计划已更新，请刷新后检查最新状态": "The plan has changed. Refresh before trying again.",
    "找不到计划，请刷新": "Plan not found. Refresh to reload the list.",
    "工作台每个计划最多容纳 200 项任务": "The editor accepts up to 200 tasks per plan.",
    "任务依赖未完成": "Complete this task's dependencies first.",
    "已达到最大并行数": "Parallel limit reached. Finish an active task first.",
    "任务读写范围冲突": "A running task has a conflicting file scope.",
    "任务、动作和说明应为文字": "The task ID, action and note must be text.",
    "任务不存在": "Unknown task. Check the ID with status.",
    "不支持的动作": "Unsupported action.",
    "任务未就绪": "This task is not ready to start.",
    "只有运行中任务才能完成": "Start the task before finishing it.",
    "完成必须提供总结": "Add a summary to finish this task.",
    "完成必须提供非空证据字符串列表": "Provide at least one nonempty piece of evidence.",
    "只有运行中任务才能阻塞": "Only a running task can be blocked.",
    "阻塞必须提供原因": "Give a reason for blocking the task.",
    "只有阻塞任务才能重试": "Only a blocked task can be retried.",
    "只有已完成任务才能重开": "Only a completed task can be reopened.",
    "重开必须提供原因": "Give a reason for reopening the task.",
    "存在运行中的下游任务，不能重开": "Stop running downstream tasks before reopening this task.",
    "端口范围为 0 到 65535": "Choose a port from 0 to 65535.",
    "请使用同一周内递减的剩余百分比和正时间间隔": "Enter non-increasing remaining percentages from one window and a positive duration.",
    "目标剩余应在 0 至 100 之间": "Use a target between 0 and 100.",
    "多个文件来自同一会话，请只选最完整的一个": "Duplicate session. Keep only the most complete log for each session.",
}


def diagnostic(exc, language):
    message = str(exc)
    if language != "en":
        return message
    if message in _EN:
        return _EN[message]
    match = re.fullmatch(r"字段 (\w+) 非法(?:（任务 (.*)）)?", message)
    if match:
        field, task = match.groups()
        where = f" in task {task!r}" if task else ""
        return f"Invalid field '{field}'{where}. Check the plan format."
    if message.startswith("未知任务 "):
        return "Unknown task " + message.removeprefix("未知任务 ")
    if message.startswith("状态正被写入"):
        return "State file locked. Check for active writers before inspecting the .lock file."
    if message.startswith("请检查 ") and "UTF-8" in message:
        return "Check UTF-8 encoding and JSON syntax in " + message.removeprefix(
            "请检查 "
        ).replace(" 的 UTF-8 编码和 JSON 格式，", ". ")
    return message
