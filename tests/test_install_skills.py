import tempfile
import unittest
from pathlib import Path

from scripts.install_skills import (
    InstallationConflict,
    MissingLocalizedSkill,
    UnknownSkill,
    UnsafeSkillTree,
    install_skills,
    main,
)


class InstallSkillsTest(unittest.TestCase):
    def setUp(self):
        self.repo_directory = tempfile.TemporaryDirectory()
        self.target_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.repo_directory.cleanup)
        self.addCleanup(self.target_directory.cleanup)
        self.repo = Path(self.repo_directory.name)
        self.target = Path(self.target_directory.name)
        self._make_skill("example", "original")
        self._make_skill("other", "other")

    def _make_skill(self, name, content, chinese_content=None):
        skill = self.repo / "skills" / name
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(content, encoding="utf-8")
        (skill / "SKILL.zh-CN.md").write_text(
            chinese_content if chinese_content is not None else "中文-" + content,
            encoding="utf-8",
        )
        (skill / "references").mkdir()
        (skill / "references" / "guide.md").write_text(
            "{} guide".format(name), encoding="utf-8"
        )

    def test_installs_into_each_agent_directory(self):
        agent_directories = {
            "cursor": ".cursor/skills",
            "claude": ".claude/skills",
            "codex": ".agents/skills",
        }
        for agent, relative_directory in agent_directories.items():
            with self.subTest(agent=agent):
                target = self.target / agent
                result = install_skills(
                    repo_root=self.repo,
                    target_root=target,
                    agent=agent,
                    selected=["example"],
                )
                self.assertEqual(result.installed, ["example"])
                self.assertEqual(result.skipped, [])
                installed = target / relative_directory / "example"
                self.assertEqual(
                    (installed / "SKILL.md").read_text(encoding="utf-8"),
                    "original",
                )
                self.assertTrue((installed / "references/guide.md").is_file())
                self.assertFalse(installed.is_symlink())

    def test_installs_only_selected_skill(self):
        result = install_skills(
            repo_root=self.repo,
            target_root=self.target,
            agent="cursor",
            selected=["other"],
        )

        self.assertEqual(result.installed, ["other"])
        self.assertFalse(
            (self.target / ".cursor/skills/example/SKILL.md").exists()
        )

    def test_existing_skill_is_a_conflict_and_is_not_overwritten(self):
        destination = self.target / ".cursor/skills/example"
        destination.mkdir(parents=True)
        existing = destination / "SKILL.md"
        existing.write_text("user content", encoding="utf-8")

        with self.assertRaises(InstallationConflict) as raised:
            install_skills(
                repo_root=self.repo,
                target_root=self.target,
                agent="cursor",
                selected=["example"],
            )

        self.assertEqual(raised.exception.conflicts, ["example"])
        self.assertEqual(existing.read_text(encoding="utf-8"), "user content")

    def test_force_replaces_existing_skill(self):
        destination = self.target / ".cursor/skills/example"
        destination.mkdir(parents=True)
        (destination / "user-file.txt").write_text("keep me", encoding="utf-8")

        result = install_skills(
            repo_root=self.repo,
            target_root=self.target,
            agent="cursor",
            selected=["example"],
            force=True,
        )

        self.assertEqual(result.installed, ["example"])
        self.assertFalse((destination / "user-file.txt").exists())
        self.assertEqual(
            (destination / "SKILL.md").read_text(encoding="utf-8"), "original"
        )

    def test_unknown_skill_is_reported(self):
        with self.assertRaises(UnknownSkill) as raised:
            install_skills(
                repo_root=self.repo,
                target_root=self.target,
                agent="cursor",
                selected=["missing"],
            )

        self.assertEqual(raised.exception.names, ["missing"])

    def test_all_installs_every_available_skill(self):
        result = install_skills(
            repo_root=self.repo,
            target_root=self.target,
            agent="cursor",
        )

        self.assertEqual(result.installed, ["example", "other"])

    def test_cli_rejects_skill_and_all_together(self):
        with self.assertRaises(SystemExit) as raised:
            main(
                [
                    "--agent",
                    "cursor",
                    "--target",
                    str(self.target),
                    "--skill",
                    "example",
                    "--all",
                ]
            )

        self.assertEqual(raised.exception.code, 2)

    def test_zh_cn_install_promotes_chinese_skill_to_skill_md(self):
        result = install_skills(
            repo_root=self.repo,
            target_root=self.target,
            agent="cursor",
            selected=["example"],
            language="zh-CN",
        )

        installed = self.target / ".cursor/skills/example"
        self.assertEqual(result.installed, ["example"])
        self.assertEqual(
            (installed / "SKILL.md").read_text(encoding="utf-8"),
            "中文-original",
        )
        self.assertEqual(
            (installed / "SKILL.zh-CN.md").read_text(encoding="utf-8"),
            "中文-original",
        )

    def test_zh_cn_install_fails_when_chinese_skill_is_missing(self):
        (self.repo / "skills/example/SKILL.zh-CN.md").unlink()

        with self.assertRaises(MissingLocalizedSkill) as raised:
            install_skills(
                repo_root=self.repo,
                target_root=self.target,
                agent="cursor",
                selected=["example"],
                language="zh-CN",
            )

        self.assertEqual(raised.exception.name, "example")
        self.assertEqual(raised.exception.language, "zh-CN")
        self.assertFalse((self.target / ".cursor/skills/example").exists())

    def test_zh_cn_batch_preflight_leaves_target_untouched(self):
        (self.repo / "skills/other/SKILL.zh-CN.md").unlink()

        with self.assertRaises(MissingLocalizedSkill):
            install_skills(
                repo_root=self.repo,
                target_root=self.target,
                agent="cursor",
                selected=["example", "other"],
                language="zh-CN",
            )

        self.assertFalse((self.target / ".cursor/skills").exists())

    def test_outbound_symlink_in_skill_is_rejected(self):
        outside = Path(self.repo_directory.name) / "outside-secret.txt"
        outside.write_text("secret", encoding="utf-8")
        link = self.repo / "skills/example/references/leak.md"
        link.symlink_to(outside)

        with self.assertRaises(UnsafeSkillTree) as raised:
            install_skills(
                repo_root=self.repo,
                target_root=self.target,
                agent="cursor",
                selected=["example"],
            )

        self.assertEqual(raised.exception.name, "example")
        self.assertFalse((self.target / ".cursor/skills/example").exists())

    def test_internal_symlink_is_preserved_not_followed(self):
        guide = self.repo / "skills/example/references/guide.md"
        link = self.repo / "skills/example/references/alias.md"
        link.symlink_to(guide.name)

        result = install_skills(
            repo_root=self.repo,
            target_root=self.target,
            agent="cursor",
            selected=["example"],
        )

        installed_link = self.target / ".cursor/skills/example/references/alias.md"
        self.assertEqual(result.installed, ["example"])
        self.assertTrue(installed_link.is_symlink())
        self.assertEqual(installed_link.read_text(encoding="utf-8"), "example guide")


if __name__ == "__main__":
    unittest.main()
