// Playwright CLI on the English demo. Capture the real four-wave layout for link previews.
async (site) => {
  const page = await site.context().browser().newPage({viewport: {width: 1200, height: 630}});
  try {
    for (const lang of ["en", "zh"]) {
      await page.goto(site.url().split("?")[0] + (lang === "zh" ? "zh/" : ""));
      await page.locator(".task").first().waitFor();
      await page.evaluate(zh => {
        document.querySelector("h1").textContent = zh
          ? "八项任务，三路并行，四批完成。"
          : "Eight tasks. Three agents. Four waves.";
        document.querySelector("nav").textContent = "github.com/dominciyue/codex-flow";
        document.querySelector(".hero p").textContent = zh
          ? "第六个代理能减少批次吗？试试修改并行上限，找出需要错开的任务。"
          : "Would a sixth agent help? Try the interactive code review planner.";
      }, lang === "zh");
      await page.addStyleTag({content: `
        body { background:#122f2b; min-height:630px; color:#fff }
        header, main { width:1090px }
        header { border:0; height:100px }
        .brand { font-size:32px; gap:14px }
        .brand svg { width:45px; height:45px }
        nav { font:19px var(--mono); color:#c0f5ac }
        .hero { padding:12px 0 34px }
        .hero h1 { margin:0 0 13px; font-size:58px; letter-spacing:-.044em }
        .hero h1:lang(zh) { letter-spacing:-.025em }
        .hero p { font-size:24px; color:#ceebe1; max-width:none }
        .hero .primary,.hero .eyebrow,.controls,.notice,.detail,.tip,.fine,#install,footer,.diagram-title { display:none }
        .workbench { color:var(--ink); background:white; border:0; border-radius:18px }
        .diagram { padding:28px 32px 32px }
        #canvas { margin:0 }
        .task { font-size:16px; padding:8px 11px; min-height:63px }
        .wave-label { font-size:15px; font-weight:700 }
        .task .tag { font-size:13px }
        #waves { gap:55px }
      `});
      await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve(true)))));
      const box = await page.locator(".workbench").boundingBox();
      if (box.y + box.height > 610) throw Error("Card does not fit");
      await page.screenshot({ path: "site/cover-" + lang + ".png" });
    }
    return "PASS · 1200 × 630 English and Chinese link previews";
  } finally {
    await page.close();
  }
}
