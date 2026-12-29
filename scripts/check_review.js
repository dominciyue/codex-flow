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
      await result("sample").click();
      await control("answer").filter({hasText:"190"}).waitFor();
      await checkWidth();
      await result("sources").click();
      await control("error").waitFor();
      await control("task").click();
      await page.locator(".task.active[data-val=sources]").waitFor();
      await nav("review").click();
      await control("error").waitFor();
      await control("clear").click();
      await control("example").waitFor();
      await nav("board").click();
      if (await page.locator(".resume-bar").count()) throw Error("Review changed progress");
    }
    if (errors.length) throw Error(errors.join("\n"));
    return "PASS · ZIP, demo review, timeout, task navigation, clear and zero progress at three widths";
  } finally {
    await page.close();
  }
}
