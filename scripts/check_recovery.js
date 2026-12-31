// Run in a fresh test tab without previous drafts. No project writes.
// prettier-ignore
async (board) => {
  // Isolate native confirmation dialogs and storage from the user's board.
  const page = await board.context().browser().newPage();
  try {
    await page.goto(board.url());
    await page.locator('#nav [data-val="edit"]').waitFor();
    return await verify(page);
  } finally {
    await page.close();
  }

  async function verify(page) {
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    const button = (act, val) =>
      page
        .locator(
          'button[data-act="' +
            act +
            '"]' +
            (val ? '[data-val="' + val + '"]' : ""),
        )
        .first();
    const title = page.locator('#planForm [data-field="title"]');
    const originalLanguage = await page.locator("#language").inputValue();
    const reload = async () => {
      page.once("dialog", (dialog) => dialog.accept());
      await page.reload();
      // The board and the recovery banner render together after /api/data resolves.
      await page.locator('#nav [data-val="edit"]').waitFor();
      if (!(await page.locator("#draftRecovery").isVisible()))
        throw Error("The board loaded without the saved draft");
    };
    await page.locator('#nav [data-val="edit"]').click();
    const original = await title.inputValue();
    await title.fill("Recovery · 测试");
    await reload();
    await page
      .locator("#language")
      .selectOption(originalLanguage === "en" ? "zh" : "en");
    await page.locator("#draftRecovery button.primary").click();
    if ((await title.inputValue()) !== "Recovery · 测试")
      throw Error("Lost form draft after reload");
    await button("editMode", "json").click();
    const source = page.locator("#json");
    for (const invalid of ["{", ""]) {
      await source.fill(invalid);
      await reload();
      await page.locator("#draftRecovery button.primary").click();
      await source.waitFor({ state: "visible" });
      if ((await source.inputValue()) !== invalid)
        throw Error("Invalid or empty JSON was lost");
    }
    await source.fill('{"unfinished":');
    await reload();
    page.once("dialog", (dialog) => dialog.accept());
    await button("discardDraft").click();
    await page.locator("#draftRecovery").waitFor({ state: "detached" });
    await page.locator("#language").selectOption(originalLanguage);
    await page.reload();
    await page.locator('#nav [data-val="edit"]').click();
    if (
      (await title.inputValue()) !== original ||
      (await page.locator("#draftRecovery").count())
    )
      throw Error("Discard did not clear the tab draft");
    // A different server can reuse both the local URL and the same plan fingerprint.
    const refreshAfterRestart = async (allow) => {
      await page.route("**/api/data", async route => {
        const response = await route.fetch();
        await route.fulfill({json: {...await response.json(), draft_session: "other-server"}});
      }, {times: 1});
      const prompted = page.waitForEvent("dialog", {timeout: 5000});
      const refresh = page.locator("#refresh").click();
      const dialog = await prompted;
      if (allow) await dialog.accept();
      else await dialog.dismiss();
      await refresh;
    };
    await button("editMode", "json").click();
    const unfinished = '{"title":"Previous project","tasks":[';
    await source.fill(unfinished);
    await refreshAfterRestart(false);
    if (await source.inputValue() !== unfinished)
      throw Error("Cancelling a workspace change lost the draft");
    const [backup] = await Promise.all([page.waitForEvent("download"), button("downloadDraft").click()]);
    const stream = await backup.createReadStream();
    stream.setEncoding("utf8");
    let raw = "";
    for await (const part of stream) raw += part;
    if (raw !== unfinished || backup.suggestedFilename() !== "plan-draft.json")
      throw Error("The backup should keep unfinished JSON exactly as typed");
    await refreshAfterRestart(true);
    await page.locator("#changedNotice").waitFor({state: "hidden"});
    if (JSON.parse(await source.inputValue()).title !== original)
      throw Error("The next workspace inherited the previous draft");
    await page.locator('#nav [data-val="board"]').click();
    if (errors.length) throw Error(errors.join("\n"));
    return "PASS · form, language, invalid JSON, reload, discard, workspace change and draft backup";
  }
}
