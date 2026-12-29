"use strict";

window.FlowQuick = (() => {
  const words = {
    en: {
      title: "Quick find",
      search: "Find a task, ID or page",
      batch: "Next batch",
      tasks: "Tasks",
      jump: "Jump to",
      graph: "Dependency graph",
      briefs: "Wave briefs",
      empty: "No matches. Try a task ID or a page name.",
      close: "Close",
      move: "Navigate",
      select: "Open",
      ready: "Ready",
      running: "In progress",
      blocked: "Blocked",
      done: "Done",
      pending: "Waiting",
    },
    zh: {
      title: "快速查找",
      search: "搜索任务标题、ID 或页面",
      batch: "下一批",
      tasks: "任务",
      jump: "快速跳转",
      graph: "依赖图",
      briefs: "本批简报",
      empty: "没有匹配项。试试任务 ID 或页面名称。",
      close: "关闭",
      move: "移动",
      select: "打开",
      ready: "可开始",
      running: "进行中",
      blocked: "已阻塞",
      done: "已完成",
      pending: "等待依赖",
    },
  };

  function element(tag, className, text) {
    const node = document.createElement(tag);
    node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function entries(context, labels) {
    const { tasks = [], batch = [], statuses = {}, pages = {} } = context;
    const order = new Map(batch.map((id, i) => [id, i]));
    const next = [];
    const rest = [];
    for (const { id, title } of tasks) {
      const inBatch = order.has(id);
      const status = statuses[id];
      const group = inBatch ? next : rest;
      group.push({
        type: "task",
        value: id,
        title,
        status: ["ready", "running", "blocked", "done", "pending"].includes(status)
          ? status
          : "",
        group: inBatch ? labels.batch : labels.tasks,
      });
    }
    next.sort((a, b) => order.get(a.value) - order.get(b.value));
    const jumps = Object.entries(pages).map(([value, title]) => ({
      type: "page",
      value,
      title,
      group: labels.jump,
    }));
    for (const type of ["graph", "briefs"]) {
      jumps.push({ type, value: "", title: labels[type], group: labels.jump });
    }
    return [...next, ...jumps, ...rest];
  }

  function matches(items, query) {
    const term = query.trim().toLowerCase();
    if (!term) return items;
    const exact = [];
    const partial = [];
    for (const item of items) {
      const key = String(item.value === "" ? item.type : item.value).toLowerCase();
      const title = item.title.toLowerCase();
      if (key === term || title === term) exact.push(item);
      else if (key.includes(term) || title.includes(term)) partial.push(item);
    }
    return [...exact, ...partial];
  }

  function install({ getContext, onSelect }) {
    const dialog = document.createElement("dialog");
    dialog.id = "quickDialog";
    // The template is static. Workspace text is added only through DOM properties.
    dialog.innerHTML = `
      <div class="quick-search">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
          stroke-linecap="round" aria-hidden="true">
          <circle cx="10" cy="10" r="7"/><path d="M15 15l6 6"/>
        </svg>
        <input id="quickSearch" type="text" autocomplete="off" spellcheck="false"
          role="combobox" aria-controls="quickResults" aria-expanded="true"
          aria-autocomplete="list" enterkeyhint="go" autofocus />
        <button id="quickClose" type="button">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
            stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>
        </button>
      </div>
      <div id="quickResults" role="listbox"></div>
      <p id="quickEmpty" role="status" hidden></p>
      <div class="quick-help"></div>`;
    document.body.append(dialog);
    const input = dialog.querySelector("#quickSearch");
    const close = dialog.querySelector("#quickClose");
    const list = dialog.querySelector("#quickResults");
    const empty = dialog.querySelector("#quickEmpty");
    const help = dialog.querySelector(".quick-help");
    let labels, items, results, previous;
    let active = -1;
    let composing = false;

    function activate(index, scroll = true) {
      if (index === active) return;
      const current = list.querySelector('[aria-selected="true"]');
      if (current) current.setAttribute("aria-selected", "false");
      active = index;
      const option = list.querySelector("#quickOption-" + index);
      option.setAttribute("aria-selected", "true");
      input.setAttribute("aria-activedescendant", option.id);
      if (scroll) option.scrollIntoView({ block: "nearest" });
    }

    function render() {
      results = matches(items, input.value);
      active = -1;
      input.removeAttribute("aria-activedescendant");
      const fragment = document.createDocumentFragment();
      let group;
      results.forEach((item, index) => {
        if (item.group !== group) {
          group = item.group;
          const heading = element("div", "quick-heading", group);
          heading.setAttribute("role", "presentation");
          fragment.append(heading);
        }
        const option = element("div", "quick-option");
        option.id = "quickOption-" + index;
        option.dataset.index = index;
        option.dataset.type = item.type;
        option.dataset.value = item.value;
        option.setAttribute("role", "option");
        option.setAttribute("aria-selected", "false");
        const label = element("span", "quick-label", item.title);
        option.append(label);
        if (item.type === "task") {
          label.append(element("span", "quick-id", item.value));
          if (item.status) {
            const state = element("span", "quick-state " + item.status, labels[item.status]);
            option.append(state);
          }
        } else {
          const arrow = element("span", "quick-arrow", "→");
          arrow.setAttribute("aria-hidden", "true");
          option.append(arrow);
        }
        fragment.append(option);
      });
      list.replaceChildren(fragment);
      list.scrollTop = 0;
      empty.hidden = !!results.length;
      if (results.length) activate(0, false);
    }

    function open() {
      if (document.querySelector("dialog[open]")) return;
      const context = getContext();
      if (!context) return;
      previous = document.activeElement;
      composing = false;
      labels = context.language === "zh" ? words.zh : words.en;
      items = entries(context, labels);
      dialog.setAttribute("aria-label", labels.title);
      list.setAttribute("aria-label", labels.title);
      input.setAttribute("aria-label", labels.search);
      input.placeholder = labels.search;
      input.value = "";
      close.setAttribute("aria-label", labels.close);
      empty.textContent = labels.empty;
      help.replaceChildren();
      const hints = [
        ["↑ ↓", labels.move],
        ["Enter", labels.select],
        ["Esc", labels.close],
      ];
      for (const [key, text] of hints) {
        const hint = element("span", "quick-hint");
        hint.append(element("kbd", "", key), text);
        help.append(hint);
      }
      render();
      dialog.showModal();
      list.scrollTop = 0;
      input.focus({ preventScroll: true });
    }

    function dismiss(item) {
      if (!dialog.open) return;
      dialog.close();
      if (previous?.isConnected) previous.focus({ preventScroll: true });
      if (item) onSelect({ type: item.type, value: item.value });
    }

    input.addEventListener("input", render);
    input.addEventListener("compositionstart", () => (composing = true));
    input.addEventListener("compositionend", () => (composing = false));
    input.addEventListener("keydown", (event) => {
      if (composing || event.isComposing || event.keyCode === 229) return;
      const { key } = event;
      if (key === "Enter") {
        event.preventDefault();
        if (active >= 0) dismiss(results[active]);
      } else if (key === "ArrowUp" || key === "ArrowDown") {
        event.preventDefault();
        const n = results.length;
        if (n) activate((active + (key === "ArrowUp" ? -1 : 1) + n) % n);
      }
    });
    dialog.addEventListener("cancel", (event) => {
      event.preventDefault();
      if (!composing) dismiss();
    });
    close.addEventListener("click", () => dismiss());
    dialog.addEventListener("click", (event) => {
      if (event.target !== dialog) return;
      const box = dialog.getBoundingClientRect();
      const { clientX: x, clientY: y } = event;
      if (x < box.left || x > box.right || y < box.top || y > box.bottom)
        dismiss();
    });
    list.addEventListener("pointermove", (event) => {
      const option = event.target.closest('[role="option"]');
      if (option && event.pointerType === "mouse")
        activate(Number(option.dataset.index), false);
    });
    list.addEventListener("click", (event) => {
      const option = event.target.closest('[role="option"]');
      if (option) dismiss(results[Number(option.dataset.index)]);
    });
    document.addEventListener("keydown", (event) => {
      if (
        event.defaultPrevented ||
        event.repeat ||
        event.isComposing ||
        event.keyCode === 229 ||
        !(event.ctrlKey || event.metaKey) ||
        event.altKey ||
        event.shiftKey ||
        event.key.toLowerCase() !== "k" ||
        document.querySelector("dialog[open]")
      )
        return;
      const target = event.composedPath()[0];
      if (
        target.isContentEditable ||
        target.closest?.('input, textarea, select, [role="textbox"]')
      )
        return;
      event.preventDefault();
      open();
    });
    return { open };
  }

  return { install };
})();
