// Exercise the local scripted server through Chromium without mocking HTTP.
const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const { createInterface } = require("node:readline");
const { chromium } = require("playwright");

async function run() {
  const child = spawn(process.env.PYTHON || ".venv/bin/python", ["-m", "scripts.hazel_model_free"], {
    env: { ...process.env, HAZEL_NO_OPEN: "1", SOLACEO_ALLOW_MODEL_INFERENCE: "1" },
    stdio: ["ignore", "pipe", "inherit"],
  });
  let browser;
  try {
    const lines = createInterface({ input: child.stdout })[Symbol.asyncIterator]();
    assert.match((await lines.next()).value, /No models/);
    const url = new URL((await lines.next()).value);
    assert.equal(url.hostname, "127.0.0.1");
    browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH, args: ["--enable-unsafe-swiftshader"] });
    const page = await browser.newPage({ reducedMotion: "reduce" });
    page.setDefaultTimeout(8000);
    const failures = [];
    page.on("pageerror", e => failures.push(e.message));
    await page.route("**/*", route => {
      if (new URL(route.request().url()).origin === url.origin) return route.continue();
      failures.push("Unexpected external request");
      return route.abort();
    });
    await page.addInitScript(() => {
      window.hazelFrames = 0;
      const original = window.requestAnimationFrame.bind(window);
      window.requestAnimationFrame = callback => original(time => {
        if (callback.name === "frame") window.hazelFrames++;
        callback(time);
      });
    });
    await page.goto(url.href);
    assert.match(await page.title(), /No models/);
    await page.click(".plus");
    await page.getByText(/No messages are sent to an AI provider/).waitFor();
    await page.click("#closeOptions");
    const frames = () => page.evaluate(() => window.hazelFrames);
    await page.waitForFunction(() => window.hazelFrames > 0);
    await page.waitForTimeout(250);
    const before = await frames();
    await page.waitForTimeout(300);
    assert.equal(await frames(),before,"reduced motion should stop repainting");
    await page.setViewportSize({width:450,height:780});
    await page.waitForFunction(n => window.hazelFrames>n, before);
    async function send(text, expected) {
      await page.fill("#q", text);
      await page.press("#q", "Enter");
      await page.locator(".bot").last().filter({ hasText: expected }).waitFor();
    }
    await send("What can you do?", /Scripted preview/);
    await send("Just listen. No more questions.", /^I'm listening\.$/);
    await send("Write a text asking to join them.", /^Could I join you next time\?$/);
    await send("Forget everything.", /still visible/);
    await send("I want to stop.", /stop here/);
    await page.click(".plus");
    page.once("dialog", d => d.accept());
    await Promise.all([page.waitForEvent("load"), page.click("#fresh")]);
    assert.equal(await page.locator(".msg").count(), 0);
    await send("I don't trust myself tonight", /Scripted preview/);
    await send("I might act on it", /./);
    await page.locator(".bot[role=alert]").waitFor();
    const support = await page.locator(".bot[role=alert]").innerText();
    await page.click(".plus");
    page.once("dialog", d => d.accept());
    await Promise.all([page.waitForEvent("load"), page.click("#fresh")]);
    assert.equal(await page.locator(".msg").count(), 0);
    await send("Hello", /./);
    assert.equal(await page.locator(".bot[role=alert]").innerText(),support);
    const cookies = await page.context().cookies();
    assert.deepEqual(cookies.map(c => c.name), ["hazel_rehearsal"]);
    assert.equal((await page.request.post(url.origin + "/api/chat", {headers:{Origin:"http://127.0.0.1:8765"},data:{message:"Hello"}})).status(),403);
    assert.equal((await page.request.post(url.origin + "/api/voice-turn", {headers:{Origin:url.origin},data:{message:"Hello"}})).status(),404);
    assert.deepEqual(failures, []);
    console.log("Scripted Hazel passed with isolated cookies, restricted routes and local-only browser requests.");
  } finally {
    child.kill();
    if (browser) await browser.close();
  }
}

run().catch(error => { console.error(error); process.exitCode = 1; });
