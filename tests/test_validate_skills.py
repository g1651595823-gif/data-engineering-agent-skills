import tempfile
import unittest
from pathlib import Path

from scripts.validate_skills import validate_repository


def make_repo(files=None):
    temporary_directory = tempfile.TemporaryDirectory()
    root = Path(temporary_directory.name)
    (root / "skills").mkdir()
    for relative_path, content in (files or {}).items():
        path = root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return temporary_directory, root


def valid_skill(name="good", body="Read-only."):
    return (
        "---\n"
        f"name: {name}\n"
        "description: Use for tests.\n"
        "---\n"
        f"# {name.title()}\n\n"
        f"## Safety\n{body}\n"
    )


class ValidateSkillsTest(unittest.TestCase):
    def assert_repository_errors(self, files, expected_fragment, **kwargs):
        temporary_directory, root = make_repo(files)
        self.addCleanup(temporary_directory.cleanup)
        errors = validate_repository(root, **kwargs)
        self.assertTrue(
            any(expected_fragment in error for error in errors),
            f"Expected {expected_fragment!r} in {errors!r}",
        )

    def test_rejects_skill_without_required_frontmatter(self):
        self.assert_repository_errors(
            {"skills/broken/SKILL.md": "# Broken\n"},
            "frontmatter",
        )

    def test_rejects_missing_frontmatter_field(self):
        self.assert_repository_errors(
            {
                "skills/broken/SKILL.md": (
                    "---\nname: broken\n---\n# Broken\n\n## Safety\nRead-only.\n"
                )
            },
            "description",
        )

    def test_rejects_name_that_differs_from_directory(self):
        self.assert_repository_errors(
            {"skills/broken/SKILL.md": valid_skill(name="other")},
            "directory",
        )

    def test_rejects_missing_safety_section(self):
        self.assert_repository_errors(
            {
                "skills/broken/SKILL.md": (
                    "---\n"
                    "name: broken\n"
                    "description: Use for tests.\n"
                    "---\n"
                    "# Broken\n"
                )
            },
            "Safety",
        )

    def test_rejects_private_ipv4(self):
        self.assert_repository_errors(
            {
                "skills/broken/SKILL.md": valid_skill(
                    name="broken",
                    body="Connect to http://10.1.2.3.",
                )
            },
            "private IPv4",
        )

    def test_rejects_configured_internal_term_case_insensitively(self):
        self.assert_repository_errors(
            {
                "skills/broken/SKILL.md": valid_skill(
                    name="broken",
                    body="Connect to INTERNAL.EXAMPLE.COM.",
                )
            },
            "configured internal term",
            internal_terms=["internal.example.com"],
        )

    def test_accepts_minimal_valid_skill(self):
        temporary_directory, root = make_repo(
            {"skills/good/SKILL.md": valid_skill()}
        )
        self.addCleanup(temporary_directory.cleanup)
        self.assertEqual(validate_repository(root), [])

    def test_accepts_empty_skills_directory(self):
        temporary_directory, root = make_repo()
        self.addCleanup(temporary_directory.cleanup)
        self.assertEqual(validate_repository(root), [])


if __name__ == "__main__":
    unittest.main()
