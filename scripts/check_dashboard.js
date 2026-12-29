// Run with playwright-cli run-code --filename=scripts/check_dashboard.js on a fresh demo.
// Uses public controls only. No plans or state files are saved.
// The CLI wraps this function in parentheses. Keep the closing brace bare.
// prettier-ignore
async (page) => {
  const select = page.locator("#language");
  const previous = await select.inputValue();
  const size = page.viewportSize();
  const errors = [];
  page.on("pageerror", (err) => errors.push(err.message));
  page.on("console", (msg) => {
    if (msg.type() === "error") errors.push(msg.text());
  });
  const button = (name) => page.getByRole("button", { name, exact: true });
  const checkWidth = async (width) => {
    if (
      await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth,
      )
    ) {
      throw Error("Unexpected horizontal scrolling at " + width);
    }
  };
  const checkCount = async (selector, expected) => {
    const actual = await page.locator(selector).count();
    if (actual !== expected)
      throw Error(`${selector}: expected ${expected}, got ${actual}`);
  };
  await select.selectOption("en");
  await page
    .getByRole("heading", { name: "Workflow readiness review" })
    .waitFor();
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: 900 });
    await checkWidth(width);
    const search = page.getByRole("searchbox", {
      name: "Search by title or ID",
    });
    await search.fill("  USAGE TOTALS ");
    await checkCount(".task", 1);
    await page
      .locator("#detail")
      .getByRole("heading", { name: "Verify usage totals" })
      .waitFor();
    await search.fill("PLAN-TEST");
    await checkCount('.task[data-val="plan-test"]', 1);
    await search.press("Enter");
    await checkCount("#detail:focus", 1);
    await page.locator("#filter").selectOption("ready");
    await page.getByText("No matching tasks").waitFor();
    await checkCount(".task", 0);
    await button("Clear filters").click();
    await checkCount(".task", 8);
    await search.fill("no such task");
    await button("Clear search").click();
    if (
      (await search.inputValue()) ||
      !(await search.evaluate((el) => el.matches(":focus")))
    ) {
      throw Error("Search was not cleared and focused");
    }
    await search.fill("sample");
    await button("Dependency graph").click();
    await page.locator(".graph-edge").first().waitFor({ state: "attached" });
    await checkWidth(width);
    await checkCount(".graph-wave", 4);
    await checkCount(".graph-node", 8);
    await checkCount(".graph-edge", 7);
    await checkCount(".graph-node.critical", 4);
    await checkCount(".graph-edge.critical", 3);
    await checkCount('.graph-edge[data-from="docs"][data-to="release"]', 1);
    await checkCount(".graph-node .badge.ready", 3);
    await button("Task queue").click();
    if ((await search.inputValue()) !== "sample")
      throw Error("Lost queue search");
    await button("Dependency graph").click();
    await select.selectOption("zh");
    await page
      .getByText(/关键路径/)
      .first()
      .waitFor();
    await checkWidth(width);
    await page.getByLabel("跳转到批次").selectOption("3");
    await checkCount('.graph-node[data-val="release"]:focus', 1);
    await page.keyboard.press("ArrowLeft");
    await checkCount('.graph-node[data-val="recheck"]:focus', 1);
    await page.keyboard.press("Enter");
    await checkCount('.task.active[data-val="recheck"]', 1);
    await checkCount("#detail:focus", 1);
    await select.selectOption("en");
    await button("Dependency graph").click();
    await page.locator('.graph-node[data-val="release"]').click();
    await page
      .locator("#detail")
      .getByRole("heading", { name: "Prepare release handoff" })
      .waitFor();
    if (await search.inputValue()) {
      throw Error("Selected graph node is hidden by a stale filter");
    }
    await checkWidth(width);
    await button("Wave briefs").click();
    await page
      .getByRole("dialog")
      .getByText(/Acceptance criteria/)
      .waitFor();
    await page.keyboard.press("Escape");
    await page.keyboard.press("Control+k");
    await page.locator("#quickSearch").fill("plan-test");
    await page.keyboard.press("Enter");
    await checkCount('.task.active[data-val="plan-test"]', 1);
    await checkCount("#detail:focus", 1);
    await button("Quick find").click();
    await checkWidth(width);
    await page.keyboard.press("Escape");
    await checkCount("#quickOpen:focus", 1);
    await button("Plan editor").click();
    await button("Form").click();
    await checkWidth(width);
    const editor = page.locator("#json");
    const original = await editor.inputValue();
    const title = page.locator('#planForm [data-field="title"]');
    await title.fill("Draft plan");
    await button("JSON").click();
    if (JSON.parse(await editor.inputValue()).title !== "Draft plan")
      throw Error("Form changes lost in JSON");
    await editor.fill("{");
    await button("Form").click();
    if (!(await editor.isVisible()) || (await editor.inputValue()) !== "{")
      throw Error("Invalid JSON draft lost");
    await editor.fill(original);
    await page.locator("#recipe").selectOption("feature");
    await page
      .locator("#schedule")
      .getByText(/Locate the export entry point/)
      .first()
      .waitFor();
    const source = await editor.inputValue();
    if (JSON.parse(source).language !== "en")
      throw Error("Unexpected template language");
    await button("Board").click();
    await button("Dependency graph").click();
    await select.selectOption("zh");
    await button("任务队列").click();
    await button("计划编排").click();
    await button("校验与排程").waitFor();
    if ((await editor.inputValue()) !== source)
      throw Error("Lost draft on language switch");
    await select.selectOption("en");
    await button("Validate and schedule").waitFor();
    await editor.fill(original);
    await page.locator("#recipe").selectOption("current");
    await page
      .locator("#schedule")
      .getByText(/Map task dependencies/)
      .first()
      .waitFor();
    await button("Guides").click();
    await page.locator("#search").fill("RAG");
    await page
      .getByText(/Ground RAG answers/)
      .first()
      .waitFor();
    await page
      .getByRole("navigation")
      .getByRole("button", { name: "Usage", exact: true })
      .click();
    await page.getByText("Sample data", { exact: true }).first().waitFor();
    await button("Board").click();
  }
  if (size) await page.setViewportSize(size);
  await select.selectOption(previous);
  if (errors.length) throw Error(errors.join("\n"));
  return "PASS · quick find, task search, graph, keyboard navigation, briefs, forms, JSON, templates, draft preservation, guides and demo usage at both widths";
}
