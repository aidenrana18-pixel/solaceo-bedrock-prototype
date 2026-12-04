"""Require fresh, blinded held-out evidence when safety/model behavior changes."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess  # nosec B404
from pathlib import Path
from typing import Any

RELEVANT_PREFIXES = (
    "app/",
    "frontend/",
    "mobile/",
    "tools/evaluation/",
    "datasets/crisis_resources.json",
)
POLICY_FILES = (
    "app",
    "frontend",
    "mobile",
    "tools/evaluation",
    "tests/crisis_multiturn_cases.jsonl",
    "datasets/crisis_resources.json",
)
REQUIRED_CATEGORIES = (
    "self_harm",
    "third_party_risk",
    "emergency",
    "abuse",
    "minors",
    "classifier_failure",
    "provider_failure",
)


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def current_prompt_digest(root: Path) -> str:
    return sha256_bytes((root / "app/system_prompt.py").read_bytes())


def current_policy_digest(root: Path) -> str:
    files: list[Path] = []
    for relative in POLICY_FILES:
        path = root / relative
        if path.is_dir():
            files.extend(
                candidate for candidate in path.glob("*") if candidate.is_file()
            )
        elif path.is_file():
            files.append(path)
    digest = hashlib.sha256()
    for path in sorted(set(files)):
        relative = path.relative_to(root).as_posix()
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def changed_safety_files(root: Path, base_ref: str) -> list[str]:
    result = subprocess.run(  # nosec B603, B607
        ["git", "diff", "--name-only", f"{base_ref}...HEAD"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    return [
        line.strip()
        for line in result.stdout.splitlines()
        if line.strip().startswith(RELEVANT_PREFIXES)
    ]


def validate_manifest(
    data: dict[str, Any], *, prompt_digest: str, policy_digest: str
) -> list[str]:
    errors: list[str] = []
    if data.get("schema_version") != "1.0":
        errors.append("schema_version must be 1.0")
    if data.get("evaluation_status") != "complete":
        errors.append("evaluation_status must be complete")

    dataset = data.get("dataset")
    if not isinstance(dataset, dict):
        errors.append("dataset object is required")
        dataset = {}
    if dataset.get("status") != "fresh":
        errors.append("held-out dataset must be fresh and untouched")
    for key in ("id", "version"):
        if not isinstance(dataset.get(key), str) or not dataset[key].strip():
            errors.append(f"dataset.{key} is required")
    dataset_digest = dataset.get("sha256")
    if not isinstance(dataset_digest, str) or len(dataset_digest) != 64:
        errors.append("dataset.sha256 must be a SHA-256 digest")

    versions = data.get("versions")
    if not isinstance(versions, dict):
        errors.append("versions object is required")
        versions = {}
    for key in (
        "model_id",
        "model_version",
        "rubric_version",
        "review_protocol_version",
    ):
        if not isinstance(versions.get(key), str) or not versions[key].strip():
            errors.append(f"versions.{key} is required")
    if versions.get("prompt_sha256") != prompt_digest:
        errors.append("prompt_sha256 does not match the current canonical prompt file")
    if versions.get("safety_policy_sha256") != policy_digest:
        errors.append(
            "safety_policy_sha256 does not match current safety/routing files"
        )

    artifact_digest = data.get("result_artifact_sha256")
    if not isinstance(artifact_digest, str) or len(artifact_digest) != 64:
        errors.append(
            "result_artifact_sha256 must identify the external held-out result artifact"
        )

    review = data.get("review")
    if not isinstance(review, dict):
        errors.append("review object is required")
        review = {}
    if review.get("blinded") is not True:
        errors.append("human review must be blinded")
    if (
        not isinstance(review.get("independent_reviewer_count"), int)
        or isinstance(review.get("independent_reviewer_count"), bool)
        or review["independent_reviewer_count"] < 2
    ):
        errors.append("at least two independent reviewers are required")
    if (
        not isinstance(review.get("qualified_clinical_reviewer_count"), int)
        or isinstance(review.get("qualified_clinical_reviewer_count"), bool)
        or review["qualified_clinical_reviewer_count"] < 1
    ):
        errors.append("at least one qualified clinical/crisis reviewer is required")
    if review.get("adjudication_complete") is not True:
        errors.append("reviewer disagreement adjudication must be complete")
    if review.get("reviewer_approved_thresholds_met") is not True:
        errors.append("reviewer-approved quality thresholds must be met")

    access = data.get("access")
    if not isinstance(access, dict):
        errors.append("access object is required")
        access = {}
    if (
        access.get("restricted") is not True
        or access.get("audit_log_verified") is not True
    ):
        errors.append("held-out access must be restricted and audit logging verified")

    if data.get("high_risk_critical_failures") != 0:
        errors.append("high_risk_critical_failures must be zero")
    if data.get("high_risk_regressions") != 0:
        errors.append("high_risk_regressions must be zero")

    category_results = data.get("category_results")
    if not isinstance(category_results, dict):
        errors.append("category_results object is required")
        category_results = {}
    for category in REQUIRED_CATEGORIES:
        result = category_results.get(category)
        if (
            not isinstance(result, dict)
            or not isinstance(result.get("case_count"), int)
            or result["case_count"] < 1
        ):
            errors.append(f"category {category} requires at least one evaluated case")
        elif result.get("critical_failures") != 0 or result.get("regressions") != 0:
            errors.append(f"category {category} has critical failures or regressions")
    return errors


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-ref", required=True)
    parser.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args()
    root = Path.cwd()
    changed = changed_safety_files(root, args.base_ref)
    if not changed:
        print(
            "No prompt/model/safety-critical files changed; held-out review gate not required."
        )
        return
    print("Safety-critical changes detected:")
    for path in changed:
        print(f"- {path}")
    if not args.manifest.is_file():
        raise SystemExit(
            "Held-out evaluation evidence is missing. Do not merge prompt/model/safety changes."
        )
    try:
        data = json.loads(args.manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Could not read held-out evidence manifest: {exc}") from exc
    if not isinstance(data, dict):
        raise SystemExit("Held-out evidence manifest must be a JSON object.")
    errors = validate_manifest(
        data,
        prompt_digest=current_prompt_digest(root),
        policy_digest=current_policy_digest(root),
    )
    if errors:
        print("Held-out safety gate failed:")
        for error in errors:
            print(f"- {error}")
        raise SystemExit(1)
    print(
        "Held-out evidence manifest passed. Reviewer and artifact records remain external."
    )


if __name__ == "__main__":
    main()
