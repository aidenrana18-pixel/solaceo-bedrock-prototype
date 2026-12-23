// Run with Playwright available via NODE_PATH. No service or model required.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const path = require("node:path");

async function run() {
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM_PATH,args:["--enable-unsafe-swiftshader"]});
  try {
    const context = await browser.newContext({viewport:{width:390,height:844}});
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    const root = path.resolve(__dirname, "../frontend/hazel");
    let failClear = true, release, checks = [], chat = [], instant = false;
    const held = new Promise(resolve => {release=resolve});
    await page.context().route("**/*", async route => {
      const url = new URL(route.request().url());
      assert.equal(url.origin,"http://127.0.0.1:8765");
      if (url.pathname === "/hazel/") return route.fulfill({path:path.join(root,"index.html")});
      if (url.pathname === "/hazel/vendor/three.min.js") return route.fulfill({path:path.join(root,"vendor/three.min.js")});
      if (!url.pathname.startsWith("/api/")) return route.abort();
      const body = route.request().postDataJSON();
      if (url.pathname === "/api/hazel-clear") {
        assert.deepEqual(body, {conversation_id:chat[0].conversation_id});
        if (failClear) { failClear=false; return route.abort(); }
        return route.fulfill({json:{cleared:true}});
      }
      if (url.pathname === "/api/hazel-check") {
        checks.push(body);
        return route.fulfill({json:{reply:body.message==="urgent" ? "Immediate support" : null}});
      }
      chat.push(body);
      if (body.message==="slow") await held;
      if (body.message==="too long") return route.fulfill({status:413,body:""});
      if (body.message==="busy") return route.fulfill({status:429,body:"busy"});
      if (body.message==="outage") return route.fulfill({status:502,body:""});
      if (body.message==="lost" || body.message==="Off the record: Marigold") return route.abort();
      if (body.message==="urgent") return route.fulfill({json:{reply:"Confirmed support",safety_state:"active"}});
      return route.fulfill({json:{reply:instant?"Quick answer":"Long answer ".repeat(55)+"end",safety_state:"clear"}});
    });
    await page.goto("http://127.0.0.1:8765/hazel/");
    page.setDefaultTimeout(6000);
    const send = async text => { await page.fill("#q",text); await page.press("#q","Enter"); };
    const bot = page.locator(".bot").last();
    assert.deepEqual(errors,[]);
    assert.equal(await page.locator("canvas").count(),1);
    await page.click(".plus");
    await page.getByText("Just listen",{exact:true}).click();
    assert.equal(await page.inputValue("#q"),"Just listen. ");
    await send("test");
    await page.locator(".pending[role=button]").press("Enter");
    assert(await page.locator("#q").evaluate(el=>el===document.activeElement));
    assert.equal(await bot.getAttribute("aria-busy"),"false");
    assert.match(await bot.textContent(),/end$/);
    await send("lost");
    await page.click(".retry");
    assert.equal(await page.inputValue("#q"), "lost");
    await page.click(".plus");
    await page.check("#motion");
    await page.click("#closeOptions");
    instant=true;
    await send("quick");
    await page.getByText("Quick answer").waitFor();
    assert.equal(chat.at(-1).previous, "lost");
    assert.equal(checks.at(-1).previous, "lost");
    await send("outage");
    await page.getByText(/temporarily unavailable/).waitFor();
    await page.locator(".retry").last().press("Enter");
    assert.equal(await page.inputValue("#q"),"outage");
    assert.equal(chat.filter(t=>t.message==="outage").length,1);
    const retryCount = await page.locator(".retry").count();
    const answerCount = await page.getByText("Quick answer").count();
    await send("Off the record: Marigold");
    await page.locator(".retry").nth(retryCount).waitFor();
    const checked = page.waitForRequest(request => request.url().endsWith("/api/hazel-check") && request.postDataJSON().message === "after failure");
    await send("after failure");
    await checked;
    await page.getByText("Quick answer").nth(answerCount).waitFor();
    assert.equal(chat.at(-2).private_turn,true);
    assert.equal(chat.at(-1).previous,"[Private turn]");
    assert.equal(checks.at(-1).previous,"[Private turn]");
    await send("too long");
    await page.getByText(/Please shorten/).waitFor();
    await send("busy");
    await page.getByText(/Too many messages/).waitFor();
    assert.equal(chat.filter(t=>t.message==="busy").length,1);
    await page.click(".plus");
    const dialogs = [];
    const handle = async d => { dialogs.push(d.type()); await d.accept(); };
    page.on("dialog",handle);
    await page.click("#fresh");
    await page.waitForFunction(() => !clearing);
    page.off("dialog",handle);
    assert.deepEqual(dialogs,["confirm","alert"]);
    assert.ok(await page.locator(".msg").count());
    page.once("dialog", d => d.accept());
    await Promise.all([page.waitForEvent("load"),page.click("#fresh")]);
    assert.equal(await page.locator(".msg").count(),0);
    const other = await page.context().newPage();
    await other.goto(page.url());
    await page.fill("#q","slow");
    await page.evaluate(() => {
      const form = document.querySelector("#form"), field = document.querySelector("#q");
      form.requestSubmit();
      field.value = "slow";
      form.requestSubmit();
    });
    assert.equal(await page.locator(".user").count(),1);
    assert.equal(await page.inputValue("#q"),"slow");
    await page.waitForTimeout(850);
    await send("slow");
    assert.equal(await page.locator(".user").count(),1);
    await Promise.all([
      send("Between us: My friend Marigold called."),
      other.fill("#q","independent").then(()=>other.press("#q","Enter"))
    ]);
    await other.getByText("Quick answer").waitFor();
    assert.notEqual(chat.find(t=>t.message==="independent").conversation_id,chat.find(t=>t.message==="slow").conversation_id);
    await other.close();
    await send("second cue");
    await send("urgent");
    await page.getByText("Immediate support").waitFor();
    assert.equal(checks.find(c=>c.message==="urgent").previous,"second cue");
    assert.equal(checks.find(c=>c.message==="second cue").previous,"[Private turn with reported speaker]");
    assert.equal(chat.some(c=>c.message==="second cue"),false);
    release();
    await page.getByText("Confirmed support").waitFor();
    assert.equal(await page.locator(".bot[role=alert]").count(),1);
    assert.deepEqual(chat.slice(-3).map(c=>c.message), ["Between us: My friend Marigold called.","second cue","urgent"]);
    assert.equal(await page.locator(".pending").count(),0);
    assert.notEqual(chat[0].conversation_id,chat.at(-1).conversation_id);
    assert.deepEqual(errors,[]);
    console.log("Hazel mobile viewport, preferences, reveal, recovery, motion, reset and fast handoff passed");
  } finally { await browser.close(); }
}
run().catch(e=>{console.error(e);process.exitCode=1;});
