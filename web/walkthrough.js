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
      actions.append(accept, button("case-correct", t("Limit it to leading ..", "改为仅限开头的 .."), () => result(false)));
      panel.replaceChildren(title, claim, checks, hint, actions);
      if (focus) accept.focus({preventScroll:true});
    }
    function result(reopened) {
      const state = reopened ? data.reopened : data.accepted;
      const title = node("h3", reopened ? t("2/4 complete · Recheck required", "已完成 2/4 · 需要复核")
        : t("4/4 complete · Example handoff", "已完成 4/4 · 示例交接"));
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
        () => reopened ? question(true) : result(true)));
      if (next) actions.append(button("case-next", next.label, next.run));
      const finding = state.finding;
      const decision = node("p", finding.decision
        ? t("No code change · ", "无需改代码 · ") + finding.decision.reason
        : t("Verify first · The earlier decision expired. Check the implementation before changing how ../tool/.. works.",
          "继续验证 · 此前的决定已失效，先核实实现，再判断是否需要放行 ../tool/..。"), "walk-explain");
      decision.dataset.verdict = finding.verdict;
      panel.replaceChildren(title, conclusion, rows, decision, actions);
      title.focus({preventScroll:true});
    }
    question(false);
  }
  return { mount };
})();
