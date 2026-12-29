(() => {
  "use strict";
  const el = (id) => document.getElementById(id);
  const zh = document.documentElement.lang === "zh-CN";
  const t = (en, cn) => zh ? cn : en;
  const themeKey = "codex-flow-theme";
  function applyTheme(value) {
    const light = value === "light";
    document.documentElement.dataset.theme = light ? "light" : "dark";
    document.querySelector('meta[name="theme-color"]').content = light ? "#f4f7fa" : "#090b0e";
    const label = light ? t("Use dark theme", "切换到深色模式") : t("Use light theme", "切换到浅色模式");
    el("theme").title = label;
    el("theme").setAttribute("aria-label", label);
  }
  let savedTheme;
  try { savedTheme = localStorage.getItem(themeKey); } catch { /* Storage may be disabled. */ }
  applyTheme(savedTheme);
  el("theme").addEventListener("click", () => {
    const value = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    applyTheme(value);
    try { localStorage.setItem(themeKey, value); } catch { /* Keep the in-page choice. */ }
  });
  const [separate, shared] = JSON.parse(el("fixtures").textContent);
  const params = new URLSearchParams(location.search);
  let limit = /^[1-6]$/.test(params.get("limit")) ? Number(params.get("limit")) : 3;
  let selected = params.get("task") || "plan-test";
  el("shared").checked = params.get("shared") === "1";
  const current = () => el("shared").checked ? shared : separate;
  const create = (tag, text, cls) => {
    const node = document.createElement(tag);
    node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  const nodes = new Map();
  const hosted = /^https?:$/.test(location.protocol);
  const canonical = document.querySelector('link[rel="canonical"]').href;
  const alternate = el("language").getAttribute("href");
  if (!hosted) el("home").href = new URL(el("home").getAttribute("href"), canonical).href;
  function urlFor(base) {
    const link = new URL(base);
    link.search = new URLSearchParams({
      limit, shared: el("shared").checked ? 1 : 0, task: selected,
    });
    return link.href;
  }
  function inspect(id) {
    const tasks = current().plan.tasks;
    const task = tasks.find((item) => item.id === id) || tasks[0];
    selected = task.id;
    for (const [key, node] of nodes)
      node.setAttribute("aria-pressed", String(key === selected));
    const deps = task.depends_on.join(" + ") || t("None", "无");
    const writes = task.writes.join(", ") || t("Read only", "只读");
    el("task").replaceChildren(
      create("strong", task.title),
      create("p", task.objective),
      create("code", t("Needs ", "前置任务 ") + deps + t("  ·  Writes ", "  ·  写入 ") + writes),
    );
    el("language").href = urlFor(new URL(alternate, hosted ? location.href : canonical));
    if (hosted) history.replaceState(null, "", urlFor(location.href));
  }

  function drawEdges() {
    const svg = el("edges");
    svg.replaceChildren();
    if (!svg.clientWidth) return;
    const box = svg.getBoundingClientRect();
    const { plan, report } = current();
    const positions = new Map();
    for (const [idx, wave] of report.scenarios[limit - 1].waves.entries())
      for (const id of wave) positions.set(id, idx);
    const rects = Array.from(nodes.values(), (n) => n.getBoundingClientRect());
    const top = Math.min(...rects.map(r => r.top)) - box.top;
    const bottom = Math.max(...rects.map(r => r.bottom)) - box.top;
    const gap = parseFloat(getComputedStyle(el("waves")).columnGap);
    let upper = 0, lower = 0;
    function line(from, to, kind) {
      const a = nodes.get(from).getBoundingClientRect();
      const b = nodes.get(to).getBoundingClientRect();
      const x = a.right - box.left, y = a.top + a.height / 2 - box.top;
      const end = b.left - box.left, target = b.top + b.height / 2 - box.top;
      const mid = (x + end) / 2;
      const path = document.createElementNS(svg.namespaceURI, "path");
      let route = `M${x},${y} C${mid},${y} ${mid},${target} ${end},${target}`;
      // Skip intervening columns via an empty lane outside the task cards.
      if (positions.get(to) - positions.get(from) > 1) {
        const above = kind === "critical" || from === "sample";
        const lane = above ? top - 8 - 6 * upper++ : bottom + 7 + 6 * lower++;
        const offset = gap * (above ? 0.35 : 0.65);
        const left = x + offset, right = end - offset;
        const bend = (above ? -1 : 1) * Math.min(6, gap / 4);
        const r = Math.abs(bend);
        route = `M${x},${y} H${left-r} q${r} 0 ${r} ${bend} V${lane-bend}
          q0 ${bend} ${r} ${bend} H${right-r} q${r} 0 ${r} ${-bend} V${target+bend}
          q0 ${-bend} ${r} ${-bend} H${end}`;
      }
      path.setAttribute("d", route);
      path.setAttribute("fill", "none");
      path.setAttribute("class", kind);
      if (kind === "dependency") svg.prepend(path);
      else svg.append(path);
    }
    for (const task of plan.tasks) {
      for (const dep of task.depends_on) {
        const index = report.critical_path.indexOf(task.id);
        const critical = index > 0 && report.critical_path[index - 1] === dep;
        line(dep, task.id, critical ? "critical" : "dependency");
      }
    }
    for (const [a, b] of report.conflicts) {
      if (positions.get(a) < positions.get(b)) line(a, b, "conflict");
      else line(b, a, "conflict");
    }
  }

  function render() {
    const { plan, report } = current();
    const row = report.scenarios[limit - 1];
    const collision = report.conflicts.length > 0;
    const conflictIds = new Set(report.conflicts.flat());
    const { best_limit: best, min_waves: fewest } = report;
    const other = (collision ? separate : shared).report.scenarios[limit - 1];
    const diff = Math.abs(row.wave_count - other.wave_count);
    document.body.classList.toggle("shared", collision);
    el("conflict").hidden = !collision;
    el("total").textContent = row.wave_count;
    const insight = collision
      ? t("Both tests write to test_local_meter.py. ", "两项测试都写入 test_local_meter.py，必须错开。") +
        (diff ? t("Separate files save one wave.", "分开写可少排一批。")
          : t("At this limit they already run in separate waves.", "当前上限下，它们原本就分属不同批次。"))
      : limit < best
        ? t(`Raise the limit to ${best} to finish in ${fewest} waves instead of ${row.wave_count}.`,
          `把并行上限调到 ${best}，可从 ${row.wave_count} 批缩短到 ${fewest} 批。`)
        : t(`The longest chain takes ${fewest} waves. More than ${best} agents won’t shorten it.`,
          `最长依赖链需要 ${fewest} 批。并行上限超过 ${best} 也无法再减少批次。`);
    el("insight").textContent = insight;
    for (const button of el("limits").children)
      button.setAttribute("aria-pressed", String(Number(button.textContent) === limit));
    const grid = el("waves");
    grid.replaceChildren();
    nodes.clear();
    grid.style.setProperty("--n", row.wave_count);
    grid.classList.toggle("serial", row.wave_count > 5);
    for (const [index, ids] of row.waves.entries()) {
      const wave = create("section", "", "wave");
      const stack = create("div", "", "stack");
      wave.append(create("div", t(`Wave ${index + 1}`, `第 ${index + 1} 批`), "wave-label"), stack);
      for (const id of ids) {
        const task = plan.tasks.find((item) => item.id === id);
        const button = create("button", task.title, "task");
        button.prepend(create("span", id, "tag"));
        if (report.critical_path.includes(id)) button.classList.add("chain");
        if (conflictIds.has(id)) button.classList.add("collision");
        button.addEventListener("click", () => inspect(id));
        stack.append(button);
        nodes.set(id, button);
      }
      grid.append(wave);
    }
    inspect(selected);
    drawEdges();
  }
  for (let n = 1; n <= 6; n++) {
    const button = create("button", n);
    button.addEventListener("click", () => { limit = n; render(); });
    el("limits").append(button);
  }
  el("shared").addEventListener("change", render);
  el("download").addEventListener("click", () => {
    const plan = { ...current().plan, max_parallel: limit };
    const url = URL.createObjectURL(new Blob([JSON.stringify(plan, null, 2) + "\n"], { type: "application/json" }));
    const link = document.createElement("a");
    link.download = "flow-demo.json";
    link.href = url;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  });
  function copy(button, content) {
    const label = button.textContent;
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(content());
        button.textContent = t("Copied", "已复制");
        setTimeout(() => { button.textContent = label; }, 1600);
      } catch {
        window.prompt(t("Copy this text", "请复制以下内容"), content());
      }
    });
  }
  copy(el("share"), () => urlFor(canonical));
  copy(el("copy"), () => el("pip").textContent);
  render();
  new ResizeObserver(drawEdges).observe(el("canvas"));
})();
