// Fresh demo only. Changes the isolated tab draft without saving any plan.
async (board) => {
  const page = await board.context().browser().newPage();
  const errors = [];
  let validations = 0;
  page.on("pageerror", (err) => errors.push(err.message));
  page.on("request", (req) => {
    if (req.url().endsWith("/api/validate")) validations++;
    if (/\/api\/(action|create|setup-create)/.test(req.url())) errors.push(req.url());
  });
  const json = page.locator("#json");
  const choice = (n) => page.locator(".capacity [data-limit='" + n + "']");
  try {
    await page.goto(board.url());
    await page.locator('#nav [data-val="edit"]').click();
    for (const [width, lang] of [[1440, "en"], [320, "zh"]]) {
      await page.setViewportSize({width, height:900});
      await page.locator("#language").selectOption(lang);
      await choice(6).waitFor();
      for (const limit of [2, 3, 1, 6]) {
        await choice(limit).click();
        if (JSON.parse(await json.inputValue()).max_parallel !== limit ||
            Number(await page.locator("[data-field=max_parallel]").inputValue()) !== limit ||
            await page.locator(".schedule-detail .fields").count() !== [0,8,5,4,4,4,4][limit])
          throw Error("Limit, form, JSON or preview mismatch");
      }
      await page.locator('[data-act=editMode][data-val=json]').click();
      const original = await json.inputValue();
      const draft = JSON.parse(original);
      draft.tasks[3].writes = draft.tasks[4].writes;
      await json.fill(JSON.stringify(draft));
      await choice(3).click();
      if (await page.locator(".schedule-detail .fields").count() !== 5)
        throw Error("Overlap did not add a wave");
      if (await page.locator(".schedule-conflicts .hint").count() !== 1)
        throw Error("The single conflict should be visible without expanding");
      const [download] = await Promise.all([
        page.waitForEvent("download"),
        page.locator('[data-act="exportSchedule"]').click(),
      ]);
      if (await download.failure() || download.suggestedFilename() !== "schedule.html")
        throw Error("Schedule export failed");
      if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth))
        throw Error("Unexpected page overflow");
      draft.tasks = Array.from({length: 200}, (_, i) => ({
        ...draft.tasks[0], id: "t" + i, title: "Write <b>" + i + "</b>",
        role: "build", depends_on: [], reads: [], writes: ["src"],
      }));
      await json.fill(JSON.stringify(draft));
      const conflicts = page.locator(".schedule-conflicts");
      const rows = conflicts.locator("details");
      const last = rows.last();
      await last.waitFor();
      if (await rows.count() !== 200 || await conflicts.locator("li").count() ||
          !(await page.locator(".schedule-detail .hint").textContent()).includes("19900"))
        throw Error("Dense conflicts should initially show only per-task summaries");
      await last.locator("summary").click();
      const items = last.locator("li");
      await items.first().waitFor();
      const checked = validations;
      await choice(2).click();
      if (validations !== checked || await items.count() !== 199 ||
          await items.first().textContent() !== "Write <b>0</b>" ||
          await conflicts.locator("b").count())
        throw Error("Limit change lost the inspected conflicts or trusted task HTML");
      if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth))
        throw Error("Dense conflicts overflowed the editor");
      await json.fill("{");
      await page.locator("#invalid").filter({hasText:/./}).waitFor();
      if (await choice(3).count()) throw Error("Stale limits on invalid JSON");
      await json.fill(original);
      await page.locator('[data-act=editMode][data-val=form]').click();
    }
    if (errors.length) throw Error(errors.join("\n"));
    return "PASS · editor, form, JSON, drafts, invalid input, conflicts and both languages";
  } finally {
    await page.close();
  }
}
