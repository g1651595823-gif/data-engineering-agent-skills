#!/usr/bin/env python3
"""Install repository skills into a supported agent directory."""

import argparse
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence


AGENT_DIRS = {
    "cursor": Path(".cursor/skills"),
    "claude": Path(".claude/skills"),
    "codex": Path(".agents/skills"),
}

SUPPORTED_LANGS = ("en", "zh-CN")
SOURCE_SKILL_FILES = {
    "en": "SKILL.md",
    "zh-CN": "SKILL.zh-CN.md",
}


@dataclass
class InstallResult:
    installed: List[str]
    skipped: List[str]


class UnknownSkill(ValueError):
    def __init__(self, names: Sequence[str]):
        self.names = list(names)
        super().__init__("unknown skill(s): {}".format(", ".join(self.names)))


class MissingLocalizedSkill(FileNotFoundError):
    def __init__(self, name: str, language: str, source_name: str):
        self.name = name
        self.language = language
        self.source_name = source_name
        super().__init__(
            "skill {!r} is missing {} for language {!r}".format(
                name, source_name, language
            )
        )


class InstallationConflict(RuntimeError):
    def __init__(self, conflicts: Sequence[str]):
        self.conflicts = list(conflicts)
        super().__init__(
            "destination already exists for skill(s): {}; use --force to replace".format(
                ", ".join(self.conflicts)
            )
        )


def _available_skills(repo_root: Path) -> List[str]:
    skills_directory = repo_root / "skills"
    if not skills_directory.is_dir():
        return []
    return sorted(
        path.name
        for path in skills_directory.iterdir()
        if path.is_dir() and (path / "SKILL.md").is_file()
    )


class UnsafeSkillTree(ValueError):
    def __init__(self, name: str, relative_path: str):
        self.name = name
        self.relative_path = relative_path
        super().__init__(
            "skill {!r} contains a symlink that leaves the skill directory: {}".format(
                name, relative_path
            )
        )


def _remove_destination(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    else:
        shutil.rmtree(str(path))


def _apply_language(destination: Path, language: str) -> None:
    source_name = SOURCE_SKILL_FILES[language]
    source = destination / source_name
    if not source.is_file():
        raise MissingLocalizedSkill(destination.name, language, source_name)
    target = destination / "SKILL.md"
    if source.resolve() != target.resolve():
        shutil.copyfile(str(source), str(target))


def _ensure_language_sources(
    repo_root: Path, skill_names: Sequence[str], language: str
) -> None:
    source_name = SOURCE_SKILL_FILES[language]
    for name in skill_names:
        source = repo_root / "skills" / name / source_name
        if not source.is_file():
            raise MissingLocalizedSkill(name, language, source_name)


def _reject_outbound_symlinks(skill_root: Path, skill_name: str) -> None:
    root = skill_root.resolve()
    for path in skill_root.rglob("*"):
        if not path.is_symlink():
            continue
        relative = path.relative_to(skill_root).as_posix()
        try:
            resolved = path.resolve()
        except OSError as error:
            raise UnsafeSkillTree(skill_name, relative) from error
        if root not in resolved.parents and resolved != root:
            raise UnsafeSkillTree(skill_name, relative)


def install_skills(
    repo_root: Path,
    target_root: Path,
    agent: str,
    selected: Optional[Sequence[str]] = None,
    force: bool = False,
    language: str = "en",
) -> InstallResult:
    """Copy selected skills and report installed or duplicate selections."""
    if agent not in AGENT_DIRS:
        raise ValueError("unsupported agent: {}".format(agent))
    if language not in SUPPORTED_LANGS:
        raise ValueError("unsupported language: {}".format(language))

    repo_root = Path(repo_root)
    target_root = Path(target_root)
    available = _available_skills(repo_root)
    requested = available if selected is None else list(selected)

    unknown = sorted(set(requested).difference(available))
    if unknown:
        raise UnknownSkill(unknown)

    unique_requested = []
    skipped = []
    for name in requested:
        if name in unique_requested:
            skipped.append(name)
        else:
            unique_requested.append(name)

    destination_root = target_root / AGENT_DIRS[agent]
    conflicts = [
        name
        for name in unique_requested
        if (destination_root / name).exists()
        or (destination_root / name).is_symlink()
    ]
    if conflicts and not force:
        raise InstallationConflict(conflicts)

    # Validate the full batch before mutating the target tree.
    _ensure_language_sources(repo_root, unique_requested, language)
    for name in unique_requested:
        _reject_outbound_symlinks(repo_root / "skills" / name, name)

    installed = []
    destination_root.mkdir(parents=True, exist_ok=True)
    for name in unique_requested:
        source = repo_root / "skills" / name
        destination = destination_root / name
        if destination.exists() or destination.is_symlink():
            _remove_destination(destination)
        # Preserve symlinks instead of copying their targets into the install tree.
        shutil.copytree(str(source), str(destination), symlinks=True)
        _apply_language(destination, language)
        installed.append(name)

    return InstallResult(installed=installed, skipped=skipped)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agent", required=True, choices=sorted(AGENT_DIRS))
    parser.add_argument("--target", required=True, type=Path)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument(
        "--skill",
        action="append",
        dest="skills",
        help="skill name to install; repeat to install multiple skills",
    )
    selection.add_argument(
        "--all",
        action="store_true",
        help="install every skill in the repository",
    )
    parser.add_argument(
        "--lang",
        choices=SUPPORTED_LANGS,
        default="en",
        help="skill language to install as SKILL.md (default: en)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="replace existing destination skill directories",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    arguments = _build_parser().parse_args(argv)
    repo_root = Path(__file__).resolve().parent.parent
    selected = None if arguments.all else arguments.skills

    try:
        result = install_skills(
            repo_root=repo_root,
            target_root=arguments.target,
            agent=arguments.agent,
            selected=selected,
            force=arguments.force,
            language=arguments.lang,
        )
    except (
        InstallationConflict,
        MissingLocalizedSkill,
        UnknownSkill,
        UnsafeSkillTree,
        ValueError,
    ) as error:
        print("error: {}".format(error), file=sys.stderr)
        return 1

    print("Installed: {}".format(", ".join(result.installed) or "none"))
    print("Skipped: {}".format(", ".join(result.skipped) or "none"))
    print("Language: {}".format(arguments.lang))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
