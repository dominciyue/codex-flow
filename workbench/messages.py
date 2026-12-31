"""Presentation-layer translations for planner, state and usage diagnostics."""

import re

_EN = {
    "这条来源的判断没有变化": "This source already has the same assessment.",
    "请选择有验收记录的已完成任务": "Choose a completed task with recorded evidence.",
    "请输入不超过 240 个字符的单行问题标题": "Give the finding a one-line title of at most 240 characters.",
    "请选择本次验收中的一条证据": "Choose an evidence number from this completion.",
    "请选择影响程度与证据判断": "Select an impact and evidence assessment.",
    "请输入不超过 500 个字符的单行决定理由": "Give a one-line decision reason of at most 500 characters.",
    "请选择当前问题和处理方式": "Choose a current finding and a valid decision.",
    "建议修复前至少需要一项已确认的来源": "At least one confirmed source is required to recommend a fix.",
    "Git 无法核实仓库所有权。请核对目录所有权和 Git 信任设置。": (
        "Git could not verify repository ownership. Check the owner and Git trust settings."
    ),
    "无法读取 Git 改动。请在项目根目录检查 git status。": (
        "Could not read Git changes. Check git status at the repository root."
    ),
    "指定目录不是 Git 仓库": "Choose a Git repository with --root and check that Git is installed.",
    "只允许检查仓库根目录": "Run from the Git repository root or point --root to it.",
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
    "事件记录无效：当前任务与历史记录不一致": "Task progress differs from its history. Check the saved state before continuing.",
    "计划指纹不匹配": "This state belongs to a different plan. Restore the original plan or select a new --state file.",
    "状态任务与计划不匹配": "The task IDs in the state and plan differ.",
    "状态版本冲突": "The state has changed. Refresh and retry.",
    "复核记录无效": "Choose distinct answered tasks and supply your own summary and evidence.",
    "请为本次复核涉及的每个问题至多提交一个决定": "Choose at most one decision per issue in this review.",
    "复核内容已变化，请重新预览后再决定": "Review details changed. Preview the evidence again before deciding.",
    "回执已过期，无法批量验收": "This receipt is outdated. Check the latest progress on the board.",
    "该计划已更新，请刷新后检查最新状态": "The plan has changed. Refresh before trying again.",
    "工作台已更换，请刷新并核对当前计划": "The workspace changed. Refresh and check the current plan before continuing.",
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


_PLAN_HINTS = {
    "language": ("请选择 zh 或 en。", "Choose zh or en."),
    "text": ("请填写非空文本。", "Enter nonempty text."),
    "max_parallel": ("请填入 1 到 6 的整数。", "Use an integer from 1 to 6."),
    "tasks": (
        "请提供包含至少一个任务对象的列表。",
        "Provide a list of at least one task object.",
    ),
    "id": (
        "任务 ID 须以小写英文字母开头，只含小写英文字母、数字或连字符，最多 48 个字符。",
        "Start the ID with a lowercase letter. Use up to 48 characters from a-z, 0-9 and -.",
    ),
    "duplicate_id": (
        "任务 ID 重复，请改用唯一的 ID。",
        "Duplicate task ID. Choose a unique ID.",
    ),
    "task_id": ("请使用计划中已有的任务 ID。", "Use an existing task ID from the plan."),
    "duplicate_title": (
        "与任务 {ref} 的任务名重复，请修改其中一个标题。",
        "Duplicate title shared with task '{ref}'. Rename one of the tasks.",
    ),
    "role": (
        "请选择 explore、build、verify 或 research。",
        "Choose explore, build, verify or research.",
    ),
    "list": ("请使用列表，无内容时填 []。", "Use a list. Enter [] if empty."),
    "acceptance": (
        "请在列表中填写至少一条可验证的验收标准，每项都应为非空文本。",
        "List at least one testable acceptance criterion. Each entry must be nonempty text.",
    ),
    "build_writes": (
        "build 任务须在列表中写明至少一个要修改的相对路径。",
        "For a build task, list at least one relative path to modify.",
    ),
    "readonly_writes": (
        "只有 build 任务可以写入。请将 writes 设为 []，或将修改交给 build 任务。",
        "Only build tasks can write files. Set writes to [] or move the edits to a build task.",
    ),
    "dependency": (
        "请用计划中已有的任务 ID 表示依赖，无依赖时填 []。",
        "Use an existing task ID for each dependency. Enter [] for no dependencies.",
    ),
    "self_dependency": (
        "任务不能依赖自己，请从依赖列表中移除自身 ID。",
        "A task cannot depend on itself. Remove its own ID from the list.",
    ),
    "duplicate_dependency": (
        "依赖 {ref} 重复，请只保留一次。",
        "Duplicate dependency '{ref}'. Keep only one entry.",
    ),
    "unknown_dependency": (
        "找不到依赖任务 {ref}，请核对任务 ID 或移除该依赖。",
        "Unknown dependency '{ref}'. Correct the task ID or remove this dependency.",
    ),
    "path": (
        "请使用项目相对路径，如 src/main.py。用 / 分隔，避免 ..、通配符和保留字符。",
        "Use a project-relative path like src/main.py with / separators. "
        "Avoid .., wildcards and reserved characters.",
    ),
    "path_segment": (
        "请检查相对路径的各段，去掉空段、..、末尾的点或空格，避开系统保留名。",
        "Check each part of the relative path. Avoid empty parts, .., trailing dots "
        "or spaces, and reserved names.",
    ),
    "duplicate_path": (
        "路径重复，请只保留一项。比较路径时忽略大小写。",
        "Remove the duplicate path. Paths are compared case-insensitively.",
    ),
}


class PlanError(ValueError):
    """Only pass validated task IDs as context, never raw field values."""

    def __init__(self, field, task_id=None, code=None, *, ref=None, cycle=(), index=None):
        self.field = field
        self.task_id = task_id
        self.code = code or field
        self.ref = ref
        self.cycle = cycle
        self.index = index
        super().__init__(self.render("zh"))

    def render(self, language):
        en = language == "en"
        if self.cycle:
            ids = self.cycle
            if len(ids) > 64 or len(" -> ".join(ids)) > 320:
                ids = (*ids[:4], "...", *ids[-2:])
            route = " -> ".join(ids)
            if en:
                return (
                    f"Dependency cycle in depends_on ({route}). "
                    f"Check whether '{ids[0]}' needs '{ids[1]}'. "
                    "Remove or correct one dependency in the cycle."
                )
            return (
                f"字段 depends_on 非法（存在依赖环）{route}。"
                f"请检查 {ids[0]} 是否需要依赖 {ids[1]}，移除或修正环中的一条依赖。"
            )
        zh_hint, en_hint = _PLAN_HINTS[self.code]
        hint = (en_hint if en else zh_hint).format(ref=self.ref)
        item = ""
        if self.index is not None:
            name = "tasks" if self.field == "id" else self.field
            item = f" ({name}[{self.index}])" if en else f"（{name}[{self.index}]）"
        if en:
            where = f" in task '{self.task_id}'" if self.task_id else ""
            return f"Invalid field '{self.field}'{where}{item}. {hint}"
        where = f"（任务 {self.task_id}）" if self.task_id else ""
        return f"字段 {self.field} 非法{where}{item}。{hint}"


def diagnostic(exc, language):
    if isinstance(exc, PlanError):
        return exc.render(language)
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
