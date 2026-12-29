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
    const initial = page.waitForResponse("**/api/data");
    await page.goto(board.url());
    const plan = await (await initial).json();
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
    // Simulate a saved copy without writing to disk. Type while each response is in flight.
    const key = "f00dcafe12345678";
    const copy = {...plan, key, choices: {...plan.choices, [key]: "Copy"}};
    const project = page.locator("#project");
    const delayCopy = async (endpoint, start, edit) => {
      const url = "**/api/" + endpoint;
      await page.route(url, async route => {
        await edit();
        await route.fulfill({json: copy});
      }, {times: 1});
      await start();
      await page.waitForFunction(({key, original}) => {
        const select = document.querySelector("#project");
        return select.value === original && [...select.options].some(o => o.value === key);
      }, {key, original: plan.key}, {timeout: 5000});
      if (!(await control("note").count()))
        throw Error("A late " + endpoint + " response discarded the review");
    };
    await nav("review").click();
    await control("example").click();
    await control("note").waitFor();
    await nav("edit").click();
    await delayCopy("create", () => page.locator("[data-act=create]").click(), async () => {
      await nav("review").click();
      await control("note").fill("New finding");
    });
    if (await control("note").inputValue() !== "New finding")
      throw Error("Expected both the new review draft and the saved copy");
    page.once("dialog", dialog => dialog.accept());
    await delayCopy("data", () => project.selectOption(key),
      () => control("evidence").fill("planner.py:42"));
    if (await control("evidence").inputValue() !== "planner.py:42")
      throw Error("New evidence lost after an earlier discard confirmation");
    await page.route("**/api/data", route => route.fulfill({json: copy}), {times: 1});
    page.once("dialog", dialog => dialog.accept());
    await project.selectOption(key);
    await page.locator("[data-act=briefs]").waitFor();
    if (await project.inputValue() !== key)
      throw Error("Could not switch plans after confirming discard without further edits");
    if (errors.length) throw Error(errors.join("\n"));
    return "PASS · ZIP, drafts, preview, timeout, navigation, clear, zero progress and delayed plan responses";
  } finally {
    await page.close();
  }
}
