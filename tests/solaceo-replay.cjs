const {chromium}=require("playwright");
const assert=require("node:assert/strict");
const {pathToFileURL}=require("node:url");
async function run(){
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH});
 try{
  const page=await browser.newPage({viewport:{width:390,height:790}});
  const errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  page.on("request",r=>{if(!r.url().startsWith("file:"))errors.push(r.url())});
  await page.goto(pathToFileURL("evaluation_runs/solaceo-matrix/dashboard.html").href);
  page.setDefaultTimeout(5000);
  for(const split of ["Development","Reserved"]){
   const index=await page.locator("#run option").evaluateAll((options,name)=>options.findIndex(o=>o.text.startsWith(name)),split);
   assert(index>=0);
   await page.selectOption("#run",{index});
   await page.getByText("Changes",{exact:true}).click();
   assert((await page.locator("#results").innerText()).length);
   await page.getByText("Replay",{exact:true}).click();
   await page.fill("#find",split==="Development"?"long-0150":"long-1500");
   await page.getByText(/Turn 1 of 250/).waitFor();
   await page.click("#forward");
   await page.getByText(/Turn 2 of 250/).waitFor();
   await page.locator("#step").press("End");
   await page.getByText(/Turn 250 of 250/).waitFor();
   assert.match(await page.locator("#detail").innerText(),/selected/);
   assert.match(await page.locator("#detail").innerText(),/Passed · long/);
   await page.click("#back");
   await page.getByText(/Turn 249 of 250/).waitFor();
   await page.fill("#find","missing");
   await page.getByText("No matching cases").waitFor();
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  }
  assert.deepEqual(errors,[]);
  console.log("Both synthetic replay splits passed at phone width.");
 } finally {await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1});
