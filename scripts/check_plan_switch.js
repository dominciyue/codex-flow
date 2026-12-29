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
    let started, release;
    const pending = new Promise((resolve) => { started = resolve; });
    const gate = new Promise((resolve) => { release = resolve; });
    const handler = async (route) => {
      const response = op === "action"
        ? await route.fetch({url: new URL("/api/data", page.url()).href})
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
  if (errors.length) throw Error(errors.join("\n"));
  return "PASS · delayed plans, task updates and briefs preserve the latest selection and edits";
}
