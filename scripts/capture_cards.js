// Run from the English homepage. Regenerate the social previews from the live layout.
async (site) => {
  const page = await site.context().browser().newPage({viewport:{width:1200,height:630},reducedMotion:"reduce"});
  try {
    for (const lang of ["en", "zh"]) {
      await page.goto(site.url().split(/[?#]/)[0] + (lang === "zh" ? "zh/" : ""));
      await page.locator("#workflow .task").first().waitFor();
      await page.addStyleTag({content: `
        header, .hero p, .actions, #workflow h2, #workflow > p,.brief, .split,.faq,footer { display:none }
        .hero { padding:84px 0 22px; border:0 }
        .hero h1 { font-size:76px }
        .hero h1 span { font-size:50px }
        .ribbons svg { top:54%; width:25% }
        #workflow { padding:0; border:none; width:1040px }
        .flow { margin-top:38px }
        .micro { font-size:15px }
        .task, .final button { font-size:18px }
        .task code { font-size:14px }
        .task i { width:40px; height:40px }
        #workflow::after { display:block; text-align:center; font:17px var(--mono); color:var(--quiet);
          content:"github.com/dominciyue/codex-flow"; margin-top:44px }
      `});
      await page.evaluate(() => document.fonts.ready);
      const rect = await page.locator("#workflow").boundingBox();
      if (rect.y + rect.height > 609) throw Error("Card does not fit");
      await page.screenshot({path:"site/cover-" + lang + ".png"});
    }
    return "PASS · bilingual 1200 × 630 cards";
  } finally {
    await page.close();
  }
}
