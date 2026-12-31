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
      preview: "Preview from the project folder",
      hint: "See the proposed tasks and prompts without starting a model.",
      prior: "You can still open a previous receipt for this plan (up to 512 KiB).",
      manual: "Assign write tasks manually",
      manualHint: "Dispatch only runs read-only tasks. Check each write scope before sharing.",
      briefs: "View batch briefs",
      noBatch: "No new tasks can start",
      noBatchHint: "Check tasks in progress, blockers and dependencies on the board.",
      board: "Open board",
      complete: "All tasks complete",
      completeHint: "Review the saved findings and evidence in the handoff.",
      readOnly: "Importing a receipt does not run Codex or change progress.",
      notes: "Your findings",
      help: "Verify the source yourself. Drafts stay in this tab and are cleared on reload.",
      summary: "Review summary",
      evidence: "Evidence · one item per line",
      track: "Track an issue with this review",
      issue: "Issue title · matching titles merge",
      reuse: "Use a title from another review…",
      related: "Issues from this receipt",
      openIssue: "Open in handoff",
      decided: "Decided",
      suggested: "Suggested",
      useSummary: "Uses the review summary",
      chooseTitle: "Shorten the issue title",
      cite: "Evidence for this issue",
      chooseEvidence: "Select evidence",
      impact: "Impact if true",
      signal: "Does the evidence support the claim?",
      exampleNote:
        "Practice only. You can preview your notes without changing progress.",
      evidenceHint: "File and line number, or a test command and exit code",
      citations: "Check cited lines",
      citationsHint: "Choose a local copy to see the lines here. Only the filename can be matched. Check the folder and version yourself. Click a reference to add it as evidence.",
      viewLines: "Choose file…",
      addRef: "Add as evidence",
      localOnly: "Local snapshot · stays in this tab. Reselect after edits.",
      wrongFile: "Choose a file named",
      badFile: "Choose a UTF-8 text file up to 1 MB.",
      noLines: "Range outside file. Line count",
      tooLong: "Long excerpt. Check it in your editor.",
      hideLines: "Hide lines",
      draft: "Incomplete",
      ready: "Ready to review",
      previewNotes: "Preview findings",
      reset: "Clear this draft",
      next: "Next answer",
      saved: "Recorded",
      savedNote: "All answered tasks recorded. Failed and timed-out tasks stay open.",
      remaining: "Answers left to review",
      handoff: "Open handoff",
      exportHtml: "Export HTML",
      historyHint: "Includes earlier evidence. Check the history before sharing.",
      missingNote: "Add summary",
      missingEvidence: "Add evidence",
      skipped:
        "No answer was returned. This result cannot be recorded as complete.",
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
      preview: "在项目根目录预览",
      hint: "查看待派发的任务和提示词，不会启动模型。",
      prior: "仍可导入本计划此前的回执，文件最大 512 KiB。",
      manual: "请人工分发写入任务",
      manualHint: "自动派发只运行只读任务。分享简报前，请核对每项任务的写入范围。",
      briefs: "查看本批简报",
      noBatch: "当前没有可开始的新任务",
      noBatchHint: "请在看板查看进行中的任务、阻塞原因和未完成的依赖。",
      board: "打开看板",
      complete: "全部任务已完成",
      completeHint: "可在交接记录中核对已保存的结论和证据。",
      readOnly: "导入回执不会运行 Codex，也不会改变任务进度。",
      notes: "我的复核记录",
      help: "请自行核对原始文件。草稿仅保留在当前标签页，刷新网页后会清除。",
      summary: "验收总结",
      evidence: "证据（每行一条）",
      track: "同时登记一个问题",
      issue: "问题标题 · 相同标题将合并",
      reuse: "选用其他复核记录的问题标题…",
      related: "这份回执涉及的问题",
      openIssue: "在交接中查看",
      decided: "已决定",
      suggested: "建议",
      useSummary: "留空沿用验收总结",
      chooseTitle: "请缩短问题标题",
      cite: "这个问题的依据",
      chooseEvidence: "请选择证据",
      impact: "若属实，影响有多大",
      signal: "证据是否支持该问题？",
      exampleNote: "演练模式下可以预览复核记录，不会修改进度。",
      evidenceHint: "文件与行号，或测试命令及退出码",
      citations: "核对引用行",
      citationsHint: "选择本地文件即可在这里查看原文。浏览器只能匹配文件名，请核对目录和版本。确认后点击引用添加证据。",
      viewLines: "选择文件…",
      addRef: "添加为证据",
      localOnly: "本地快照仅在当前标签页显示，修改文件后请重新选择。",
      wrongFile: "请选择同名文件",
      badFile: "请选择不超过 1 MB 的 UTF-8 文本文件。",
      noLines: "行号超出文件范围，文件总行数",
      tooLong: "片段过长，请在编辑器中核对。",
      hideLines: "收起原文",
      draft: "待补充",
      ready: "待确认",
      previewNotes: "预览验收记录",
      reset: "清除此项草稿",
      next: "下一份回答",
      saved: "已记录",
      savedNote: "已登记全部有回答的任务。失败和超时的任务仍保留原状态。",
      remaining: "待复核回答",
      handoff: "查看交接记录",
      exportHtml: "导出 HTML",
      historyHint: "包含历史证据，分享前请检查完整记录。",
      missingNote: "补充总结",
      missingEvidence: "补充证据",
      skipped: "这项任务没有返回回答，无法通过这份回执验收。",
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

  function emptyState(root, labels, choose, options) {
    const { data, onExample, onBriefs, onBoard, onReport } = options;
    const writers = data.plan.tasks.filter(
      (task) => data.batch.includes(task.id) && task.writes.length,
    );
    const canDispatch = data.batch.length > writers.length;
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
    else if (!canDispatch) source.textContent = labels.prior;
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
    root.append(drop, preview);
    if (!canDispatch) {
      const done = Object.values(data.statuses).every((status) => status === "done");
      const [title, hint, action] = writers.length
        ? [labels.manual, labels.manualHint, button("briefs", labels.briefs, onBriefs)]
        : done
          ? [labels.complete, labels.completeHint, button("handoff", labels.handoff, onReport)]
          : [labels.noBatch, labels.noBatchHint, button("board", labels.board, onBoard)];
      help.append(element("h3", "", title), element("p", "", hint));
      preview.append(help, action);
      return;
    }
    help.append(
      element("h3", "", labels.preview),
      element("p", "", writers.length ? labels.manualHint : labels.hint),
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
    if (writers.length) preview.append(button("briefs", labels.briefs, onBriefs));
  }

  function statusLabel(labels, status, count) {
    const badge = element("span", "review-status", labels[status]);
    badge.dataset.status = status;
    if (count != null) badge.append(element("strong", "", count));
    return badge;
  }

  function receiptIssues(root, labels, ids, { data, t, onIssue }) {
    const issues = (data.findings || []).filter(issue =>
      issue.sources.some(source => ids.includes(source.task)),
    );
    if (!issues.length) return;
    const w = window.FlowFindings.wording(t);
    const panel = element("section", "review-issues");
    panel.append(element("h3", "", labels.related + " · " + issues.length));
    for (const issue of issues) {
      const link = button("open-issue", "", () => onIssue(issue.id));
      link.dataset.finding = issue.id;
      link.append(
        element("span", "", issue.id + " · " + issue.title),
        element("small", "", (issue.decision ? labels.decided : labels.suggested) + " · " + w[issue.verdict]),
        element("span", "", labels.openIssue + " →"),
      );
      panel.append(link);
    }
    root.append(panel);
  }

  function summary(root, labels, receipt, choose, options) {
    const { onClear, onReport, onExport } = options;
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
    if (receipt.recorded) {
      const remaining = receipt.results.filter(
        (row) => row.status === "ok" && !receipt.recorded.includes(row.id),
      );
      const saved = element("div", "review-saved");
      saved.setAttribute("role", "status");
      saved.append(
        element("span", "", remaining.length
          ? labels.saved + " " + receipt.recorded.length + " · " + labels.remaining + " " + remaining.length
          : labels.savedNote),
        button("handoff", labels.handoff, onReport),
        button("export", labels.exportHtml, onExport),
        element("small", "", labels.historyHint),
      );
      root.append(saved);
      receiptIssues(root, labels, receipt.recorded, options);
    } else if (receipt.stale) {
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

  const proofLines = (text) => text.split("\n").map(line => line.trim()).filter(Boolean);
  const issueTitle = (draft) => draft.finding.title.trim() || draft.note.trim().replace(/\s+/g, " ");

  function draftRecords(receipt) {
    return receipt.results
      .filter((row) => receipt.drafts.has(row.id))
      .map(({ id }) => {
        const draft = receipt.drafts.get(id);
        return {
          id,
          note: draft.note.trim(),
          evidence: proofLines(draft.evidence),
          ...(draft.finding ? { finding: { ...draft.finding, title: issueTitle(draft) } } : {}),
        };
      });
  }

  function reviewField(name, label, value, update) {
    const field = element("label", "review-field", label);
    const input = element("textarea", "");
    input.rows = 2;
    input.value = value;
    input.autocomplete = "off";
    input.dataset.review = name;
    input.addEventListener("input", update);
    field.append(input);
    return field;
  }

  // File contents stay in this view. Never add them to a draft or request.
  function sourcePicker(ref, item, labels) {
    const row = element("div", "review-source");
    const input = element("input", "");
    input.type = "file";
    input.hidden = true;
    input.dataset.review = "source-file";
    const open = button("inspect", labels.viewLines, () => input.click());
    open.setAttribute("aria-label", labels.viewLines + " " + ref);
    item.setAttribute("aria-label", labels.addRef + " " + ref);
    const output = element("div", "review-excerpt");
    output.setAttribute("role", "status");
    let version = 0;
    const hide = button("hide-lines", labels.hideLines, () => {
      version++;
      output.replaceChildren();
      open.focus({ preventScroll: true });
    });
    async function displayFile(file) {
      if (!file) return;
      const request = ++version;
      output.replaceChildren();
      const [path, range] = ref.split(":");
      const name = path.split("/").pop();
      const [start, end = start] = range.split("-").map(Number);
      if (file.name !== name) {
        output.textContent = labels.wrongFile + " · " + name;
        return;
      }
      try {
        if (file.size > 1000000) throw Error();
        const bytes = await file.arrayBuffer();
        if (request !== version || !row.isConnected) return;
        const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
        if (text.includes("\0")) throw Error();
        const lines = text ? text.replace(/\r\n?/g, "\n").split("\n") : [];
        if (lines.at(-1) === "") lines.pop();
        if (end > lines.length) {
          output.textContent = labels.noLines + " · " + lines.length;
          return;
        }
        if (end - start >= 80 || lines.slice(start - 1, end).join("").length > 12000) {
          output.textContent = labels.tooLong;
          return;
        }
        const excerpt = lines.slice(start - 1, end).map((line, i) =>
          String(start + i) + " | " + line.replace(/[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]/gu,
            c => "\\u{" + c.codePointAt(0).toString(16) + "}"),
        ).join("\n");
        if (excerpt.length > 12000) {
          output.textContent = labels.tooLong;
          return;
        }
        const code = element("pre", "review-text", excerpt);
        code.tabIndex = 0;
        code.setAttribute("aria-label", ref);
        output.append(code, element("small", "", labels.localOnly), hide);
      } catch {
        if (request === version) output.textContent = labels.badFile;
      }
    }
    input.onchange = () => {
      displayFile(input.files[0]);
      input.value = "";
    };
    // A source dropped on a citation must never reach the receipt uploader.
    row.ondragover = row.ondrop = (event) => {
      event.preventDefault();
      event.stopPropagation();
      row.closest(".flow-review")?.classList.remove("review-dragging");
      if (event.type === "drop" && event.dataTransfer.files.length === 1)
        displayFile(event.dataTransfer.files[0]);
    };
    row.append(item, open, input, output);
    return row;
  }

  function results(
    root,
    labels,
    { data, receipt, onTask, onCopy, selectedId, onSelect, onPreview, t },
  ) {
    const tasks = new Map(data.plan.tasks.map((task) => [task.id, task]));
    const layout = element("div", "review-layout");
    const list = element("div", "review-list");
    list.setAttribute("role", "group");
    list.setAttribute("aria-label", labels.results);
    const detail = element("div", "review-detail");
    const rows = receipt.results;
    const drafts = receipt.drafts;
    function missingField(record) {
      if (!record.note) return ["note", labels.missingNote];
      if (!record.evidence.length) return ["evidence", labels.missingEvidence];
      if (record.finding) {
        if (Array.from(record.finding.title).length > 240) return ["title", labels.chooseTitle];
        if (!record.finding.citation) return ["citation-number", labels.chooseEvidence];
      }
    }
    const complete = (record) => !missingField(record);
    const answered = rows.filter(
      (row) => row.status === "ok" && !receipt.recorded?.includes(row.id),
    );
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
        element("span", "review-draft-state"),
      );
      return item;
    });

    function showAnswer(id) {
      const index = rows.findIndex((row) => row.id === id && row.status === "ok");
      if (index < 0) return;
      select(index);
      detail.querySelector(".review-text").focus({ preventScroll: true });
      detail.scrollIntoView({ block: "start" });
    }

    const overview = element("div", "review-overview");
    const preview = button("preview-notes", labels.previewNotes, () => {
      const records = draftRecords(receipt);
      if (records.length && records.every(complete)) onPreview(records, showAnswer);
    });
    const missing = button("missing", "", () => {
      const first = draftRecords(receipt).find((record) => !complete(record));
      if (!first) return;
      const index = rows.findIndex((row) => row.id === first.id);
      if (choices[index].getAttribute("aria-pressed") !== "true") select(index);
      const [field] = missingField(first);
      detail.querySelector('[data-review="' + field + '"]').focus();
    });
    missing.setAttribute("aria-live", "polite");
    overview.append(missing, preview);
    function syncDrafts() {
      const records = draftRecords(receipt);
      for (const [i, row] of rows.entries()) {
        const item = records.find((record) => record.id === row.id);
        const status = choices[i].querySelector(".review-draft-state");
        status.textContent = receipt.recorded?.includes(row.id)
          ? labels.saved
          : item
            ? complete(item)
              ? labels.ready
              : labels.draft
            : "";
      }
      const partial = records.find((record) => !complete(record));
      preview.textContent = labels.previewNotes + " · " + records.length;
      preview.disabled = !records.length || !!partial;
      missing.hidden = !partial;
      const hint = partial
        ? missingField(partial)[1] + " · " + partial.id
        : "";
      if (missing.textContent !== hint) missing.textContent = hint;
    }
    function editor(row) {
      const panel = element("section", "review-editor");
      const value = drafts.get(row.id) || { note: "", evidence: "" };
      const citations = new Map();
      function syncCitations() {
        const lines = new Set(proof.value.split("\n").map((line) => line.trim()));
        for (const [ref, item] of citations) item.disabled = lines.has(ref);
      }
      function update(event) {
        const draft = { note: summary.value, evidence: proof.value };
        controls.hidden = !track.checked;
        if (track.checked) {
          const prior = drafts.get(row.id);
          const claim = (titleInput.value.trim() || summary.value.trim()).replace(/\s+/g, " ");
          if (event?.target === citation ||
              (prior?.finding && claim !== issueTitle(prior).replace(/\s+/g, " ")))
            signal.value = "uncertain";
          const lines = proofLines(proof.value);
          if (lines.join("\n") !== previousLines.join("\n")) {
            const chosen = previousLines[Number(citation.value) - 1];
            // Keep a selection only while the same evidence line is present.
            const number = chosen ? lines.indexOf(chosen) + 1 : 0;
            setLines(lines, number);
            if (chosen && !number) signal.value = "uncertain";
          }
          draft.finding = {
            title: titleInput.value, impact: impact.value, signal: signal.value,
            citation: Number(citation.value),
          };
        }
        if (draft.note.trim() || draft.evidence.trim() || draft.finding)
          drafts.set(row.id, draft);
        else drafts.delete(row.id);
        reset.hidden = !drafts.has(row.id);
        syncCitations();
        syncDrafts();
      }
      const note = reviewField("note", labels.summary, value.note, update);
      const evidence = reviewField(
        "evidence",
        labels.evidence,
        value.evidence,
        update,
      );
      const summary = note.querySelector("textarea");
      const proof = evidence.querySelector("textarea");
      const track = element("input", "");
      track.type = "checkbox";
      track.dataset.review = "track";
      track.checked = !!value.finding;
      track.disabled = receipt.stale;
      const toggle = element("label", "review-track");
      toggle.append(track, labels.track);
      const controls = element("div", "review-fields review-assessment");
      controls.hidden = !track.checked;
      const w = window.FlowFindings.wording(t);
      function field(name, text, tag, options = []) {
        const label = element("label", "review-field", text);
        const input = element(tag, "");
        input.dataset.review = name;
        input.autocomplete = "off";
        input.disabled = receipt.stale;
        for (const key of options) input.add(new Option(w[key], key));
        input.addEventListener("input", update);
        label.append(input);
        controls.append(label);
        return input;
      }
      const titleInput = field("title", labels.issue, "input");
      titleInput.placeholder = labels.useSummary;
      const names = new Map((data.findings || []).map(issue => [issue.title, issue.id]));
      for (const [id, draft] of drafts) {
        if (id === row.id || !draft.finding) continue;
        const name = issueTitle(draft).replace(/\s+/g, " ");
        if (name && Array.from(name).length <= 240 && !names.has(name)) names.set(name, id);
      }
      if (names.size && !receipt.stale) {
        const reuse = element("select", "review-reuse");
        reuse.dataset.review = "reuse";
        reuse.setAttribute("aria-label", labels.reuse);
        reuse.add(new Option(labels.reuse, ""));
        for (const [name, id] of names) reuse.add(new Option(id + " · " + name, name));
        reuse.onchange = () => {
          if (!reuse.value) return;
          titleInput.value = reuse.value;
          reuse.value = "";
          update();
          titleInput.focus({ preventScroll: true });
        };
        controls.prepend(reuse);
      }
      const citation = field("citation-number", labels.cite, "select");
      const impact = field("impact", labels.impact, "select", ["high", "medium", "low"]);
      const signal = field("signal", labels.signal, "select", ["uncertain", "confirmed", "refuted"]);
      let previousLines;
      function setLines(lines, selected) {
        previousLines = lines;
        citation.replaceChildren(new Option(labels.chooseEvidence, ""));
        lines.forEach((line, i) => citation.add(new Option("@" + (i+1) + " · " + line, i+1)));
        citation.value = String(selected || (lines.length === 1 ? 1 : ""));
      }
      function populate(assessment) {
        titleInput.value = assessment?.title || "";
        impact.value = assessment?.impact || "medium";
        signal.value = assessment?.signal || "uncertain";
        setLines(proofLines(proof.value), assessment?.citation);
      }
      populate(value.finding);
      track.onchange = () => { populate(); update(); };
      proof.placeholder = labels.evidenceHint;
      summary.readOnly = proof.readOnly = receipt.stale;
      const reset = button("reset", labels.reset, () => {
        if (!window.confirm(labels.reset + "?")) return;
        summary.value = proof.value = "";
        track.checked = false;
        populate();
        update();
        if (receipt.stale) panel.remove();
        else summary.focus();
      });
      reset.hidden = !drafts.has(row.id);
      const title = element("div", "review-output");
      title.append(element("h3", "", labels.notes), reset);
      const fields = element("div", "review-fields");
      fields.append(note, evidence);
      panel.append(title, fields);
      if (!receipt.stale || value.finding) panel.append(toggle, controls);
      if (!receipt.stale) {
        const refs = receipt.references?.[row.id] || [];
        if (refs.length) {
          const picker = element("details", "review-citations");
          const list = element("div", "review-sources");
          for (const ref of refs) {
            const item = button("citation", ref, () => {
              proof.value = (proof.value.trimEnd() ? proof.value.trimEnd() + "\n" : "") + ref;
              update();
              proof.focus({ preventScroll: true });
              proof.scrollTop = proof.scrollHeight;
            });
            citations.set(ref, item);
            list.append(sourcePicker(ref, item, labels));
          }
          syncCitations();
          picker.append(
            element("summary", "", labels.citations + " · " + refs.length),
            element("p", "review-help", labels.citationsHint),
            list,
          );
          panel.append(picker);
        }
        const actions = element("div", "review-actions");
        if (answered.length > 1) {
          const next = answered[(answered.indexOf(row) + 1) % answered.length];
          actions.append(button("next", labels.next, () => showAnswer(next.id)));
        }
        actions.append(overview);
        panel.append(
          actions,
          element(
            "p",
            "review-help",
            receipt.example ? labels.exampleNote : labels.help,
          ),
        );
      }
      return panel;
    }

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
      if (receipt.recorded?.includes(row.id)) {
        const saved = data.state.tasks[row.id];
        const findings = element("section", "review-entry");
        const refs = element("ul", "");
        for (const ref of saved.evidence) refs.append(element("li", "", ref));
        findings.append(element("h3", "", labels.saved), element("p", "", saved.note), refs);
        detail.append(findings);
      } else if (ok && (!receipt.stale || drafts.has(row.id)))
        detail.append(editor(row));
      if (!ok) detail.append(element("p", "review-help", labels.skipped));
      syncDrafts();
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
    const { language, receipt, onFile } = options;
    const labels = language === "zh" ? words.zh : words.en;
    const root = element("div", "flow-review");
    const choose = filePicker(root, labels, onFile, !!receipt);
    if (receipt) {
      summary(root, labels, receipt, choose, options);
      results(root, labels, options);
    } else {
      emptyState(root, labels, choose, options);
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
