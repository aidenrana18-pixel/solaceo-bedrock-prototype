# Solaceo Candidate Freeze Manifest

**Status: CANDIDATE FREEZE NOT APPROVED**

Created 2026-12-04 for the Downloads main project. This records a reproducible local file inventory, not a signed release freeze.

## Scope
English-only research prototype. Hashes cover application source, safety and context rules, provider adapters and prompts, frontend/mobile source, dependency manifests, relevant tests, evaluation cases, and review/governance specifications.

## Provider and prompt inventory
- Gemini: selectable through `app.provider`; prompt in `app/gemini.py`.
- Groq: selectable through `app.provider`; prompt in `app/groq.py`.
- Amazon Bedrock: adapter and prompt exist in `app/bedrock.py`, but it is not included in `app.provider.SUPPORTED_PROVIDERS`.
- Groq and Bedrock SYSTEM strings are byte-identical at this checkpoint; Gemini is materially longer. Exact prompt hashes and selector status are recorded in the JSON manifest. Provider/prompt parity remains unresolved.

## Non-secret runtime settings
```json
{
  "AWS_REGION": "ap-southeast-2 (adapter default)",
  "BEDROCK_MODEL_ID": "amazon.nova-lite-v1:0 (adapter default; not selectable via app.provider)",
  "GEMINI_MODEL_ID": "gemini-3.5-flash-lite",
  "GROQ_MODEL_ID": "openai/gpt-oss-20b (code default)",
  "SOLACEO_ALLOW_VOICE_INFERENCE": "1",
  "SOLACEO_PROVIDER": "gemini (code default)",
  "credential_values_recorded": false,
  "credential_presence": {
    "GEMINI_API_KEY": false,
    "GROQ_API_KEY": false,
    "AWS_ACCESS_KEY_ID": false,
    "AWS_SECRET_ACCESS_KEY": false
  }
}
```

Credential values are excluded. Only credential-presence booleans are recorded. `.env` is neither copied nor hashed. The local non-secret configuration has voice inference enabled (`SOLACEO_ALLOW_VOICE_INFERENCE=1`), but no provider credential was detected. Do not run inference until the setting, provider quota/billing and data-handling approval are checked.

## Evaluation integrity
- The 48-case English holdout candidate is hashed by its reviewer-facing `cases.jsonl` only.
- The restricted answer key is excluded and was not inspected during this freeze operation.
- The holdout has not been run against the router.
- No live provider inference or human review was performed.

## Git and reproducibility
- Git commit: `unavailable: project is not a Git repository`.
- Git status: not a git repository.
- Exact file hashes, sizes and relative paths are in the adjacent JSON manifest.

## Approval gates before calling this frozen
1. Create a version-controlled source revision and confirm no unreviewed changes.
2. Approve one provider/model configuration and resolve prompt parity or explicitly define separate provider-specific evaluation tracks.
3. Record exact provider model identifiers, API versions, generation parameters and runtime feature flags for each run.
4. Obtain independent qualified review of provisional holdout labels and rationales, then seal an approved answer key separately.
5. Obtain privacy/security approval and explicit authorization before any external inference or reviewer data sharing.
6. Recompute hashes after approval and sign the resulting manifest.

## Limitations
- Local hashes do not pin remote model behavior or provider-side version changes.
- Environment-variable overrides can change runtime behavior; secrets are intentionally not recorded.
- This manifest does not establish clinical safety, safeguarding adequacy, model quality, or release readiness.
- The Antigravity handoff folder was not modified.


## Local source-control anchor

The authoritative Downloads project is initialized as a local Git repository. The pre-evaluation baseline is tagged `pre-evaluation-baseline-2026-12-04`. No remote is configured and nothing was pushed. This tag anchors the source baseline only; provider-specific evaluation freeze and inference remain unapproved.
