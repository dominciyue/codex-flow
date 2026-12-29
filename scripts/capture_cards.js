// Use the same hero and print artwork as the public homepage.
async (site) => {
  const page = await site.context().browser().newPage({viewport:{width:1200,height:630},reducedMotion:"reduce"});
  try {
    for (const lang of ["en", "zh"]) {
      await page.goto(site.url().split(/[?#]/)[0] + (lang === "zh" ? "zh/" : ""));
      await page.locator("#workflow .task").first().waitFor();
      await page.addStyleTag({content: `
        .navlinks,.tools,.actions,#workflow,.split,footer { display:none }
        .brand { font-size:28px }
        nav::after { content:"github.com/dominciyue/codex-flow"; margin-left:auto; font:17px var(--mono); color:var(--muted) }
        nav { height:108px }
        .wrap { width:1050px }
        .hero { height:502px; padding:0 }
        .hero h1 { font-size:61px }
        :lang(zh) .hero h1 { font-size:68px }
        .hero p { font-size:20px; margin:32px 0 0 }
        .flight { width:107%; margin-left:-3% }
      `});
      await page.evaluate(() => document.fonts.ready);
      const rect = await page.locator(".intro").boundingBox();
      if (rect.y + rect.height > 600) throw Error("Card does not fit");
      await page.screenshot({path:"site/cover-" + lang + ".png"});
    }
    return "PASS · bilingual 1200 × 630 cards";
  } finally {
    await page.close();
  }
}
