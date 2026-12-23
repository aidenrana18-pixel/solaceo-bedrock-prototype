// Check the generated local release snapshot and its links without any network access.
const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const { pathToFileURL } = require("node:url");
async function run() {
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM_PATH});
  try {
    const page = await browser.newPage({viewport:{width:1280,height:900}});
    const errors = [];
    page.on("pageerror",error=>errors.push(error.message));
    await page.route("**/*",route=>{
      if (route.request().url().startsWith("file:")) return route.continue();
      errors.push("external request");
      return route.abort();
    });
    const url = pathToFileURL("evaluation_runs/quality-gate/index.html").href;
    await page.goto(url);
    assert.equal(await page.locator("progress").count(),5);
    assert.equal(await page.locator("article strong").first().textContent(),"100,000");
    assert.equal(await page.locator(".hold").textContent(),"Human review pending");
    assert.equal(await page.locator("table").first().locator("tbody tr").count(),4);
    if(process.env.READINESS_CAPTURE) await page.screenshot({path:process.env.READINESS_CAPTURE});
    await page.setViewportSize({width:360,height:800});
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    for(const label of ["Replay synthetic conversations","Open original lab"]){
      await page.getByRole("link",{name:label}).click();
      await page.waitForSelector("#results table",{timeout:5000});
      await page.goto(url);
    }
    assert.deepEqual(errors,[]);
    console.log("Readiness summary, links and mobile viewport passed");
  } finally {await browser.close()}
}
run().catch(error=>{console.error(error);process.exitCode=1});
