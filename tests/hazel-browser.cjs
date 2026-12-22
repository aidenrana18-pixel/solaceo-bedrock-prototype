// Run with Playwright available via NODE_PATH. No service or model required.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const path = require("node:path");

async function run() {
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM_PATH,args:["--enable-unsafe-swiftshader"]});
  try {
    const page = await browser.newPage({viewport:{width:390,height:844}});
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    const root = path.resolve(__dirname, "../frontend/hazel");
    let failClear = true, release, checks = [], chat = [], instant = false;
    const held = new Promise(resolve => {release=resolve});
    await page.route("**/*", async route => {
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
      if (body.message==="lost") return route.abort();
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
    await page.locator(".pending[role=button]").click();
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
    await page.fill("#q","slow");
    await page.evaluate(() => {
      const form = document.querySelector("#form"), field = document.querySelector("#q");
      form.requestSubmit();
      field.value = "slow";
      form.requestSubmit();
    });
    assert.equal(await page.locator(".user").count(),1);
    assert.equal(await page.inputValue("#q"),"slow");
    await send("second cue");
    await send("urgent");
    await page.getByText("Immediate support").waitFor();
    assert.equal(checks.find(c=>c.message==="urgent").previous,"second cue");
    assert.equal(chat.at(-1).message, "slow");
    release();
    await page.getByText("Confirmed support").waitFor();
    assert.equal(await page.locator(".bot").count(),1);
    assert.deepEqual(chat.slice(-3).map(c=>c.message), ["slow","second cue","urgent"]);
    assert.equal(await page.locator(".pending").count(),0);
    assert.notEqual(chat[0].conversation_id,chat.at(-1).conversation_id);
    assert.deepEqual(errors,[]);
    console.log("Hazel mobile viewport, preferences, reveal, recovery, motion, reset and fast handoff passed");
  } finally { await browser.close(); }
}
run().catch(e=>{console.error(e);process.exitCode=1;});
