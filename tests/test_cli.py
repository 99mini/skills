import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


class CliTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "repo"
        shutil.copytree(REPO, self.root, ignore=shutil.ignore_patterns(".git", "local", "__pycache__"))
        subprocess.run(["git", "init", "-q", self.root], check=True)
        self.home = self.tmp / "claude"

    def run_cli(self, *args, ok=True):
        r = subprocess.run([sys.executable, self.root / "bin/skills", *args], capture_output=True, text=True,
                           env={**os.environ, "CLAUDE_CONFIG_DIR": str(self.home)})
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def local_skill(self, name="mine"):
        doc = Path(self.run_cli("new", "skill", name, "--local").strip())
        doc.write_text(doc.read_text().replace("TODO ", ""))
        return doc

    def test_install_is_repeatable_and_uninstall_removes_only_links(self):
        for _ in range(2):
            self.run_cli("install", "land", "pr-reviewer")
        self.assertTrue((self.home / "skills/land/SKILL.md").is_file())
        self.assertTrue((self.home / "agents/pr-reviewer.md").is_symlink())
        self.run_cli("uninstall", "land", "pr-reviewer")
        self.assertFalse((self.home / "skills/land").is_symlink())
        self.assertTrue((self.root / "skills/land/SKILL.md").is_file())

    def test_conflict_changes_nothing(self):
        other = self.home / "skills/land/SKILL.md"
        other.parent.mkdir(parents=True)
        other.write_text("other")
        self.run_cli("install", "next-task", "land", ok=False)
        self.assertFalse((self.home / "skills/next-task").exists())
        self.run_cli("uninstall", "land")
        self.assertEqual(other.read_text(), "other")

    def test_project_link_is_not_committed_but_copy_is(self):
        project = self.tmp / "project"
        subprocess.run(["git", "init", "-q", project], check=True)
        status = lambda: subprocess.run(["git", "-C", project, "status", "--porcelain", "-uall"], capture_output=True, text=True).stdout
        self.run_cli("install", "land", "--project", str(project))
        self.assertEqual(status(), "")
        self.run_cli("install", "next-task", "--copy", "--project", str(project))
        self.assertIn(".claude/skills/next-task/SKILL.md", status())

    def test_local_skill_installs_but_stays_out_of_git(self):
        self.local_skill()
        self.run_cli("check")
        self.run_cli("install", "mine")
        self.assertTrue((self.home / "skills/mine").is_symlink())
        files = subprocess.run(["git", "-C", self.root, "status", "--porcelain", "-uall"], capture_output=True, text=True).stdout
        self.assertNotIn("local/", files)
        subprocess.run(["git", "-C", self.root, "add", "-f", "local"], check=True)
        self.assertIn("local/", self.run_cli("check", ok=False))

    def test_check_finds_private_information_without_printing_it(self):
        readme = self.root / "README.md"
        original = readme.read_text()
        for value in ("/Users" + "/someone/x", "a" + "@example.com", "192.168" + ".0.7"):
            readme.write_text(original + value)
            self.assertNotIn(value, self.run_cli("check", ok=False))
        readme.write_text(original + "Secret-Project")
        self.run_cli("check")
        (self.root / "local").mkdir(exist_ok=True)
        (self.root / "local/private-words.txt").write_text("secret-project\n")
        self.run_cli("check", ok=False)

    def test_unfinished_skill_is_rejected(self):
        self.run_cli("new", "skill", "draft")
        self.run_cli("check", ok=False)
        self.run_cli("install", "draft", ok=False)


if __name__ == "__main__":
    unittest.main()
