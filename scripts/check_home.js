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
    await context.grantPermissions(["clipboard-read", "clipboard-write"]);
    for (const [lang, width] of [["",1440],["zh/",390],["",320],["zh/",800]]) {
      await page.setViewportSize({width,height:930});
      await page.goto(root + lang);
      await fits();
      const original = await page.locator("html").getAttribute("data-theme");
      await page.locator("#theme").click();
      await page.reload();
      const next = await page.locator("html").getAttribute("data-theme");
      check(next !== original,"Theme lost on reload");
      await page.locator(".task").nth(2).click();
      await page.locator(".brief .copy").click();
      await page.locator("#message").waitFor();
      check((await page.evaluate(() => navigator.clipboard.readText())).includes("tests/test_main.py"),"Wrong brief");
      await page.locator("#conflict").check();
      check((await page.locator("#waves").textContent()).startsWith("5"),"Expected five waves");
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
      check((await page.locator("html").getAttribute("data-theme")) === next,"Demo theme mismatch");
      await page.locator("#home").click();
      await page.locator("#workflow").waitFor();
      check(page.url() === root + lang,"Wrong home URL");
      await page.locator("#language").click();
      check(page.url() === root + (lang ? "" : "zh/"),"Wrong language URL");
      await page.goto(root + lang + "?limit=6&shared=1&task=docs");
      await page.locator("#waves .task[aria-pressed=true] .tag", {hasText:"docs"}).waitFor();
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
