"""Strict validation for Security Extension manifests (metadata only)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from jsonschema import Draft202012Validator, FormatChecker


DEFAULT_SCHEMA = Path(__file__).resolve().parents[2] / "schemas" / "security-extension-manifest-v1.json"


def validate_manifest(manifest: Mapping[str, Any], schema_path: str | Path | None = None) -> None:
    """Raise ValueError with a concise reason when a manifest violates its schema.

    This validates metadata only. It does not verify artifacts, publisher signatures,
    grant capabilities, or enforce runtime sandboxing.
    """
    schema_file = Path(schema_path) if schema_path is not None else DEFAULT_SCHEMA
    try:
        schema = json.loads(schema_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("manifest_schema_unavailable_or_invalid") from exc
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(manifest), key=lambda err: (list(err.path), err.message))
    if errors:
        first = errors[0]
        field_path = ".".join(str(part) for part in first.path) or "<root>"
        raise ValueError(f"manifest_invalid:{field_path}:{first.message}")
