"use strict";

window.FlowResume = (() => {
  const words = {
    en: {
      heading: "Resume work",
      last: "Last activity",
      actions: {
        start: "Started",
        finish: "Completed",
        block: "Blocked",
        retry: "Requeued",
        reopen: "Reopened",
        finding: "Assessed finding",
        decide: "Recorded decision",
      },
      running: "Continue",
      ready: "Next up",
      blocked: "Review blocker",
      waiting: "Review task",
      done: "All tasks complete",
      blockers: (n) => `${n} blocked`,
      batch: "Next batch",
      report: "Handoff",
      open: "View handoff",
    },
    zh: {
      heading: "继续工作",
      last: "上次操作",
      actions: {
        start: "已开始",
        finish: "已完成",
        block: "已标记阻塞",
        retry: "已重新排队",
        reopen: "已重开",
        finding: "已登记发现",
        decide: "已记录决定",
      },
      running: "继续",
      ready: "下一项",
      blocked: "查看阻塞",
      waiting: "查看等待原因",
      done: "全部任务已完成",
      blockers: (n) => `${n} 项阻塞`,
      batch: "下一批",
      report: "交接记录",
      open: "查看交接记录",
    },
  };

  function element(tag, className, text) {
    const node = document.createElement(tag);
    node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function choose({ plan, state, statuses, batch }, tasks, labels) {
    const blocked = plan.tasks.filter((task) => statuses[task.id] === "blocked");
    const running = plan.tasks.find((task) => statuses[task.id] === "running");
    const history = state.history || [];
    let last, active, blocker;
    // History is append-only. A later reopen can invalidate earlier task activity.
    for (let i = history.length - 1; i >= 0; i--) {
      const event = history[i];
      if (
        !tasks.has(event?.task) ||
        !Object.hasOwn(labels.actions, event.action)
      )
        continue;
      last ||= event;
      if (statuses[event.task] === "running") active ||= event.task;
      if (statuses[event.task] === "blocked") blocker ||= event.task;
      if ((active || !running) && (blocker || !blocked.length)) break;
    }
    active ||= running?.id;
    blocker ||= blocked[0]?.id;

    // Only the scheduled batch has passed the capacity and file conflict checks.
    const ready = batch.filter(
      (id) => tasks.has(id) && statuses[id] === "ready",
    );
    const next = ready.includes(last?.task) ? last.task : ready[0];
    const waiting = plan.tasks.find((task) => statuses[task.id] !== "done");
    const id = active || (last?.task === blocker && blocker) || next || blocker;
    return {
      last,
      id: id || waiting?.id,
      mode: id ? statuses[id] : waiting ? "waiting" : "done",
      blocker,
      blockedCount: blocked.length,
      next,
    };
  }

  function mount(container, { data, language, onTask, onReport }) {
    if (!container) return;
    container.replaceChildren();
    if (!(data?.state?.revision > 0) || !data.plan.tasks.length) return;
    const labels = language === "zh" ? words.zh : words.en;
    const tasks = new Map(data.plan.tasks.map((task) => [task.id, task.title]));
    const { last, id, mode, blocker, blockedCount, next } = choose(
      data,
      tasks,
      labels,
    );
    const bar = element("section", "resume-bar");
    bar.setAttribute("aria-label", labels.heading);
    const info = element("div", "resume-info");
    if (last) {
      const date = new Date(last.at);
      const stamp = Number.isFinite(date.getTime())
        ? date.toLocaleString(language, {
            month: "short",
            day: "numeric",
            hour: "2-digit",
            minute: "2-digit",
          })
        : "";
      const activity = `${labels.actions[last.action]} · ${tasks.get(last.task)}`;
      const summary = element("div", "resume-activity", activity);
      summary.title = activity;
      info.append(
        element(
          "div",
          "resume-meta",
          stamp ? `${labels.last} · ${stamp}` : labels.last,
        ),
        summary,
      );
    } else {
      info.append(element("div", "resume-activity", labels.heading));
    }

    const actions = element("div", "resume-actions");
    function taskButton(taskId, label, primary = false) {
      const button = element(
        "button",
        primary ? "resume-main" : "resume-shortcut",
        label,
      );
      button.type = "button";
      button.dataset.resumeTask = taskId;
      const title = tasks.get(taskId);
      button.title = `${label} · ${title}`;
      button.setAttribute("aria-label", button.title);
      if (primary) button.append(element("span", "resume-title", title));
      button.addEventListener("click", () => onTask(taskId));
      actions.append(button);
    }

    if (id) {
      taskButton(id, labels[mode], true);
      if (blocker && blocker !== id)
        taskButton(blocker, labels.blockers(blockedCount));
      else if (mode === "blocked" && next) taskButton(next, labels.batch);
    } else {
      actions.append(element("strong", "resume-done", labels.done));
    }
    const report = element(
      "button",
      id ? "resume-report" : "resume-main",
      id ? labels.report : labels.open,
    );
    report.type = "button";
    report.dataset.resumeReport = "";
    report.addEventListener("click", () => onReport());
    actions.append(report);
    bar.append(info, actions);
    container.append(bar);
  }

  return { mount };
})();
