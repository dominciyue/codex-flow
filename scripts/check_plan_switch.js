// Run against a disposable main plan with a ready task and at least one saved copy.
// The action request is intercepted and replaced with a read of the original plan.
// prettier-ignore
async (page) => {
  const project = page.locator("#project");
  const current = await project.inputValue();
  const other = await project.locator("option").evaluateAll(
    (options, id) => options.find((option) => option.value !== id)?.value,
    current,
  );
  if (!other) throw Error("Save a second plan before running this check.");
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  const delay = async (op, start, whileLoading) => {
    const path = "**/api/" + op;
    let started, release, payload;
    const pending = new Promise((resolve) => { started = resolve; });
    const gate = new Promise((resolve) => { release = resolve; });
    const handler = async (route) => {
      payload = route.request().postDataJSON();
      const response = op === "action"
        ? await route.fetch({url: route.request().url().replace(/action$/, "data")})
        : await route.fetch();
      started();
      await gate;
      await route.fulfill({ response });
    };
    await page.route(path, handler, { times: 1 });
    try {
      await start();
      await pending;
      await whileLoading();
      const finished = page.waitForResponse(path);
      release();
      await (await finished).finished();
      await page.evaluate(() => new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve(true))),
      ));
    } finally {
      release();
      await page.unroute(path, handler);
    }
    return payload;
  };
  const loadSlowly = async (whileLoading) => {
    await delay("data", () => project.selectOption(other), whileLoading);
    if (await project.inputValue() !== current)
      throw Error("A stale response replaced the current plan");
  };
  await loadSlowly(() => project.selectOption(current));
  await page.locator('#nav [data-val="edit"]').click();
  const title = page.locator('#planForm [data-field="title"]');
  const original = await title.inputValue();
  await loadSlowly(() => title.fill("Newer draft"));
  if (await title.inputValue() !== "Newer draft")
    throw Error("A late response discarded a newer draft");
  await title.fill(original);
  await page.locator('#nav [data-val="board"]').click();
  const switchTo = async id => {
    await project.selectOption(id);
    await page.waitForURL(url => url.hash === (id === "main" ? "" : "#plan=" + id));
  };
  await page.locator(".task:has(.badge.ready)").first().click();
  await delay("action", () => page.locator('#detail [data-val="start"]').click(),
    () => switchTo(other));
  if (await project.inputValue() !== other)
    throw Error("A delayed task response reopened the previous plan");
  await switchTo(current);
  await delay("brief", () => page.locator('#detail [data-act="brief"]').click(),
    () => page.locator('#nav [data-val="edit"]').click());
  if (await page.locator("#modal").isVisible())
    throw Error("A delayed brief covered the editor after leaving the board");
  await page.locator('#nav [data-val="board"]').click();

  // Simulate a running task without creating a state file.
  const task = page.locator(".task:has(.badge.ready)").first();
  const id = await task.getAttribute("data-val");
  await page.route("**/api/data", async route => {
    const response = await route.fetch();
    const json = await response.json();
    json.statuses[id] = json.state.tasks[id].status = "running";
    json.batch = json.batch.filter(value => value !== id);
    await route.fulfill({response, json});
  }, {times: 1});
  await page.locator("#refresh").click();
  await page.locator('.task[data-val="' + id + '"]:has(.badge.running)').click();
  const note = page.locator('#event [name="note"]');
  const submit = page.locator('#event [type="submit"]');
  await loadSlowly(async () => {
    await page.locator('#detail [data-val="finish"]').click();
    const criteria = await page.locator("#detail .checklist li").allTextContents();
    const shown = await page.locator("#event .checklist li").allTextContents();
    if (!criteria.length || JSON.stringify(shown) !== JSON.stringify(criteria))
      throw Error("The completion form does not show the current acceptance criteria");
    if (!["Save and mark complete", "保存并标记完成"].includes(await submit.innerText()))
      throw Error("The completion button does not explain the change of status");
    await note.fill("Checked in the original plan");
    await page.locator('#event [name="evidence"]').fill("test.txt:42");
  });
  await page.route("**/api/action", route => route.fulfill({
    status: 400, json: {error: "Simulated save failure"},
  }), {times: 1});
  await submit.click();
  await page.getByText("Simulated save failure").waitFor();
  if (!await note.isEditable() || await note.inputValue() !== "Checked in the original plan")
    throw Error("A failed save left the original review inaccessible");
  const sent = await delay("action", () => submit.click(), async () => {
    await page.keyboard.press("Escape");
    if (!await submit.isVisible() || !await submit.isDisabled() || await note.isEditable())
      throw Error("Could dismiss or edit an in-flight save");
  });
  if (sent.key !== current || sent.task !== id || sent.evidence[0] !== "test.txt:42")
    throw Error("Review was submitted to a different plan or task");
  await page.locator("#modal").waitFor({state: "hidden"});
  if (errors.length) throw Error(errors.join("\n"));
  return "PASS · delayed plans, task updates and briefs preserve the latest selection and edits";
}
