"use strict";
const $ = (s) => document.querySelector(s);
const paths = {
  board: "M3 4h7v7H3z M14 4h7v4h-7z M14 12h7v8h-7z M3 15h7v5H3z",
  queue: "M3 5h2 M9 5h12 M3 12h2 M9 12h12 M3 19h2 M9 19h12",
  graph: "M2 9h6v6H2z M16 2h6v6h-6z M16 16h6v6h-6z M8 12h4V5h4 M12 12v7h4",
  edit: "M4 20l5-1 12-12-4-4L5 15z M14 6l4 4 M13 20h8",
  review: "M4 4h16v12H9l-5 4z M8 10l3 3 5-6",
  report: "M6 3h9l4 4v14H5V3h1 M14 3v5h5 M9 12h6 M9 16h5",
  usage: "M4 20V9 M11 20V4 M18 20v-7 M2 20h20",
  library: "M12 6Q7 2 2 5v15q5-3 10 0 5-3 10 0V5q-5-3-10 1v14",
  explore: "M16 16l5 5 M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0",
  build: "M8 6l-6 6 6 6 M16 6l6 6-6 6 M14 3l-4 18",
  verify: "M12 2l8 3v7q0 6-8 10-8-4-8-10V5z M8 12l3 3 5-6",
  research: "M5 3h14v18H5z M9 7h6 M9 11h6 M9 15h3",
  down: "M12 3v12 M7 10l5 5 5-5 M4 16v4h16v-4",
  go: "M5 12h14 M14 7l5 5-5 5",
  close: "M6 6l12 12M18 6L6 18",
  plus: "M5 12h14 M12 5v14",
  folder: "M3 6V4h7l2 3h9v13H3z M3 10h18",
  refresh: "M21 4v6h-6 M3 20v-6h6 M20 10A8 8 0 0 0 5 7 M4 14a8 8 0 0 0 15 3",
  copy: "M9 9h11v12H9z M5 15H3V3h11v2",
  play: "M6 4l13 8-13 8z",
  check: "M21 12a9 9 0 1 1-9-9 M9 11l3 3 8-9",
  branch: "M5 4v12q0 3 3 3h11 M5 5h14 M16 2l3 3-3 3 M16 16l3 3-3 3",
};
const icon = (id, cls = "") =>
  `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[id]}"/></svg>`;
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const languageKey = "codex-flow.language";
function preferredLanguage() {
  try {
    const saved = localStorage.getItem(languageKey);
    if (saved === "en" || saved === "zh") return saved;
  } catch {
    // Storage may be disabled in a private browser session.
  }
  return /^zh/i.test(navigator.language || navigator.languages?.[0])
    ? "zh"
    : "en";
}
let language = preferredLanguage();
const t = (en, zh) => (language === "zh" ? zh : en);
const count = (n, noun, zh) =>
  t(`${n} ${noun}${n === 1 ? "" : "s"}`, `${n} ${zh}`);
const waveName = (n) => t(`Wave ${n}`, `第 ${n} 批`);
let pages, names, verbs, roles;
function localize() {
  pages = {
    board: t("Board", "任务看板"),
    edit: t("Plan editor", "计划编排"),
    review: t("Review", "结果复核"),
    report: t("Handoff", "交接记录"),
    usage: t("Usage", "用量与评测"),
    library: t("Guides", "技术手册"),
  };
  names = {
    ready: t("Ready", "可开始"),
    running: t("In progress", "进行中"),
    blocked: t("Blocked", "已阻塞"),
    done: t("Done", "已完成"),
    pending: t("Waiting", "等待依赖"),
  };
  verbs = {
    start: t("Start task", "开始任务"),
    finish: t("Review and finish", "核验并完成"),
    block: t("Mark as blocked", "标记阻塞"),
    retry: t("Requeue", "重新排队"),
    reopen: t("Reopen task", "重开任务"),
  };
  roles = {
    explore: t("Explore", "探索"),
    build: t("Build", "开发"),
    research: t("Research", "研究"),
    verify: t("Verify", "验证"),
  };
  document.documentElement.lang = language;
  const workspace = t("Workspace", "工作空间");
  const local = t("Local workspace", "本地工作台");
  document.title = "Codex Flow · " + local;
  $(".sub").textContent = $(".crumb span").textContent = workspace;
  $("#nav").setAttribute("aria-label", workspace);
  $("#local").textContent = local;
  showVersion();
  const shortcut = /Mac|iPhone|iPad/.test(navigator.platform)
    ? "⌘ K"
    : "Ctrl K";
  $("#quickOpen").title = t("Quick find", "快速查找") + " · " + shortcut;
  $("#quickOpen").setAttribute("aria-label", t("Quick find", "快速查找"));
  $("#quickOpen").innerHTML = icon("explore") + `<span>${shortcut}</span>`;
  $("#language").value = language;
  $("#language").setAttribute("aria-label", t("Language", "语言"));
  $("#refresh").title = t("Refresh status", "刷新状态");
  $("#refresh").setAttribute("aria-label", $("#refresh").title);
  if ($("#loading"))
    $("#loading").textContent = t("Loading local plan…", "正在读取本地计划…");
}
const btn = (act, title, ico = "", cls = "", val = "") =>
  `<button class="${cls}" data-act="${act}" data-val="${esc(val)}">${ico ? icon(ico) : ""}${esc(title)}</button>`;
const badge = (k) => `<span class="badge ${k}"><i></i>${names[k]}</span>`;
const heading = (title, desc, actions = "") =>
  `<div class="between heading"><div><h1>${esc(title)}</h1><p>${esc(desc)}</p></div><div class="actions">${actions}</div></div>`;
const option = (v, label, on) =>
  `<option value="${esc(v)}" ${on ? "selected" : ""}>${esc(label)}</option>`;
const fmt = (x) => x.toLocaleString(language, { maximumFractionDigits: 2 });
let data,
  tasksById,
  graphObserver,
  key = "main",
  page = "board",
  boardView = "queue",
  selected = "",
  filter = "",
  taskQuery = "",
  article = "",
  category = "",
  query = "",
  timer,
  editText = null,
  editMode = "form",
  savingPlan = false,
  draftPending = false,
  draftStored = true,
  outdated = false,
  workspaceChanged = false,
  checkingRevision = false,
  formTask = "",
  validationTimer,
  viewRequest = 0,
  reviewRequest = 0,
  loadedReceipt = null,
  reviewTask = "",
  setupDraft,
  notes = [],
  preview = "";
const task = (k) => tasksById.get(k);
const info = (k) => notes.find((n) => n.id === k);
const handoff = () =>
  (language === "en" && data.report_en) || data.report || "";
function showVersion() {
  $("#access").textContent =
    t("Local access only", "仅本机访问") + (data?.version ? " · v" + data.version : "");
}
function localizedNotes() {
  const original = data.notes || [];
  if (language !== "en" || !Array.isArray(data.notes_en)) return original;
  const english = new Map(data.notes_en.map((n) => [n.id, n]));
  return original.length
    ? original.map((n) => ({ ...n, ...english.get(n.id) }))
    : data.notes_en;
}
const alertUser = (msg) => {
  const el = $("#toast");
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(timer);
  timer = setTimeout(() => (el.hidden = true), 3800);
};
function error(err) {
  const target = $("#modal").open ? $("#modalError") : $("#pageError");
  if (target) target.textContent = err.message;
  else alertUser(err.message);
}
async function api(op, extra = {}) {
  if (workspaceChanged && op !== "data" && op !== "revision")
    throw Error(t("Refresh to open the new workspace.", "请刷新以打开新的工作台。"));
  let r, result;
  try {
    r = await fetch("/api/" + op, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Flow": "local" },
      body: JSON.stringify({
        key,
        language,
        draft_session: data?.draft_session,
        ...extra,
      }),
    });
  } catch {
    throw Error(t("Could not reach the local server.", "无法连接本地服务器。"));
  }
  try {
    if (
      op === "bundle" &&
      r.ok &&
      r.headers.get("content-type") === "application/zip"
    )
      return await r.blob();
    result = await r.json();
  } catch {
    throw Error(
      t(
        "Invalid response from the local server.",
        "本地服务器返回的数据无效。",
      ),
    );
  }
  if (!r.ok) throw Error(result.error || t("Request failed.", "请求失败。"));
  return result;
}
function draftScope() {
  return {
    session: data.draft_session,
    key,
    fingerprint: data.state.plan_fingerprint,
  };
}
function persistDraft() {
  draftPending = false;
  draftStored = hasEdits()
    ? window.FlowDrafts.write(draftScope(), editText)
    : window.FlowDrafts.clear(draftScope());
  if (!draftStored) window.FlowDrafts.clear(draftScope());
  showDraftStatus();
}
function showDraftStatus() {
  const label = $("#draftStatus");
  if (!label) return;
  label.textContent = !hasEdits()
    ? ""
    : draftStored
      ? t(
          "Unsaved · recoverable in this tab while the server runs",
          "未保存 · 服务运行期间可在本标签页恢复",
        )
      : t(
          "Recovery unavailable. Save or export before leaving.",
          "无法暂存，请在离开前另存或导出。",
        );
}
function recoveryBanner() {
  if (!draftPending) return "";
  return `<section id="draftRecovery" class="flow-notice"><strong>${t("There’s an unsaved draft in this tab.", "这个标签页里有一份未保存的草稿。")}</strong>
  <div class="actions">${btn("discardDraft", t("Discard", "丢弃"))}${btn("page", t("Resume draft", "恢复草稿"), "edit", "primary", "edit")}</div></section>`;
}
function changeActions() {
  const message = workspaceChanged
    ? t("The workspace or plan changed. Check your drafts before refreshing.", "工作台或计划已更换，请先核对草稿再刷新。")
    : t("Progress changed in another window or terminal.", "其他窗口或终端更新了进度。");
  const backup = workspaceChanged && hasEdits()
    ? btn("downloadDraft", t("Download draft", "下载草稿"), "down")
    : "";
  return `<strong>${message}</strong>${backup}${btn("sync", t("Refresh status", "刷新状态"), "refresh")}`;
}
function markChanges(replaced) {
  outdated = true;
  workspaceChanged = replaced;
  if (replaced) clearTimeout(validationTimer);
  const notice = $("#changedNotice");
  notice.innerHTML = changeActions();
  notice.hidden = false;
  markOutdatedBrief();
  markOutdatedReview();
}
async function checkRevision() {
  if (!data || checkingRevision || document.hidden || outdated) return;
  const current = data;
  checkingRevision = true;
  try {
    const latest = await api("revision");
    if (current !== data) return;
    const replaced = latest.workspace_changed || latest.fingerprint !== data.state.plan_fingerprint;
    if (replaced || latest.revision !== data.state.revision) markChanges(replaced);
  } catch {
    // A background probe must not interrupt editing when the service is offline.
  } finally {
    checkingRevision = false;
  }
}
function accept(result, reset = false) {
  ++viewRequest;
  const first = !data;
  const replaced = !first && (data.draft_session !== result.draft_session ||
    data.state.plan_fingerprint !== result.state.plan_fingerprint);
  if (reset || replaced) {
    // Explicit plan switches already asked. A refresh can also discover a new server or plan.
    if (
      !reset &&
      (hasEdits() || loadedReceipt?.drafts.size) &&
      !window.confirm(
        t(
          "The workspace or plan changed. Discard unsaved drafts and refresh? Cancel to save a copy first.",
          "工作台或计划已更换。放弃未保存的草稿并刷新吗？取消后可以先备份草稿。",
        ),
      )
    ) {
      ++reviewRequest;
      if (loadedReceipt) {
        loadedReceipt.stale = true;
        delete loadedReceipt.recorded;
        delete loadedReceipt.recordedAt;
      }
      markChanges(true);
      if (page === "review") render();
      return false;
    }
    clearReceipt();
  }
  if (loadedReceipt) {
    if (loadedReceipt.recordedAt !== result.state.revision) {
      delete loadedReceipt.recorded;
      delete loadedReceipt.recordedAt;
    }
    loadedReceipt.stale = !loadedReceipt.recorded && loadedReceipt.revision !== result.state.revision;
  }
  if ((reset || replaced) && data && hasEdits()) window.FlowDrafts.clear(draftScope());
  if (replaced) {
    editText = null;
    formTask = "";
  }
  outdated = false;
  workspaceChanged = false;
  data = result;
  if (!first) markOutdatedReview();
  showVersion();
  tasksById = new Map(data.plan.tasks.map((item) => [item.id, item]));
  key = data.key;
  $("#quickOpen").disabled = false;
  if (reset)
    history.replaceState(null, "", key === "main" ? "/" : "/#plan=" + key);
  if (reset) {
    selected = "";
    filter = "";
    taskQuery = "";
    boardView = "queue";
    editText = null;
    editMode = "form";
    formTask = "";
    page = "board";
  }
  if (first || reset || replaced) {
    const saved = window.FlowDrafts.read(draftScope());
    draftPending =
      saved !== null && saved !== JSON.stringify(data.plan, null, 2);
    draftStored = true;
    if (draftPending) editText = saved;
  }
  if (!task(selected))
    selected =
      data.batch[0] ||
      data.plan.tasks.find((t) => data.statuses[t.id] === "running")?.id ||
      data.plan.tasks[0].id;
  render();
  return true;
}
function download(text, filename, mime = "text/plain") {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([text], { type: mime + ";charset=utf-8" }),
  );
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
async function copy(text, hint = "") {
  try {
    await navigator.clipboard.writeText(text);
    alertUser([t("Copied to clipboard", "已复制到剪贴板"), hint].filter(Boolean).join(" · "));
  } catch {
    modal(
      t("Copy content", "复制内容"),
      (hint ? `<p class="hint">${esc(hint)}</p>` : "") +
        '<textarea aria-labelledby="dialogTitle" rows="12" readonly>' +
        esc(text) +
        "</textarea>",
    );
    $("#modal textarea").select();
  }
}
function modal(title, body) {
  // A dialog belongs to the displayed plan, even if another plan is still loading.
  if ($("#project").value !== key) {
    ++viewRequest;
    $("#project").value = key;
  }
  $("#dialogContent").innerHTML =
    `<div class="between"><h2 id="dialogTitle">${esc(title)}</h2>${btn("close", t("Close", "关闭"), "close", "link")}</div>${body}<div class="error" role="alert" id="modalError"></div>`;
  $("#modal").showModal();
}
function lockDialog(dialog) {
  const controls = dialog.querySelectorAll("button:enabled, textarea:enabled, select:enabled, input:enabled");
  const preventClose = (event) => event.preventDefault();
  dialog.addEventListener("cancel", preventClose);
  dialog.setAttribute("aria-busy", "true");
  for (const node of controls) node.disabled = true;
  return () => {
    dialog.removeEventListener("cancel", preventClose);
    dialog.removeAttribute("aria-busy");
    for (const node of controls) node.disabled = false;
  };
}
function markOutdatedBrief() {
  const controls = $("#briefControls");
  if (!controls || !outdated) return;
  controls.disabled = true;
  $("#briefWarning").hidden = false;
}
function showBriefs(items, batch, finding = null) {
  const multiple = items.length > 1;
  preview = items.map((item) => item.text).join("\n\n---\n\n");
  const picker = multiple
    ? `<div class="brief-picker">
      <select id="briefTask" aria-label="${t("Choose a task brief", "选择任务简报")}">
        ${items.map(({ id }) => option(id, id + " · " + task(id).title, false)).join("")}
      </select>
      <button type="button" id="copyOne" class="primary">${icon("copy")}${t("Copy this brief", "复制本项")}</button>
    </div><p id="briefStatus" role="status"></p>`
    : "";
  const save = multiple ? t("Export all", "导出全部") : t("Export brief", "导出简报");
  const copyLabel = multiple ? t("Copy all", "复制全部") : t("Copy brief", "复制简报");
  modal(
    finding ? t("Recheck brief · ", "复核简报 · ") + finding
      : t("Task briefs · ", "任务简报 · ") + count(items.length, "task", "项"),
    `<div id="briefWarning" class="flow-notice" role="alert" hidden>
      <strong>${t("Progress changed. Refresh before sharing this brief.", "进度已变化，请刷新后再分发简报。")}</strong>
      ${btn("sync", t("Refresh status", "刷新状态"), "refresh")}
    </div>
    <fieldset id="briefControls" aria-labelledby="dialogTitle">
    ${picker}<pre id="briefText" tabindex="0"></pre>
    ${finding ? `<p class="handoff-reminder">${t("Check the quoted evidence for private details before sharing. No agent has been started.", "分享前请检查引文是否含有敏感信息。尚未启动代理。")}</p>` : ""}
    ${batch ? `<p class="handoff-reminder">${t("Check paths and prior evidence. Share only the brief each person needs.", "核对路径和上游证据，只向每位协作者发送其所需的简报。")}</p>` : ""}
    <div class="actions">
      ${batch ? btn("bundle", t("Download ZIP", "下载 ZIP"), "down") : ""}
      ${btn("saveBrief", save, "down")}
      ${btn("copyBrief", copyLabel, "copy", multiple ? "" : "primary")}
    </div></fieldset>`,
  );
  markOutdatedBrief();
  const body = $("#briefText");
  if (finding) body.dataset.recheckId = finding;
  body.textContent = items[0].text;
  if (!multiple) return;
  const pickerElement = $("#briefTask"),
    copyOne = $("#copyOne"),
    status = $("#briefStatus");
  pickerElement.onchange = () => {
    body.textContent = items[pickerElement.selectedIndex].text;
    body.scrollTop = 0;
    status.textContent = "";
  };
  copyOne.onclick = async () => {
    const item = items[pickerElement.selectedIndex];
    copyOne.disabled = true;
    try {
      await navigator.clipboard.writeText(item.text);
      if (pickerElement.value === item.id)
        status.textContent = t("Copied · ", "已复制 · ") + item.id;
    } catch {
      if (!body.isConnected || item.id !== pickerElement.value) return;
      const selection = window.getSelection();
      selection.selectAllChildren(body);
      status.textContent = t("Text selected. Copy it manually.", "已选中本项内容，请手动复制。");
    } finally {
      copyOne.disabled = false;
    }
  };
}
function setupBanner() {
  if (!data.setup?.demo) return "";
  const { available, folder } = data.setup;
  const title = t("You're viewing a demo", "你正在查看示例计划");
  return `<section class="setup-banner">
    ${icon("folder")}
    <div><h2>${title}</h2><p>${t("Check a real fix and download a practice handoff. No model runs.", "核对一次真实修复，下载示例交接页。演练不调用模型。")}</p>
      ${available ? `<p>${t("Preview project", "预览项目")} · <strong dir="auto">${esc(folder)}</strong> · ${t("Nothing is written until you confirm.", "确认前不写入文件。")}</p>` : ""}</div>
    ${btn("walkthrough", t("Try a 1-minute review", "一分钟复核"), "go", "primary")}
    ${available ? btn("setup", t("Preview project", "预览当前项目"), "folder") : ""}
  </section>`;
}
async function practiceReview() {
  const snapshot = data;
  modal(t("Review a real fix", "复核一次真实修复"),
    `<p class="hint">${t("Compare three checks of the sibling-project fix. The proposed handoff is simulated. Practice leaves your project unchanged.",
      "对照三项并行审查的证据，判断相邻项目路径修复后支持哪些写法。交接结论为模拟内容，演练不会改动项目。")}</p><div id="practiceReview"></div>`);
  const panel = $("#practiceReview");
  const current = () => panel.isConnected && $("#modal").open && data === snapshot;
  try {
    const example = await api("walkthrough");
    if (!current()) return;
    window.FlowWalkthrough.mount(panel, example, language, "https://github.com/dominciyue/codex-flow",
      data.setup?.available ? {
        label: t("Preview project →", "预览当前项目 →"),
        run: () => {
          if (!current()) return;
          $("#modal").close();
          action("setup").catch(error);
        },
      } : null);
  } catch (err) {
    if (current()) error(err);
  }
}
function retrySetup(panel, limit, err) {
  if (!panel.isConnected || !$("#modal").open) return;
  panel.innerHTML = btn("setup-retry", t("Preview again", "重新预览"), "refresh", "", String(limit));
  error(err);
}
async function previewSetup(limit = 3) {
  setupDraft = null;
  const panel = $("#setupPanel");
  $("#modalError").textContent = "";
  panel.textContent = t("Checking filenames…", "正在检查文件名…");
  let draft;
  try {
    draft = await api("setup-preview", { max_parallel: limit });
  } catch (err) {
    return retrySetup(panel, limit, err);
  }
  if (!panel.isConnected || !$("#modal").open) return;
  setupDraft = draft;
  const { plan } = draft;
  panel.innerHTML = `<p class="hint">${t("Review the proposed file list. This step reads names and metadata only.", "请核对文件范围。这一步只读取名称和元数据。")}</p>
  <label class="field">${t("Parallel limit", "并行上限")}<select id="setupLimit">${[1, 2, 3, 4, 5, 6].map((n) => option(n, n, limit === n)).join("")}</select></label>
  <div class="setup-list">${plan.tasks.map((item) => `<section><h3>${esc(item.title)} <code>${esc(item.id)}</code></h3>${item.reads.length ? `<ul>${item.reads.map((path) => `<li><code dir="auto">${esc(path)}</code></li>`).join("")}</ul>` : `<p>${esc(item.objective)}</p>`}</section>`).join("")}</div>
  <p class="hint">${t("Creates", "创建")} <code>.workbench/plan.json</code> · ${t("No model calls", "不调用模型")}</p>
  <div class="actions">${btn("setup-create", t("Create plan", "创建计划"), "check", "primary")}</div>`;
}
function board() {
  const { plan, analysis, statuses, batch } = data;
  const done = Object.values(statuses).filter((s) => s === "done").length,
    n = plan.tasks.length,
    pct = Math.round((done / n) * 100);
  const waves = analysis.waves
    .map((wave, i) => {
      const left = wave.filter((k) => statuses[k] !== "done").length;
      const active = wave.some(
        (k) => batch.includes(k) || statuses[k] === "running",
      );
      return (
        (i ? icon("go", "connector") : "") +
        `<button class="phase ${active ? "active" : ""}" data-act="wave" data-val="${i}"><b>${waveName(i + 1)}</b><span>${left ? count(wave.length, "task", "项任务") : t("All done", "全部完成")}</span></button>`
      );
    })
    .join("");
  const views = [
    ["queue", t("Task queue", "任务队列")],
    ["graph", t("Dependency graph", "依赖图")],
  ]
    .map(
      ([id, label]) =>
        `<button data-act="view" data-val="${id}" aria-pressed="${boardView === id}">${icon(id)}${label}</button>`,
    )
    .join("");
  return (
    setupBanner() +
    heading(
      plan.title,
      plan.goal,
      (key !== "main"
        ? btn("nextCommand", t("Copy CLI command", "复制终端命令"), "queue")
        : "") +
        btn("briefs", t("Wave briefs", "本批简报"), "copy") +
        btn("page", t("Edit plan", "编排计划"), "edit", "primary", "edit"),
    ) +
    `<section class="card summary space">
 <div class="progress"><div class="ring"><svg viewBox="0 0 72 72"><circle cx="36" cy="36" r="31" fill="none" stroke="#e8efeb" stroke-width="6"/><circle cx="36" cy="36" r="31" fill="none" stroke="#218361" stroke-width="6" pathLength="100" stroke-dasharray="${pct} 100"/></svg><b>${pct}%</b></div>
 <div><small>${t("Completed", "已完成")}</small><div class="count">${done} <span>/ ${n}</span></div></div></div>
 <div class="wide"><div class="between"><h3>${t("Execution waves", "执行批次")}</h3><small>${t(`${batch.length} ready to assign · Up to ${plan.max_parallel} in parallel`, `可派发 ${batch.length} 项 · 并行上限 ${plan.max_parallel}`)}</small></div><div class="pipes">${waves}</div></div>
 </section>
 <div id="resume"></div>
 <div class="view-switch" role="group" aria-label="${t("Board view", "看板视图")}">${views}</div>` +
    (boardView === "graph" ? dependencyGraph() : queue())
  );
}
function queue() {
  const searchLabel = t("Search by title or ID", "搜索任务标题或 ID");
  return `<div class="grid"><div class="card">
 <div class="panelhead queue-tools">
 <div class="task-search">${icon("explore")}
 <input type="search" id="taskSearch" autocomplete="off" aria-label="${searchLabel}" placeholder="${searchLabel}" value="${esc(taskQuery)}">
 <button data-act="clearSearch" aria-label="${t("Clear search", "清除搜索")}" hidden>${icon("close")}</button></div>
 <select aria-label="${t("Filter by status", "筛选状态")}" id="filter">${option("", t("All statuses", "全部状态"), !filter)}${Object.keys(
   names,
 )
   .map((k) => option(k, names[k], k === filter))
   .join("")}</select></div>
 <div id="matchCount" role="status"></div><div class="tasklist"></div></div>
 <div class="card detail" id="detail" tabindex="-1" aria-labelledby="taskTitle"></div></div>`;
}
function matches(id) {
  const term = taskQuery.trim().toLowerCase();
  return (
    (!filter || filter === data.statuses[id]) &&
    (id.includes(term) || task(id).title.toLowerCase().includes(term))
  );
}
function showQueue() {
  const groups = data.analysis.waves.map((wave) => wave.filter(matches));
  const visible = groups.flat();
  if (visible.length && !visible.includes(selected)) selected = visible[0];
  $('[data-act="clearSearch"]').hidden = !taskQuery;
  $("#matchCount").textContent =
    filter || taskQuery.trim()
      ? t(
          `${visible.length} of ${tasksById.size} tasks`,
          `匹配 ${visible.length} / ${tasksById.size} 项任务`,
        )
      : "";
  $(".tasklist").innerHTML =
    groups
      .map((tasks, i) => {
        if (!tasks.length) return "";
        return (
          `<div class="group">${waveName(i + 1)} · ${count(tasks.length, "task", "项")}</div>` +
          tasks
            .map((k) => {
              const { role, title } = task(k);
              return `<button data-act="select" data-val="${esc(k)}" class="task ${selected === k ? "active" : ""}"><div class="identity"><span class="tile ${role}">${icon(role)}</span><span><b>${esc(title)}</b><small>${roles[role]} · ${esc(k)}</small></span></div>${badge(data.statuses[k])}</button>`;
            })
            .join("")
        );
      })
      .join("") ||
    `<div class="empty">${t("No matching tasks", "没有匹配的任务")}<div>${btn("clearFilters", t("Clear filters", "清除筛选"), "refresh", "link")}</div></div>`;
  $("#detail").hidden = !visible.length;
  $("#detail").innerHTML = visible.length ? detail() : "";
}
function dependencyGraph() {
  const { waves, critical_path: path } = data.analysis;
  const critical = new Set(path);
  const columns = waves
    .map((wave, i) => {
      const nodes = wave
        .map((id) => {
          const { title, depends_on: deps } = task(id);
          const status = data.statuses[id];
          const label = [
            title,
            id,
            names[status],
            critical.has(id) && t("Critical path", "关键路径"),
            deps.length &&
              t("Depends on ", "前置任务 ") + deps.join(t(", ", "、")),
          ]
            .filter(Boolean)
            .join(" · ");
          return `<button class="graph-node${critical.has(id) ? " critical" : ""}" data-act="select" data-val="${esc(id)}" title="${esc(label)}" aria-label="${esc(label)}" aria-current="${selected === id}">
        <span class="node-meta"><span class="node-id">${esc(id)}</span>${badge(status)}</span>
        <b>${esc(title)}</b></button>`;
        })
        .join("");
      return `<section class="graph-wave"><h3>${waveName(i + 1)}<span class="number">${wave.length}</span></h3><div class="graph-stack">${nodes}</div></section>`;
    })
    .join("");
  const jump = t("Jump to wave", "跳转到批次");
  return `<section class="card graph" aria-label="${t("Dependency graph", "依赖图")}">
    <div class="between panelhead">
      <div class="graph-legend"><span class="path-key">${t("Critical path", "关键路径")} · ${count(path.length, "task", "项任务")}</span>
      <span>${t("Dependency", "依赖关系")}</span></div>
      <select id="waveJump" aria-label="${jump}">${option("", jump, true)}${waves.map((_, i) => option(i, waveName(i + 1))).join("")}</select>
    </div>
    <div class="graph-scroll" role="group" aria-describedby="graphHelp">
      <div class="graph-canvas"><svg class="graph-edges" aria-hidden="true"></svg>${columns}</div>
    </div>
    <p id="graphHelp">${t("Use the arrow keys to move between tasks. Select a task to open its details.", "用方向键在任务间移动，选择节点可打开任务详情。")}</p>
  </section>`;
}
function drawEdges(canvas) {
  const origin = canvas.getBoundingClientRect();
  const positions = new Map();
  canvas.querySelectorAll(".graph-wave").forEach((column, wave) => {
    for (const node of column.querySelectorAll(".graph-node")) {
      const box = node.getBoundingClientRect();
      positions.set(node.dataset.val, {
        left: box.left - origin.left,
        right: box.right - origin.left,
        y: box.top - origin.top + box.height / 2,
        wave,
      });
    }
  });
  const path = data.analysis.critical_path;
  const next = new Map(path.slice(1).map((id, i) => [path[i], id]));
  const normal = [],
    critical = [];
  for (const { id, depends_on } of data.plan.tasks) {
    const to = positions.get(id);
    // Separate incoming arrowheads and keep long connections in the lower ports.
    const incoming = [...depends_on].sort((a, b) => {
      const left = positions.get(a),
        right = positions.get(b);
      return right.wave - left.wave || left.y - right.y;
    });
    const step = Math.min(20, 64 / Math.max(1, incoming.length - 1));
    for (const [index, dep] of incoming.entries()) {
      const from = positions.get(dep);
      const x = from.right,
        y = from.y,
        end = to.left - 3;
      const h = to.y + (index - (incoming.length - 1) / 2) * step;
      const mid = (x + end) / 2;
      // Route edges spanning intermediate waves beneath their cards.
      const lane = origin.height - 14 - (from.wave % 4) * 5;
      const curve =
        to.wave === from.wave + 1
          ? `C${mid} ${y} ${mid} ${h} ${end} ${h}`
          : `h8 q10 0 10 10 V${lane - 10} q0 10 10 10 H${end - 28} q10 0 10 -10 V${h + 10} q0 -10 10 -10 H${end}`;
      const onPath = next.get(dep) === id;
      (onPath ? critical : normal).push(
        `<path class="graph-edge${onPath ? " critical" : ""}" data-from="${esc(dep)}" data-to="${esc(id)}" d="M${x} ${y} ${curve} m-6 -4 l6 4 -6 4"/>`,
      );
    }
  }
  canvas.querySelector(".graph-edges").innerHTML =
    normal.join("") + critical.join("");
}
function mountGraph() {
  const canvas = $(".graph-canvas");
  const nodes = new Map(
    Array.from(canvas.querySelectorAll(".graph-node"), (node) => [
      node.dataset.val,
      node,
    ]),
  );
  const links = new Map();
  let traced = [];
  const highlight = (node) => {
    canvas.classList.toggle("tracing", !!node);
    for (const el of traced) el.classList.remove("traced");
    traced = links.get(node?.dataset.val) || [];
    for (const el of traced) el.classList.add("traced");
  };
  graphObserver = new ResizeObserver(() => {
    drawEdges(canvas);
    for (const id of nodes.keys()) links.set(id, []);
    for (const edge of canvas.querySelectorAll(".graph-edge")) {
      const { from, to } = edge.dataset;
      links.get(from).push(edge, nodes.get(to));
      links.get(to).push(edge, nodes.get(from));
    }
    highlight(canvas.querySelector(".graph-node:is(:focus-visible, :hover)"));
  });
  graphObserver.observe(canvas);
  for (const node of nodes.values()) {
    node.onmouseenter = node.onfocus = () => highlight(node);
    node.onmouseleave = () => highlight(canvas.querySelector(":focus-visible"));
    node.onblur = () => highlight(null);
    node.onkeydown = (e) => {
      const wave = node.closest(".graph-wave");
      const index = Array.from(node.parentNode.children).indexOf(node);
      const neighbor = (column) => {
        const stack = column?.querySelector(".graph-stack");
        return stack?.children[index] || stack?.lastElementChild;
      };
      const target = {
        ArrowLeft: neighbor(wave.previousElementSibling),
        ArrowRight: neighbor(wave.nextElementSibling),
        ArrowUp: node.previousElementSibling,
        ArrowDown: node.nextElementSibling,
      }[e.key];
      if (target) {
        e.preventDefault();
        target.focus();
      }
    };
  }
  const viewport = $(".graph-scroll");
  const current = nodes.get(selected);
  viewport.scrollLeft =
    current.offsetLeft + (current.offsetWidth - viewport.clientWidth) / 2;
}
function jumpToWave(index) {
  const node = document
    .querySelectorAll(".graph-wave")
    [index].querySelector(".graph-node");
  node.focus({ preventScroll: true });
  node.scrollIntoView({ block: "nearest", inline: "center" });
}
function reviewedResult(id) {
  return loadedReceipt?.results.find((row) => row.id === id);
}
function resultReference(id) {
  const row = reviewedResult(id);
  if (!row) return "";
  const title =
    row.status === "ok"
      ? t("Read the returned answer", "对照返回的回答")
      : t("Read the dispatch error", "查看派发错误");
  const tip = loadedReceipt.stale
    ? t(
        "Progress changed since dispatch. Recheck this result against the current task.",
        "派发后进度已变化，请按当前任务重新核对。",
      )
    : t(
        "Verify this text independently. Only your own summary and evidence will be saved.",
        "请独立核实。只会记录你填写的总结和证据。",
      );
  return `<details class="result-reference"><summary>${title}</summary><p>${tip}</p><pre>${esc(row.answer || row.error)}</pre></details>`;
}
function acceptanceCriteria(item) {
  return `<h3>${t("Acceptance criteria", "验收条件")}</h3><ul class="checklist">${item.acceptance
    .map((v) => `<li>${icon("check")}<span>${esc(v)}</span></li>`)
    .join("")}</ul>`;
}
function detail() {
  const item = task(selected),
    s = data.statuses[item.id],
    r = data.state.tasks[item.id];
  const files = (arr) => arr.map((p) => "<code>" + esc(p) + "</code>").join("");
  const links = (data.related?.[item.role] || [])
    .map((id) => btn("article", info(id)?.title || id, "library", "link", id))
    .join("");
  const primary = {
    ready: "start",
    running: "finish",
    done: "reopen",
    blocked: "retry",
  }[s];
  return `<div class="between"><span class="tag">${roles[item.role]} / ${esc(item.id)}</span>${badge(s)}</div>
 <h2 id="taskTitle">${esc(item.title)}</h2><p>${esc(item.objective)}</p>
 <dl class="fields"><dt>${t("Depends on", "前置任务")}</dt><dd>${item.depends_on.map((id) => btn("select", task(id).title, "", "link", id)).join("　") || t("None", "无")}</dd>
 <dt>${t("Reads", "读取范围")}</dt><dd>${files(item.reads) || t("Unspecified", "未指定")}</dd><dt>${t("Writes", "写入范围")}</dt><dd>${files(item.writes) || t("Read only", "只读")}</dd></dl>
 <div class="divider"></div>${acceptanceCriteria(item)}
 ${r.note ? `<div class="hint"><b>${t("Latest update", "最近记录")}</b><p>${esc(r.note)}</p>${r.evidence.map((v) => "<p>· " + esc(v) + "</p>").join("")}</div>` : ""}
 ${data.wait[item.id] ? '<div class="hint">' + esc(data.wait[item.id]) + "</div>" : ""}
 ${reviewedResult(item.id) ? btn("reviewTask", loadedReceipt.stale ? t("Review earlier result", "复核此前结果") : t("Review result", "复核结果"), "review", "link", item.id) : ""}
 <div class="actions">${btn("brief", t("View brief", "查看简报"), "report")}${s === "running" ? btn("act", t("Block", "阻塞"), "", "danger", "block") : ""}${primary ? btn("act", verbs[primary], primary === "start" ? "play" : "", primary === "reopen" ? "danger" : "primary", primary) : ""}</div>
 <div class="fine">${t("Starting a task only updates its status. Copy the brief to the agent to assign it.", "开始仅记录任务状态。派发时请复制简报给代理。")}</div>
 <div class="divider"></div><h3>${t("Related guides", "相关手册")}</h3><div class="related">${links}</div>`;
}
function parsePlan(text) {
  // JSON.parse can decode a lone surrogate or overflow to Infinity. Both
  // would change or fail when the editor writes the plan back to UTF-8.
  const invalid = /[\ud800-\udfff]/u;
  return JSON.parse(text, (key, value) => {
    if (invalid.test(key) || (typeof value === "string" && invalid.test(value)))
      throw Error(t("Check the Unicode escapes in the plan.", "请检查计划中的 Unicode 转义字符。"));
    if (typeof value === "number" && !Number.isFinite(value))
      throw Error(t("A number is out of range.", "计划中有数字超出范围。"));
    return value;
  });
}
function scheduleValidation() {
  clearTimeout(validationTimer);
  if (workspaceChanged) return;
  const draft = editText,
    target = $("#schedule"),
    invalid = $("#invalid");
  invalid.textContent = "";
  target.textContent = t("Checking your draft…", "正在校验草稿…");
  validationTimer = setTimeout(async () => {
    if (!target.isConnected) return;
    try {
      const plan = parsePlan(draft);
      const analysis = await api("validate", { plan, capacity: true });
      if (draft === editText && target.isConnected)
        showSchedule(target, plan, analysis);
    } catch (err) {
      if (draft !== editText || !target.isConnected) return;
      invalid.textContent = planError(err);
      target.textContent = planError(err);
    }
  }, 300);
}
function setPlanSaving(pending) {
  savingPlan = pending;
  const button = $('[data-act="create"]');
  if (!button) return;
  button.disabled = pending;
  button.setAttribute("aria-busy", String(pending));
}
function mountEditor(validate = true) {
  if (editMode === "form") {
    try {
      window.FlowPlanForm.mount($("#planForm"), {
        plan: parsePlan(editText),
        language,
        selectedId: formTask,
        onChange(plan, id) {
          formTask = id;
          const value = JSON.stringify(plan, null, 2);
          if (value === editText) return;
          editText = $("#json").value = value;
          persistDraft();
          scheduleValidation();
        },
      });
    } catch (err) {
      editMode = "json";
      render();
      $("#invalid").textContent = planError(err);
      return;
    }
  }
  if (validate) scheduleValidation();
}
function editor() {
  const plan = data.plan;
  if (editText === null) editText = JSON.stringify(plan, null, 2);
  return (
    heading(
      pages.edit,
      t(
        "Start with a template or the current plan. Saving a new plan keeps the original history intact.",
        "从模板或当前计划开始。另存为独立计划，原始记录会保留。",
      ),
      btn("import", t("Import JSON", "导入 JSON"), "folder") +
        btn("export", t("Export JSON", "导出 JSON"), "down") +
        btn("create", t("Save as new plan", "另存计划"), "plus", "primary"),
    ) +
    `<div class="grid"><div class="card pad"><div class="between"><h2>${t("Edit plan", "编辑计划")}</h2>${btn("check", t("Validate and schedule", "校验与排程"), "check")}</div>
 <div id="draftStatus" role="status"></div>
 <input type="file" id="planImport" accept="application/json,.json" hidden>
 <label class="field">${t("Load template", "导入模板")}<select id="recipe">${option("", t("Choose a plan template…", "选择计划模板…"), true)}${option("current", t("Restore current plan", "恢复当前计划"))}${Object.entries(
   data.templates,
 )
   .map(([k, t]) => option(k, t.title))
   .join("")}</select></label>
 <div class="view-switch editor-switch" role="group" aria-label="${t("Editor mode", "编辑模式")}">
 <button data-act="editMode" data-val="form" aria-pressed="${editMode === "form"}">${t("Form", "表单")}</button>
 <button data-act="editMode" data-val="json" aria-pressed="${editMode === "json"}">JSON</button></div>
 <div id="planForm"></div>
 <textarea class="editor code" id="json" ${editMode === "form" ? "hidden" : ""} aria-label="${t("Plan JSON", "计划 JSON")}" spellcheck="false">${esc(editText)}</textarea><div id="invalid" role="alert" class="error"></div></div>
 <div class="card pad"><div class="between"><h2>${t("Schedule preview", "排程预览")}</h2>${btn("exportSchedule", t("Export schedule", "导出排程"), "down")}</div>
 <p class="fine">${t("Offline HTML includes task IDs and short titles. Check them before sharing.", "离线 HTML 含任务编号和短标题，分享前请核对。")}</p>
 <div id="schedule"></div><div class="divider"></div>
 <h3>${t("Scheduling rules", "编排规则")}</h3><div class="prose">
 <p>${t("Use depends_on to set dependencies. Set the parallel task limit between 1 and 6. Only build tasks can write files.", "用 depends_on 指定依赖，并行上限为 1 到 6。只有 build 任务可写入文件。")}</p>
 <p>${t("Use project-relative paths without trailing slashes or wildcards. Tasks run in separate waves when one writes to a path the other reads or writes.", "路径使用项目内相对路径，不带尾部斜杠或通配符。读写、写写范围重叠时，任务会分批执行。")}</p>
 <p>${t("Adjust template paths to your project. Validation checks structure and dependencies only. It skips file existence checks.", "模板路径需要按实际项目调整。校验只检查结构和依赖，不检查文件是否存在。")}</p></div></div></div>`
  );
}
function showSchedule(target, plan, analysis) {
  const { best_limit, min_waves, scenarios } = analysis;
  const titles = new Map(plan.tasks.map(({ id, title }) => [id, esc(title)]));
  const title = (id) => titles.get(id);
  const label = t("Parallel limit", "并行上限");
  const note = t(
    `Limit ${best_limit} is the first to reach the fewest waves (${min_waves}). Select a limit to update this draft. Wave counts do not predict runtime.`,
    `最少可排成 ${min_waves} 批，达到这个批次数只需 ${best_limit} 路并行。点击上限可修改草稿。批次数不代表耗时。`,
  );
  const choices = scenarios.map(({ limit, wave_count }) =>
    `<button type="button" data-limit="${limit}" aria-pressed="${limit === plan.max_parallel}"
      aria-label="${label} ${limit} · ${count(wave_count, "wave", "个批次")}">
      <strong>${limit}</strong><span>${count(wave_count, "wave", "批")}</span></button>`,
  ).join("");
  target.innerHTML = `<div class="capacity"><h3>${label}</h3>
    <div role="group" aria-label="${label}">${choices}</div><p class="fine">${note}</p></div>
    <div class="schedule-detail" aria-live="polite">${scheduleHtml(title, analysis)}</div>
    <div class="divider"></div><h3>${t("Longest dependency chain", "最长依赖链")}</h3>
    <p class="hint">${analysis.critical_path.map(title).join(" → ")}</p>
    <div class="schedule-conflicts"></div>`;
  showConflicts(target.querySelector(".schedule-conflicts"), analysis.conflicts, titles);
  const buttons = target.querySelectorAll("[data-limit]");
  for (const button of buttons) {
    button.addEventListener("click", () => {
      const limit = Number(button.dataset.limit);
      if (!button.isConnected || limit === plan.max_parallel) return;
      // The validated scenarios differ only in their limit. Keep focus and reuse them.
      plan.max_parallel = limit;
      editText = $("#json").value = JSON.stringify(plan, null, 2);
      persistDraft();
      mountEditor(false);
      for (const item of buttons)
        item.setAttribute("aria-pressed", String(item === button));
      target.querySelector(".schedule-detail").innerHTML = scheduleHtml(title, {
        ...analysis,
        waves: scenarios[limit - 1].waves,
      });
    });
  }
}
function scheduleHtml(title, a) {
  return (
    `<p class="hint">${count(a.task_count, "task", "项任务")} · ${count(a.waves.length, "wave", "个批次")} · ${count(a.conflicts.length, "conflict", "处需错开")}</p>` +
    a.waves
      .map(
        (w, i) =>
          `<div class="fields"><span class="muted">${waveName(i + 1)}</span><span>${w.map(title).join(t(", ", "、"))}</span></div>`,
      )
      .join("")
  );
}
function showConflicts(target, pairs, titles) {
  if (!pairs.length) return;
  const title = (id) => titles.get(id);
  if (pairs.length <= 6) {
    target.innerHTML = pairs
      .map((pair) => `<p class="hint">${pair.map(title).join(" ↔ ")}</p>`)
      .join("");
    return;
  }
  // A 200-task draft can have 19,900 pairs. Expand only the task being checked.
  const neighbors = new Map(Array.from(titles.keys(), (id) => [id, []]));
  for (const [a, b] of pairs) {
    neighbors.get(a).push(b);
    neighbors.get(b).push(a);
  }
  target.innerHTML = `<h3>${t("Conflicts by task", "按任务查看文件冲突")}</h3>`;
  for (const [id, others] of neighbors) {
    if (!others.length) continue;
    const row = document.createElement("details");
    row.innerHTML = `<summary>${title(id)} · ${count(others.length, "conflict", "处需错开")}</summary><ul></ul>`;
    row.addEventListener("toggle", () => {
      row.querySelector("ul").innerHTML = row.open
        ? others.map((other) => `<li>${title(other)}</li>`).join("")
        : "";
    });
    target.append(row);
  }
}
function clearReceipt() {
  ++reviewRequest;
  loadedReceipt = null;
  reviewTask = "";
}
function confirmReviewDiscard() {
  return (
    !loadedReceipt?.drafts.size ||
    window.confirm(
      t(
        "Discard the unsaved review notes for this receipt?",
        "放弃这份回执尚未保存的复核草稿？",
      ),
    )
  );
}
function hasNewReviewEdits(before) {
  // Each input replaces its draft object. A previous confirmation covers only those versions.
  if (!loadedReceipt) return false;
  for (const [id, draft] of loadedReceipt.drafts)
    if (before.get(id) !== draft) return true;
  return false;
}
function review() {
  return (
    heading(
      pages.review,
      t(
        "Check each answer against the files. Write your findings, then review them together before saving.",
        "对照文件和验收条件逐项核查回答。写下自己的结论和证据，最后一起预览并保存。",
      ),
      '<div id="findingTools"></div>',
    ) + '<div id="reviewPanel"></div>'
  );
}
function receiptBytes(file) {
  if (file.size > 512 * 1024)
    throw Error(
      t("Choose a receipt of 512 KiB or less.", "回执大小不能超过 512 KiB。"),
    );
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",").pop());
    reader.onerror = reader.onabort = () =>
      reject(Error(t("Could not read the receipt.", "无法读取回执。")));
    reader.readAsDataURL(file);
  });
}
function snapshotFields() {
  return {
    revision: data.state.revision,
    fingerprint: data.state.plan_fingerprint,
  };
}
function selectRemaining(receipt, recorded, revision) {
  // Only the local server can link past decisions to this exact receipt.
  if (!recorded?.length || receipt.example) return;
  receipt.recorded = recorded;
  receipt.recordedAt = revision;
  receipt.stale = false;
  reviewTask = receipt.results.find(
    (row) => row.status === "ok" && !recorded.includes(row.id),
  )?.id || recorded[0];
}
async function importReceipt(file) {
  const request = ++reviewRequest,
    snapshot = data;
  const current = () =>
    request === reviewRequest && snapshot === data && page === "review";
  $("#pageError").textContent = "";
  try {
    const content = file ? await receiptBytes(file) : undefined;
    if (!current()) return;
    const receipt = await api(file ? "review" : "review-example", {
      ...snapshotFields(),
      content,
      details: true,
    });
    if (!current()) return;
    if (!confirmReviewDiscard()) return;
    const { recorded, ...details } = receipt;
    loadedReceipt = { ...details, example: !file, language, content, drafts: new Map() };
    reviewTask = "";
    selectRemaining(loadedReceipt, recorded, snapshot.state.revision);
    mountReview();
  } catch (err) {
    if (current()) error(err);
  }
}
function markOutdatedReview() {
  const preview = $("#modal[open] #reviewProposals");
  if (!preview || $("#modal").hasAttribute("aria-busy")) return;
  const confirm = $("#confirmReviews");
  if (confirm) confirm.disabled = true;
  if (!preview.children.length) preview.textContent = "";
  for (const select of preview.querySelectorAll("select")) select.disabled = true;
  for (const input of preview.querySelectorAll("input")) input.readOnly = true;
  $("#reviewPreviewWarning").hidden = false;
}
async function previewReviews(records, showAnswer) {
  const request = ++reviewRequest;
  const receipt = loadedReceipt,
    snapshot = data;
  if (!receipt || receipt.stale || outdated) {
    error(
      Error(
        t(
          "Refresh the board before recording reviews.",
          "请先刷新看板，核对最新进度。",
        ),
      ),
    );
    return;
  }
  const entries = records
    .map(
      ({ id, note, evidence }) =>
        `<section class="review-entry"><h3>${esc(task(id).title)} <code>${esc(id)}</code></h3>
    <p>${esc(note)}</p><ul>${evidence.map((value) => `<li>${esc(value)}</li>`).join("")}</ul></section>`,
    )
    .join("");
  const included = new Set(records.map((record) => record.id));
  const remaining = receipt.results.filter(
    (row) => row.status === "ok" && !included.has(row.id) && !receipt.recorded?.includes(row.id),
  );
  const reviewLinks = remaining.length
    ? `<div class="review-unreviewed"><span>${t("Answers left out of this review", "未纳入本次验收的回答")}</span>
      ${remaining.map(({ id }) => `<button type="button" data-unreviewed="${esc(id)}">${esc(id)}</button>`).join("")}</div>`
    : "";
  const notice = receipt.example
    ? t(
        "Practice preview. These notes will not be saved.",
        "这是演练预览，示例不会写入进度。",
      )
    : remaining.length
      ? t(
          "Only these tasks will be marked complete. You can continue with this receipt if no other progress changes.",
          "只将下列任务标为完成。只要没有其他进度变更，就可以用同一份回执继续复核。",
        )
      : t("The tasks below will be marked complete.", "将下列任务标为完成。");
  modal(
    t("Check your findings", "核对验收记录") +
      " · " +
      count(records.length, "task", "项"),
    `<p class="handoff-reminder">${notice}</p>
    <p id="reviewPreviewWarning" role="alert" hidden>${t(
      "This preview is out of date. Copy any reasons you need, then close and refresh.",
      "预览已过期。请先复制需要保留的理由，再关闭预览并刷新状态。",
    )}</p>
    ${reviewLinks}<div id="reviewProposals" role="status"></div>${entries}
    <div class="actions review-confirm">${btn("close", t("Back to editing", "返回编辑"))}
    ${receipt.example ? "" : `<button type="button" class="primary" id="confirmReviews">${t("Save and mark complete", "保存并标记完成")}</button>`}</div>`,
  );
  for (const link of document.querySelectorAll("#modal [data-unreviewed]")) {
    link.onclick = () => {
      if (snapshot !== data || loadedReceipt !== receipt) return;
      $("#modal").close();
      showAnswer(link.dataset.unreviewed);
    };
  }
  const confirm = $("#confirmReviews");
  let readDecisions = () => [];
  let previewKey;
  if (records.some(row => row.finding)) {
    const proposals = $("#reviewProposals");
    if (confirm) confirm.disabled = true;
    proposals.textContent = t("Comparing evidence…", "正在对照证据…");
    const active = () => !outdated && request === reviewRequest && snapshot === data &&
      loadedReceipt === receipt && proposals.isConnected && $("#modal").open;
    try {
      const preview = await api("preview-reviews", {
        ...snapshotFields(), records, content: receipt.content, receipt_key: receipt.receipt_key,
        ...(receipt.example ? { example: true, language: receipt.language } : {}),
      });
      if (!active()) return;
      previewKey = preview.preview_key;
      readDecisions = window.FlowFindings.preview(proposals, {
        issues: preview.findings, t, esc, confirm,
      });
      if (confirm) confirm.disabled = false;
    } catch (err) {
      if (active()) {
        proposals.textContent = "";
        error(err);
      }
      return;
    }
  }
  if (!confirm) return;
  confirm.onclick = async () => {
    if (confirm.disabled) return;
    if (snapshot !== data || loadedReceipt !== receipt || outdated) {
      error(
        Error(
          t("Progress changed. Refresh the board.", "进度已变化，请刷新看板。"),
        ),
      );
      return;
    }
    const decisions = readDecisions();
    if (!decisions) return;
    const dialog = $("#modal");
    const unlock = lockDialog(dialog);
    try {
      const result = await api("record-reviews", {
        ...snapshotFields(),
        content: receipt.content,
        receipt_key: receipt.receipt_key,
        records,
        ...(decisions.length ? { decisions, preview_key: previewKey } : {}),
      });
      if (loadedReceipt !== receipt || data !== snapshot) return;
      receipt.drafts.clear();
      selectRemaining(receipt, result.recorded, result.state.revision);
      dialog.close();
      accept(result);
      window.scrollTo(0, 0);
      alertUser(
        t("Review saved", "验收记录已保存") +
          " · " +
          count(records.length, "task", "项"),
      );
    } catch (err) {
      error(err);
    } finally {
      unlock();
      if (outdated || snapshot !== data) markOutdatedReview();
    }
  };
}
function mountReview() {
  window.FlowReview.mount($("#reviewPanel"), {
    data,
    language,
    t,
    receipt: loadedReceipt,
    selectedId: reviewTask,
    onSelect: (id) => {
      reviewTask = id;
    },
    onFile: importReceipt,
    onExample: data.review_example ? () => importReceipt() : null,
    onTask: openTask,
    onCopy: (text) => copy(text).catch(error),
    onPreview: previewReviews,
    onBriefs: () => action("briefs").catch(error),
    onBoard: () => action("page", "board").catch(error),
    onReport: () => action("page", "report").catch(error),
    onIssue: (id) => action("page", "report")
      .then(() => focusIssue(id))
      .catch(error),
    onExport: () => action("saveHtml").catch(error),
    onClear: () => {
      if (!confirmReviewDiscard()) return;
      clearReceipt();
      render();
    },
  });
}
function focusIssue(id) {
  const issue = $(`[data-issue="${id}"]`);
  issue?.focus({ preventScroll: true });
  issue?.scrollIntoView({ block: "center" });
}
function mountFindings() {
  const snapshot = data;
  const showReport = () => action("page", "report").catch(error);
  window.FlowFindings.mount($("#findingTools"), {
    data, t, esc, modal, showReport, compact: page === "review",
    async recheck(finding) {
      if (snapshot !== data || outdated) {
        error(Error(t("Progress changed. Refresh the board.", "进度已变化，请刷新看板。")));
        return;
      }
      modal(t("Recheck brief", "复核简报"), `<p id="recheckLoading" role="status">${t("Checking sources…", "正在核对来源…")}</p>`);
      const loading = $("#recheckLoading");
      const current = () => loading.isConnected && $("#modal").open && data === snapshot;
      try {
        const { text } = await api("verification-brief", { ...snapshotFields(), finding });
        if (current()) showBriefs([{ id: finding, text }], false, finding);
      } catch (err) {
        if (!current()) return;
        loading.remove();
        error(err);
      }
    },
    async submit(op, fields) {
      if (snapshot !== data || outdated) {
        error(Error(t("Progress changed. Refresh the board.", "进度已变化，请刷新看板。")));
        return;
      }
      const dialog = $("#modal");
      const unlock = lockDialog(dialog);
      try {
        const result = await api(op, { ...snapshotFields(), fields });
        if (snapshot !== data) return;
        if (loadedReceipt?.recordedAt === data.state.revision)
          loadedReceipt.recordedAt = result.state.revision;
        dialog.close();
        page = "report";
        accept(result);
        const updated = data.findings.find(r => r.decision?.revision === data.state.revision ||
          r.sources.some(s => s.revision === data.state.revision));
        if (updated) focusIssue(updated.id);
        alertUser(op === "finding" ? t("Assessment saved", "判断已保存") : t("Decision saved", "决定已保存"));
      } catch (err) {
        error(err);
      } finally {
        unlock();
      }
    },
  });
}
function report() {
  const past = new Set(data.superseded_reviews);
  const actions = {
    start: t("Started", "已开始"),
    finish: t("Completed", "已完成"),
    block: t("Blocked", "已阻塞"),
    retry: t("Requeued", "已重新排队"),
    reopen: t("Reopened", "已重开"),
    finding: t("Finding", "发现"),
    decide: t("Decision", "人工决定"),
  };
  const timeline = data.state.history.map((event, index) => {
    const label = past.has(index) ? t("Superseded", "已失效") : actions[event.action];
    const reset = event.reset?.length
      ? "<p>" + t("Downstream tasks reset: ", "重置下游 ") + esc(event.reset.join(t(", ", "、"))) + "</p>"
      : "";
    const evidence = (event.evidence || [])
      .map((value) => "<div><code>" + esc(value) + "</code></div>")
      .join("");
    return `<div class="divider"></div><div class="between">
      <h3>${esc(task(event.task).title)}</h3>
      <span class="badge${past.has(index) ? " blocked" : ""}">${esc(label)}</span></div>
      <small>${esc(new Date(event.at).toLocaleString(language))}</small>
      <p>${esc(window.FlowFindings.eventText(event, t, index + 1))}</p>
      <p>${esc(event.note)}</p>${evidence}${reset}`;
  });
  return (
    heading(
      pages.report,
      t(
        "Review outstanding work, acceptance evidence and past events for the current plan.",
        "按当前状态汇总未决事项、验收证据和历史事件。",
      ),
      btn("copyReport", t("Copy handoff", "复制交接"), "copy") +
        btn("saveReport", t("Export Markdown", "导出 Markdown"), "down") +
        btn("saveHtml", t("Export HTML", "导出 HTML"), "down", "primary"),
    ) +
    `<p class="handoff-reminder">${t("Markdown lists current evidence. Offline HTML also includes earlier evidence. Check the full history before sharing.", "Markdown 只列出当前有效的证据。离线 HTML 还包含历史证据，分享前请检查完整记录。")}</p>` +
    '<div id="findingTools"></div>' +
    `<div class="grid"><div class="card pad"><h2>${t("Event timeline", "事件时间线")}</h2>${
      timeline.reverse().join("") ||
      `<div class="empty">${t("Events appear here once you start a task.", "开始一项任务后，事件将在这里显示。")}</div>`
    }</div>
 <div class="card pad"><h2>${t("Handoff preview", "交接预览")}</h2><pre>${esc(handoff())}</pre></div></div>`
  );
}
function usage() {
  const u = data.usage,
    p = data.pairs;
  return (
    heading(
      t("Usage and evaluations", "用量与评测"),
      t(
        "Local token counts and weekly account quotas are tracked separately. Evaluations compare runs on the same cases.",
        "本地 token 计数和账户周额度分别记录。对照评测按相同案例配对。",
      ),
    ) +
    `<div class="grid"><div>
 <section class="card pad space"><div class="between"><h2>${t("Log summary", "日志汇总")}</h2><span class="badge">${data.demo.usage ? t("Sample data", "合成示例") : t("Selected logs", "指定日志")}</span></div>
 <div class="hint">${count(u.files, "file", "个文件")} · ${count(u.events, "usage event", "条用量事件")} · ${t(count(u.skipped_lines, "line", "行") + " skipped", `跳过 ${u.skipped_lines} 行`)}</div>
 <div class="stats">${[
   [t("Total", "总计"), u.total_tokens],
   [t("Input", "输入"), u.input_tokens],
   [t("Output", "输出"), u.output_tokens],
   [t("Cached input", "缓存输入"), u.cached_input_tokens],
   [t("Reasoning output", "推理输出"), u.reasoning_output_tokens],
 ]
   .map(([k, v]) => `<div><small>${k}</small><strong>${fmt(v)}</strong></div>`)
   .join("")}</div>
 <div class="divider"></div>${u.warnings.map((w) => '<p class="fine">' + esc(w) + "</p>").join("")}
 <p class="fine">${t("Start with <code>serve --log file.jsonl</code> to load a log. Repeat --log for more files.", "启动时用 <code>serve --log 文件.jsonl</code> 读取指定日志，可重复传入。")}</p></section>
 <section class="card pad"><div class="between"><h2>${t("Paired evaluation", "配对评测")}</h2><span class="badge">${data.demo.pairs ? t("Sample data", "合成示例") : t("Selected experiment", "指定实验")}</span></div>
 <div class="wide"><table><thead><tr><th>${t("Metric", "指标")}</th><th>${t("Baseline", "基线")}</th><th>${t("Candidate", "候选")}</th><th>${t("Difference", "差值")}</th></tr></thead><tbody>
 ${Object.entries({
   seconds: t("Seconds", "秒数"),
   tokens: t("Tokens", "Token"),
   passed: t("Passed", "通过数"),
   retries: t("Retries", "重试数"),
 })
   .map(
     ([k, v]) =>
       `<tr><td>${v}</td><td>${fmt(p.baseline[k])}</td><td>${fmt(p.candidate[k])}</td><td>${fmt(p.delta[k])}</td></tr>`,
   )
   .join("")}</tbody></table></div>
 <p class="fine">${count(p.cases, "case", "组案例")}${t(". Difference is candidate minus baseline. Load your own data with <code>serve --pairs file.json</code>.", "，差值为候选减去基线。用 <code>serve --pairs 文件.json</code> 替换样例。")}</p></section></div>
 <section class="card pad"><h2>${t("Weekly quota estimate", "周额度估算")}</h2><p class="hint">${t("Enter two remaining quota readings from the same period. Calculations stay in your browser. Other sessions and rounding can affect the estimate.", "输入同一计量周期的两次剩余读数。计算仅在浏览器内进行，结果受其他会话和读数取整影响。")}</p>
 <form id="quota">
 ${[
   ["before", t("Initially remaining (%)", "开始时剩余（%）")],
   ["after", t("Currently remaining (%)", "当前剩余（%）")],
   ["minutes", t("Elapsed time (minutes)", "间隔（分钟）")],
   ["target", t("Target remaining (%)", "目标剩余（%）")],
 ]
   .map(
     ([k, v]) =>
       `<label class="field">${v}<input type="number" required name="${k}" step="any" min="0" ${k === "minutes" ? "" : 'max="100"'}></label>`,
   )
   .join("")}
 <button type="submit" class="primary">${t("Calculate usage rate", "计算消耗速率")}</button></form><div id="estimate" aria-live="polite"></div>
 <div class="divider"></div>${btn("article", t("Understanding quotas and metering", "如何理解额度与计量"), "library", "link", "usage-metering")}</section></div>`
  );
}
function library() {
  return (
    heading(
      pages.library,
      t(
        "Find practical steps, common pitfalls and primary sources for your task.",
        "按当前任务查找实践建议、常见误区和一手来源。",
      ),
    ) +
    `<div class="grid"><div class="card pad"><input type="search" aria-label="${t("Search guides", "搜索手册")}" id="search" placeholder="${t("Search titles, steps or keywords…", "搜索标题、步骤或关键词…")}" value="${esc(query)}">
 <div class="filters">${["", "@labs", ...new Set(notes.map((n) => n.category))].map((c) => btn("category", c === "@labs" ? t("Labs", "实验") : c || t("All", "全部"), "", category === c ? "active" : "", c)).join("")}</div><div id="results"></div></div><article class="card detail prose" id="article"></article></div>`
  );
}
function showNotes() {
  const rows = notes.filter(
    (n) =>
      (!category ||
        n.category === category ||
        (category === "@labs" && n.lab)) &&
      JSON.stringify(n).toLowerCase().includes(query.trim().toLowerCase()),
  );
  if (!rows.some((n) => n.id === article)) article = rows[0]?.id;
  $("#results").innerHTML =
    '<div class="group">' +
    count(rows.length, "note", "条笔记") +
    "</div>" +
    rows
      .map(
        (n) =>
          `<button class="article ${n.id === article ? "active" : ""}" data-act="read" data-val="${esc(n.id)}"><span><b>${esc(n.title)}</b><small>${esc(n.summary)}</small></span></button>`,
      )
      .join("");
  const n = info(article);
  $("#article").innerHTML = n
    ? `<span class="tag">${esc(n.category)}</span><h2>${esc(n.title)}</h2><p>${esc(n.body)}</p>
 <h3>${t("Steps", "操作步骤")}</h3><ol>${(n.steps || []).map((x) => "<li>" + esc(x) + "</li>").join("")}</ol>
 ${n.lab ? btn("labCopy", t("Copy lab command", "复制实验命令"), "copy", "", n.id) : ""}
 <div class="hint"><b>${t("Common pitfalls", "常见误区")}</b><p>${esc(n.pitfall)}</p></div><h3>${t("Sources and further reading", "依据与延伸阅读")}</h3>
 ${(n.sources || [])
   .filter((s) => s.url.startsWith("https://"))
   .map(
     (s) =>
       `<a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.title)} ↗</a>`,
   )
   .join("")}`
    : `<div class="empty">${t("No matches. Try another search or filter.", "没有匹配项，请调整关键词或筛选。")}</div>`;
}
function projectOptions(active) {
  const entries = Object.entries(data.choices);
  const groups = new Map();
  for (const [id, title] of entries) {
    if (id === "main") continue;
    // Native selects collapse whitespace. Match those labels, even after import.
    const name = title.trim().replace(/\s+/g, " ").normalize();
    if (!groups.has(name)) groups.set(name, []);
    groups.get(name).push(id);
  }
  const tags = new Map();
  for (const ids of groups.values()) {
    if (ids.length < 2) continue;
    // Use a recognizable prefix from `codex-flow plans`, extending on collision.
    let length = 6;
    while (length < 16 && new Set(ids.map((id) => id.slice(0, length))).size < ids.length)
      length++;
    for (const id of ids) tags.set(id, id.slice(0, length));
  }
  return entries.map(([id, title]) => {
    const label = tags.has(id) ? tags.get(id) + " · " + title : title;
    return option(id, (id === "main" ? "" : "· ") + label, id === active);
  }).join("");
}
function render() {
  if (page !== "review") ++reviewRequest;
  graphObserver?.disconnect();
  graphObserver = null;
  notes = localizedNotes();
  $("#pageName").textContent = pages[page];
  $("#nav").innerHTML = Object.entries(pages)
    .map(([k, v]) => btn("page", v, k, k === page ? "on" : "", k))
    .join("");
  $("#choose").innerHTML =
    icon("folder") +
    `<select id="project" aria-label="${t("Choose plan", "选择计划")}">${projectOptions(key)}</select>`;
  if (page === "edit") draftPending = false;
  $("#content").innerHTML =
    '<div id="pageError" class="error" role="alert"></div>' +
    `<div class="flow-notice" id="changedNotice" ${outdated ? "" : "hidden"}>${changeActions()}</div>` +
    recoveryBanner() +
    { board, edit: editor, review, report, usage, library }[page]();
  if (page === "review") mountReview();
  if (page === "review" || page === "report") mountFindings();
  if (page === "board") {
    window.FlowResume.mount($("#resume"), {
      data,
      language,
      onTask: openTask,
      onReport: () => action("page", "report").catch(error),
    });
    if (boardView === "graph") mountGraph();
    else showQueue();
  }
  if (page === "library") showNotes();
  if (page === "edit") {
    setPlanSaving(savingPlan);
    mountEditor();
    showDraftStatus();
  }
}
function openTask(id) {
  page = "board";
  filter = taskQuery = "";
  chooseTask(id);
  $("#detail").focus({ preventScroll: true });
}
function chooseTask(id) {
  const fromGraph = boardView === "graph";
  if (!matches(id)) filter = taskQuery = "";
  const top = $(".tasklist")?.scrollTop || 0;
  boardView = "queue";
  selected = id;
  render();
  $(".tasklist").scrollTop = top;
  $(".task.active")?.scrollIntoView({ block: "nearest" });
  if (fromGraph || window.innerWidth <= 755) {
    $("#detail").focus({ preventScroll: true });
    $("#detail").scrollIntoView({ block: "start" });
  }
}
function bindEventForm(action) {
  const form = $("#event"),
    snapshot = data,
    taskId = selected;
  form.onsubmit = (event) => {
    event.preventDefault();
    if (form.querySelector("button").disabled) return;
    if (snapshot !== data || taskId !== selected) {
      error(
        Error(
          t(
            "The task changed. Copy your notes and reopen the task.",
            "任务已变化，请先复制记录，再重新打开任务。",
          ),
        ),
      );
      return;
    }
    const fields = Object.fromEntries(new FormData(form));
    const evidence = (fields.evidence || "")
      .split("\n")
      .map((s) => s.trim())
      .filter(Boolean);
    const unlock = lockDialog($("#modal"));
    transition(action, fields.note.trim(), evidence).catch(error).finally(unlock);
  };
}
async function transition(action, note = "", evidence = []) {
  const snapshot = data,
    request = viewRequest,
    form = $("#event");
  const current = () =>
    snapshot === data &&
    request === viewRequest &&
    (form ? form === $("#event") : !$("#modal").open);
  let res;
  try {
    res = await api("action", {
      task: selected,
      action,
      note,
      evidence,
      ...snapshotFields(),
    });
  } catch (err) {
    if (current()) throw err;
    return;
  }
  if (!current()) {
    if (key === snapshot.key) checkRevision();
    return;
  }
  if (form) $("#modal").close();
  filter = "";
  accept(res);
  alertUser(
    t("Status saved · Revision ", "状态已保存 · 版本 ") + res.state.revision,
  );
}
async function action(act, val) {
  if (act === "downloadDraft" && workspaceChanged && hasEdits()) {
    download(editText, "plan-draft.json", "application/json");
    return;
  }
  if (act === "sync") {
    if ($("#briefControls")) $("#modal").close();
    return loadPlan(true);
  }
  if (act === "discardDraft" && confirmReplace()) {
    window.FlowDrafts.clear(draftScope());
    draftPending = false;
    editText = null;
    render();
    return;
  }
  if (act === "walkthrough") return practiceReview();
  if (act === "setup") {
    modal(
      t("Preview project", "预览当前项目") + " · " + data.setup.folder,
      '<div id="setupPanel"></div>',
    );
    return previewSetup();
  }
  if (act === "setup-retry") return previewSetup(Number(val));
  if (act === "setup-create" && setupDraft && confirmReplace() && confirmReviewDiscard()) {
    const dialog = $("#modal"),
      panel = $("#setupPanel"),
      { token, plan } = setupDraft;
    setupDraft = null;
    ++viewRequest;
    ++reviewRequest;
    const unlock = lockDialog(dialog);
    try {
      const result = await api("setup-create", { token, max_parallel: plan.max_parallel });
      dialog.close();
      accept(result, true);
      alertUser(t("Created .workbench/plan.json", "已创建 .workbench/plan.json"));
    } catch (err) {
      retrySetup(panel, plan.max_parallel, err);
    } finally {
      unlock();
    }
    return;
  }
  if (act === "editMode" && editMode !== val) {
    editMode = val;
    render();
    $('.editor-switch [aria-pressed="true"]').focus({ preventScroll: true });
  }
  if (act === "reviewTask") {
    reviewTask = val;
    return action("page", "review");
  }
  if (act === "page") {
    page = val;
    render();
    window.scrollTo(0, 0);
  }
  if (act === "select") chooseTask(val);
  if (act === "view") {
    boardView = val;
    render();
    $('.view-switch [aria-pressed="true"]').focus({ preventScroll: true });
  }
  if (act === "clearSearch" || act === "clearFilters") {
    taskQuery = $("#taskSearch").value = "";
    if (act === "clearFilters") filter = $("#filter").value = "";
    showQueue();
    $("#taskSearch").focus();
  }
  if (act === "wave") {
    if (boardView === "graph") return jumpToWave(Number(val));
    filter = taskQuery = "";
    chooseTask(data.analysis.waves[Number(val)][0]);
  }
  if (act === "close") $("#modal").close();
  if (act === "import") {
    const input = $("#planImport");
    if (input) input.click();
  }
  if (act === "article") {
    article = val;
    category = query = "";
    page = "library";
    render();
    window.scrollTo(0, 0);
  }
  if (act === "category") {
    category = val;
    render();
  }
  if (act === "labCopy") await copy(info(val).command);
  if (act === "read") {
    article = val;
    showNotes();
    if (window.innerWidth <= 755)
      $("#article").scrollIntoView({ block: "start" });
  }
  if (act === "brief" || act === "briefs") {
    const origin = page,
      request = viewRequest;
    const ids = act === "brief" ? [selected] : data.batch;
    if (!ids.length)
      return alertUser(t("No tasks are ready to assign.", "没有可派发的任务"));
    const fields = snapshotFields();
    if (act === "brief") fields.task = selected;
    const brief = await api(act, fields);
    if (
      request !== viewRequest ||
      page !== origin ||
      (act === "brief" && fields.task !== selected) ||
      $("#modal").open
    )
      return;
    showBriefs(
      act === "brief" ? [{ id: fields.task, text: brief.text }] : brief.briefs,
      act === "briefs",
    );
  }
  if (act === "saveBrief") {
    const id = $("#briefText")?.dataset.recheckId;
    download(preview, id ? `recheck-${id}.txt` : "brief.md");
  }
  if (act === "bundle") {
    const snapshot = data;
    const controls = $("#briefControls");
    try {
      const blob = await api("bundle", snapshotFields());
      if (
        snapshot === data &&
        controls?.isConnected &&
        !controls.disabled &&
        $("#modal").open &&
        blob instanceof Blob
      )
        download(blob, "briefs.zip", "application/zip");
    } catch (err) {
      if (!controls?.isConnected) return;
      checkRevision();
      throw err;
    }
  }
  if (act === "copyBrief") {
    await copy(preview);
    if ($("#modal").open && !$("#modal textarea")) $("#modal").close();
  }
  if (act === "act") {
    if (val === "start" || val === "retry") return transition(val);
    const confirm = val === "finish"
      ? t("Save and mark complete", "保存并标记完成")
      : t(verbs[val], "确认" + verbs[val]);
    modal(
      verbs[val] + " · " + task(selected).title,
      `<form id="event">${val === "reopen" ? `<div class="warn hint">${t("Reopening resets the status and current evidence of all downstream tasks. Event history is kept. You cannot reopen while any downstream task is running.", "此操作会重置所有下游任务的状态与当前证据，历史事件仍会保留。有下游任务进行中时无法重开。")}</div>` : ""}
   ${val === "finish" ? acceptanceCriteria(task(selected)) : ""}
   ${val === "finish" || val === "block" ? resultReference(selected) : ""}
   <label class="field">${val === "finish" ? t("Review summary", "验收总结") : t("Reason", "原因")}<textarea required rows="3" name="note"></textarea></label>
   ${val === "finish" ? `<label class="field">${t("Verifiable evidence (one item per line)", "可复核证据（每行一条）")}<textarea required rows="4" name="evidence" placeholder="${t("Files and line numbers, commands and exit codes, sources…", "文件与行号、命令及退出码、引用来源…")}"></textarea></label>` : ""}
   <button type="submit" class="primary">${confirm}</button></form>`,
    );
    bindEventForm(val);
  }
  if (act === "copyReport") await copy(handoff());
  if (act === "nextCommand" && /^[0-9a-f]{16}$/.test(key)) {
    await copy(
      "codex-flow next --plan .workbench/plans/" + key + ".json",
      t("Run from the project folder", "请在项目根目录运行"),
    );
  }
  if (act === "saveReport") download(handoff(), "handoff.md");
  if (act === "saveHtml") {
    const snapshot = data;
    const result = await api("html-report", {
      revision: data.state.revision,
      fingerprint: data.state.plan_fingerprint,
    });
    if (snapshot === data) download(result.html, "handoff.html", "text/html");
  }
  if (["create", "check", "export", "exportSchedule"].includes(act)) {
    const invalid = $("#invalid"),
      draft = editText,
      request = viewRequest;
    invalid.textContent = "";
    try {
      const plan = parsePlan(draft);
      if (act === "exportSchedule") {
        const result = await api("schedule-report", { plan });
        if (invalid.isConnected && request === viewRequest && draft === editText)
          download(result.html, "schedule.html", "text/html");
        return;
      }
      if (act === "create") {
        if (savingPlan || !confirmReviewDiscard()) return;
        const reviews = new Map(loadedReceipt?.drafts);
        // A mode switch replaces the button before the original request completes.
        setPlanSaving(true);
        const saved = await api("create", { plan }).finally(() => setPlanSaving(false));
        if (
          request !== viewRequest ||
          draft !== editText ||
          hasNewReviewEdits(reviews)
        ) {
          if (!data.choices[saved.key]) {
            data.choices[saved.key] = saved.plan.title;
            const project = $("#project");
            project.innerHTML = projectOptions(project.value);
          }
          alertUser(
            t(
              "Saved a copy. Kept your current view and edits.",
              "已保存副本，当前页面和新修改已保留。",
            ),
          );
          return;
        }
        accept(saved, true);
        alertUser(t("Plan saved locally", "计划已保存到本地"));
        return;
      }
      const analysis = await api("validate", { plan, capacity: true });
      if (!invalid.isConnected || draft !== editText) return;
      showSchedule($("#schedule"), plan, analysis);
      if (act === "export")
        download(JSON.stringify(plan, null, 2), "plan.json");
      else alertUser(t("Plan validated", "计划校验通过"));
    } catch (err) {
      if (!invalid.isConnected || draft !== editText) return error(err);
      invalid.textContent = planError(err);
      $("#schedule").textContent = t("Fix the plan first.", "请先修正计划。");
    }
  }
}
function planError(err) {
  return err instanceof SyntaxError
    ? t("Invalid JSON. ", "JSON 格式无效。") + err.message
    : err.message;
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("button[data-act]");
  if (!b) return;
  b.disabled = true;
  action(b.dataset.act, b.dataset.val)
    .catch(error)
    .finally(() => (b.disabled = false));
});
function showEstimate(fields) {
  const { before, after, minutes, target } = Object.fromEntries(
    Object.entries(fields).map(([k, v]) => [k, Number(v)]),
  );
  const result = $("#estimate");
  result.className = "hint";
  if (minutes <= 0 || before < after) {
    result.textContent = t(
      "Check the elapsed time and quota reset period.",
      "请检查时间间隔与重置周期。",
    );
    return;
  }
  const used = before - after;
  const rate = (used * 60) / minutes;
  let forecast;
  if (after <= target) {
    forecast = t("You have reached the target.", "已到达目标剩余量。");
  } else if (rate > 0) {
    const remaining = fmt(((after - target) * 60) / rate);
    forecast = t(
      `At this rate, you will reach the target in about ${remaining} minutes.`,
      `按此速率约需 ${remaining} 分钟达到目标。`,
    );
  } else {
    forecast = t(
      "The readings are unchanged, so an estimate is unavailable.",
      "读数未变化，暂时无法外推。",
    );
  }
  result.textContent =
    t(
      `Used ${fmt(used)} percentage points, averaging ${fmt(rate)} per hour. `,
      `已消耗 ${fmt(used)} 个百分点，平均每小时 ${fmt(rate)} 个百分点。`,
    ) + forecast;
}
document.addEventListener("submit", (e) => {
  if (e.target.id === "quota") {
    e.preventDefault();
    showEstimate(Object.fromEntries(new FormData(e.target)));
  }
});
document.addEventListener("input", (e) => {
  const { id, value } = e.target;
  if (id === "json") {
    editText = value;
    persistDraft();
    scheduleValidation();
  }
  if (id === "search") {
    query = value;
    showNotes();
  }
  if (id === "taskSearch") {
    taskQuery = value;
    showQueue();
    $(".tasklist").scrollTop = 0;
  }
});
document.addEventListener("keydown", (e) => {
  if (e.target.id === "taskSearch" && e.key === "Enter" && !e.isComposing) {
    const result = $(".task.active");
    if (result) {
      chooseTask(result.dataset.val);
      $("#detail").focus({ preventScroll: true });
    }
  }
});
function hasEdits() {
  return editText !== null && editText !== JSON.stringify(data.plan, null, 2);
}
function confirmReplace() {
  return (
    !hasEdits() ||
    window.confirm(
      t("Discard unsaved changes in the editor?", "放弃编辑器中的未保存修改？"),
    )
  );
}
window.addEventListener("beforeunload", (e) => {
  if ((hasEdits() && !draftPending) || loadedReceipt?.drafts.size) {
    e.preventDefault();
    e.returnValue = true;
  }
});
document.addEventListener("change", async (e) => {
  const { id, value } = e.target;
  if (id === "setupLimit") return previewSetup(Number(value)).catch(error);
  if (id === "language") {
    const edited = hasEdits();
    const quota = $("#quota");
    const fields = quota && new FormData(quota);
    const estimated = $("#estimate")?.textContent;
    const categoryId = notes.find((n) => n.category === category)?.id;
    language = value;
    try {
      localStorage.setItem(languageKey, language);
    } catch {
      // Keep the selected language for this session.
    }
    $("#toast").hidden = true;
    localize();
    if (!data) return loadPlan();
    if (!edited) editText = null;
    if (categoryId)
      category =
        localizedNotes().find((n) => n.id === categoryId)?.category || "";
    await loadPlan();
    if (fields && $("#quota")) {
      for (const [name, v] of fields) $("#quota").elements[name].value = v;
      if (estimated && $("#quota").checkValidity())
        showEstimate(Object.fromEntries(fields));
    }
    return;
  }
  if (id === "planImport") {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    const current = JSON.stringify(data.plan, null, 2);
    if (
      editText !== current &&
      !window.confirm(
        t(
          "Importing will replace your unsaved changes in the editor. Continue?",
          "当前计划有未保存修改，导入将替换编辑器内容。继续吗？",
        ),
      )
    )
      return;
    const reader = new FileReader();
    const before = editText,
      importKey = key;
    reader.onload = () => {
      if (key !== importKey || editText !== before) {
        alertUser(
          t(
            "Draft changed. Import again to replace it.",
            "草稿已变化，如需替换请重新导入。",
          ),
        );
        return;
      }
      let text;
      try {
        text = new TextDecoder("utf-8", { fatal: true }).decode(reader.result);
      } catch {
        alertUser(t("Save the plan as UTF-8 and import it again.", "请将计划另存为 UTF-8 后重新导入。"));
        return;
      }
      try {
        const parsed = parsePlan(text);
        if (
          !parsed ||
          typeof parsed !== "object" ||
          !Array.isArray(parsed.tasks)
        )
          throw Error(
            t(
              "The JSON must contain a tasks array.",
              "JSON 必须包含 tasks 数组。",
            ),
          );
        editText = JSON.stringify(parsed, null, 2);
        persistDraft();
        formTask = "";
        if (page === "edit") render();
        alertUser(
          t(
            "Plan imported. Validate it before saving a new plan.",
            "已导入计划，请校验后另存",
          ),
        );
      } catch (err) {
        alertUser(t("Import failed: ", "导入失败：") + planError(err));
      }
    };
    reader.onerror = () =>
      alertUser(t("Could not read the file.", "无法读取该文件"));
    reader.readAsArrayBuffer(file);
    return;
  }
  if (id === "project") {
    const request = ++viewRequest,
      draft = editText;
    if (value === key || !confirmReplace() || !confirmReviewDiscard()) {
      e.target.value = key;
      return;
    }
    const reviews = new Map(loadedReceipt?.drafts);
    try {
      const result = await api("data", { key: value });
      if (request !== viewRequest) return;
      if ((editText !== draft && hasEdits()) || hasNewReviewEdits(reviews)) {
        $("#project").value = key;
        alertUser(
          t(
            "Draft changed. Stayed on this plan.",
            "草稿有新修改，已保留当前计划。",
          ),
        );
        return;
      }
      accept(result, true);
    } catch (err) {
      if (request !== viewRequest) return;
      $("#project").value = key;
      error(err);
    }
    return;
  }
  if (id === "filter") {
    filter = value;
    showQueue();
    $(".tasklist").scrollTop = 0;
  }
  if (id === "waveJump" && value !== "") {
    jumpToWave(Number(value));
    e.target.value = "";
  }
  if (id === "recipe" && value) {
    if (!confirmReplace()) {
      e.target.value = "";
      return;
    }
    editText = JSON.stringify(
      value === "current" ? data.plan : data.templates[value],
      null,
      2,
    );
    persistDraft();
    formTask = "";
    render();
  }
});
async function loadPlan(refresh = false) {
  const request = ++viewRequest;
  try {
    const saved = !data && /^#plan=([0-9a-f]{16})$/.exec(location.hash);
    if (saved) {
      try {
        const result = await api("data", { key: saved[1] });
        if (request === viewRequest) accept(result);
        return;
      } catch {
        if (request !== viewRequest) return;
        history.replaceState(null, "", "/");
        alertUser(
          t(
            "Saved plan unavailable. Opening the main plan.",
            "找不到另存的计划，已打开主计划。",
          ),
        );
      }
    }
    const result = await api("data");
    if (request !== viewRequest) return;
    const updated = accept(result);
    if (refresh && updated)
      alertUser(t("Task status refreshed", "已刷新任务状态"));
  } catch (err) {
    if (request !== viewRequest) return;
    if (data) error(err);
    else
      $("#content").textContent =
        t("Could not load the plan. ", "无法读取计划。") + err.message;
  }
}
localize();
const finder = window.FlowQuick.install({
  getContext: () =>
    data && {
      language,
      tasks: data.plan.tasks,
      statuses: data.statuses,
      batch: data.batch,
      pages,
    },
  onSelect({ type, value }) {
    if (type === "task") openTask(value);
    else if (type === "graph") {
      boardView = "graph";
      action("page", "board").catch(error);
    } else if (type === "page") action("page", value).catch(error);
    else if (type === "briefs") action("briefs").catch(error);
  },
});
$("#quickOpen").onclick = () => finder.open();
$("#refresh").innerHTML = icon("refresh");
$("#refresh").onclick = () => loadPlan(true);
window.addEventListener("focus", checkRevision);
$("#modal").addEventListener("close", () => {
  if (!$("#modal").open) {
    preview = "";
    setupDraft = null;
    $("#dialogContent").replaceChildren();
  }
});
document.addEventListener("visibilitychange", checkRevision);
loadPlan();
