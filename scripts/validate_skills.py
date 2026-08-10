#!/usr/bin/env python3
"""Validate the structure and public-safety requirements of repository skills."""

import argparse
import os
import re
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional, Sequence, Tuple


REQUIRED_FRONTMATTER = {"name", "description"}
PRIVATE_IPV4 = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|192\.168\.\d{1,3}\.\d{1,3}"
    r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b"
)
SAFETY_HEADING = re.compile(
    r"^#{2,6}\s+(?:Safety|安全)\s*$", re.IGNORECASE | re.MULTILINE
)
RELATED_SKILLS_HEADING = re.compile(
    r"^#{2,6}\s+Related Skills\s*$", re.IGNORECASE | re.MULTILINE
)
LOCALIZED_SKILL_FILES = ("SKILL.md", "SKILL.zh-CN.md")
INTERNAL_TERMS_ENV = "SKILLS_INTERNAL_TERMS"
URL_CREDENTIALS = re.compile(
    r"\b[a-z][a-z0-9+.-]*://(?P<userinfo>[^\s/@]+(?::[^\s/@]*)?)@",
    re.IGNORECASE,
)
PEM_PRIVATE_KEY = re.compile(
    r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----"
)
SECRET_ASSIGNMENT = re.compile(
    r"""(?ix)
    (?P<quote>["']?)
    \b(?:access[_-]?token|api[_-]?key|client[_-]?secret|
        password|passwd|secret|token)\b
    (?P=quote)\s*(?:=|:)\s*
    (?P<value>"[^"\n]*"|'[^'\n]*'|[^\s#,;]+)
    """
)
PLACEHOLDER = re.compile(
    r"^(?:<[A-Z][A-Z0-9_-]*>|\$\{[A-Z][A-Z0-9_-]*\}|"
    r"\[(?:REDACTED|MASKED|REMOVED)\])$",
    re.IGNORECASE,
)

# These exact files intentionally contain scanner patterns or fictional
# credential material used to test validation and log redaction. Keeping this
# list exact preserves repository-wide coverage for all other current and
# future text files, including Python, shell, documentation, and workflows.
SECURITY_SCAN_EXCLUDED_PATHS = frozenset(
    {
        Path("scripts/validate_skills.py"),
        Path("tests/test_validate_skills.py"),
        Path("tests/test_query_yarn_app.py"),
        Path("tests/fixtures/yarn/am_log.html"),
    }
)
SECURITY_SCAN_EXCLUDED_DIRECTORIES = frozenset(
    {".git", "__pycache__", ".mypy_cache", ".pytest_cache"}
)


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
    """Check one skill's metadata and required Safety / Related Skills sections."""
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
    if not RELATED_SKILLS_HEADING.search(text):
        errors.append("{}: missing required Related Skills section".format(prefix))

    return errors


def _is_placeholder(value: str) -> bool:
    normalized = value.strip().strip("\"'")
    return not normalized or bool(PLACEHOLDER.fullmatch(normalized))


def _contains_url_credentials(text: str) -> bool:
    for match in URL_CREDENTIALS.finditer(text):
        parts = match.group("userinfo").split(":", 1)
        if any(not _is_placeholder(part) for part in parts):
            return True
    return False


def _contains_secret_assignment(text: str) -> bool:
    return any(
        not _is_placeholder(match.group("value"))
        for match in SECRET_ASSIGNMENT.finditer(text)
    )


def _iter_repository_text(root: Path) -> Iterator[Tuple[Path, str]]:
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        relative_path = path.relative_to(root)
        if (
            relative_path in SECURITY_SCAN_EXCLUDED_PATHS
            or any(
                part in SECURITY_SCAN_EXCLUDED_DIRECTORIES
                for part in relative_path.parts
            )
        ):
            continue
        raw = path.read_bytes()
        if b"\0" in raw:
            continue
        try:
            yield relative_path, raw.decode("utf-8")
        except UnicodeDecodeError:
            continue


def _security_errors(
    root: Path, internal_terms: Optional[Iterable[str]]
) -> List[str]:
    normalized_terms = [
        term.strip().casefold() for term in internal_terms or () if term.strip()
    ]
    errors = []
    for relative_path, text in _iter_repository_text(root):
        rules = []
        if PRIVATE_IPV4.search(text):
            rules.append("private IPv4")
        if _contains_url_credentials(text):
            rules.append("URL credentials")
        if PEM_PRIVATE_KEY.search(text):
            rules.append("PEM private key")
        if _contains_secret_assignment(text):
            rules.append("secret assignment")
        folded_text = text.casefold()
        if any(term in folded_text for term in normalized_terms):
            rules.append("configured internal domain")
        errors.extend(
            "{}: {}".format(relative_path.as_posix(), rule) for rule in rules
        )
    return errors


def validate_repository(
    root: Path, internal_terms: Optional[Iterable[str]] = None
) -> List[str]:
    """Validate skills and scan repository text for sensitive information."""
    root = Path(root)
    skills_directory = root / "skills"
    if not skills_directory.is_dir():
        return ["{}: skills directory does not exist".format(skills_directory)]

    errors = []
    for skill_directory in sorted(
        path for path in skills_directory.iterdir() if path.is_dir()
    ):
        english = skill_directory / "SKILL.md"
        chinese = skill_directory / "SKILL.zh-CN.md"
        if not english.is_file() and not chinese.is_file():
            continue
        for required_name in LOCALIZED_SKILL_FILES:
            required_path = skill_directory / required_name
            if not required_path.is_file():
                errors.append(
                    "{}: missing required {}".format(
                        skill_directory.as_posix(), required_name
                    )
                )
        for skill_file in LOCALIZED_SKILL_FILES:
            path = skill_directory / skill_file
            if path.is_file():
                errors.extend(validate_skill(path, internal_terms=internal_terms))
    errors.extend(_security_errors(root, internal_terms))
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
