#!/usr/bin/env python3
"""Validate a skill folder against the current open-standard metadata surface."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import yaml

ALLOWED_PROPERTIES = {
    "argument-hint",
    "compatibility",
    "description",
    "disable-model-invocation",
    "license",
    "metadata",
    "name",
    "user-invocable",
}

NAME_PATTERN = re.compile(r"^[a-z0-9-]+$")


def _read_frontmatter(content: str) -> dict[str, Any] | str:
    if not content.startswith("---"):
        return "No YAML frontmatter found"

    match = re.match(r"^---\n(.*?)\n---", content, re.DOTALL)
    if not match:
        return "Invalid frontmatter format"

    try:
        frontmatter = yaml.safe_load(match.group(1))
    except yaml.YAMLError as exc:
        return f"Invalid YAML in frontmatter: {exc}"

    if not isinstance(frontmatter, dict):
        return "Frontmatter must be a YAML dictionary"

    return frontmatter


def _validate_name(name: Any, expected_name: str) -> str | None:
    if not isinstance(name, str):
        return f"Name must be a string, got {type(name).__name__}"

    value = name.strip()
    if not value:
        return "Name cannot be empty"
    if len(value) > 64:
        return f"Name is too long ({len(value)} characters). Maximum is 64 characters."
    if not NAME_PATTERN.match(value):
        return f"Name '{value}' should be kebab-case (lowercase letters, digits, and hyphens only)"
    if value.startswith("-") or value.endswith("-") or "--" in value:
        return f"Name '{value}' cannot start/end with hyphen or contain consecutive hyphens"
    if value != expected_name:
        return f"Name '{value}' must match the parent directory name '{expected_name}'"
    return None


def _validate_description(description: Any) -> str | None:
    if not isinstance(description, str):
        return f"Description must be a string, got {type(description).__name__}"

    value = description.strip()
    if not value:
        return "Description cannot be empty"
    if "<" in value or ">" in value:
        return "Description cannot contain angle brackets (< or >)"
    if len(value) > 1024:
        return f"Description is too long ({len(value)} characters). Maximum is 1024 characters."
    return None


def _validate_optional_string(value: Any, field_name: str, max_length: int | None = None) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        return f"{field_name} must be a string, got {type(value).__name__}"
    if max_length is not None and len(value) > max_length:
        return f"{field_name} is too long ({len(value)} characters). Maximum is {max_length} characters."
    return None


def _validate_optional_bool(value: Any, field_name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, bool):
        return f"{field_name} must be a boolean, got {type(value).__name__}"
    return None


def _validate_compatibility(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return None
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return None
    if isinstance(value, dict) and all(isinstance(key, str) for key in value):
        return None
    return "compatibility must be a string, list of strings, or mapping"


def _validate_metadata(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        return f"metadata must be a mapping, got {type(value).__name__}"
    if not all(isinstance(key, str) for key in value):
        return "metadata keys must all be strings"
    return None


def validate_skill(skill_path: str | Path) -> tuple[bool, str]:
    """Validate a skill directory and return (is_valid, message)."""
    skill_path = Path(skill_path)
    skill_md = skill_path / "SKILL.md"
    if not skill_md.exists():
        return False, "SKILL.md not found"

    frontmatter = _read_frontmatter(skill_md.read_text(encoding="utf-8"))
    if isinstance(frontmatter, str):
        return False, frontmatter

    unexpected_keys = set(frontmatter) - ALLOWED_PROPERTIES
    if unexpected_keys:
        allowed = ", ".join(sorted(ALLOWED_PROPERTIES))
        found = ", ".join(sorted(unexpected_keys))
        return False, f"Unexpected key(s) in SKILL.md frontmatter: {found}. Allowed properties are: {allowed}"

    if "name" not in frontmatter:
        return False, "Missing 'name' in frontmatter"
    if "description" not in frontmatter:
        return False, "Missing 'description' in frontmatter"

    expected_name = skill_path.resolve().name
    for validation in (
        _validate_name(frontmatter.get("name"), expected_name),
        _validate_description(frontmatter.get("description")),
        _validate_optional_string(frontmatter.get("license"), "license"),
        _validate_optional_string(frontmatter.get("argument-hint"), "argument-hint"),
        _validate_optional_bool(frontmatter.get("disable-model-invocation"), "disable-model-invocation"),
        _validate_optional_bool(frontmatter.get("user-invocable"), "user-invocable"),
        _validate_compatibility(frontmatter.get("compatibility")),
        _validate_metadata(frontmatter.get("metadata")),
    ):
        if validation:
            return False, validation

    return True, "Skill is valid!"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python quick_validate.py <skill_directory>")
        sys.exit(1)

    valid, message = validate_skill(sys.argv[1])
    print(message)
    sys.exit(0 if valid else 1)