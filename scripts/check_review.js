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
    // Keep clipboard checks in the isolated test page, away from the system clipboard.
    await page.addInitScript(() => {
      Object.defineProperty(navigator, "clipboard", {
        value: {writeText: async text => {
          if (window.denyCopy) throw Error("Clipboard unavailable");
          window.copiedText = text;
        }},
      });
    });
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
      if (body.revision !== plan.state.revision || body.fingerprint !== plan.state.plan_fingerprint ||
          body.draft_session !== plan.draft_session)
        throw Error("Batch preview did not use the displayed plan revision");
      const items = (await (await request.response()).json()).briefs;
      const picker = page.locator("#briefTask");
      for (const {id, text} of items) {
        await picker.selectOption(id);
        if (await page.locator("#briefText").textContent() !== text)
          throw Error("Wrong brief displayed for " + id);
        await page.locator("#copyOne").click();
        if (await page.evaluate(() => window.copiedText) !== text)
          throw Error("Copied content differs from this task's brief");
      }
      await page.evaluate(() => { window.denyCopy = true; });
      await picker.selectOption(items[0].id);
      await page.locator("#copyOne").click();
      if (await page.evaluate(() => getSelection().toString()) !== items[0].text)
        throw Error("Clipboard fallback did not select exactly one brief");
      await page.evaluate(() => { window.denyCopy = false; });
      if (await page.locator("#modal").evaluate(node => node.scrollWidth > node.clientWidth))
        throw Error("Brief dialog overflowed at " + width);
      const [download] = await Promise.all([
        page.waitForEvent("download"),
        page.locator("[data-act=bundle]").click(),
      ]);
      if (await download.failure() || download.suggestedFilename() !== "briefs.zip")
        throw Error("Task bundle download failed");
      await page.locator("[data-act=copyBrief]").click();
      if (await page.evaluate(() => window.copiedText) !== items.map(item => item.text).join("\n\n---\n\n"))
        throw Error("Copy all changed the order or content of the batch");
      await nav("review").click();
      await checkWidth();
      await control("example").click();
      await control("answer").waitFor();
      if (await control("result").count() !== 3) throw Error("Expected three results");
      if (await control("note").inputValue() || await control("evidence").inputValue())
        throw Error("An answer was copied into the reviewer’s notes");
      await page.locator(".review-citations summary").click();
      const citation = control("citation").first();
      if (await citation.textContent() !== "workbench/planner.py:289-304")
        throw Error("Wrong citation or reference order");
      const source = control("source-file").first();
      const excerpt = page.locator(".review-excerpt").first();
      const choose = async (name, text) => {
        const [chooser] = await Promise.all([
          page.waitForEvent("filechooser"), control("inspect").first().click(),
        ]);
        await chooser.setFiles({name, mimeType:"text/plain", buffer:Buffer.from(text)});
      };
      const outgoing = [];
      const watch = request => outgoing.push(request.postData() || "");
      page.on("request", watch);
      await choose("another.py", "private-line");
      await excerpt.filter({hasText:/named|同名文件/}).waitFor();
      await choose("planner.py", "a\r\nb\r\n");
      await excerpt.filter({hasText:/· 2$/}).waitFor();
      await choose("planner.py", "a\0b");
      await excerpt.filter({hasText:"UTF-8"}).waitFor();
      const fixture = Array.from({length:305}, (_, i) => i === 288
        ? "<b>private-line</b>\u202efake"
        : "value-" + (i + 1)).join("\r\n");
      await choose("planner.py", fixture);
      await excerpt.locator("pre").waitFor();
      const code = await excerpt.locator("pre").textContent();
      if (!code.startsWith("289 | <b>private-line</b>\\u{202e}fake\n") ||
          !code.endsWith("304 | value-304") || await excerpt.locator("b").count() ||
          await control("note").inputValue() || await control("evidence").inputValue() ||
          await source.inputValue() || outgoing.some(text => text.includes("private-line")))
        throw Error("Source preview leaked text or selected the wrong lines");
      page.off("request", watch);
      await checkWidth();
      await control("hide-lines").first().click();
      if (await excerpt.textContent()) throw Error("Local preview was retained");
      const imports = [];
      const uploaded = request => { if (request.url().endsWith("/api/review")) imports.push(request.url()); };
      page.on("request", uploaded);
      await page.locator(".review-source").first().evaluate((node, text) => {
        const transfer = new DataTransfer();
        transfer.items.add(new File([text], "planner.py"));
        node.dispatchEvent(new DragEvent("drop", {bubbles:true, cancelable:true, dataTransfer:transfer}));
      }, fixture);
      await excerpt.locator("pre").waitFor();
      await control("hide-lines").first().click();
      if (imports.length || await page.locator("#pageError").innerText())
        throw Error("Source drop reached receipt import");
      page.off("request", uploaded);
      await control("evidence").fill("Manual reference");
      await citation.click();
      if (await control("evidence").inputValue() !== "Manual reference\nworkbench/planner.py:289-304" ||
          !await citation.isDisabled() || await control("preview-notes").isEnabled())
        throw Error("Adding a reference lost evidence, allowed a duplicate or skipped the summary");
      await checkWidth();
      await control("evidence").fill("");
      if (!await citation.isEnabled()) throw Error("Removed citation was still disabled");
      await control("note").fill("Reviewed <strong>map</strong>");
      if (await control("preview-notes").isEnabled()) throw Error("Missing evidence accepted");
      await control("next").click();
      await control("answer").filter({hasText:"190"}).waitFor();
      if (await control("note").inputValue()) throw Error("Draft belongs to another task");
      await control("evidence").fill("usage-demo.jsonl:4");
      if (!(await control("missing").innerText()).includes("map"))
        throw Error("Incomplete draft did not identify the first task");
      await control("missing").click();
      if (!(await control("evidence").evaluate(node => node === document.activeElement)))
        throw Error("Jump did not focus missing evidence");
      await control("evidence").fill("planner.py:12\nplanner.py:43");
      await control("track").check();
      await control("title").fill("Double count <em>total</em>");
      await control("citation-number").selectOption("2");
      await control("signal").selectOption("confirmed");
      await control("citation-number").selectOption("1");
      if (await control("signal").inputValue() !== "uncertain")
        throw Error("A different citation inherited a confirmed verdict");
      await control("citation-number").selectOption("2");
      await control("signal").selectOption("confirmed");
      await control("evidence").fill("planner.py:43\nplanner.py:12");
      if (await control("citation-number").inputValue() !== "1")
        throw Error("Moving evidence changed the selected reference");
      await control("evidence").fill("planner.py:12\nplanner.py:17");
      if (await control("citation-number").inputValue() !== "" || await control("signal").inputValue() !== "uncertain")
        throw Error("Removed evidence must lose its assessment");
      await control("citation-number").selectOption("2");
      await control("signal").selectOption("confirmed");
      await checkWidth();
      await control("missing").click();
      if (!(await control("note").evaluate(node => node === document.activeElement)) ||
          await control("evidence").inputValue() !== "usage-demo.jsonl:4")
        throw Error("Jump did not preserve the other draft or focus its missing summary");
      await control("note").fill("Verified totals");
      await control("track").check();
      await control("reuse").selectOption("Double count <em>total</em>");
      if (await control("title").inputValue() !== "Double count <em>total</em>" ||
          await control("signal").inputValue() !== "uncertain" || await control("reuse").locator("em").count())
        throw Error("Title picker copied an assessment or rendered HTML");
      await control("signal").selectOption("refuted");
      await control("title").fill("Double   count <em>total</em>");
      if (await control("signal").inputValue() !== "refuted")
        throw Error("Whitespace changed the claim");
      await control("title").fill("Different issue");
      if (await control("signal").inputValue() !== "uncertain")
        throw Error("A different issue inherited the assessment");
      await control("reuse").selectOption("Double count <em>total</em>");
      await control("signal").selectOption("refuted");
      if (await control("missing").isVisible()) throw Error("Complete drafts still show a warning");
      await control("preview-notes").click();
      const merged = page.locator(".review-proposal");
      await merged.filter({hasText:/Conflicting evidence|证据冲突/}).waitFor({timeout:5000});
      if (await merged.count() !== 1 || await merged.locator("em").count() ||
          !(await merged.textContent()).includes("planner.py:17"))
        throw Error("Practice should merge matching titles, escape text and bind exact evidence");
      if (await page.locator("[data-unreviewed]").count()) throw Error("Timeout shown as reviewable");
      if (await page.locator("#confirmReviews").count() || await page.locator(".review-entry").count() !== 2)
        throw Error("Practice must be preview-only");
      const decision = merged.locator("[data-review-decision]");
      if (await decision.inputValue() !== "") throw Error("A decision was preselected");
      await decision.selectOption("verify");
      await merged.locator("[data-review-reason]").fill("Compare both traces");
      await checkWidth();
      await decision.selectOption("");
      if (await merged.locator("[data-review-reason]").isVisible())
        throw Error("Clearing a decision left its reason visible");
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
    await page.locator("[data-act=briefs]").click();
    await page.locator("#briefControls").waitFor();
    await page.route("**/api/revision", route => route.fulfill({json: {
      revision: plan.state.revision + 1, fingerprint: plan.state.plan_fingerprint,
    }}), {times: 1});
    await page.evaluate(() => window.dispatchEvent(new Event("focus")));
    await page.locator("#briefWarning").waitFor();
    for (const selector of ["#copyOne", "[data-act=copyBrief]", "[data-act=saveBrief]", "[data-act=bundle]"])
      if (!await page.locator(selector).isDisabled())
        throw Error("An outdated brief could still be shared using " + selector);
    await page.locator("#modal [data-act=sync]").click();
    await page.locator("#changedNotice").waitFor({state: "hidden"});
    await page.locator("#modal").waitFor({state: "hidden"});
    // A revision change makes notes read-only. A different workspace must never inherit them.
    await nav("review").click();
    await control("example").click();
    await control("note").fill("Keep this finding");
    await control("evidence").fill("planner.py:19");
    await control("track").check();
    const language = page.locator("#language");
    const originalLanguage = await language.inputValue();
    for (const locale of [originalLanguage === "zh" ? "en" : "zh", originalLanguage]) {
      await language.selectOption(locale);
      await control("next").filter({hasText: locale === "zh" ? "下一份回答" : "Next answer"}).waitFor();
      if (await control("note").inputValue() !== "Keep this finding" ||
          await control("evidence").inputValue() !== "planner.py:19" ||
          !(await control("preview-notes").isEnabled()))
        throw Error("A language switch changed this review");
      await control("preview-notes").click();
      await page.locator(".review-proposal").filter({hasText:locale === "zh" ? "证据不足" : "Evidence incomplete"}).waitFor({timeout:5000});
      if (await page.locator("[data-review-decision] option").count() !== 3 ||
          await page.locator('[data-review-decision] option:is([value=now],[value=later])').count())
        throw Error("Uncertain evidence offered a fix");
      await page.keyboard.press("Escape");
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
