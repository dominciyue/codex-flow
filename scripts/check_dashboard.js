// Run with playwright-cli run-code --filename=scripts/check_dashboard.js on a fresh demo.
// Uses public controls only. No plans or state files are saved.
async (page) => {
  const select = page.locator("#language");
  const previous = await select.inputValue();
  const size = page.viewportSize();
  const errors = [];
  page.on("pageerror", (err) => errors.push(err.message));
  const button = (name) => page.getByRole("button", { name, exact: true });
  await select.selectOption("en");
  await page.getByRole("heading", { name: "Workflow readiness review" }).waitFor();
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: 900 });
    if (await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth)) {
      throw Error("Unexpected horizontal scrolling at " + width);
    }
    await button("Wave briefs").click();
    await page.getByRole("dialog").getByText(/Acceptance criteria/).waitFor();
    await page.keyboard.press("Escape");
    await button("Plan editor").click();
    const editor = page.locator("#json");
    const original = await editor.inputValue();
    await page.locator("#recipe").selectOption("feature");
    await page.locator("#schedule").getByText(/Locate the export entry point/).first().waitFor();
    const source = await editor.inputValue();
    if (JSON.parse(source).language !== "en") throw Error("Unexpected template language");
    await select.selectOption("zh");
    await button("校验与排程").waitFor();
    if ((await editor.inputValue()) !== source) throw Error("Lost draft on language switch");
    await select.selectOption("en");
    await button("Validate and schedule").waitFor();
    await editor.fill(original);
    await page.locator("#recipe").selectOption("current");
    await page.locator("#schedule").getByText(/Map task dependencies/).first().waitFor();
    await button("Guides").click();
    await page.locator("#search").fill("RAG");
    await page.getByText(/Ground RAG answers/).first().waitFor();
    await page.getByRole("navigation").getByRole("button", { name: "Usage", exact: true }).click();
    await page.getByText("Sample data", {exact:true}).first().waitFor();
    await button("Board").click();
  }
  if (size) await page.setViewportSize(size);
  await select.selectOption(previous);
  if (errors.length) throw Error(errors.join("\n"));
  return "PASS · wave briefs, templates, draft preservation, guide search and demo usage at both widths";
}
