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
      const [request] = await Promise.all([
        page.waitForRequest("**/api/briefs"),
        page.locator("[data-act=briefs]").click(),
      ]);
      const body = request.postDataJSON();
      if (body.revision !== plan.state.revision || body.fingerprint !== plan.state.plan_fingerprint)
        throw Error("Batch preview did not use the displayed plan revision");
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
    // A revision change makes notes read-only. A different workspace must never inherit them.
    await nav("review").click();
    await control("example").click();
    await control("note").fill("Keep this finding");
    await control("evidence").fill("planner.py:19");
    const language = page.locator("#language");
    const originalLanguage = await language.inputValue();
    for (const locale of [originalLanguage === "zh" ? "en" : "zh", originalLanguage]) {
      await language.selectOption(locale);
      await control("next").filter({hasText: locale === "zh" ? "下一份回答" : "Next answer"}).waitFor();
      if (await control("note").inputValue() !== "Keep this finding" ||
          await control("evidence").inputValue() !== "planner.py:19" ||
          !(await control("preview-notes").isEnabled()))
        throw Error("A language switch changed this review");
    }
    const refreshWith = async json => {
      await page.route("**/api/data", route => route.fulfill({json}), {times: 1});
      await page.locator("#refresh").click();
    };
    await refreshWith({...plan, state: {...plan.state, revision: plan.state.revision + 1}});
    await control("stale").waitFor();
    if (await control("note").isEditable() || await control("note").inputValue() !== "Keep this finding")
      throw Error("A progress update must retain the draft read-only");
    const restarted = {...plan, draft_session: "new-session"};
    let warned = false;
    page.once("dialog", async dialog => {
      warned = true;
      await dialog.dismiss();
    });
    await refreshWith(restarted);
    await page.locator("#changedNotice:visible, [data-review=example]").first().waitFor({timeout: 5000});
    if (!warned || !(await control("evidence").count()) ||
        await control("evidence").inputValue() !== "planner.py:19" ||
        await control("evidence").isEditable() || await control("preview-notes").count())
      throw Error("Refreshing a restarted workspace lost or reactivated a draft");
    page.once("dialog", dialog => dialog.accept());
    await refreshWith(restarted);
    await control("example").waitFor({timeout: 5000});
    if (await control("note").count() || await page.locator("#changedNotice").isVisible())
      throw Error("The new workspace inherited the old review");
    await page.reload();
    await page.locator("[data-act=briefs]").waitFor();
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
    // The review entry point should only suggest commands that work for this batch.
    await nav("review").click();
    const target = {...copy, review_example: false, custom_target: false};
    await refreshWith({...target, batch: ["map", "plan-test"]});
    await control("briefs").waitFor();
    const command = page.locator(".review-source code");
    if (!(await command.innerText()).includes("--plan .workbench/plans/" + key + ".json"))
      throw Error("Mixed batch lost the saved plan target");
    await checkWidth();
    await refreshWith({...target, batch: ["plan-test"]});
    await command.waitFor({state: "detached"});
    if (!(await control("briefs").isVisible()) || await page.locator(".review-preview code").count())
      throw Error("Writer-only batch suggested an unusable dispatch command");
    await checkWidth();
    await refreshWith({...target, batch: [], statuses: {map: "running"}});
    await control("board").click();
    await page.locator("#detail").waitFor();
    await nav("review").click();
    await refreshWith({...target, batch: [], statuses: {map: "done"}});
    await control("handoff").click();
    await page.locator("[data-act=copyReport]").waitFor();
    if (errors.length) throw Error(errors.join("\n"));
    return "PASS · ZIP, drafts, preview, timeout, navigation, language, stale results, restart and delayed responses";
  } finally {
    await page.close();
  }
}
