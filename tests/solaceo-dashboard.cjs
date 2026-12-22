const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const {pathToFileURL} = require("node:url");
async function test(){
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH});
  try{
    const page=await browser.newPage({viewport:{width:1250,height:1000}});
    const errors=[];
    page.on("pageerror",e=>errors.push(e.message));
    page.on("request",r=>{if(!r.url().startsWith("file:"))errors.push("external request")});
    await page.goto(pathToFileURL("evaluation_runs/solaceo-lab/dashboard.html").href);
    assert.deepEqual(errors,[]);
    assert.equal(await page.locator("#results tbody tr").count(),11);
    await page.screenshot({path:"/tmp/solaceo-lab-screen.png"});
    await page.getByText("Run history",{exact:true}).click();
    const rows=page.locator("#results tbody button");
    assert.ok((await rows.count())>=2);
    await rows.last().click();
    await page.getByText(/Failures \(/).click();
    if(await page.locator("#filter").count()){
      await page.fill("#filter","grief-0001");
      assert.equal(await page.locator("#list tbody tr").count(),1);
    }
    await page.setViewportSize({width:375,height:790});
    await page.getByText("By area",{exact:true}).click();
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    assert.deepEqual(errors,[]);
    console.log("Dashboard navigation, local requests, filters and responsive layout passed");
  } finally{await browser.close()}
}
test().catch(e=>{console.error(e);process.exitCode=1});
