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


def valid_skill(name="good", body="Read-only.", language="en"):
    title = name.title() if language == "en" else name
    safety = "## Safety" if language == "en" else "## 安全"
    related = (
        "## Related Skills\n\n- Sibling workflow: `other-skill`.\n"
        if language == "en"
        else "## Related Skills\n\n- 关联工作流：`other-skill`。\n"
    )
    description = (
        "Use for tests."
        if language == "en"
        else "用于测试场景，在需要审查流水线时使用。"
    )
    return (
        "---\n"
        f"name: {name}\n"
        f"description: {description}\n"
        "---\n"
        f"# {title}\n\n"
        f"{related}\n"
        f"{safety}\n{body}\n"
    )


def skill_files(name="good", body="Read-only."):
    return {
        f"skills/{name}/SKILL.md": valid_skill(name=name, body=body, language="en"),
        f"skills/{name}/SKILL.zh-CN.md": valid_skill(
            name=name, body=body, language="zh-CN"
        ),
    }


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
            {
                "skills/broken/SKILL.md": "# Broken\n",
                "skills/broken/SKILL.zh-CN.md": valid_skill(
                    name="broken", language="zh-CN"
                ),
            },
            "frontmatter",
        )

    def test_rejects_missing_frontmatter_field(self):
        self.assert_repository_errors(
            {
                "skills/broken/SKILL.md": (
                    "---\nname: broken\n---\n# Broken\n\n## Safety\nRead-only.\n"
                ),
                "skills/broken/SKILL.zh-CN.md": valid_skill(
                    name="broken", language="zh-CN"
                ),
            },
            "description",
        )

    def test_rejects_name_that_differs_from_directory(self):
        self.assert_repository_errors(
            {
                "skills/broken/SKILL.md": valid_skill(name="other"),
                "skills/broken/SKILL.zh-CN.md": valid_skill(
                    name="broken", language="zh-CN"
                ),
            },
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
                    "# Broken\n\n"
                    "## Related Skills\n\n"
                    "- Sibling workflow: `other-skill`.\n"
                ),
                "skills/broken/SKILL.zh-CN.md": valid_skill(
                    name="broken", language="zh-CN"
                ),
            },
            "Safety",
        )

    def test_rejects_missing_related_skills_section(self):
        self.assert_repository_errors(
            {
                "skills/broken/SKILL.md": (
                    "---\n"
                    "name: broken\n"
                    "description: Use for tests.\n"
                    "---\n"
                    "# Broken\n\n"
                    "## Safety\n"
                    "Read-only.\n"
                ),
                "skills/broken/SKILL.zh-CN.md": valid_skill(
                    name="broken", language="zh-CN"
                ),
            },
            "Related Skills",
        )

    def test_rejects_private_ipv4(self):
        self.assert_repository_errors(
            {
                **skill_files(
                    name="broken",
                    body="Connect to http://10.1.2.3.",
                )
            },
            "private IPv4",
        )

    def test_rejects_configured_internal_term_case_insensitively(self):
        self.assert_repository_errors(
            {
                **skill_files(
                    name="broken",
                    body="Connect to INTERNAL.EXAMPLE.COM.",
                )
            },
            "configured internal domain",
            internal_terms=["internal.example.com"],
        )

    def test_rejects_credentials_embedded_in_url_outside_skills(self):
        self.assert_repository_errors(
            {
                "README.md": (
                    "Connect to https://example-user:"
                    "fictional-passphrase@example.test/api.\n"
                )
            },
            "URL credentials",
        )

    def test_rejects_pem_private_key_header_in_script(self):
        self.assert_repository_errors(
            {
                "scripts/bootstrap.sh": (
                    "#!/usr/bin/env bash\n"
                    "printf '%s\\n' '-----BEGIN PRIVATE KEY-----'\n"
                )
            },
            "PEM private key",
        )

    def test_rejects_common_secret_assignments(self):
        examples = {
            "token": "fictional-token-value",
            "password": "fictional-password-value",
            "client_secret": "fictional-secret-value",
        }
        for key, value in examples.items():
            with self.subTest(key=key):
                self.assert_repository_errors(
                    {"config/example.conf": f"{key} = {value}\n"},
                    "secret assignment",
                )

    def test_rejects_internal_domain_outside_skills(self):
        self.assert_repository_errors(
            {"docs/operations.md": "Endpoint: api.private.example.test\n"},
            "configured internal domain",
            internal_terms=["private.example.test"],
        )

    def test_security_error_does_not_echo_suspected_secret(self):
        suspected_secret = "fictional-sensitive-value"
        temporary_directory, root = make_repo(
            {"scripts/config.py": f'password = "{suspected_secret}"\n'}
        )
        self.addCleanup(temporary_directory.cleanup)

        errors = validate_repository(root)

        self.assertTrue(any("secret assignment" in error for error in errors))
        self.assertTrue(all(suspected_secret not in error for error in errors))

    def test_accepts_documented_secret_placeholders(self):
        temporary_directory, root = make_repo(
            {
                "docs/configuration.md": (
                    "token = <TOKEN>\n"
                    "password = ${PASSWORD}\n"
                    "client_secret = [REDACTED]\n"
                    "api_key = <API_KEY>\n"
                    "endpoint = https://<USER>:<PASSWORD>@example.test/api\n"
                )
            }
        )
        self.addCleanup(temporary_directory.cleanup)
        self.assertEqual(validate_repository(root), [])

    def test_accepts_minimal_valid_skill(self):
        temporary_directory, root = make_repo(skill_files())
        self.addCleanup(temporary_directory.cleanup)
        self.assertEqual(validate_repository(root), [])

    def test_rejects_missing_chinese_skill(self):
        self.assert_repository_errors(
            {"skills/broken/SKILL.md": valid_skill(name="broken")},
            "missing required SKILL.zh-CN.md",
        )

    def test_accepts_chinese_safety_heading(self):
        temporary_directory, root = make_repo(skill_files())
        self.addCleanup(temporary_directory.cleanup)
        self.assertEqual(validate_repository(root), [])

    def test_accepts_empty_skills_directory(self):
        temporary_directory, root = make_repo()
        self.addCleanup(temporary_directory.cleanup)
        self.assertEqual(validate_repository(root), [])

if __name__ == "__main__":
    unittest.main()
