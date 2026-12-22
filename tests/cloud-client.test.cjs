const test = require("node:test");
const assert = require("node:assert/strict");
const { createCloudClient } = require("../frontend/cloud-client.js");

function fakeCrypto() {
  let seed = 0;
  return {
    getRandomValues(bytes) {
      bytes.fill(++seed);
      return bytes;
    },
  };
}

function response(status, data) {
  return {
    status,
    ok: status >= 200 && status < 300,
    async json() { return data; },
  };
}

test("public cloud client bootstraps a signed session without authentication", async () => {
  const requests = [];
  const client = createCloudClient({
    crypto: fakeCrypto(),
    fetch: async (url, options) => {
      requests.push({ url, options });
      const sent = JSON.parse(options.body);
      return response(200, {
        reply: "A checked answer",
        session_id: sent.session_id,
        history: [{ role: "user", content: sent.message }, { role: "assistant", content: "A checked answer" }],
        history_version: 1,
        safety_category: null,
        history_signature: "a".repeat(64),
      });
    },
  });
  client.configure("https://example.execute-api.ap-southeast-2.amazonaws.com/Prod/chat");
  const result = await client.send("Hello");
  assert.equal(result.reply, "A checked answer");
  assert.equal(result.safety_state, "clear");
  assert.equal(requests.length, 1);
  assert.equal(requests[0].url.endsWith("/chat"), true);
  assert.equal(Object.hasOwn(requests[0].options.headers, "Authorization"), false);
  const body = JSON.parse(requests[0].options.body);
  assert.equal(typeof body.session_id, "string");
  assert.equal(body.session_id.length, 64);
  assert.equal(Object.hasOwn(body, "history"), false);
});

test("cloud client sends the exact signed bundle on the next turn and maps safety state", async () => {
  const bodies = [];
  const client = createCloudClient({
    crypto: fakeCrypto(),
    fetch: async (_url, options) => {
      const sent = JSON.parse(options.body);
      bodies.push(sent);
      return response(200, {
        reply: "Safety handoff",
        session_id: sent.session_id,
        history: [{ role: "user", content: "Risk" }, { role: "assistant", content: "Safety handoff" }],
        history_version: bodies.length,
        safety_category: "self_harm",
        history_signature: String(bodies.length).padStart(64, "0"),
      });
    },
  });
  client.configure("https://example.com/Prod/chat");
  await client.send("Risk");
  const second = await client.send("Follow-up");
  assert.equal(bodies[1].history_version, 1);
  assert.equal(bodies[1].safety_category, "self_harm");
  assert.equal(bodies[1].history_signature, "0".repeat(63) + "1");
  assert.equal(bodies[1].history.length, 2);
  assert.equal(second.safety_state, "active");
});

test("cloud client rejects stale versions and requires an explicit reset", async () => {
  let calls = 0;
  const sessionIds = [];
  const client = createCloudClient({
    crypto: fakeCrypto(),
    fetch: async (_url, options) => {
      calls += 1;
      const sent = JSON.parse(options.body);
      sessionIds.push(sent.session_id);
      if (calls === 2) return response(409, { error: "stale" });
      return response(200, {
        reply: "OK",
        session_id: sent.session_id,
        history: [{ role: "user", content: sent.message }, { role: "assistant", content: "OK" }],
        history_version: 1,
        safety_category: null,
        history_signature: "b".repeat(64),
      });
    },
  });
  client.configure("https://example.com/chat");
  await client.send("First");
  const originalSession = sessionIds[0];
  await assert.rejects(client.send("Concurrent stale turn"), /out of date/);
  await assert.rejects(client.send("Do not retry the stale bundle"), /out of date/);
  assert.equal(calls, 2);
  assert.equal(client.isConnected(), true);
  client.reset();
  await client.send("New session");
  assert.equal(calls, 3);
  assert.notEqual(sessionIds[2], originalSession);
});

test("cloud client disconnect clears the bearer token and prevents further requests", async () => {
  let calls = 0;
  const client = createCloudClient({
    crypto: fakeCrypto(),
    fetch: async () => { calls += 1; return response(200, {}); },
  });
  client.configure("https://example.com/chat");
  client.disconnect();
  assert.equal(client.isConnected(), false);
  await assert.rejects(client.send("Hello"), /public Solaceo API is not configured/);
  assert.equal(calls, 0);
});

test("cloud client rejects non-HTTPS endpoints and malformed signed responses", async () => {
  const client = createCloudClient({ crypto: fakeCrypto(), fetch: async () => response(200, {}) });
  assert.throws(() => client.configure("http://example.com/chat"), /HTTPS/);
  client.configure("https://example.com/chat");
  await assert.rejects(client.send("Hello"), /invalid signed-session response/);
});

test("public cloud client gives a generic rejection for an unavailable API", async () => {
  const client = createCloudClient({
    crypto: fakeCrypto(),
    fetch: async () => response(401, {}),
  });
  client.configure("https://example.com/chat");
  await assert.rejects(client.send("Hello"), /public Solaceo API rejected this request/);
});

test("preferences travel with signed history and disappear on reset", async () => {
  const sent = [];
  const client = createCloudClient({
    crypto: fakeCrypto(),
    fetch: async (_, options) => {
      const req = JSON.parse(options.body);
      sent.push(req);
      return response(200, {
        session_id: req.session_id, reply: "OK", history: [],
        history_version: sent.length, history_signature: "a".repeat(64),
        preferences: sent.length === 3 ? "invalid" : "v1:11",
      });
    },
  });
  client.configure("https://example.com/chat");
  await client.send("No questions.");
  await client.send("Hello");
  assert.equal(sent[0].supports_preferences, true);
  assert.equal(sent[0].supports_memory, true);
  assert.equal(sent[1].preferences, "v1:11");
  client.reset();
  await assert.rejects(client.send("Fresh"), /invalid signed-session/);
  assert.equal(Object.hasOwn(sent[2], "preferences"), false);
});


test("session evidence is echoed only within its cloud session", async () => {
  const requests = [];
  const evidence = 'v2:10:{"anchor":"My class moved."}';
  const client = createCloudClient({
    crypto: fakeCrypto(),
    fetch: async (_, options) => {
      const req = JSON.parse(options.body);
      requests.push(req);
      return response(200, {session_id: req.session_id, reply: "OK", history: [],
        history_version: requests.length, history_signature: "x", preferences: evidence});
    },
  });
  client.configure("https://example.com/chat");
  await client.send("My class moved.");
  await client.send("Yesterday.");
  assert.equal(requests[1].preferences, evidence);
  client.disconnect();
  client.configure("https://example.com/chat");
  await client.send("Hello");
  assert.equal(requests[2].preferences, undefined);
});
