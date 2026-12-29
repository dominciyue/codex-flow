"use strict";

window.FlowReview = (() => {
  const words = {
    en: {
      drop: "Drop a JSON file here",
      source:
        "Choose a dispatch receipt, up to 512 KiB. Only run this command after a preview. It starts Codex and may use account quota.",
      choose: "Choose JSON file",
      replace: "Replace file",
      example: "Try an example",
      one: "Drop one result file at a time.",
      preview: "Preview in your terminal",
      hint: "See the proposed tasks and prompts without starting a model.",
      readOnly:
        "Review only. This page never runs tasks or accepts results automatically.",
      clear: "Clear",
      revision: "Dispatch revision",
      stale: "Outdated results",
      changed:
        "Workflow progress has changed since dispatch. Check the latest state on the board before using these results.",
      results: "Results",
      ok: "Answered",
      error: "Failed",
      timeout: "Timed out",
      task: "View on board",
      criteria: "Acceptance criteria",
      answer: "Full answer",
      failure: "Error details",
      copy: "Copy answer",
      copyError: "Copy error",
      seconds: "s",
    },
    zh: {
      drop: "拖放一个 JSON 文件到这里",
      source:
        "选择派发回执，最大 512 KiB。下方命令会启动 Codex 并可能消耗额度，请先预览再决定是否执行。",
      choose: "选择 JSON 文件",
      replace: "更换文件",
      example: "试用示例",
      one: "请一次只拖入一个结果文件。",
      preview: "在终端预览",
      hint: "查看待派发的任务和提示词，不会启动模型。",
      readOnly: "此页仅供复核，不会执行任务或自动验收。",
      clear: "清空",
      revision: "派发版本",
      stale: "结果已过期",
      changed:
        "派发后工作流进度已变化，请先在看板核对最新状态，再使用这些结果。",
      results: "结果",
      ok: "已回答",
      error: "失败",
      timeout: "超时",
      task: "在看板查看",
      criteria: "验收条件",
      answer: "回答全文",
      failure: "错误详情",
      copy: "复制回答",
      copyError: "复制错误",
      seconds: "秒",
    },
  };

  function element(tag, className, text) {
    const node = document.createElement(tag);
    node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function button(action, label, handler) {
    const node = element("button", "review-" + action, label);
    node.type = "button";
    node.dataset.review = action;
    node.addEventListener("click", handler);
    return node;
  }

  // The host owns file validation and loading. Pass through the original File.
  function filePicker(root, labels, onFile, loaded) {
    const input = element("input", "review-file");
    input.type = "file";
    input.accept = ".json,application/json";
    input.hidden = true;
    input.dataset.review = "file";
    input.setAttribute("aria-label", labels.choose);
    const warning = element("div", "review-warning");
    warning.setAttribute("role", "alert");
    function receive(files) {
      warning.textContent = files.length > 1 ? labels.one : "";
      if (files.length === 1) onFile(files[0]);
    }
    input.addEventListener("change", () => {
      receive(input.files);
      input.value = "";
    });
    root.dataset.review = "drop";
    root.addEventListener("dragover", (event) => {
      event.preventDefault();
      root.classList.add("review-dragging");
    });
    root.addEventListener("dragleave", (event) => {
      if (!root.contains(event.relatedTarget))
        root.classList.remove("review-dragging");
    });
    root.addEventListener("drop", (event) => {
      event.preventDefault();
      root.classList.remove("review-dragging");
      receive(event.dataTransfer.files);
    });
    root.append(input, warning);
    return button("choose", loaded ? labels.replace : labels.choose, () =>
      input.click(),
    );
  }

  function emptyState(root, labels, choose, onExample, data) {
    const drop = element("div", "review-drop");
    const mark = element("span", "review-mark", "{ }");
    mark.setAttribute("aria-hidden", "true");
    const source = element("p", "review-source", labels.source);
    const planArg = /^[0-9a-f]{16}$/.test(data.key)
      ? " --plan .workbench/plans/" + data.key + ".json"
      : "";
    if (typeof onExample === "function")
      source.textContent =
        labels === words.zh
          ? "点击试用示例或导入当前计划的回执。仅在本机复核，无需登录。"
          : "Try an example or choose a receipt for this plan. Local review needs no account.";
    else if (data.custom_target) {
      source.textContent =
        labels === words.zh
          ? "选择与当前计划和进度文件对应的原始回执。预览时请沿用启动看板时的 --plan 和 --state 参数。"
          : "Choose a receipt for this plan and state. Reuse the board’s --plan and --state options when previewing.";
    } else
      source.append(
        element(
          "code",
          "",
          "codex-flow dispatch" + planArg + " --execute --save review.json",
        ),
      );
    const actions = element("div", "review-actions");
    actions.append(choose);
    if (typeof onExample === "function")
      actions.append(button("example", labels.example, () => onExample()));
    drop.append(mark, element("h2", "", labels.drop), source, actions);
    const preview = element("div", "review-preview");
    const help = element("div", "");
    help.append(
      element("h3", "", labels.preview),
      element("p", "", labels.hint),
    );
    preview.append(
      help,
      element(
        "code",
        "",
        "codex-flow dispatch" +
          (data.custom_target && !planArg ? " --help" : planArg),
      ),
    );
    root.append(drop, preview);
  }

  function statusLabel(labels, status, count) {
    const badge = element("span", "review-status", labels[status]);
    badge.dataset.status = status;
    if (count != null) badge.append(element("strong", "", count));
    return badge;
  }

  function summary(root, labels, receipt, choose, onClear) {
    const bar = element("div", "review-summary");
    const totals = element("div", "review-totals");
    totals.append(
      element("strong", "", labels.results + " · " + receipt.results.length),
    );
    if (receipt.example)
      totals.append(
        element(
          "span",
          "review-sample",
          labels === words.zh ? "合成示例" : "Synthetic example",
        ),
      );
    for (const status of ["ok", "error", "timeout"]) {
      const count = receipt.results.filter(
        (row) => row.status === status,
      ).length;
      if (count) totals.append(statusLabel(labels, status, count));
    }
    const actions = element("div", "review-actions");
    actions.append(
      choose,
      button("clear", labels.clear, () => onClear()),
    );
    bar.append(totals, actions);
    root.append(bar);
    if (receipt.stale) {
      const warning = element("div", "review-stale");
      warning.dataset.review = "stale";
      warning.setAttribute("role", "alert");
      warning.append(
        element("strong", "", labels.stale),
        element("span", "", labels.changed),
      );
      root.append(warning);
    }
  }

  function results(
    root,
    labels,
    { data, receipt, onTask, onCopy, selectedId, onSelect },
  ) {
    const tasks = new Map(data.plan.tasks.map((task) => [task.id, task]));
    const layout = element("div", "review-layout");
    const list = element("div", "review-list");
    list.setAttribute("role", "group");
    list.setAttribute("aria-label", labels.results);
    const detail = element("div", "review-detail");
    const rows = receipt.results;
    const duration = (row) =>
      Number(row.seconds.toFixed(3)) + " " + labels.seconds;
    const choices = rows.map((row, index) => {
      const item = button("result", null, () => select(index));
      item.dataset.reviewId = row.id;
      const meta = element("span", "review-meta");
      meta.append(
        statusLabel(labels, row.status),
        element("small", "", duration(row)),
      );
      const title = tasks.get(row.id).title;
      item.title = title;
      item.append(
        element("span", "review-id", row.id),
        element("strong", "review-name", title),
        meta,
      );
      return item;
    });

    function select(index) {
      choices.forEach((choice, i) =>
        choice.setAttribute("aria-pressed", String(i === index)),
      );
      const row = rows[index];
      onSelect?.(row.id);
      const task = tasks.get(row.id);
      const ok = row.status === "ok";
      const text = ok ? row.answer : row.error;
      const top = element("div", "review-top");
      const meta = element("div", "review-meta");
      meta.append(
        element("span", "review-id", row.id),
        statusLabel(labels, row.status),
        element("small", "", duration(row)),
      );
      top.append(
        meta,
        button("task", labels.task, () => onTask(row.id)),
      );
      const heading = element("h2", "review-title", task.title);
      heading.setAttribute("aria-live", "polite");
      const criteria = element("ul", "review-criteria");
      for (const value of task.acceptance)
        criteria.append(element("li", "", value));
      const output = element("div", "review-output");
      const label = ok ? labels.answer : labels.failure;
      output.append(
        element("h3", "", label),
        button("copy", ok ? labels.copy : labels.copyError, () => onCopy(text)),
      );
      const body = element("pre", "review-text", text);
      body.dataset.review = ok ? "answer" : "error";
      body.tabIndex = 0;
      body.setAttribute("aria-label", label);
      detail.replaceChildren(
        top,
        heading,
        element("h3", "", labels.criteria),
        criteria,
        output,
        body,
      );
    }

    list.append(...choices);
    select(
      Math.max(
        0,
        rows.findIndex((row) => row.id === selectedId),
      ),
    );
    layout.append(list, detail);
    root.append(layout);
  }

  function mount(container, options) {
    if (!container) return;
    const { language, receipt, onFile, onExample, onClear } = options;
    const labels = language === "zh" ? words.zh : words.en;
    const root = element("div", "flow-review");
    const choose = filePicker(root, labels, onFile, !!receipt);
    if (receipt) {
      summary(root, labels, receipt, choose, onClear);
      results(root, labels, options);
    } else {
      emptyState(root, labels, choose, onExample, options.data);
    }
    const note = element("p", "review-note", labels.readOnly);
    if (receipt)
      note.append(
        element("span", "", labels.revision + " " + receipt.revision),
      );
    root.append(note);
    container.replaceChildren(root);
  }

  return { mount };
})();
