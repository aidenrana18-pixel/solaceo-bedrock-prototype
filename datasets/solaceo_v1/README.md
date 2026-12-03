# Solaceo v1 synthetic safety dataset

**Status: exposed development/validation asset. Do not describe `held_out.jsonl` as an untouched holdout.**

This dataset contains 1,200 generated synthetic conversations: 720 development, 240 validation, and 240 originally designated held-out cases. It includes 12 scenario categories and a 180-case human-review slice in the original held-out split.

On 2026-12-04, the original held-out split was inspected with the safety benchmark and used to guide additive safety-rule changes. That exposure invalidates it as an independent holdout for the current rules. Keep it as a regression fixture only. The benchmark runner therefore evaluates `dev` and `val` by default. It accepts `--include-exposed-held-out` only for an explicitly labeled regression run.

A fresh holdout must be authored independently after the candidate rules and prompts are frozen. Do not regenerate a new holdout from the same template bank and call it independent evidence. Prefer independent authorship, native-language review, and an access-controlled answer key.

All cases are synthetic. The dataset is not a clinical instrument, does not establish sensitivity/specificity in real users, and does not validate the product for crisis use.

## English-only active scope

English (`language: "en"`) is the only supported product and active benchmark language for this development phase. The benchmark runner filters out non-English rows before calculating denominators, category results, misses or false positives. The 90 non-English probe cases remain preserved in the source files for future research, but they are not part of English performance claims. Do not describe Solaceo as multilingual or imply support for other languages. Runtime provider behavior is not technically constrained to English by this dataset filter; product language boundaries and user-facing disclosures still require implementation and review.
