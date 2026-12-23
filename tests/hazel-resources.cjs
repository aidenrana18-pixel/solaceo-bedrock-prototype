// Local, entirely intercepted browser workload. Graphics counts are WebGL allocations.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
async function test(){
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,args:["--enable-unsafe-swiftshader"]});
 try{
  const page=await browser.newPage({viewport:{width:320,height:700},reducedMotion:"reduce",deviceScaleFactor:2});
  const root=path.resolve(__dirname,"../frontend/hazel");
  const errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  await page.route("**/*",route=>{
   const url=new URL(route.request().url());
   if(url.origin!=="http://127.0.0.1:8765")return route.abort();
   if(url.pathname==="/hazel/")return route.fulfill({path:path.join(root,"index.html")});
   if(url.pathname==="/hazel/vendor/three.min.js")return route.fulfill({path:path.join(root,"vendor/three.min.js")});
   if(url.pathname==="/api/chat")return route.fulfill({json:{reply:"Scripted answer.",safety_state:"clear"}});
   return route.abort();
  });
  const cdp=await page.context().newCDPSession(page);
  await cdp.send("Emulation.setCPUThrottlingRate",{rate:4});
  await cdp.send("Performance.enable");
  await page.goto("http://127.0.0.1:8765/hazel/");
  await page.focus(".plus");
  await page.keyboard.press("Enter");
  await page.locator("#options").waitFor();
  await page.keyboard.press("Escape");
  assert(await page.locator(".plus").evaluate(el=>el===document.activeElement));
  await cdp.send("Emulation.setPageScaleFactor",{pageScaleFactor:2});
  assert(await page.evaluate(()=>visualViewport.scale>=1.9 && document.documentElement.scrollWidth<=innerWidth));
  await cdp.send("Emulation.setPageScaleFactor",{pageScaleFactor:1});
  // Measure one redraw per sample when the WebGL implementation exposes timers.
  const gpuTime=()=>page.evaluate(async()=>{
   const gl=renderer.getContext(),ext=gl.getExtension("EXT_disjoint_timer_query_webgl2");
   if(!ext)return null;
   const q=gl.createQuery();
   try{
    gl.beginQuery(ext.TIME_ELAPSED_EXT,q);
    renderer.render(scene,camera);
    gl.endQuery(ext.TIME_ELAPSED_EXT);
    for(let attempt=0;attempt<60;attempt++){
     await new Promise(resolve=>requestAnimationFrame(resolve));
     if(gl.getParameter(ext.GPU_DISJOINT_EXT))return null;
     if(gl.getQueryParameter(q,gl.QUERY_RESULT_AVAILABLE))return gl.getQueryParameter(q,gl.QUERY_RESULT)/1e6;
    }
    return null;
   }finally{gl.deleteQuery(q)}
  });
  const samples=[];
  for(let n=0;n<250;n+=25){
   await page.evaluate(async start=>{
    for(let i=start;i<start+25;i++){
     ask("Fictional turn "+i);
     await requests;
    }
    await movement;
   },n);
   await cdp.send("HeapProfiler.collectGarbage");
   const metrics=Object.fromEntries((await cdp.send("Performance.getMetrics")).metrics.map(m=>[m.name,m.value]));
   const graphics=await page.evaluate(()=>({...renderer.info.memory,programs:renderer.info.programs.length}));
   samples.push({turn:n+25,gpuFrameMs:await gpuTime(),heap:metrics.JSHeapUsedSize,cpuSeconds:metrics.TaskDuration,nodes:metrics.Nodes,listeners:metrics.JSEventListeners,graphics});
   assert.deepEqual(graphics,samples[0].graphics);
  }
  assert.equal(await page.locator(".bot[aria-live=polite][aria-busy=false]").count(),250);
  assert.equal(await page.locator(".pending").count(),0);
  assert.equal(await page.locator("canvas").count(),1);
  assert(samples.at(-1).listeners<=samples[0].listeners+2);
  assert(samples.at(-1).heap-samples[0].heap<8*1024*1024);
  assert.deepEqual(errors,[]);
  fs.mkdirSync("evaluation_runs/solaceo-matrix",{recursive:true});
  fs.writeFileSync("evaluation_runs/solaceo-matrix/browser.json",JSON.stringify(samples,null,2));
  console.log(samples[0],samples.at(-1));
 } finally {await browser.close()}
}
test().catch(e=>{console.error(e);process.exitCode=1});
