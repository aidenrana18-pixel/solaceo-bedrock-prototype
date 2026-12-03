# Solaceo language scope — English-only development phase

**Status:** Active product-development scope. This is a scope boundary, not evidence of language safety or clinical validation.

## Supported language

English is the sole supported language for the current prototype evaluation phase. This includes typed conversations, user-confirmed voice transcripts, safety routing, generated responses and human review. Use English for all test prompts, reviewer instructions and quality reports.

## Out of scope

- Other languages and translation
- Mixed-language or code-switched conversations
- Claims of equivalent safety across dialects, accents or regional varieties not separately evaluated

## Handling language outside scope

Do not claim that the model reliably supports a non-English input just because the underlying provider may answer it. The current benchmark filter does not enforce a runtime language restriction. Before enabling real user conversations, implement and test a clear product behavior for unsupported-language input, including voice transcription, and obtain policy review. Do not silently translate safety-critical disclosures.

## English evaluation requirements

- Include natural paraphrases, indirect expressions, slang, misspellings, punctuation variation, quoted content, negation, historical disclosure, third-party risk, multi-turn context and prompt injection.
- Separate ordinary distress from immediate danger and ambiguous risk.
- Measure critical route mismatches (including wrong-category routes) and false positives separately by scenario category.
- Use a fresh independently authored holdout after candidate rules and prompts are frozen. The exposed v1 held-out split remains regression-only.
- Score identical real model outputs through blinded independent human review. Synthetic fixture matches are not evidence of real-world sensitivity, specificity or quality.

## Reporting language

Say: “English-only development evaluation on synthetic fixtures.”

Do not say: “English is safe,” “clinically validated,” “crisis-safe,” or “validated for mental-health use” based on current tests.
