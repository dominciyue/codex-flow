// The public page and local starter board use exactly the same recorded example.
window.FlowWalkthrough = (() => {
  "use strict";
  function node(tag, text = "", cls = "") {
    const el = document.createElement(tag);
    el.className = cls;
    el.textContent = text;
    return el;
  }
  function button(id, text, click) {
    const control = node("button", text);
    control.type = "button";
    control.id = id;
    control.onclick = click;
    return control;
  }
  function mount(root, data, language, repo, next) {
    const t = (en, zh) => language === "zh" ? zh : en;
    root.classList.add("flow-walkthrough");
    const link = (label, path) => {
      const a = node("a", label);
      a.href = repo + path;
      a.rel = "noopener noreferrer";
      a.target = "_blank";
      return a;
    };
    const citation = id => {
      const {path, lines} = data.sources[id];
      const label = path.split("/").pop() + ":" + lines.split("-")[0];
      return link(label, "/blob/" + data.commit + "/" + path + "#L" + lines.replace("-", "-L"));
    };
    const heading = node("div", "", "walk-head");
    heading.append(
      link("codex-flow / " + data.commit.slice(0, 7) + " ↗", "/commit/" + data.commit),
      node("span", t("Recorded test results", "已复现的测试结果")),
    );
    const panel = node("div", "", "walk-panel");
    root.replaceChildren(heading, panel);
    function question(focus) {
      const title = node("h3", t("Proposed handoff", "待复核的交接结论"));
      const claim = node("p", t("“The fix accepts any --root path containing ..”",
        "“修复后，--root 可以接受所有包含 .. 的路径。”"), "walk-claim");
      const checks = node("div", "", "walk-checks");
      for (const [id, path, result] of [
        ["source-1", data.sibling, t("Preview · exit 2 → 0", "预览退出码 2 → 0")],
        ["tests", data.rejected, t("Still rejected", "仍然拒绝")],
        ["config", data.titles.config, t("Leading .. only", "仅限开头的 ..")],
      ]) {
        const row = node("div");
        row.append(node("code", path), node("span", result), citation(id));
        checks.append(row);
      }
      const hint = node("p", "", "walk-explain");
      hint.setAttribute("role", "status");
      const actions = node("div", "", "walk-actions");
      const accept = button("case-accept", t("Approve as written", "按原文通过"), () => {
        hint.textContent = t("The second test contradicts “any”. The path ../tool/.. still fails. Narrow the finding to keep it accurate.",
          "第二条测试就是反例。../tool/.. 仍被拒绝，请缩小结论范围后再交接。");
      });
      actions.append(accept, button("case-correct", t("Limit it to leading ..", "改为仅限开头的 .."), decide));
      panel.replaceChildren(title, claim, checks, hint, actions);
      if (focus) accept.focus({preventScroll:true});
    }
    function decide() {
      const title = node("h3", t("Your decision", "由你决定"));
      title.tabIndex = -1;
      const claim = node("p", t("Is rejecting ../tool/.. a regression?", "拒绝 ../tool/.. 算功能回退吗？"), "walk-claim");
      const evidence = node("p", t("The release notes promise support for leading .. only. The test shows the rejection, but does that warrant a fix?",
        "更新说明只承诺支持路径开头的 ..。测试证实这条路径仍被拒绝，是否需要修复？"));
      const choices = node("div", "", "walk-choices");
      for (const [state, label] of [[data.accepted, t("No change", "无需修改")], [data.verify, t("Verify first", "继续验证")]]) {
        const {verdict, reason} = state.finding.decision;
        const action = button("case-" + verdict, "", () => result(false, verdict));
        action.append(node("strong", label), node("span", reason));
        choices.append(action);
      }
      const actions = node("div", "", "walk-actions");
      actions.append(button("case-back", t("Review evidence", "返回查看证据"), () => question(true)));
      panel.replaceChildren(title, claim, evidence, choices, actions);
      title.focus();
    }
    function briefPanel(text) {
      const details = node("details", "", "walk-brief");
      const body = node("pre", text);
      const actions = node("div", "", "walk-actions");
      const status = node("span");
      status.setAttribute("role", "status");
      actions.append(button("case-copy", t("Copy brief", "复制简报"), async () => {
        try {
          await navigator.clipboard.writeText(text);
          status.textContent = t("Copied", "已复制");
        } catch {
          if (!body.isConnected || !details.open) return;
          window.getSelection().selectAllChildren(body);
          status.textContent = t("Text selected. Copy it manually.", "文本已选中，请手动复制。");
        }
      }), status);
      details.append(node("summary", t("View recheck brief", "查看复核简报")), body, actions);
      return details;
    }
    function result(reopened, verdict) {
      const state = verdict === "verify" ? (reopened ? data.verifyReopened : data.verify)
        : (reopened ? data.reopened : data.accepted);
      const title = node("h3", reopened ? t("Practice · 2/4 reviews current", "演练 · 仍有效的审查 2/4")
        : t("Practice · 4/4 reviews recorded", "演练 · 已记录审查 4/4"));
      title.tabIndex = -1;
      const conclusion = node("p", reopened
        ? t("The summary depends on the implementation. Tests and release notes keep their evidence.",
          "汇总依赖实现，现已失效。测试和更新说明的验收证据仍然有效。")
        : data.summary, "walk-claim");
      const rows = node("div", "", "walk-checks");
      const labels = {
        done: t("Accepted", "已验收"),
        ready: t("Recheck", "待复核"),
        pending: t("Waiting", "等待上游"),
      };
      for (const [id, status] of Object.entries(state.statuses)) {
        const row = node("div");
        row.dataset.review = id;
        row.dataset.status = status;
        row.append(node("span", data.titles[id]), data.sources[id] ? citation(id) : node("code", id),
          node("b", labels[status]));
        rows.append(row);
      }
      const actions = node("div", "", "walk-actions");
      const download = button("case-download", t("Download handoff", "下载交接页"), () => {
        const url = URL.createObjectURL(new Blob([state.html], {type:"text/html;charset=utf-8"}));
        const a = node("a");
        a.href = url;
        a.download = reopened ? "review-reopened.html" : "review-complete.html";
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 10000);
      });
      actions.append(download, button("reopen",
        reopened ? t("Try again", "重新演练") : t("Reopen implementation", "重开实现审查"),
        () => reopened ? question(true) : result(true, verdict)));
      if (!reopened) actions.append(button("case-change", t("Change decision", "改判"), decide));
      if (next) actions.append(button("case-next", next.label, next.run));
      const finding = state.finding;
      const decision = node("p", finding.decision
        ? (verdict === "verify" ? t("Verify first · ", "继续验证 · ") : t("No code change · ", "无需改代码 · ")) + finding.decision.reason
        : t("Verify first · The earlier decision expired. Check the implementation before changing how ../tool/.. works.",
          "继续验证 · 此前的决定已失效，先核实实现，再判断是否需要放行 ../tool/..。"), "walk-explain");
      decision.dataset.verdict = finding.verdict;
      panel.replaceChildren(title, conclusion, rows, decision);
      if (state.brief) panel.append(briefPanel(state.brief));
      panel.append(actions);
      if (next?.feedback) {
        const report = button("case-feedback", t("Share feedback on this exercise", "反馈这次演练体验"),
          () => next.feedback(reopened ? "reopen" : verdict));
        report.className = "case-feedback";
        panel.append(report);
      }
      title.focus();
    }
    question(false);
  }
  return { mount };
})();
