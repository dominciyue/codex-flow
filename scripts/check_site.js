// Run in Playwright CLI with the public demo (or a local HTTP copy) open.
async (site) => {
  const page = await site.context().browser().newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("request", (request) => {
    if (["fetch", "xhr", "websocket"].includes(request.resourceType()))
      errors.push("Unexpected network request: " + request.url());
  });
  try {
    await page.goto(site.url());
    for (const width of [1280, 320]) {
      await page.setViewportSize({width, height: 900});
      for (const shared of [false, true]) {
        await page.locator("#shared").setChecked(shared);
        for (let limit=1; limit<=6; limit++) {
          await page.locator("#limits button").nth(limit - 1).click();
          const expected = limit === 1 ? 8 : shared || limit === 2 ? 5 : 4;
          const rendered = await page.locator(".wave").count();
          if (rendered !== expected || Number(await page.locator("#total").textContent()) !== expected)
            throw Error("Wave count mismatch");
          if (await page.locator(".task").count() !== 8 || await page.locator(".collision").count() !== (shared ? 2 : 0))
            throw Error("Task or conflict count mismatch");
          if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth))
            throw Error("Page overflow at " + width);
          if (width > 900 && await page.locator("#edges path").count() !== (shared ? 8 : 7))
            throw Error("Missing dependency or conflict link");
        }
      }
      await page.locator(".task").filter({has: page.locator(".tag", {hasText:"release"})}).click();
      await page.locator("#task code").filter({hasText:"recheck + docs"}).waitFor();
      if (await page.locator("#task li").count() !== 2) throw Error("Missing acceptance criteria");
      const [download] = await Promise.all([page.waitForEvent("download"), page.locator("#download").click()]);
      if (download.suggestedFilename() !== "flow-demo.json" || await download.failure())
        throw Error("Plan download failed");
      const stream = await download.createReadStream();
      let body = "";
      stream.setEncoding("utf8");
      for await (const chunk of stream) body += chunk;
      const plan = JSON.parse(body);
      if (plan.max_parallel !== 6 || !plan.tasks.find(task => task.id === "plan-test").writes.includes("tests/test_local_meter.py"))
        throw Error("Download did not reflect edits");
      await page.locator("#language").click();
      await page.locator("#task-id", {hasText:"release"}).waitFor();
      if (!await page.locator("#shared").isChecked() || !page.url().includes("limit=6"))
        throw Error("Language switch lost schedule");
    }
    if (errors.length) throw Error(errors.join("\n"));
    return "PASS · 24 selections, both languages, task inspection, links and downloads";
  } finally {
    await page.close();
  }
}
