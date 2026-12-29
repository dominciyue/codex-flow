(() => {
  "use strict";

  const copy = (value) =>
    typeof structuredClone === "function"
      ? structuredClone(value)
      : JSON.parse(JSON.stringify(value));

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function button(action, text, handle) {
    const node = element("button", "", text);
    node.type = "button";
    node.dataset.action = action;
    node.addEventListener("click", handle);
    return node;
  }

  function option(value, text) {
    const node = element("option", "", text);
    node.value = value;
    return node;
  }

  function field(parent, key, label, tag = "input") {
    const wrapper = element("label", "pf-field");
    const control = element(tag);
    control.dataset.field = key;
    wrapper.append(element("span", "", label), control);
    parent.append(wrapper);
    return control;
  }

  function textField(parent, key, label, value, update, rows = 0) {
    const input = field(parent, key, label, rows ? "textarea" : "input");
    if (rows) input.rows = rows;
    input.value = value ?? "";
    input.addEventListener("input", () => update(input.value));
    return input;
  }

  function selectField(parent, key, label, value, choices, update) {
    const select = field(parent, key, label, "select");
    if (!choices.has(value)) select.append(option("", value ?? "—"));
    for (const [id, title] of choices) select.append(option(id, title));
    select.value = choices.has(value) ? String(value) : "";
    select.addEventListener("change", () => update(select.value));
    return select;
  }

  // A task cannot wait for a task that already waits for it, even indirectly.
  function dependents(tasks, id) {
    const edges = new Map();
    for (const task of tasks) {
      for (const dep of task.depends_on ?? []) {
        if (!edges.has(dep)) edges.set(dep, []);
        edges.get(dep).push(task.id);
      }
    }
    const seen = new Set([id]);
    for (const current of seen) {
      for (const next of edges.get(current) ?? []) seen.add(next);
    }
    return seen;
  }

  function mount(container, { plan, language, onChange, selectedId }) {
    const t = (en, zh) => (language === "zh" ? zh : en);
    const root = element("div", "flow-plan-form");
    root.lang = t("en", "zh");
    container.replaceChildren(root);

    const draft = copy(plan);
    const tasks = draft?.tasks;
    const lists = ["depends_on", "reads", "writes", "acceptance"];
    const ids = new Set();
    function editableTask(task) {
      if (!task || typeof task !== "object" || Array.isArray(task))
        return false;
      // Renaming or deleting a duplicate ID would make its references ambiguous.
      if (ids.has(task.id)) return false;
      ids.add(task.id);
      return lists.every(
        (key) =>
          !(key in task) ||
          (Array.isArray(task[key]) &&
            task[key].every((item) => typeof item === "string")),
      );
    }
    if (!Array.isArray(tasks) || !tasks.every(editableTask)) {
      root.append(
        element(
          "p",
          "pf-warning",
          t(
            "Check task IDs and list fields in JSON. Each task needs a unique ID.",
            "请在 JSON 中检查任务 ID 和列表字段。每项任务的 ID 必须唯一。",
          ),
        ),
      );
      return;
    }
    let index = Math.max(
      0,
      tasks.findIndex((task) => task.id === selectedId),
    );
    function notify() {
      if (root.parentNode === container)
        onChange(copy(draft), tasks[index]?.id);
    }
    function set(object, key, value) {
      object[key] = value;
      notify();
    }

    const overview = element("div", "pf-row");
    root.append(overview);
    textField(
      overview,
      "title",
      t("Plan title", "计划标题"),
      draft.title,
      (value) => set(draft, "title", value),
    );
    selectField(
      overview,
      "max_parallel",
      t("Parallel limit", "并行上限"),
      draft.max_parallel,
      new Map([1, 2, 3, 4, 5, 6].map((n) => [n, n])),
      (value) => set(draft, "max_parallel", Number(value)),
    );
    textField(
      root,
      "goal",
      t("Plan goal", "计划目标"),
      draft.goal,
      (value) => set(draft, "goal", value),
      2,
    );

    const toolbar = element("div", "pf-toolbar");
    const heading = element("h3");
    const add = button("add-task", t("+ Add task", "＋ 新增任务"), addTask);
    const remove = button("delete-task", t("Delete", "删除任务"), deleteTask);
    toolbar.append(heading, add, remove);
    root.append(toolbar);
    const picker = field(
      root,
      "selectedId",
      t("Edit task", "选择任务"),
      "select",
    );
    const details = element("div", "pf-details");
    root.append(details);
    picker.addEventListener("change", () => {
      index = picker.selectedIndex;
      renderTask();
      notify();
    });

    function taskName(task) {
      return (task.title || t("Untitled", "未命名")) + " · " + task.id;
    }

    function addTask() {
      const ids = new Set(
        tasks.flatMap((task) => [task.id, ...(task.depends_on ?? [])]),
      );
      const titles = new Set(
        tasks.map((task) => String(task.title).trim().toLowerCase()),
      );
      let n = 1;
      const name = () => t("Task ", "任务 ") + n;
      while (ids.has("task-" + n) || titles.has(name().toLowerCase())) n++;
      index = tasks.length;
      tasks.push({
        id: "task-" + n,
        title: name(),
        role: "explore",
        objective: "",
        depends_on: [],
        reads: [],
        writes: [],
        acceptance: [],
      });
      const title = renderTask();
      title.focus();
      title.select();
      notify();
    }

    function deleteTask() {
      if (tasks.length < 2) return;
      const task = tasks[index];
      const affected = tasks.filter(
        (item) => item !== task && item.depends_on?.includes(task.id),
      );
      let message = t(
        "Delete “" + taskName(task) + "”?",
        "删除“" + taskName(task) + "”？",
      );
      if (affected.length) {
        message +=
          "\n\n" +
          t(
            "This also removes its dependency link from the following tasks.",
            "以下任务也将解除对它的依赖。",
          ) +
          "\n" +
          affected.map(taskName).join("\n");
      }
      if (!window.confirm(message)) return;
      for (const item of affected) {
        item.depends_on = item.depends_on.filter((id) => id !== task.id);
      }
      tasks.splice(index, 1);
      index = Math.min(index, tasks.length - 1);
      renderTask();
      picker.focus();
      notify();
    }

    function renderTask() {
      heading.textContent = t("Tasks", "任务") + " (" + tasks.length + ")";
      remove.disabled = tasks.length < 2;
      remove.title = remove.disabled
        ? t("Keep at least one task", "至少保留一项任务")
        : "";
      picker.disabled = !tasks.length;
      picker.replaceChildren(
        ...tasks.map((task) => option(task.id, taskName(task))),
      );
      picker.selectedIndex = index;
      details.replaceChildren();
      const task = tasks[index];
      if (!task) {
        details.append(
          element(
            "p",
            "pf-note",
            t("Add your first task.", "请新增第一项任务。"),
          ),
        );
        return;
      }
      const current = picker.options[index];
      const title = textField(
        details,
        "task.title",
        t("Task title", "任务标题"),
        task.title,
        (value) => {
          task.title = value;
          current.textContent = taskName(task);
          notify();
        },
      );
      const row = element("div", "pf-row");
      details.append(row);
      const id = field(row, "task.id", t("Task ID", "任务 ID"));
      id.value = task.id ?? "";
      id.spellcheck = false;
      id.autocapitalize = "none";
      id.pattern = "[a-z][a-z0-9\\-]{0,47}";
      const roles = new Map([
        ["explore", t("Explore", "探索")],
        ["build", t("Build", "开发")],
        ["verify", t("Verify", "验证")],
        ["research", t("Research", "调研")],
      ]);
      selectField(
        row,
        "task.role",
        t("Role", "角色"),
        task.role,
        roles,
        (value) => {
          task.role = value;
          updateWriteHint();
          notify();
        },
      );
      const warning = element("p", "pf-warning");
      warning.setAttribute("role", "alert");
      details.append(warning);
      id.addEventListener("input", () => {
        const next = id.value;
        let error = "";
        if (!/^[a-z][a-z0-9-]{0,47}$/.test(next)) {
          error = t(
            "Start with a lowercase letter. Use up to 48 lowercase letters, digits or hyphens.",
            "以小写字母开头，仅用小写字母、数字或连字符，最多 48 个字符。",
          );
        } else if (tasks.some((other) => other !== task && other.id === next)) {
          error = t("That ID is already in use.", "该 ID 已被使用。");
        }
        id.setCustomValidity(error);
        warning.textContent = error
          ? error + t(" Current ID is ", " 当前 ID 为 ") + task.id
          : "";
        if (error || next === task.id) return;
        for (const item of tasks) {
          if (item.depends_on?.includes(task.id)) {
            item.depends_on = item.depends_on.map((dep) =>
              dep === task.id ? next : dep,
            );
          }
        }
        task.id = next;
        current.value = next;
        current.textContent = taskName(task);
        if (task.depends_on?.includes(next)) {
          const replacement = dependencyList(task);
          dependencies.replaceWith(replacement);
          dependencies = replacement;
        }
        notify();
      });
      textField(
        details,
        "task.objective",
        t("Objective", "任务目标"),
        task.objective,
        (value) => set(task, "objective", value),
        2,
      );
      let dependencies = dependencyList(task);
      details.append(dependencies);

      const paths = element("div", "pf-paths");
      details.append(paths);
      function lines(parent, key, label, placeholder) {
        const input = textField(
          parent,
          "task." + key,
          label,
          (task[key] ?? []).join("\n"),
          (value) => {
            task[key] = value
              .split(/\r?\n/)
              .map((line) => line.trim())
              .filter(Boolean);
            if (key === "writes") updateWriteHint();
            notify();
          },
          2,
        );
        input.placeholder = placeholder;
        input.spellcheck = key === "acceptance";
        return input;
      }
      const pathHint = t("One path per line", "每行一个相对路径");
      lines(paths, "reads", t("Read paths", "读取路径"), pathHint);
      const writes = lines(
        paths,
        "writes",
        t("Write paths", "写入路径"),
        pathHint,
      );
      const hint = element("p");
      hint.setAttribute("role", "status");
      details.append(hint);
      function updateWriteHint() {
        const build = task.role === "build";
        const hasPaths = Boolean(task.writes?.length);
        hint.className = build === hasPaths ? "pf-note" : "pf-warning";
        writes.disabled = !build && !hasPaths && !writes.value;
        hint.textContent = build
          ? t(
              "Build tasks need at least one project-relative write path.",
              "开发任务至少需要一个项目内的相对写入路径。",
            )
          : hasPaths
            ? t(
                "Clear the write paths or choose Build. Only Build can write files.",
                "请清空写入路径或改为开发角色。只有开发任务可写入文件。",
              )
            : t(
                "Use project-relative paths. Only Build can write files.",
                "请使用项目内的相对路径。只有开发任务可写入文件。",
              );
      }
      updateWriteHint();
      lines(
        details,
        "acceptance",
        t("Acceptance criteria", "验收条件"),
        t("One criterion per line", "每行一条验收条件"),
      );
      return title;
    }

    function dependencyList(task) {
      const group = element("fieldset", "pf-deps");
      group.append(element("legend", "", t("Wait for", "前置任务")));
      const options = element("div", "pf-options");
      const blocked = dependents(tasks, task.id);
      const choices = new Map(
        tasks
          .filter((item) => item !== task)
          .map((item) => [item.id, taskName(item)]),
      );
      for (const dep of task.depends_on ?? []) {
        if (!choices.has(dep))
          choices.set(dep, t("Invalid dependency · ", "无效依赖 · ") + dep);
      }
      for (const [dep, label] of choices) {
        const wrapper = element("label", "pf-option");
        const box = element("input");
        box.type = "checkbox";
        box.dataset.field = "task.depends_on";
        box.value = dep;
        box.checked = task.depends_on?.includes(dep) ?? false;
        box.disabled = !box.checked && blocked.has(dep);
        box.addEventListener("change", () => {
          const previous = task.depends_on ?? [];
          task.depends_on = box.checked
            ? [...previous, dep]
            : previous.filter((id) => id !== dep);
          if (
            !box.checked &&
            (blocked.has(dep) || !tasks.some((item) => item.id === dep))
          ) {
            box.disabled = true;
          }
          notify();
        });
        wrapper.append(box, element("span", "", label));
        options.append(wrapper);
      }
      group.append(options);
      if (!choices.size || blocked.size > 1) {
        group.append(
          element(
            "p",
            "pf-note",
            !choices.size
              ? t(
                  "Add another task to set dependencies.",
                  "新增其他任务后可设置依赖。",
                )
              : t(
                  "Unavailable tasks already depend on this one.",
                  "不可选的任务已直接或间接依赖本任务。",
                ),
          ),
        );
      }
      return group;
    }
    renderTask();
  }

  window.FlowPlanForm = { mount };
})();
