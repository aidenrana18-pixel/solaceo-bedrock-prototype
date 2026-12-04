(function (root) {
  function createCloudClient(options = {}) {
    const fetcher = options.fetch || root.fetch.bind(root);
    const cryptoApi = options.crypto || root.crypto;
    let apiUrl = "";
    let accessToken = "";
    let sessionId = createSessionId();
    let bundle = null;
    let stale = false;

    function createSessionId() {
      if (!cryptoApi || typeof cryptoApi.getRandomValues !== "function") {
        throw new Error("Secure random session IDs are unavailable in this browser.");
      }
      const bytes = new Uint8Array(32);
      cryptoApi.getRandomValues(bytes);
      return Array.from(bytes, value => value.toString(16).padStart(2, "0")).join("");
    }

    function configure(url, token) {
      const cleanUrl = String(url || "").trim().replace(/\/+$/, "");
      const cleanToken = String(token || "").trim();
      if (!/^https:\/\//i.test(cleanUrl) || !cleanUrl.endsWith("/chat")) {
        throw new Error("Enter the full HTTPS Chat API URL ending in /chat.");
      }
      if (cleanToken.split(".").length !== 3) {
        throw new Error("Enter a current OIDC JWT access token. It is held in memory only.");
      }
      apiUrl = cleanUrl;
      accessToken = cleanToken;
      reset();
    }

    function disconnect() {
      apiUrl = "";
      accessToken = "";
      reset();
    }

    function isConnected() {
      return Boolean(apiUrl && accessToken);
    }

    function reset() {
      sessionId = createSessionId();
      bundle = null;
      stale = false;
      return sessionId;
    }

    async function send(message, locale = null) {
      if (!isConnected()) {
        throw new Error("Configure the cloud API URL and a current OIDC access token in Privacy & boundaries first.");
      }
      if (stale) {
        throw new Error("This cloud conversation is out of date. Select New conversation before continuing.");
      }
      const payload = { message, session_id: sessionId, locale, adult_confirmed: true };
      if (bundle) {
        payload.history = bundle.history;
        payload.history_version = bundle.history_version;
        payload.safety_category = bundle.safety_category;
        payload.history_signature = bundle.history_signature;
      }
      const response = await fetcher(apiUrl, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: "Bearer " + accessToken,
        },
        cache: "no-store",
        body: JSON.stringify(payload),
      });
      const data = await response.json().catch(() => ({}));
      if (response.status === 409) {
        stale = true;
        throw new Error("This cloud conversation is already being processed or is out of date. Select New conversation before continuing.");
      }
      if (response.status === 401 || response.status === 403) {
        throw new Error("Cloud sign-in expired or was rejected. Paste a fresh OIDC access token in Privacy & boundaries.");
      }
      if (!response.ok) throw new Error(data.error || "Cloud Solaceo API unavailable.");
      if (
        data.session_id !== sessionId ||
        !Array.isArray(data.history) ||
        !Number.isInteger(data.history_version) ||
        typeof data.history_signature !== "string" ||
        typeof data.reply !== "string"
      ) {
        throw new Error("Cloud API returned an invalid signed-session response. This turn was not continued.");
      }
      bundle = {
        history: data.history,
        history_version: data.history_version,
        safety_category: typeof data.safety_category === "string" ? data.safety_category : null,
        history_signature: data.history_signature,
      };
      return {
        reply: data.reply,
        safety_state: bundle.safety_category ? "active" : "clear",
      };
    }

    return { configure, disconnect, isConnected, reset, send };
  }

  const api = { createCloudClient };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.SolaceoCloudClient = api;
})(typeof window !== "undefined" ? window : globalThis);
