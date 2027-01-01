// The server derives recommendations. Only reviewed evidence numbers cross the wire.
window.FlowFindings = (() => {
  const wording = (t) => ({
    high: t("High impact", "高影响"), medium: t("Medium impact", "中影响"), low: t("Low impact", "低影响"),
    confirmed: t("Confirmed", "已确认"), uncertain: t("Uncertain", "待证实"), refuted: t("Refuted", "已反驳"),
    now: t("Fix now", "立即修复"), later: t("Plan a fix", "建议修复"),
    verify: t("Verify first", "继续验证"), skip: t("No change", "无需修改"),
    conflict: t("Conflicting evidence", "证据冲突"), unresolved: t("Evidence incomplete", "证据不足"),
    disproved: t("All sources refute this", "所有来源均反驳"),
    urgent: t("Confirmed high impact", "已确认且影响高"), supported: t("Confirmed impact", "影响已确认"),
  });

  function eventText(event, t, rev) {
    const w = wording(t);
    if (event.action === "finding") return `#${rev} · ${w[event.impact]} · ${w[event.signal]} · @${event.citation}`;
    if (event.action === "decide") return `${event.finding} · ${w[event.verdict]}`;
    return "";
  }

  const verdicts = row => row.sources.some(s => s.signal === "confirmed")
    ? ["now", "later", "verify", "skip"] : ["verify", "skip"];

  // Draft decisions live only in this preview. Editing a review can reuse an
  // issue ID for different evidence, so never restore them by ID alone.
  function preview(root, { issues, t, esc, confirm }) {
    const w = wording(t);
    root.removeAttribute("role");
    root.innerHTML = issues.map(issue => {
      const prior = issue.previous_decision;
      const choices = verdicts(issue);
      return `<section class="review-proposal" aria-labelledby="preview-${issue.id}">
        <h3 id="preview-${issue.id}"><code>${issue.id}</code> · ${esc(issue.title)}</h3>
        <p><b>${t("Suggested", "建议")} · ${w[issue.suggestion]}</b> · ${w[issue.basis]}</p>
        ${issue.sources.map(source => `<p><code>${esc(source.task)}</code> · ${w[source.impact]} · ${w[source.signal]} · ${esc(source.evidence)}</p>`).join("")}
        ${prior ? `<p class="retire">${t("Saving retires the previous decision", "保存后原决定将失效")} · ${w[prior.verdict]} · ${esc(prior.reason)}</p>` : ""}
        <div class="review-decision">
          <label>${t("Your decision (optional)", "处理决定（可选）")}
            <select data-review-decision="${issue.id}" autocomplete="off">
              <option value="">${t("Leave undecided", "暂不决定")}</option>
              ${choices.map(k => `<option value="${k}">${w[k]}</option>`).join("")}
            </select>
          </label>
          <label hidden>${t("Reason", "决定理由")}
            <input data-review-reason required disabled maxlength="500" autocomplete="off">
          </label>
        </div>
        ${choices.includes("now") ? "" : `<small>${t("A fix requires a confirmed source.", "至少确认一条来源后才能建议修复。")}</small>`}
      </section>`;
    }).join("") + `<p class="review-decision-warning" hidden>${t(
      "Closing this preview clears draft decisions.", "离开预览将清除决定草稿。")}</p>`;
    const initial = confirm?.textContent;
    const fields = Array.from(root.querySelectorAll("[data-review-decision]"), select => {
      const reason = select.closest(".review-decision").querySelector("input");
      select.onchange = () => {
        reason.value = "";
        reason.setCustomValidity("");
        reason.disabled = reason.parentElement.hidden = !select.value;
        const n = fields.filter(field => field.select.value).length;
        root.querySelector(".review-decision-warning").hidden = !n;
        if (confirm) confirm.textContent = n
          ? t(`Save reviews and ${n} decision${n === 1 ? "" : "s"}`, `保存验收和 ${n} 项决定`) : initial;
      };
      reason.oninput = () => reason.setCustomValidity("");
      return { select, reason };
    });
    return () => {
      const decisions = [];
      for (const { select, reason } of fields) {
        if (!select.value) continue;
        const text = reason.value.trim();
        reason.setCustomValidity(text ? "" : t("Give a reason for this decision.", "请填写决定理由。"));
        if (!reason.reportValidity()) return null;
        decisions.push({ finding: select.dataset.reviewDecision, verdict: select.value, reason: text });
      }
      return decisions;
    };
  }

  function mount(root, { data, t, esc, modal, submit, recheck, showReport, compact }) {
    const rows = data.findings;
    if (!rows) return;
    const tasks = data.plan.tasks.filter((task) => data.state.tasks[task.id].status === "done");
    if (!tasks.length) return;
    const w = wording(t);
    const add = t("Add finding", "登记发现");
    const queue = t("Fix list", "修复清单");
    const decide = t("Record decision", "记录决定");
    const fixes = rows.filter((row) => ["now", "later"].includes(row.verdict));
    const rest = rows.filter((row) => ["verify", "skip"].includes(row.verdict));
    const options = (keys, selected) => keys.map((k) =>
      `<option value="${k}" ${k === selected ? "selected" : ""}>${w[k]}</option>`).join("");
    const details = (r) => `
      <div class="finding-basis"><strong>${w[r.basis]}</strong>${r.decision && r.verdict !== r.suggestion
        ? " · " + t("Original suggestion", "原建议") + " · " + w[r.suggestion] : ""}</div>
      ${r.decision ? `<p>${esc(r.decision.reason)}</p>` : ""}
      <ul>${r.sources.map(s => `<li><b>${esc(s.task)} #${s.finish}</b> · ${w[s.impact]} · ${w[s.signal]} · <code>${esc(s.evidence)}</code></li>`).join("")}</ul>`;
    const group = (list, title) => list.length ? `
      <h3 class="finding-group">${title} · ${list.length}</h3>
      ${list.map(r => `<article class="finding-item" tabindex="-1" data-issue="${r.id}">
        <div><span class="finding-verdict ${r.verdict}">${w[r.verdict]}</span>
        <small>${r.id} · ${w[r.impact]} · ${r.decision ? t("Decided", "已决定") : t("Suggested", "待决定")}</small></div>
        <div><h3>${esc(r.title)}</h3>${details(r)}</div>
        <div class="actions">
        ${r.verdict === "verify" ? `<button type="button" data-recheck="${r.id}">${t("Recheck brief", "复核简报")}</button>` : ""}
        <button type="button" data-decide="${r.id}">${r.decision ? t("Revise decision", "改判") : decide}</button>
        <button type="button" data-source="${r.id}">${t("Assess source", "补充或更新来源")}</button></div>
      </article>`).join("")}` : "";
    root.innerHTML = compact
      ? `<div class="actions"><button id="toFindings">${queue} · ${fixes.length}</button><button id="addFinding">${add}</button></div>`
      : `<section class="card pad space finding-panel" aria-labelledby="fixHeading">
          <div class="between"><div><h2 id="fixHeading">${t("What needs fixing?", "哪些问题值得改？")}</h2>
            <p class="hint">${rows.length ? t("Decisions override suggestions until a source changes. No code is edited.", "人工决定优先，来源变化后会重新评估。不会修改代码。")
            : t("Choose a completed review and assess one issue at a time. Start with a specific failure or risk.", "从已验收的任务中选出具体问题，逐条判断影响和证据。")}</p>
          </div><button class="primary" type="button" id="addFinding">${add}</button></div>
          ${group(fixes,queue)}${group(rest,t("Verification and no-change decisions","待验证与无需修改"))}
        </section>`;
    if (compact) root.querySelector("#toFindings").onclick = showReport;

    function bind(op, read) {
      const form = document.getElementById("findingForm");
      form.onsubmit = (event) => {
        event.preventDefault();
        if (!form.closest("dialog").hasAttribute("aria-busy")) submit(op, read(new FormData(form)));
      };
      return form;
    }

    function assess(row) {
      modal(row ? t("Assess source", "补充或更新来源") : add, `
        <form id="findingForm">
          <label>${t("Completed review", "已验收任务")}
            <select name="task">${tasks.map(x => `<option value="${esc(x.id)}">${esc(x.id)} · ${esc(x.title)}</option>`).join("")}</select>
          </label>
          <p id="sourceNote"></p>
          <label>${t("Evidence from this review", "本次验收的证据")}<select name="citation"></select></label>
          <p id="sourceText"></p>
          <label>${t("Issue title", "问题标题")}<input name="title" required maxlength="240" ${row ? "readonly" : ""}></label>
          <p class="hint" id="matchHint" aria-live="polite"></p>
          <div class="finding-fields">
          <label>${t("Impact if true", "若属实，影响有多大")}<select name="impact">${options(["high","medium","low"],"medium")}</select></label>
          <label>${t("What does the evidence show?", "证据是否支持该问题？")}<select name="signal">${options(["confirmed","uncertain","refuted"],"uncertain")}</select></label>
          </div>
          <div class="actions"><button type="submit" class="primary">${t("Save assessment", "保存判断")}</button></div>
        </form>`);
      const form = bind("finding", fd => ({...Object.fromEntries(fd), citation: Number(fd.get("citation"))}));
      const field = name => form.elements.namedItem(name);
      const task = field("task"), title = field("title"), citation = field("citation");
      let initial = "", claim = "";
      const normalizedTitle = () => title.value.trim().replace(/\s+/g, " ");
      const hint = () => {
        claim = normalizedTitle();
        const match = rows.find(r => r.title === claim);
        const same = match?.sources.find(s => s.task === task.value);
        form.querySelector("#matchHint").textContent = same
          ? t("Updates this task’s assessment for ", "将更新此任务对该问题的判断 ") + match.id + t(" and reset any decision.", "，已有决定会失效。")
          : match ? t("Adds a source to ", "将合并到 ") + match.id + t(" and reset any decision.", "，已有决定会失效。")
            : t("Identical titles merge. Include the location to distinguish similar problems.", "同名问题会合并。可在标题中注明位置，区分相似问题。");
      };
      const showEvidence = () => {
        form.querySelector("#sourceText").textContent = data.state.tasks[task.value].evidence[Number(citation.value)-1];
      };
      function source() {
        const current = data.state.tasks[task.value];
        const old = row?.sources.find(s => s.task === task.value);
        form.querySelector("#sourceNote").textContent = current.note;
        citation.innerHTML = current.evidence.map((e,i) => `<option value="${i+1}">@${i+1} · ${esc(e)}</option>`).join("");
        citation.value = String(old?.citation || 1);
        field("impact").value = old?.impact || "medium";
        field("signal").value = old?.signal || "uncertain";
        if (title.value === initial) {
          initial = row?.title || current.note.trim().replace(/\s+/g, " ");
          title.value = initial.length <= 240 ? initial : "";
          initial = title.value;
        }
        hint();
        showEvidence();
      }
      const recent = data.state.history.findLast(event =>
        event.action === "finish" && data.state.tasks[event.task].status === "done");
      task.value = row
        ? (tasks.find(x => !row.sources.some(s => s.task === x.id)) || tasks[0]).id
        : recent?.task || tasks[0].id;
      task.onchange = source;
      title.oninput = () => {
        if (normalizedTitle() !== claim) field("signal").value = "uncertain";
        hint();
      };
      citation.onchange = () => {
        field("signal").value = "uncertain";
        showEvidence();
      };
      source();
    }

    function choose(row) {
      const choices = verdicts(row);
      modal(decide + " · " + row.id, `
        <form id="findingForm">
          <div><h3>${esc(row.title)}</h3><p>${t("Current choice", "当前处理方式")} · ${w[row.verdict]}</p>${details(row)}</div>
          ${choices.includes("now") ? "" : `<p class="hint">${t("Confirm a source before recommending a fix.", "至少确认一条来源后才能建议修复。")}</p>`}
          <label>${t("Decision","处理方式")}<select name="verdict">${options(choices, row.verdict)}</select></label>
          <label>${t("Why?", "决定理由")}<input name="reason" required maxlength="500"></label>
          <div class="actions"><button type="submit" class="primary">${t("Save decision", "保存决定")}</button></div>
        </form>`);
      bind("decide", fd => ({ finding: row.id, ...Object.fromEntries(fd) }));
    }
    root.querySelector("#addFinding").onclick = () => assess(null);
    for (const button of root.querySelectorAll("[data-recheck]"))
      button.onclick = () => recheck(button.dataset.recheck);
    for (const button of root.querySelectorAll("[data-decide]"))
      button.onclick = () => choose(rows.find(r => r.id === button.dataset.decide));
    for (const button of root.querySelectorAll("[data-source]"))
      button.onclick = () => assess(rows.find(r => r.id === button.dataset.source));
  }
  return { mount, eventText, wording, preview };
})();
