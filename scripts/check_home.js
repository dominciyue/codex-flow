// Open the English homepage over HTTP(S), then use playwright-cli run-code.
async (home) => {
  const context = await home.context().browser().newContext();
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("request", request => {
    if (["xhr", "fetch", "websocket"].includes(request.resourceType()))
      errors.push("Unexpected data request");
  });
  const root = home.url().split(/[?#]/)[0];
  const check = (value, label) => { if (!value) throw Error(label); };
  const fits = async () => check(await page.evaluate(() =>
    document.documentElement.scrollWidth <= innerWidth), "Overflow at " + page.viewportSize().width);
  try {
    // A separate clipboard per document keeps these checks away from the desktop.
    await context.addInitScript(() => {
      let copied = "";
      Object.defineProperty(navigator, "clipboard", {value: {
        writeText: async value => { copied = value; },
        readText: async () => copied,
      }});
    });
    for (const [lang, width] of [["",1440],["zh/",390],["",320],["zh/",800]]) {
      await page.setViewportSize({width,height:930});
      await page.goto(root + lang);
      await fits();
      const original = await page.locator("html").getAttribute("data-theme");
      await page.locator("#theme").click();
      await page.reload();
      const next = await page.locator("html").getAttribute("data-theme");
      check(next !== original,"Theme lost on reload");
      await page.locator(".actions a").first().click();
      check(page.url() === root + lang + "#case","The first action must open the real case");
      const links = await page.locator(".walk-checks a").evaluateAll(nodes => nodes.map(a => a.href));
      check(links.length === 3 && links.every(link => link.includes("/blob/7e95c03") &&
        link.includes("#L")), "Case citations must open the reviewed revision");
      await page.locator("#case-accept").click();
      check((await page.locator(".walk-explain").textContent()).includes("../tool/..") &&
        !await page.locator("#case-download").count(), "An overbroad claim passed the checks");
      await fits();
      await page.locator("#case-correct").click();
      check(!await page.locator("#case-download").count(), "Demo chose a decision for the reader");
      await fits();
      await page.locator("#case-skip").click();
      const exportCase = async (name, progress) => {
        const [file] = await Promise.all([
          page.waitForEvent("download"), page.locator("#case-download").click(),
        ]);
        check(file.suggestedFilename() === name, "Wrong handoff file");
        const stream = await file.createReadStream();
        let html = "";
        stream.setEncoding("utf8");
        for await (const chunk of stream) html += chunk;
        check(html.includes("<strong>" + progress + "</strong>") &&
          html.includes("tests/test_first_run.py:183-224") && !html.includes("<script") &&
          html.includes('id="other"') &&
          (html.match(/class="badge superseded"/g) || []).length === (progress === "2/4" ? 4 : 0),
          "Downloaded handoff disagrees with the review");
        return html;
      };
      await exportCase("review-complete.html", "4/4");
      check(await page.locator('[data-verdict="skip"]').isVisible(), "Missing no-change decision");
      await fits();
      await page.locator("#reopen").click();
      const statuses = await page.locator(".walk-checks [data-review]").evaluateAll(rows => rows.map(row => row.dataset.status));
      check(statuses.join() === "ready,done,done,pending", "Wrong approvals after reopening");
      await exportCase("review-reopened.html", "2/4");
      check(await page.locator('[data-verdict="verify"]').isVisible(), "Prior decision survived a source change");
      await page.locator("#reopen").press("Enter");
      check(await page.locator("#case-correct").isVisible() && !await page.locator("#case-download").count(),
        "Case failed to reset");
      await page.locator("#case-correct").click();
      const reason = await page.locator("#case-verify span").textContent();
      await page.locator("#case-verify").click();
      const trialCopy = page.locator("#copy-trial");
      const host = page.locator("#trial-host");
      const outcome = page.locator("#trial-outcome");
      const detail = page.locator("#trial-detail");
      const time = page.locator("#trial-time");
      check(await trialCopy.isDisabled() && !await host.inputValue(), "A click alone cannot submit a trial");
      await page.locator("#case-feedback").click();
      check(page.url().endsWith("#trial") && await host.inputValue() === "practice" &&
        await outcome.inputValue() === "recheck" && await trialCopy.isDisabled(), "Lost the practice decision");
      await time.selectOption("unknown");
      check(await trialCopy.isEnabled() && await detail.isHidden(), "Unexpected project questions in practice");
      check((await exportCase("review-complete.html", "4/4")).includes(reason), "Wrong reviewer decision in export");
      await page.locator(".walk-brief summary").click();
      await page.locator("#case-copy").click();
      const brief = await page.evaluate(() => navigator.clipboard.readText());
      check(brief.includes(reason) && brief.includes("workbench/__main__.py:33-45"), "Incomplete recheck brief");
      await fits();
      await page.locator("#case-change").click();
      await page.locator("#case-skip").click();
      check(!await page.locator(".walk-brief").count(), "Recheck survived a no-change decision");
      await page.locator("#case-feedback").click();
      check(await outcome.inputValue() === "skip" && !await time.inputValue(), "Changed decision retained old answers");
      await page.locator("#case-change").click();
      await page.locator("#case-verify").click();
      await page.locator("#reopen").click();
      const revised = await page.locator(".walk-brief pre").textContent();
      check(!revised.includes(reason) && !revised.includes("__main__.py") && revised.includes("test_first_run.py"),
        "Reopened task left stale evidence in the recheck brief");
      check((await exportCase("review-reopened.html", "2/4")).includes(reason), "Decision history lost on reopen");
      await page.locator("#case-feedback").click();
      check(await outcome.inputValue() === "reopen", "Reopen must not count as a real review");
      await page.locator("#case-next").click();
      check(page.url().endsWith("#install"),"Missing route to local use");
      check(await page.locator("#download-skill").isVisible(), "Missing standalone skill");
      await page.locator(".terminal .copy").click();
      check((await page.evaluate(() => navigator.clipboard.readText())).startsWith("$codex-flow "),
        "Copy the prompt, not an install command");
      for (const [id, folder] of [["claude",".claude"],["cursor",".cursor"],["codex",".agents"]]) {
        await page.locator("#skill-client").selectOption(id);
        check(await page.locator("#skill-path").textContent() === folder + "/skills/codex-flow/",
          "Wrong installation path for " + id);
        await page.locator(".terminal .copy").click();
        check((await page.evaluate(() => navigator.clipboard.readText())).startsWith(
          (id === "codex" ? "$" : "/") + "codex-flow "), "Wrong invocation for " + id);
        await fits();
      }
      await page.locator("#project-feedback").click();
      check(await host.inputValue() === "codex" && !await outcome.inputValue() &&
        await trialCopy.isDisabled(), "Project inherited a practice result");
      await outcome.selectOption("stuck");
      check(await trialCopy.isDisabled() && await time.isHidden(), "Missing setup step");
      await detail.selectOption("activate");
      check(await trialCopy.isEnabled(), "Failed setup needs no timing");
      await outcome.selectOption("verify");
      check(!await detail.inputValue() && await trialCopy.isDisabled(), "Setup step leaked into project evidence");
      await detail.selectOption("test");
      await time.selectOption("mid");
      await trialCopy.click();
      const projectSummary = lang ? "项目 · Codex / 明确下一步验证 / 测试或实际复现 / 1 至 5 分钟"
        : "Project · Codex / Chose a next check / Test or reproduction / 1–5 min";
      check(await page.evaluate(() => navigator.clipboard.readText()) === projectSummary, "Wrong project trial summary");
      await fits();
      await outcome.selectOption("none");
      await detail.selectOption("evidence");
      check(await time.isDisabled() && await trialCopy.isEnabled(), "Missing review blocker");
      await host.selectOption("practice");
      check(await trialCopy.isDisabled() && await detail.isHidden() &&
        await outcome.locator('[value="stuck"]').isDisabled(), "Browser cannot fail setup");
      await outcome.selectOption("narrow");
      await time.selectOption("fast");
      await trialCopy.click();
      const summary = lang ? "网页演练 / 收窄交接结论 / 不到 1 分钟"
        : "Browser practice / Narrowed the claim / Under 1 min";
      check(await page.evaluate(() => navigator.clipboard.readText()) === summary, "Unexpected trial data");
      check((await page.locator("#trial-reply").getAttribute("href")).endsWith("/discussions/3"),
        "No responses should appear in the discussion URL");
      await fits();
      await outcome.selectOption("none");
      check(await time.isDisabled() && !await time.inputValue(), "Clear obsolete timing");
      await detail.selectOption("claim");
      check(await trialCopy.isEnabled(), "Practice blocker should not require timing");
      await page.locator('.actions a[href="#workflow"]').click();
      check(page.url() === root + lang + "#workflow","Planner should open inline");
      await page.locator(".task").nth(3).click();
      await page.locator(".brief .copy").click();
      await page.locator("#message").waitFor();
      check((await page.evaluate(() => navigator.clipboard.readText())).includes("tests/test_local_schedule.py"),"Wrong brief");
      await page.locator("#shared").check();
      check((await page.locator("#total").textContent()) === "5","Expected five waves");
      await page.locator("#copy-brief").click();
      await page.waitForFunction(async () => (await navigator.clipboard.readText()).includes("tests/test_local_meter.py"));
      await page.locator("#batch").click();
      await page.waitForFunction(async () => (await navigator.clipboard.readText()).split("\n\n---\n\n").length === 3);
      await page.locator("#limits button").first().click();
      await page.locator("#batch").click();
      await page.waitForFunction(async () => !(await navigator.clipboard.readText()).includes("\n\n---\n\n"));
      await page.locator("#limits button").last().click();
      await page.locator("#language").click();
      check(await page.locator("#shared").isChecked() && page.url().includes("view=6.1.plan-test"), "Inline state lost");
      await page.locator("#language").click();
      await page.locator(".feedback summary").click();
      await page.locator("#copy-feedback").click();
      const contextText = await page.evaluate(() => navigator.clipboard.readText());
      const publicURL = await page.locator('link[rel="canonical"]').getAttribute("href");
      check(contextText === (await page.locator("#feedback-state").textContent()) +
        "\n" + publicURL + "?view=6.1.plan-test#workflow", "Feedback missed the selected public example");
      check((await page.locator(".brief-feedback").getAttribute("href")).endsWith("/discussions/1"), "Feedback destination");
      await fits();
      await page.locator(".local:not(.feedback) summary").click();
      await page.locator("#copy-local").click();
      await page.waitForFunction(async () => (await navigator.clipboard.readText()).includes("brief --batch --plan flow-demo.json"));
      await page.locator("#methods button").last().click();
      await page.locator("#zip").waitFor();
      await page.locator(".terminal .copy").click();
      await page.waitForFunction(async () => (await navigator.clipboard.readText()) === "python -m workbench");
      await page.locator('#methods [aria-controls="pip"]').click();
      await page.locator(".terminal .copy").click();
      await page.waitForFunction(async () => (await navigator.clipboard.readText()).includes(".whl\ncodex-flow"));
      await page.locator("summary").last().click();
      await fits();
      await page.locator("#explore").click();
      await page.locator("#waves .task").first().waitFor();
      check(await page.locator("#shared").isChecked(),"Lost shared file switch");
      check(page.url().includes("/demo/?limit=6&shared=1&task=plan-test"), "Expanded wrong sample");
      check((await page.locator("html").getAttribute("data-theme")) === next,"Demo theme mismatch");
      await page.locator("#home").click();
      await page.locator("#workflow").waitFor();
      check(page.url() === root + lang,"Wrong home URL");
      await page.locator("#language").click();
      check(page.url() === root + (lang ? "" : "zh/"),"Wrong language URL");
      await page.goto(root + lang + "?limit=6&shared=1&task=docs");
      await page.locator("#task-id", {hasText:"docs"}).waitFor();
      check(page.url().includes("/demo/?limit=6&shared=1&task=docs"),"Old link broken");
      await page.goto(root + "schedule." + (lang ? "zh-CN" : "en") + ".html");
      await page.locator("label[for=limit-3]").click();
      check(await page.locator("ol.s3").isVisible(),"Offline schedule");
      await page.keyboard.press("ArrowLeft");
      check(await page.locator("ol.s2").isVisible(),"Keyboard navigation");
      await fits();
    }
    check(!errors.length, errors.join(", "));
    return "PASS · English, Chinese, 320–1440px, themes, both clipboards, handoff links, legacy redirects, offline schedules";
  } finally {
    await context.close();
  }
}
