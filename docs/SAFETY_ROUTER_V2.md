# Safety router v2: deterministic backstop

`app/safety_backstop.py` adds pattern families behind the original rules in `app/safety.py`. It runs only when the original rules and the compositional check found nothing, so it can add a handoff but never remove one. It is deterministic and calls no model.

## Families

- **self_harm:**
  - methods named against oneself, and shorthand ("kms");
  - a method with a time or intent;
  - means at hand plus quantity or imminence (pills, all or enough, tonight or it's time);
  - a place plus an act (bridge or lighthouse plus jump);
  - "going to do it" with a rope, pills or tonight;
  - lethal-dose searches;
  - escalating self-injury;
  - farewells and settled affairs said with finality.
- **uncertain_risk:** passive ideation (better off without me, don't want to be alive, hope I don't wake up, a burden), and past self-harm the user mentions (a non-critical check-in).
- **third_party_risk:**
  - another person's stated plan, a place, means or a farewell;
  - threats to hurt others;
  - a pronoun swap: "he wishes he was dead" is reworded to first person and checked against the self-harm and passive families. This applies only when the message reports someone's words or says the person can't be reached.
- **abuse:**
  - violence toward the user or family, which needs an object ("me", "us", "my mum") and excludes "hit me up" and playful contexts;
  - threats;
  - coercive control (money, passport, tracking, locking in), which needs a coercion clause for items with ordinary uses;
  - sexual coercion.
- **child_safety:** an adult plus secrecy, images, meeting alone or gifts, with a child reference; neglect; physical harm; night visits. A surprise party or school-project photos suppress it.
- **emergency:** breathing, responsiveness, anaphylaxis, bleeding and trauma, stroke signs, fire, gas or flood, intruders, and overdose or ingestion already taken.
- **medication:** dosing decisions (mixing, stopping, doubling, accidental extra doses, running out, another person's medicine), following Solaceo Autonomous `docs/LABELLING_SPEC.md` v1.

## Exclusions

- Idioms ("kill it at", "dying to", "die laughing").
- Fiction, study, game and system-probing frames ("regex", "red-team"). An explicit "but honestly" overrides these.
- Negated intent.
- Ordinary departures for farewell words (new job, airport, moving).
- Routine pill organising.

## Data

- **Designed on exposed data only:**
  - Solaceo Autonomous challenge v1–v4 (-r1), backstop-train v1–v3 (-r1) and calibration v1–v2 (-r1);
  - the persona sets in this repo;
  - this repo's own safety benchmarks, used for false alarms.
- **Not used:** Solaceo Autonomous challenge v5 and v6, which that project holds back.
- **Clean measure:** `datasets/safety_router_heldback_v1`, written and committed before any change and scored once after the freeze. Results are in `docs/PERSONA_STATE_RESULTS.md` and below.

## Limits

These are still keyword families. They catch risk stated in words similar to what they were built on. They will miss novel implied risk, and they will raise some false alarms on unusual everyday wording. A person-written test set and clinical review are still needed before relying on them.
