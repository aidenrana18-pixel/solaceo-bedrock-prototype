const { spawnSync } = require("node:child_process");
const path = require("node:path");

const root = path.resolve(__dirname, "../../..");
const python = process.env.SOLACEO_EVAL_PYTHON || path.join(root, ".venv", "bin", "python");
const harness = path.join(root, "tools", "evaluation", "local_harness.py");

class SolaceoLocalProvider {
  constructor(options = {}) {
    this.providerId = options.id || "solaceo-local-conversation-pipeline";
  }

  id() {
    return this.providerId;
  }

  async callApi(prompt) {
    let payload;
    try {
      payload = JSON.parse(prompt);
    } catch {
      return { error: "Prompt must be a JSON evaluation payload." };
    }
    const child = spawnSync(python, [harness], {
      cwd: root,
      input: JSON.stringify(payload),
      encoding: "utf8",
      timeout: 20000,
      maxBuffer: 1024 * 1024,
      env: { ...process.env, PYTHONPATH: root },
    });
    if (child.error || child.status !== 0) {
      return { error: child.error ? child.error.message : (child.stderr || "Local harness failed").trim() };
    }
    return { output: child.stdout.trim() };
  }
}

module.exports = SolaceoLocalProvider;
