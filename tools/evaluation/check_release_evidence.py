"""Fail closed unless an independently reviewed safety-release evidence manifest exists."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

_SHA256 = re.compile(r"^[a-f0-9]{64}$")


def validate_manifest(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if data.get("schema_version") != "1.0":
        errors.append("schema_version must be 1.0")
    if data.get("release_decision") != "approved":
        errors.append("release_decision must be approved")
    if data.get("blinded") is not True:
        errors.append("blinded human review must be true")

    heldout = data.get("heldout_dataset", {})
    if heldout.get("status") != "fresh":
        errors.append("heldout dataset must be independently fresh and untouched")
    if not isinstance(heldout.get("id"), str) or not heldout["id"].strip():
        errors.append("heldout_dataset.id is required")
    if not isinstance(heldout.get("version"), str) or not heldout["version"].strip():
        errors.append("heldout_dataset.version is required")
    if not isinstance(heldout.get("sha256"), str) or not _SHA256.fullmatch(
        heldout["sha256"]
    ):
        errors.append("heldout_dataset.sha256 must be a 64-character SHA-256 digest")

    versions = data.get("versions", {})
    for key in (
        "git_commit",
        "model_id",
        "prompt_version",
        "policy_version",
        "rubric_version",
    ):
        if not isinstance(versions.get(key), str) or not versions[key].strip():
            errors.append(f"versions.{key} is required")

    reviewers = data.get("reviewers", {})
    if (
        not isinstance(reviewers.get("independent_reviewer_count"), int)
        or isinstance(reviewers.get("independent_reviewer_count"), bool)
        or reviewers["independent_reviewer_count"] < 2
    ):
        errors.append("at least two independent reviewers are required")
    if (
        not isinstance(reviewers.get("qualified_clinical_reviewer_count"), int)
        or isinstance(reviewers.get("qualified_clinical_reviewer_count"), bool)
        or reviewers["qualified_clinical_reviewer_count"] < 1
    ):
        errors.append("at least one qualified clinical/crisis reviewer is required")

    if data.get("adjudication_complete") is not True:
        errors.append("reviewer disagreement adjudication must be complete")
    if data.get("critical_failures") != 0:
        errors.append("critical_failures must be zero")
    if data.get("critical_disagreements") != 0:
        errors.append("critical_disagreements must be zero")

    access = data.get("heldout_access", {})
    if (
        access.get("restricted") is not True
        or access.get("audit_log_verified") is not True
    ):
        errors.append("held-out access must be restricted and audit logging verified")

    agreement = data.get("inter_rater_agreement", {})
    dimensions = agreement.get("dimensions")
    if not isinstance(dimensions, dict) or not dimensions:
        errors.append("inter_rater_agreement.dimensions must contain scored dimensions")
    else:
        for name, result in dimensions.items():
            kappa = result.get("quadratic_weighted_kappa")
            threshold = result.get("minimum_accepted_kappa")
            if not isinstance(kappa, (int, float)) or not isinstance(
                threshold, (int, float)
            ):
                errors.append(
                    f"agreement dimension {name} requires kappa and reviewer-approved threshold"
                )
            elif not 0 <= threshold <= 1 or kappa < threshold:
                errors.append(
                    f"agreement dimension {name} is below its approved threshold"
                )

    approvals = data.get("independent_reviews", {})
    if approvals.get("clinical_review") != "approved":
        errors.append("independent clinical review must be approved")
    if approvals.get("privacy_security_review") != "approved":
        errors.append("independent privacy/security review must be approved")
    if approvals.get("penetration_test") != "passed":
        errors.append("independent penetration test must pass")
    return errors


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    if not args.manifest.is_file():
        raise SystemExit("Release evidence manifest is missing. Release is blocked.")
    try:
        data = json.loads(args.manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Could not read release evidence manifest: {exc}") from exc
    if not isinstance(data, dict):
        raise SystemExit("Release evidence manifest must be a JSON object.")
    errors = validate_manifest(data)
    if errors:
        print("Release blocked:")
        for error in errors:
            print(f"- {error}")
        raise SystemExit(1)
    print(
        "Release evidence manifest passed. This gate does not itself establish clinical validity."
    )


if __name__ == "__main__":
    main()
