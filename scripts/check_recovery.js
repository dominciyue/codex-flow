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
      await page.locator("#draftRecovery").waitFor({ timeout: 5000 });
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
    await page.locator('#nav [data-val="board"]').click();
    if (errors.length) throw Error(errors.join("\n"));
    return "PASS · form, language, invalid JSON, empty JSON, reload, discard";
  }
}
