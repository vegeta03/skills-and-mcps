#!/usr/bin/env python3
"""Package a skill folder as a portable archive.

This script exports a skill as a plain archive for sharing or backup. The default
output is `.zip`, which is widely understood across tools and operating systems.
An optional `.skill` suffix is still available for compatibility with workflows
that expect it, but it should be treated as a repo-local convention rather than
the universal Agent Skills distribution format.
"""

from __future__ import annotations

import argparse
import fnmatch
import sys
import zipfile
from pathlib import Path

if __package__ in (None, ""):
    sys.path.append(str(Path(__file__).resolve().parent.parent))
    from scripts.quick_validate import validate_skill
else:
    from scripts.quick_validate import validate_skill

# Patterns to exclude when packaging skills.
EXCLUDE_DIRS = {"__pycache__", "node_modules"}
EXCLUDE_GLOBS = {"*.pyc"}
EXCLUDE_FILES = {".DS_Store"}
# Directories excluded only at the skill root (not when nested deeper).
ROOT_EXCLUDE_DIRS = {"evals"}


def should_exclude(rel_path: Path) -> bool:
    """Check if a path should be excluded from packaging."""
    parts = rel_path.parts
    if any(part in EXCLUDE_DIRS for part in parts):
        return True
    # rel_path is relative to skill_path.parent, so parts[0] is the skill
    # folder name and parts[1] (if present) is the first subdir.
    if len(parts) > 1 and parts[1] in ROOT_EXCLUDE_DIRS:
        return True
    name = rel_path.name
    if name in EXCLUDE_FILES:
        return True
    return any(fnmatch.fnmatch(name, pat) for pat in EXCLUDE_GLOBS)


def package_skill(
    skill_path: str | Path,
    output_dir: str | Path | None = None,
    archive_format: str = "zip",
) -> Path | None:
    """
    Package a skill folder into a .skill file.

    Args:
        skill_path: Path to the skill folder
        output_dir: Optional output directory for the archive (defaults to current directory)
        archive_format: `zip` for a standard archive or `skill` for compatibility

    Returns:
        Path to the created archive, or None if error
    """
    skill_path = Path(skill_path).resolve()

    # Validate skill folder exists
    if not skill_path.exists():
        print(f"❌ Error: Skill folder not found: {skill_path}")
        return None

    if not skill_path.is_dir():
        print(f"❌ Error: Path is not a directory: {skill_path}")
        return None

    # Validate SKILL.md exists
    skill_md = skill_path / "SKILL.md"
    if not skill_md.exists():
        print(f"❌ Error: SKILL.md not found in {skill_path}")
        return None

    # Run validation before packaging
    print("🔍 Validating skill...")
    valid, message = validate_skill(skill_path)
    if not valid:
        print(f"❌ Validation failed: {message}")
        print("   Please fix the validation errors before packaging.")
        return None
    print(f"✅ {message}\n")

    # Determine output location
    skill_name = skill_path.name
    if output_dir:
        output_path = Path(output_dir).resolve()
        output_path.mkdir(parents=True, exist_ok=True)
    else:
        output_path = Path.cwd()

    suffix = ".zip" if archive_format == "zip" else ".skill"
    skill_filename = output_path / f"{skill_name}{suffix}"

    # Create the archive (zip container regardless of suffix)
    try:
        with zipfile.ZipFile(skill_filename, 'w', zipfile.ZIP_DEFLATED) as zipf:
            # Walk through the skill directory, excluding build artifacts
            for file_path in skill_path.rglob('*'):
                if not file_path.is_file():
                    continue
                arcname = file_path.relative_to(skill_path.parent)
                if should_exclude(arcname):
                    print(f"  Skipped: {arcname}")
                    continue
                zipf.write(file_path, arcname)
                print(f"  Added: {arcname}")

        print(f"\n✅ Successfully packaged skill to: {skill_filename}")
        return skill_filename

    except Exception as e:
        print(f"❌ Error creating .skill file: {e}")
        return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Package a skill folder as a portable archive")
    parser.add_argument("skill_path", help="Path to the skill folder")
    parser.add_argument("output_directory", nargs="?", default=None, help="Optional output directory")
    parser.add_argument(
        "--format",
        choices=("zip", "skill"),
        default="zip",
        help="Archive suffix to use. `zip` is the portable default; `skill` is compatibility-only.",
    )
    args = parser.parse_args()

    print(f"📦 Packaging skill: {args.skill_path}")
    if args.output_directory:
        print(f"   Output directory: {args.output_directory}")
    print(f"   Archive format: {args.format}")
    print()

    result = package_skill(args.skill_path, args.output_directory, archive_format=args.format)
    sys.exit(0 if result else 1)


if __name__ == "__main__":
    main()
