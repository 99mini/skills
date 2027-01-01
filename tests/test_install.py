"""install.sh와 install.ps1이 같은 약속을 지키는지 지금 OS에서 확인한다."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
WINDOWS = os.name == "nt"


class InstallTest(unittest.TestCase):
    shell = None if WINDOWS else "sh"

    def setUp(self):
        if self.shell is None:
            self.skipTest("아래 Windows 클래스에서 실행")
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = self.tmp / "my repo"
        shutil.copytree(REPO, self.root, ignore=shutil.ignore_patterns(".git", "local", "__pycache__"))
        self.git(self.root, "init", "-q")
        self.commit()
        self.home = self.tmp / "claude home"

    def git(self, cwd, *args):
        r = subprocess.run(["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=noreply@github.com", *args],
                           capture_output=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def commit(self):
        self.git(self.root, "add", "-A")
        self.git(self.root, "commit", "-qm", "x")

    def run_install(self, *args, ok=True):
        if WINDOWS:
            flags = {"--all": "-All", "--project": "-Project", "--uninstall": "-Uninstall"}
            cmd = [self.shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(self.root / "install.ps1")]
            cmd += [flags.get(a, a) for a in args]
        else:
            cmd = [self.shell, str(self.root / "install.sh"), *args]
        r = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, cwd=self.tmp,
                           env={**os.environ, "CLAUDE_CONFIG_DIR": str(self.home)})
        out = (r.stdout + r.stderr).decode("utf-8", errors="replace")
        self.assertEqual(r.returncode == 0, ok, out)
        return out

    def test_install_is_repeatable_and_uninstall_keeps_the_source(self):
        for _ in range(2):
            self.run_install("land", "pr-reviewer")
        skill, agent = self.home / "skills/land", self.home / "agents/pr-reviewer.md"
        self.assertTrue((skill / "SKILL.md").is_file())
        self.assertEqual(agent.read_bytes(), (self.root / "agents/pr-reviewer.md").read_bytes())
        (self.root / "skills/land/new.md").write_text("new")
        self.assertTrue((skill / "new.md").is_file(), "복사가 아니라 연결이어야 한다")
        self.run_install("--uninstall", "land", "pr-reviewer")
        self.assertFalse(os.path.lexists(skill))
        self.assertFalse(os.path.lexists(agent))
        self.assertTrue((self.root / "skills/land/SKILL.md").is_file())
        self.assertTrue((self.root / "agents/pr-reviewer.md").is_file())

    def test_all_installs_every_public_item(self):
        self.run_install("--all")
        for kind in ("skills", "agents"):
            self.assertEqual({p.name for p in (self.home / kind).iterdir()}, {p.name for p in (self.root / kind).iterdir()})
        self.run_install("--uninstall", "--all")
        self.assertEqual([p for k in ("skills", "agents") for p in (self.home / k).iterdir()], [])

    def test_conflict_changes_nothing(self):
        for other, name in ((self.home / "skills/land/SKILL.md", "land"), (self.home / "agents/pr-reviewer.md", "pr-reviewer")):
            other.parent.mkdir(parents=True)
            other.write_text("other")
            self.run_install("next-task", name, ok=False)
            self.assertFalse(os.path.lexists(self.home / "skills/next-task"))
            self.run_install("--uninstall", name)
            self.assertEqual(other.read_text(), "other")

    def test_agent_follows_an_update_of_the_repository(self):
        self.run_install("pr-reviewer")
        source = self.root / "agents/pr-reviewer.md"
        source.write_bytes(source.read_bytes() + b"\nupdated\n")
        self.commit()
        self.run_install("pr-reviewer")
        self.assertIn(b"updated", (self.home / "agents/pr-reviewer.md").read_bytes())

    def test_project_install_is_not_committed(self):
        repo = self.tmp / "project"
        project = repo / "한글 폴더"
        project.mkdir(parents=True)
        self.git(repo, "init", "-q")
        exclude = repo / ".git/info/exclude"
        exclude.parent.mkdir(exist_ok=True)
        exclude.write_text("*.log", encoding="utf-8")  # 줄바꿈 없이 끝나는 파일
        for _ in range(2):
            self.run_install("--project", str(project), "land", "pr-reviewer")
        self.assertTrue((project / ".claude/skills/land/SKILL.md").is_file())
        self.assertEqual(self.git(repo, "status", "--porcelain", "-uall"), "")
        lines = exclude.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines, ["*.log", "/한글 폴더/.claude/skills/land", "/한글 폴더/.claude/agents/pr-reviewer.md"])
        self.assertFalse(self.home.exists())

    def test_wrong_input_changes_nothing(self):
        for args in ((), ("no-such",), ("land", "no-such"), ("../skills/land",), ("--nope", "land"),
                     ("--project", str(self.tmp / "missing"), "land")):
            with self.subTest(args):
                self.run_install(*args, ok=False)
                self.assertFalse(self.home.exists())

    def test_manager_recognizes_the_same_links(self):
        self.run_install("land")
        env = {**os.environ, "CLAUDE_CONFIG_DIR": str(self.home)}
        manager = [sys.executable, str(self.root / "bin/skills")]
        subprocess.run([*manager, "install", "land", "next-task"], env=env, check=True, capture_output=True)
        listed = subprocess.run([*manager, "list"], env=env, check=True, capture_output=True, encoding="utf-8").stdout
        self.assertEqual(listed.count("설치됨"), 2, listed)
        self.run_install("--uninstall", "land", "next-task")
        self.assertEqual(list((self.home / "skills").iterdir()), [])


@unittest.skipUnless(WINDOWS, "Windows 전용")
class WindowsPowerShellTest(InstallTest):
    shell = "powershell"  # Windows에 기본으로 있는 5.1


@unittest.skipUnless(WINDOWS, "Windows 전용")
class PowerShellCoreTest(InstallTest):
    shell = "pwsh"


if __name__ == "__main__":
    unittest.main()
