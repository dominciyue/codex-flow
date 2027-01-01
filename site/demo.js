(() => {
  "use strict";
  const el = id => document.getElementById(id);
  const root = document.documentElement;
  const landing = root.classList.contains("landing");
  const t = (en, zh) => root.lang === "zh-CN" ? zh : en;
  const make = (tag, text, cls = "") => {
    const node = document.createElement(tag);
    node.textContent = text;
    node.className = cls;
    return node;
  };
  function labelTheme() {
    el("theme").title = root.dataset.theme === "dark"
      ? t("Switch to light theme", "切换到浅色主题") : t("Switch to dark theme", "切换到深色主题");
    el("theme").setAttribute("aria-label", el("theme").title);
  }
  labelTheme();
  el("theme").onclick = () => {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    try { localStorage.setItem("codex-flow-theme", root.dataset.theme); } catch {}
    labelTheme();
  };
  const [separate, shared] = JSON.parse(el("fixtures").textContent);
  const current = () => el("shared").checked ? shared : separate;
  const query = new URLSearchParams(location.search);
  const view = (query.get("view") || "").split(".");
  let limit = Number(landing ? view[0] : query.get("limit"));
  if (!Number.isInteger(limit) || limit < 1 || limit > 6) limit = 3;
  let selected = (landing ? view[2] : query.get("task")) || "map";
  el("shared").checked = (landing ? view[1] : query.get("shared")) === "1";
  const schedule = () => current().report.scenarios[limit - 1];
  const canonical = document.querySelector('link[rel="canonical"]').href;
  const hosted = /^https?:$/.test(location.protocol);
  const base = hosted ? location.href : canonical;
  const other = new URL(el("language").getAttribute("href"), base);
  if (!hosted) {
    for (const a of document.querySelectorAll('a[href^="."]'))
      a.href = new URL(a.getAttribute("href"), canonical);
  }
  function demoLink(url) {
    const dest = new URL(url);
    dest.search = new URLSearchParams({limit, shared: Number(el("shared").checked), task: selected});
    return dest.href;
  }
  function syncLinks() {
    const url = new URL(base);
    if (landing) {
      const state = [limit, Number(el("shared").checked), selected].join(".");
      if (state === "3.0.map") url.searchParams.delete("view");
      else url.searchParams.set("view", state);
      el("explore").href = demoLink(new URL("./demo/", base));
      url.hash = location.hash;
      other.search = url.search;
      other.hash = url.hash;
      el("language").href = other.href;
    } else {
      el("language").href = demoLink(other);
    }
    if (hosted) history.replaceState(null, "", landing ? url.href : demoLink(location.href));
  }
  window.addEventListener("hashchange", syncLinks);
  const rows = new Map();
  function inspect(id, manual = false) {
    const {plan} = current();
    const task = plan.tasks.find(item => item.id === id) || plan.tasks[0];
    selected = task.id;
    el("feedback-state").textContent = [
      selected,
      t("Limit " + limit, "并行上限 " + limit),
      el("shared").checked ? t("Shared file", "共用文件") : t("Separate files", "独立文件"),
      t(schedule().wave_count + " waves", schedule().wave_count + " 批"),
    ].join(" · ");
    for (const [key, row] of rows)
      row.setAttribute("aria-pressed", String(key === selected));
    el("task-id").textContent = selected;
    const meta = make("dl", "");
    function field(label, value) {
      const dd = make("dd", "");
      dd.append(make("code", value));
      meta.append(make("dt", label), dd);
    }
    field(t("Needs", "前置"), task.depends_on.join(" + ") || t("None", "无"));
    field(t("Read", "读取"), task.reads.join(", ") || "—");
    field(t("Write", "写入"), task.writes.join(", ") || t("Read only", "只读"));
    const list = make("ul", "");
    for (const entry of task.acceptance) list.append(make("li", entry));
    el("task").replaceChildren(
      make("h3", task.title), make("p", task.objective), meta,
      make("h4", t("Acceptance criteria", "验收条件")), list
    );
    syncLinks();
    if (manual && matchMedia("(max-width: 850px)").matches) {
      el("detail").focus({preventScroll:true});
      el("detail").scrollIntoView({block:"nearest"});
    }
  }

  // The markers belong to the rows, so line endpoints follow text wrapping and zoom.
  function drawEdges() {
    const svg = el("edges");
    svg.replaceChildren();
    if (!svg.clientWidth) return;
    const box = svg.getBoundingClientRect();
    const centers = new Map();
    for (const [id, row] of rows) {
      const rect = row.querySelector(".marker").getBoundingClientRect();
      centers.set(id, [rect.left + rect.width / 2 - box.left, rect.top + rect.height / 2 - box.top]);
    }
    const {plan, report} = current();
    function connect(from, to, kind) {
      const [x,y] = centers.get(from);
      const [x2,y2] = centers.get(to);
      const path = document.createElementNS(svg.namespaceURI, "path");
      const mid = (x + x2) / 2;
      path.setAttribute("d", "M"+x+" "+y+" C"+mid+" "+y+" "+mid+" "+y2+" "+x2+" "+y2);
      path.setAttribute("class", kind);
      svg.append(path);
    }
    for (const task of plan.tasks) {
      const i = report.critical_path.indexOf(task.id);
      for (const dep of task.depends_on)
        connect(dep, task.id, i > 0 && report.critical_path[i-1] === dep ? "critical" : "dependency");
    }
    for (const [a,b] of report.conflicts) connect(a,b,"conflict");
  }
  function render() {
    const {plan, report} = current();
    const {waves, wave_count: count} = schedule();
    const conflicts = new Set(report.conflicts.flat());
    const {best_limit: best, min_waves: fewest} = report;
    const diff = count - separate.report.scenarios[limit - 1].wave_count;
    el("total").textContent = count;
    el("insight").textContent = conflicts.size
      ? (diff ? t("Both tests edit test_local_meter.py. One must wait a wave.",
                  "两项测试都要改 test_local_meter.py，其中一项要晚一批。")
              : t("Both tests edit one file, but already run in different waves at this limit.",
                  "两项测试写入同一文件，当前上限已让它们分批进行。"))
      : limit < best
        ? t("Set the limit to " + best + " to finish in " + fewest + " waves.",
            "把并行上限调到 " + best + "，可以减少到 " + fewest + " 批。")
        : t("The highlighted chain needs " + fewest + " waves, even with more agents.",
            "高亮的依赖链需要 " + fewest + " 批，继续增加代理也无法减少批次。");
    for (const button of el("limits").children)
      button.setAttribute("aria-pressed", String(Number(button.textContent) === limit));
    const grid = el("waves");
    el("canvas").style.setProperty("--n", count);
    el("axis").replaceChildren();
    grid.replaceChildren();
    rows.clear();
    for (const [i, ids] of waves.entries()) {
      const label = t("Wave " + (i+1), "第 " + (i+1) + " 批");
      const tick = make("span", String(i+1).padStart(2,"0"));
      tick.title = label;
      el("axis").append(tick);
      const wave = make("div", "", "wave");
      wave.setAttribute("role", "group");
      wave.setAttribute("aria-label", label);
      for (const id of ids) {
        const task = plan.tasks.find(item => item.id === id);
        const row = make("button", "", "task");
        const track = make("span", "", "track");
        const marker = make("span", "", "marker");
        marker.style.gridColumn = i + 1;
        track.append(marker);
        row.append(make("span", task.title, "task-title"), make("code", id, "tag"), track);
        row.setAttribute("aria-label", task.title + " · " + id + " · " + label);
        if (report.critical_path.includes(id)) row.classList.add("chain");
        if (conflicts.has(id)) {
          row.classList.add("collision");
          row.querySelector(".task-title").append(make("span", "!", "warning"));
          row.setAttribute("aria-label", row.getAttribute("aria-label") + t(" · File conflict", " · 文件冲突"));
        }
        row.addEventListener("click", () => inspect(id, true));
        rows.set(id, row);
        wave.append(row);
      }
      grid.append(wave);
    }
    inspect(selected);
    drawEdges();
  }
  for (let i = 1; i <= 6; i++) {
    const button = make("button", i);
    button.onclick = () => { limit = i; render(); };
    el("limits").append(button);
  }
  el("shared").onchange = render;
  el("download").onclick = () => {
    const plan = {...current().plan, max_parallel: limit};
    const url = URL.createObjectURL(new Blob([JSON.stringify(plan, null, 2) + "\n"], {type:"application/json"}));
    const link = document.createElement("a");
    link.download = "flow-demo.json";
    link.href = url;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  };
  const methods = [...el("methods").children];
  const prompt = el("skill-prompt").textContent.slice(1);
  function chooseClient() {
    const client = el("skill-client").value;
    const parent = {codex: ".agents", claude: ".claude", cursor: ".cursor"}[client];
    el("skill-path").textContent = parent + "/skills/codex-flow/";
    el("skill-prompt").textContent = (client === "codex" ? "$" : "/") + prompt;
  }
  el("skill-client").onchange = chooseClient;
  chooseClient();
  methods.forEach(button => button.onclick = () => {
    for (const b of methods) {
      b.setAttribute("aria-pressed", String(b === button));
      el(b.getAttribute("aria-controls")).hidden = b !== button;
    }
    el("skill-cost").hidden = el("skill").hidden;
    el("cli-cost").hidden = !el("skill").hidden;
  });
  let timer;
  function copy(id, content) {
    el(id).onclick = async () => {
      const text = content();
      try {
        await navigator.clipboard.writeText(text);
        clearTimeout(timer);
        el("message").textContent = t("Copied", "已复制");
        el("message").hidden = false;
        timer = setTimeout(() => { el("message").hidden = true; }, 1700);
      } catch {
        const dialog = make("dialog", t("Copy the selected text", "请复制选中的内容"));
        const area = make("textarea", "");
        area.readOnly = true;
        area.value = text;
        area.setAttribute("aria-label", dialog.textContent);
        const close = make("button", t("Close", "关闭"), "secondary");
        close.onclick = () => dialog.close();
        dialog.onclose = () => dialog.remove();
        dialog.append(area, close);
        document.body.append(dialog);
        dialog.showModal();
        area.select();
      }
    };
  }
  copy("share", () => demoLink(landing ? new URL("./demo/", canonical) : canonical));
  copy("copy-feedback", () => {
    // Rebuild a public link from the sample. Never copy the visitor's URL or query.
    const url = new URL(landing ? "./" : "../", canonical);
    url.searchParams.set("view", [limit, Number(el("shared").checked), selected].join("."));
    url.hash = "workflow";
    return el("feedback-state").textContent + "\n" + url.href;
  });
  copy("copy", () => document.querySelector(".install-option:not([hidden]) code").textContent);
  // Only the fixed, visible choices can enter a trial summary.
  function choices(id, entries) {
    const field = el("trial-" + id);
    field.add(new Option(t("Choose…", "请选择…"), ""));
    for (const [value, en, zh] of entries) field.add(new Option(t(en, zh), value));
    field.onchange = previewTrial;
    return field;
  }
  const host = choices("host", [
    ["practice", "Browser practice", "网页演练"],
    ["codex", "Project · Codex", "项目 · Codex"],
    ["claude", "Project · Claude Code", "项目 · Claude Code"],
    ["cursor", "Project · Cursor", "项目 · Cursor"],
    ["cli", "Project · CLI", "项目 · CLI"],
    ["board", "Project · Local board", "项目 · 本地看板"],
  ]);
  const outcome = choices("outcome", [
    ["narrow", "Narrowed the claim", "收窄交接结论"],
    ["skip", "Kept the restriction", "选择保留限制"],
    ["recheck", "Asked for a recheck", "选择继续验证"],
    ["reopen", "Reopened the review", "重开了审查"],
    ["fix", "Made a fix", "采纳建议并修复"],
    ["keep", "Kept the code", "决定保留原有代码"],
    ["verify", "Chose a next check", "明确下一步验证"],
    ["wrong", "Found a false positive", "发现误报"],
    ["stuck", "Setup failed", "安装或启用失败"],
    ["none", "No useful decision", "没有得到有用结论"],
  ]);
  const details = {
    evidence: [
      ["code", "Code or diff", "代码或改动对比"],
      ["test", "Test or reproduction", "测试或实际复现"],
      ["requirement", "Requirement or docs", "需求或文档"],
      ["reply", "Only the agent’s reply", "只看了代理回答"],
      ["unknown", "Nothing yet", "尚未核对"],
    ],
    setup: [
      ["download", "Download", "下载"],
      ["install", "Installation", "安装"],
      ["activate", "Finding the skill", "找不到 Skill"],
      ["launch", "Starting the CLI or board", "启动命令行或看板"],
      ["other", "Other setup step", "其他准备步骤"],
    ],
    review: [
      ["scope", "Choosing changes", "选择改动范围"],
      ["brief", "Getting a brief", "获取简报"],
      ["reply", "Getting an answer", "获取审查回答"],
      ["evidence", "Checking evidence", "核对证据"],
      ["decision", "Deciding what to fix", "决定是否修改"],
      ["handoff", "Saving a handoff", "保存交接记录"],
      ["other", "Another review step", "其他审查步骤"],
    ],
    practice: [
      ["claim", "Understanding the claim", "理解结论"],
      ["evidence", "Reading the evidence", "核对案例证据"],
      ["choice", "Choosing an action", "选择处理方式"],
      ["brief", "Finding the recheck brief", "找到复核简报"],
      ["reopen", "Understanding reopen", "理解重开后的变化"],
      ["other", "Another practice step", "其他演练步骤"],
    ],
  };
  const detail = el("trial-detail");
  const detailLabel = el("trial-detail-label");
  const timeLabel = el("trial-time-label");
  const evidenceLabel = detailLabel.textContent;
  const projectTiming = timeLabel.textContent;
  const practiceOutcomes = new Set(["narrow", "skip", "recheck", "reopen"]);
  function askDetail(kind) {
    if (detail.dataset.kind === kind) return;
    detail.dataset.kind = kind;
    detail.disabled = detail.parentElement.hidden = !kind;
    detail.replaceChildren();
    if (kind) {
      detailLabel.textContent = kind === "evidence" ? evidenceLabel : t("Where did you stop?", "卡在哪一步？");
      choices("detail", details[kind]);
    }
  }
  const elapsed = choices("time", [
    ["fast", "Under 1 min", "不到 1 分钟"],
    ["mid", "1–5 min", "1 至 5 分钟"],
    ["slow", "Over 5 min", "超过 5 分钟"],
    ["unknown", "Didn’t time it", "未计时"],
  ]);
  function previewTrial() {
    const practice = host.value === "practice";
    outcome.disabled = !host.value;
    for (const item of outcome.options) {
      const example = practiceOutcomes.has(item.value);
      item.hidden = item.disabled = !!item.value && item.value !== "none" && example !== practice;
    }
    if (outcome.selectedOptions[0]?.disabled) outcome.value = "";
    const blocked = ["stuck", "none"].includes(outcome.value);
    const kind = !outcome.value ? "" : outcome.value === "stuck" ? "setup"
      : blocked ? (practice ? "practice" : "review") : practice ? "" : "evidence";
    askDetail(kind);
    timeLabel.textContent = practice ? t("Time spent on the example", "演练用时") : projectTiming;
    elapsed.parentElement.hidden = blocked;
    elapsed.disabled = blocked || !outcome.value;
    if (elapsed.disabled) elapsed.value = "";
    const fields = [host, outcome];
    if (kind) fields.push(detail);
    if (!elapsed.disabled) fields.push(elapsed);
    const ready = fields.every(field => field.value && !field.selectedOptions[0]?.disabled);
    el("trial-summary").textContent = ready
      ? fields.map(field => field.selectedOptions[0].text).join(" / ") : "";
    el("copy-trial").disabled = !ready;
  }
  function setTrial(client, result = "") {
    host.value = client;
    outcome.value = result;
    detail.value = elapsed.value = "";
    previewTrial();
  }
  host.onchange = () => setTrial(host.value);
  outcome.onchange = () => {
    detail.value = elapsed.value = "";
    previewTrial();
  };
  el("project-feedback").onclick = () => {
    const client = el("skill").hidden ? "" : el("skill-client").value;
    if (!outcome.value || host.value === "practice") setTrial(client);
  };
  previewTrial();
  copy("copy-trial", () => el("trial-summary").textContent);
  copy("copy-local", () => el("reproduce").textContent);
  copy("copy-brief", () => current().briefs[selected]);
  copy("batch", () => schedule().waves[0].map(id => current().briefs[id]).join("\n\n---\n\n"));
  const example = el("case-results");
  window.FlowWalkthrough.mount(example, JSON.parse(el("case-states").textContent),
    t("en", "zh"), example.dataset.repo, {
      label: t("Try your repo →", "换成我的项目 →"),
      run: () => { location.hash = "install"; },
      feedback: verdict => {
        setTrial("practice", verdict === "verify" ? "recheck" : verdict);
        location.hash = "trial";
        elapsed.focus({preventScroll:true});
      },
    });
  render();
  new ResizeObserver(drawEdges).observe(el("canvas"));
  document.fonts.ready.then(drawEdges);
})();
