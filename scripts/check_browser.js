// Invoked by check_browser.py with a fresh loopback board and a disposable copy.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { chromium } = require("playwright");
const [url, copy, channel, site] = process.argv.slice(2);

async function verifySave(page) {
  const control = (name) => page.locator(`[data-review="${name}"]`);
  assert.equal(await page.locator("#project").inputValue(), "main");
  assert.equal(await page.locator(`#project option[value="${copy}"]`).count(), 1);
  await page.locator('#nav [data-val="review"]').click();
  await control("file").setInputFiles(path.resolve(__dirname, "../examples/receipt.en.json"));
  await control("note").fill("Verified dependencies");
  await control("evidence").fill("planner.py:42");
  await control("preview-notes").click();
  const remaining = page.locator("#modal [data-unreviewed]");
  assert.deepEqual(await remaining.allTextContents(), ["sample"]);
  await remaining.click();
  assert.equal(await control("answer").evaluate(node => node === document.activeElement), true);
  assert.equal(await control("note").inputValue(), "");
  await control("note").fill("Verified totals");
  await control("evidence").fill("sample.txt:1");
  await control("preview-notes").click();
  await page.locator("#confirmReviews").click();
  await control("handoff").click();
  await page.locator("[data-act=copyReport]").waitFor();
  const report = await page.locator("#content").innerText();
  assert.match(report, /Verified dependencies/);
  assert.match(report, /Verified totals/);
  assert.equal(await page.locator("#content .badge").filter({hasText: "Completed"}).count(), 2);
  await page.locator('#nav [data-val="board"]').click();
  await page.locator('.task[data-val="map"]').click();
  await page.locator('#detail [data-val="reopen"]').click();
  await page.locator('#event [name="note"]').fill("Dependency changed");
  await page.locator('#event button[type="submit"]').click();
  await page.locator("#modal").waitFor({state: "hidden"});
  await page.locator('#nav [data-val="report"]').click();
  assert.equal(await page.locator("#content .badge").filter({hasText: "Superseded"}).count(), 1);
  assert.equal(await page.locator("#content .badge").filter({hasText: "Completed"}).count(), 1);
  const markdown = await page.locator("#content pre").textContent();
  assert.match(markdown, /Prior evidence in HTML history · 1/);
  assert.match(markdown, /sample\.txt:1/);
  assert.doesNotMatch(markdown, /planner\.py:42/);
  assert.equal(await page.locator("#content code").filter({hasText: "planner.py:42"}).count(), 1);
  return "PASS · saved both reviews, reopened one and checked the handoff";
}

async function main() {
  assert.match(url, /^http:\/\/127\.0\.0\.1:\d+\/$/);
  assert.match(site, /^http:\/\/127\.0\.0\.1:\d+\/codex-flow\/$/);
  assert.match(copy, /^[0-9a-f]{16}$/);
  const browser = await chromium.launch({ channel: channel || undefined });
  try {
    for (const name of ["dashboard", "capacity", "recovery", "plan_switch", "review", "save", "plan_copy", "setup", "home", "site"]) {
      const page = await browser.newPage({ locale: "en-US" });
      const errors = [];
      page.on("pageerror", (err) => errors.push(err.message));
      try {
        const address = name === "home" ? site : name === "site" ? site + "demo/" : url;
        await page.goto(address);
        if (address === url) await page.locator("#project").waitFor();
        const filename = path.join(__dirname, "check_" + name + ".js");
        // The CLI checks are standalone function expressions shared with playwright-cli.
        const check = name === "save" ? verifySave
          : vm.runInThisContext(fs.readFileSync(filename, "utf8"), { filename });
        console.log(name, await check(page));
        assert.deepEqual(errors, []);
      } finally {
        await page.close();
      }
    }
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
