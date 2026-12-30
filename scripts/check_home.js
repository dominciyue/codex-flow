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
      const reopen = page.locator("#reopen");
      const links = await page.locator("#case-results a").evaluateAll(nodes => nodes.map(a => a.href));
      check(links.length === 3 && links.every(link => link.includes("/blob/7e95c03") &&
        link.includes("#L")), "Case citations must open the reviewed revision");
      const label = await reopen.textContent();
      await reopen.click();
      const statuses = await page.locator("[data-review]").evaluateAll(rows => rows.map(row => row.dataset.status));
      check(statuses.join() === "ready,done,done,pending", "Wrong approvals after reopening");
      check((await page.locator("#case-explanation").textContent()).includes("2/4"), "Stale completion count");
      await fits();
      await reopen.press("Enter");
      check(await reopen.textContent() === label && await page.locator('[data-status="done"]').count() === 4, "Case failed to reset");
      check(await page.locator("#shared").isChecked(), "Case altered the planner");
      await page.locator("#methods button").last().click();
      await page.locator("#zip").waitFor();
      await page.locator(".terminal .copy").click();
      await page.waitForFunction(async () => (await navigator.clipboard.readText()) === "python -m workbench");
      await page.locator("#methods button").first().click();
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
