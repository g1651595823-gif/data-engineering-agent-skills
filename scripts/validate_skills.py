#!/usr/bin/env python3
"""Validate the structure and public-safety requirements of repository skills."""

import argparse
import os
import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple


REQUIRED_FRONTMATTER = {"name", "description"}
PRIVATE_IPV4 = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|192\.168\.\d{1,3}\.\d{1,3}"
    r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b"
)
SAFETY_HEADING = re.compile(r"^#{2,6}\s+Safety\s*$", re.IGNORECASE | re.MULTILINE)
INTERNAL_TERMS_ENV = "SKILLS_INTERNAL_TERMS"


def _parse_frontmatter(text: str) -> Tuple[Optional[Dict[str, str]], List[str]]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, ["missing required frontmatter"]

    try:
        end = lines.index("---", 1)
    except ValueError:
        return None, ["frontmatter is not closed"]

    values = {}
    errors = []
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            errors.append("frontmatter contains an invalid entry")
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        if not key:
            errors.append("frontmatter contains an empty key")
        elif key in values:
            errors.append("frontmatter contains duplicate field {!r}".format(key))
        else:
            values[key] = value.strip()
    return values, errors


def validate_skill(
    path: Path, internal_terms: Optional[Iterable[str]] = None
) -> List[str]:
    """Check one skill's metadata, safety section, and sensitive content."""
    text = path.read_text(encoding="utf-8")
    prefix = str(path)
    errors = []

    frontmatter, frontmatter_errors = _parse_frontmatter(text)
    errors.extend("{}: {}".format(prefix, error) for error in frontmatter_errors)

    if frontmatter is not None:
        for field in sorted(REQUIRED_FRONTMATTER):
            if not frontmatter.get(field):
                errors.append(
                    "{}: frontmatter field {!r} is required".format(prefix, field)
                )
        name = frontmatter.get("name")
        if name and name != path.parent.name:
            errors.append(
                "{}: frontmatter name {!r} does not match directory {!r}".format(
                    prefix, name, path.parent.name
                )
            )

    if not SAFETY_HEADING.search(text):
        errors.append("{}: missing required Safety section".format(prefix))

    if PRIVATE_IPV4.search(text):
        errors.append("{}: contains private IPv4 address".format(prefix))

    for term in internal_terms or ():
        normalized_term = term.strip()
        if normalized_term and normalized_term.casefold() in text.casefold():
            errors.append(
                "{}: contains configured internal term {!r}".format(
                    prefix, normalized_term
                )
            )

    return errors


def validate_repository(
    root: Path, internal_terms: Optional[Iterable[str]] = None
) -> List[str]:
    """Validate all skills under ``root/skills`` and return every error."""
    root = Path(root)
    skills_directory = root / "skills"
    if not skills_directory.is_dir():
        return ["{}: skills directory does not exist".format(skills_directory)]

    errors = []
    for path in sorted(skills_directory.glob("*/SKILL.md")):
        errors.extend(validate_skill(path, internal_terms=internal_terms))
    return errors


def _configured_internal_terms(cli_terms: Sequence[str]) -> List[str]:
    environment_terms = os.environ.get(INTERNAL_TERMS_ENV, "")
    return list(cli_terms) + [
        term.strip() for term in environment_terms.split(",") if term.strip()
    ]


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="repository root (default: parent of this script)",
    )
    parser.add_argument(
        "--internal-term",
        action="append",
        default=[],
        help=(
            "case-insensitive internal term to reject; repeat as needed "
            "or set {}".format(INTERNAL_TERMS_ENV)
        ),
    )
    arguments = parser.parse_args(argv)

    internal_terms = _configured_internal_terms(arguments.internal_term)
    errors = validate_repository(arguments.root, internal_terms=internal_terms)
    if errors:
        for error in errors:
            print(error)
        return 1

    skill_count = len(list((arguments.root / "skills").glob("*/SKILL.md")))
    print("Validated {} skills".format(skill_count))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
