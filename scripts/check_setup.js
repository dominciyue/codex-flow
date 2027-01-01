// Only run against the disposable three-file project created by check_browser.py.
async (page) => {
  const setup = page.locator("[data-act=setup]");
  const create = page.locator("[data-act=setup-create]");
  const limit = page.locator("#setupLimit");
  const retry = page.locator("[data-act=setup-retry]");
  const check = (value, label) => { if (!value) throw Error(label); };
  const practice = page.locator("[data-act=walkthrough]");
  await practice.click();
  await page.locator("#case-accept").click();
  check(!await page.locator("#case-download").count(), "Unverified answer enabled export");
  await page.locator("#case-correct").click();
  await page.locator("#case-verify").click();
  await page.locator("#reopen").click();
  check((await page.locator("#practiceReview h3").textContent()).includes("2/4"), "Wrong practice status");
  await page.locator("#case-next").click();
  await create.waitFor();
  await page.keyboard.press("Escape");
  await page.locator("#language").selectOption("zh");
  await setup.filter({hasText: "预览当前项目"}).waitFor();
  await practice.click();
  await page.locator("#case-correct").filter({hasText:"仅限开头"}).click();
  await page.locator("#case-skip").click();
  check((await page.locator("#practiceReview h3").textContent()).includes("4/4"), "Demo retained a previous run");
  await page.keyboard.press("Escape");
  await page.route("**/api/setup-preview", route => route.abort(), {times: 1});
  await setup.click();
  await retry.waitFor();
  check(await page.locator("#modalError").innerText(), "Missing preview failure");
  await retry.click();
  await limit.selectOption("2");
  await page.locator("#setupLimit option[value='2']:checked").waitFor({state: "attached"});
  // A second tab replaces the token on the server. Retrying must keep our limit.
  const other = await page.context().browser().newPage();
  try {
    await other.goto(page.url());
    await other.locator("[data-act=setup]").click();
    await other.locator("[data-act=setup-create]").waitFor();
  } finally {
    await other.close();
  }
  await create.click();
  await retry.waitFor();
  await retry.click();
  await create.waitFor();
  check(await limit.inputValue() === "2", "Retry changed the parallel limit");
  check(!(await page.locator("#modalError").innerText()), "Stale error stayed on the form");
  let received, release;
  const pending = new Promise(resolve => { received = resolve; });
  const gate = new Promise(resolve => { release = resolve; });
  await page.route("**/api/setup-create", async route => {
    const response = await route.fetch();
    received();
    await gate;
    await route.fulfill({response});
  }, {times: 1});
  await create.click();
  await pending;
  try {
    check(await create.isDisabled() && await limit.isDisabled(), "Duplicate creation enabled");
    await page.keyboard.press("Escape");
    check(await page.locator("#modal").isVisible(), "Closed a pending creation");
  } finally {
    release();
  }
  await page.locator("#modal").waitFor({state:"hidden"});
  await page.locator(".task[data-val=config]").waitFor();
  check(!await setup.count(), "The new plan still shows a setup prompt");
  await page.reload();
  await page.locator(".task[data-val=synthesis]").waitFor();
  await page.locator("[data-act=briefs]").click();
  await page.locator("#briefTask").waitFor();
  check(await page.locator("#briefTask option").count() === 2, "Wrong initial batch");
  return "PASS · cancelled preview, offline retry, superseded token, delayed creation and saved project";
}
