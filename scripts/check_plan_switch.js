// Run against a disposable main plan with at least one saved copy.
// Only loads plans and edits the in-memory draft. Never saves a plan or progress.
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
  const loadSlowly = async (whileLoading) => {
    let started, release;
    const pending = new Promise((resolve) => { started = resolve; });
    const gate = new Promise((resolve) => { release = resolve; });
    const handler = async (route) => {
      const response = await route.fetch();
      started();
      await gate;
      await route.fulfill({ response });
    };
    await page.route("**/api/data", handler, { times: 1 });
    try {
      await project.selectOption(other);
      await pending;
      await whileLoading();
      const finished = page.waitForResponse("**/api/data");
      release();
      await (await finished).finished();
      await page.evaluate(() => new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve(true))),
      ));
    } finally {
      release();
      await page.unroute("**/api/data", handler);
    }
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
  if (errors.length) throw Error(errors.join("\n"));
  return "PASS · delayed responses preserve the latest selection and new edits";
}
