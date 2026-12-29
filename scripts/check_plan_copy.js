// Only run against the disposable project provided by check_browser.py.
async (page) => {
  const project = page.locator("#project");
  const copies = await project.locator("option").count();
  const edit = page.locator("#nav [data-val=edit]");
  const save = page.locator("[data-act=create]");
  const title = page.locator("#planForm [data-field=title]");
  const limit = n => page.locator('[data-limit="' + n + '"]');
  const mode = name => page.locator("[data-act=editMode][data-val=" + name + "]");
  const draft = async () => JSON.parse(await page.locator("#json").inputValue());
  await edit.click();
  await title.fill("Checked copy");
  await limit(2).press("Enter");
  // A transient failure must leave the draft editable and the button usable.
  await page.route("**/api/create", route => route.abort(), {times: 1});
  await save.click();
  await page.locator("#invalid").filter({hasText: /.+/}).waitFor();
  if (await save.isDisabled() || (await draft()).max_parallel !== 2)
    throw Error("A failed save blocked retry or lost the limit");

  let received, release;
  const pending = new Promise(resolve => { received = resolve; });
  const gate = new Promise(resolve => { release = resolve; });
  await page.route("**/api/create", async route => {
    const response = await route.fetch();
    received((await response.json()).key);
    await gate;
    await route.fulfill({response});
  }, {times: 1});
  await save.click();
  const key = await pending;
  try {
    await mode("json").click();
    if (!await save.isDisabled() || (await draft()).title !== "Checked copy")
      throw Error("JSON mode enabled a second save or replaced the first draft");
    await mode("form").click();
    if (!await save.isDisabled()) throw Error("Form mode enabled a second save");
    await title.fill("Keep this later edit");
    await limit(3).click();
  } finally {
    release();
  }
  await project.locator('option[value="' + key + '"]').waitFor({state: "attached"});
  if (await save.isDisabled() || await project.inputValue() !== "main" ||
      await title.inputValue() !== "Keep this later edit" || (await draft()).max_parallel !== 3 ||
      await project.locator("option").count() !== copies + 1)
    throw Error("Late save changed the active plan or discarded later edits");
  page.once("dialog", dialog => dialog.accept());
  await project.selectOption(key);
  await page.waitForURL(url => url.hash === "#plan=" + key);
  await page.reload();
  await edit.click();
  if (await title.inputValue() !== "Checked copy" || (await draft()).max_parallel !== 2)
    throw Error("Reopened copy did not match the submitted snapshot");
  return "PASS · retry, mode changes, later edits and saved parallel limit after reload";
}
