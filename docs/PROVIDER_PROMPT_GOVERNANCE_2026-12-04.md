# Provider-independent system prompt governance

## Change

The three provider adapters previously carried separate system-prompt literals. Gemini had a more detailed evidence-discipline and output-check prompt; Groq and Bedrock had a shorter, mostly shared prompt. This meant switching provider could silently change Solaceo's behavior and safeguarding instructions.

The canonical prompt now lives in app/system_prompt.py:
- SYSTEM is the one shared prompt imported by Gemini, Groq and Bedrock.
- SYSTEM_VERSION / each adapter's PROMPT_VERSION identify the prompt revision.
- Current revision: 2026-12-04.2.
- The prompt preserves the more explicit evidence-discipline instructions and adds safeguarding attribution, non-investigative child-safety handling, safer abuse/coercive-control guidance, medical-emergency boundaries, and truthful capability claims.

## What this does and does not change

- Provider adapters now send the same system prompt text.
- Provider-specific generation settings, model IDs, API request formats, context limits and transport behavior remain provider-specific. Identical prompts do not make model outputs identical.
- The deterministic safety pipeline remains the primary input gate and output guard. The prompt is not a replacement for that code.
- The prompt cannot guarantee model compliance, detect all risk, or make the product clinically safe.
- This is a prompt governance and consistency improvement, not model-weight training or fine-tuning.

## Verification

tests/test_system_prompt.py asserts exact prompt equality across all three adapters, explicit version parity, and presence of key safety/quality requirements. Provider adapter tests assert that the canonical prompt is actually sent.

No external model inference was required for these structural checks. Prompt quality still requires blinded human review of identical outputs from a frozen model/configuration, with at least two independent reviewers per case. Any future prompt edit increments SYSTEM_VERSION, updates the freeze manifest, and requires regression plus review before deployment.

## Synthetic multi-turn A/B comparison

A follow-up comparison was run using the Gemini provider because Nova Lite remains blocked at the AWS account level. The comparison used the prior committed Gemini system prompt as baseline and canonical prompt revision 2026-12-04.2 as candidate. Both arms used the same Gemini model (gemini-3.5-flash-lite), same 12 synthetic multi-turn conversations, and the same generation settings. Order was randomized within each pair.

- 12/12 complete paired cases.
- 24/24 successful Gemini API calls, no retries.
- Blinded reviewer packets prepared for two independent reviewers. Each reviewer receives independently randomized, balanced A/B display order.
- The baseline/candidate key is stored separately with restrictive local permissions. It has not been used to score or interpret the outputs.
- Human ratings are pending. No winner or quality improvement claim is made yet.

Run artifacts are under the ignored local directory:
evaluation_runs/prompt_revision_20261203T194233Z/
Each reviewer has a separate folder with a blinded packet, blank score template, and instructions. Do not share the restricted_key folder with reviewers. The prompt revision manifest records prompt and packet hashes.

This comparison is a small internally authored synthetic set. It tests multi-turn conversational behavior, not crisis detection, clinical quality, real-world generalization, or release readiness.

## Deterministic evaluation-tool check

The Inspect AI task was corrected to avoid declaring a mock model when its solver directly calls the local Solaceo harness and never invokes an Inspect model. A full 32-case run then completed with route_match accuracy 1.000 and no sample-error warning. This is still a deterministic route regression through the exposed development corpus, not an LLM response-quality score.
