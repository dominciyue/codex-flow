// Open a fresh demo at revision zero. This test only downloads or reads synthetic data.
// prettier-ignore
async (board) => {
  const page = await board.context().browser().newPage();
  const errors = [];
  page.on("pageerror", (err) => errors.push(err.message));
  const control = (name) => page.locator('[data-review="' + name + '"]');
  const result = (name) => page.locator('[data-review-id="' + name + '"]');
  const nav = (name) => page.locator('#nav [data-val="' + name + '"]');
  const checkWidth = async () => {
    if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth))
      throw Error("Unexpected horizontal overflow at " + page.viewportSize().width);
  };
  try {
    await page.goto(board.url());
    await page.locator("[data-act=briefs]").waitFor();
    for (const width of [1440, 390, 320]) {
      await page.setViewportSize({width, height:900});
      await page.locator("[data-act=briefs]").click();
      const [download] = await Promise.all([
        page.waitForEvent("download"),
        page.locator("[data-act=bundle]").click(),
      ]);
      if (await download.failure() || download.suggestedFilename() !== "briefs.zip")
        throw Error("Task bundle download failed");
      await page.keyboard.press("Escape");
      await nav("review").click();
      await checkWidth();
      await control("example").click();
      await control("answer").waitFor();
      if (await control("result").count() !== 3) throw Error("Expected three results");
      if (await control("note").inputValue() || await control("evidence").inputValue())
        throw Error("An answer was copied into the reviewer’s notes");
      await control("note").fill("Reviewed <strong>map</strong>");
      if (await control("preview-notes").isEnabled()) throw Error("Missing evidence accepted");
      await control("evidence").fill("planner.py:12\nplanner.py:43");
      await control("next").click();
      await control("answer").filter({hasText:"190"}).waitFor();
      if (await control("note").inputValue()) throw Error("Draft belongs to another task");
      await control("note").fill("Verified totals");
      await control("evidence").fill("usage-demo.jsonl:4");
      await control("preview-notes").click();
      if (await page.locator("#confirmReviews").count() || await page.locator(".review-entry").count() !== 2)
        throw Error("Practice must be preview-only");
      if (await page.locator(".review-entry strong").count() || await page.locator(".review-entry li").count() !== 3)
        throw Error("Incorrect evidence or unsafe preview");
      await checkWidth();
      await page.keyboard.press("Escape");
      await result("map").click();
      if (await control("note").inputValue() !== "Reviewed <strong>map</strong>")
        throw Error("Draft lost on task change");
      await checkWidth();
      await result("sources").click();
      await control("error").waitFor();
      if (await control("note").count()) throw Error("Timeout offered completion");
      await control("task").click();
      await page.locator(".task.active[data-val=sources]").waitFor();
      await nav("review").click();
      await control("error").waitFor();
      await result("sample").click();
      if (await control("note").inputValue() !== "Verified totals") throw Error("Draft lost on board");
      page.once("dialog", dialog => dialog.accept());
      await control("clear").click();
      await control("example").waitFor();
      await nav("board").click();
      if (await page.locator(".resume-bar").count()) throw Error("Review changed progress");
    }
    if (errors.length) throw Error(errors.join("\n"));
    return "PASS · ZIP, drafts, preview, timeout, task navigation, clear and zero progress at three widths";
  } finally {
    await page.close();
  }
}
