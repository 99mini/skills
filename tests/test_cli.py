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
        r = subprocess.run([sys.executable, self.root / "bin/skills", *args], capture_output=True, encoding="utf-8",
                           env={**os.environ, "CLAUDE_CONFIG_DIR": str(self.home)})
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def local_skill(self, name="mine"):
        doc = Path(self.run_cli("new", "skill", name, "--local").strip())
        doc.write_text(doc.read_text(encoding="utf-8").replace("TODO ", ""), encoding="utf-8")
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
        other.write_text("other", encoding="utf-8")
        self.run_cli("install", "next-task", "land", ok=False)
        self.assertFalse((self.home / "skills/next-task").exists())
        self.run_cli("uninstall", "land")
        self.assertEqual(other.read_text(encoding="utf-8"), "other")

    def test_project_link_is_not_committed_but_copy_is(self):
        project = self.tmp / "한글 project"
        subprocess.run(["git", "init", "-q", project], check=True)
        status = lambda: subprocess.run(["git", "-C", project, "status", "--porcelain", "-uall"], capture_output=True, encoding="utf-8").stdout
        self.run_cli("install", "land", "--project", str(project))
        self.assertEqual(status(), "")
        self.run_cli("install", "next-task", "--copy", "--project", str(project))
        self.assertIn(".claude/skills/next-task/SKILL.md", status())

    def test_local_skill_installs_but_stays_out_of_git(self):
        self.local_skill()
        self.run_cli("check")
        self.run_cli("install", "mine")
        self.assertTrue((self.home / "skills/mine").is_symlink())
        files = subprocess.run(["git", "-C", self.root, "status", "--porcelain", "-uall"], capture_output=True, encoding="utf-8").stdout
        self.assertNotIn("local/", files)
        subprocess.run(["git", "-C", self.root, "add", "-f", "local"], check=True)
        self.assertIn("local/", self.run_cli("check", ok=False))

    def test_check_finds_private_information_without_printing_it(self):
        readme = self.root / "README.md"
        original = readme.read_text(encoding="utf-8")
        for value in ("/Users" + "/someone/x", "C:\\Users" + "\\someone", "C:\\\\Users" + "\\\\someone", "a" + "@example.com", "192.168" + ".0.7"):
            readme.write_text(original + value, encoding="utf-8")
            self.assertNotIn(value, self.run_cli("check", ok=False))
        readme.write_text(original + "Secret-Project", encoding="utf-8")
        self.run_cli("check")
        (self.root / "local").mkdir(exist_ok=True)
        (self.root / "local/private-words.txt").write_text("secret-project\n", encoding="utf-8")
        self.run_cli("check", ok=False)

    def test_push_is_blocked_by_anything_left_in_history(self):
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_COMMITTER_NAME": "t",
               "GIT_AUTHOR_EMAIL": "noreply@github.com", "GIT_COMMITTER_EMAIL": "1+t@users.noreply.github.com"}

        def git(*args, cwd=self.root, **extra):
            return subprocess.run(["git", "-C", cwd, *args], capture_output=True, encoding="utf-8", env={**env, **extra})

        def push(cwd=self.root):
            r = git("push", "-q", "origin", "HEAD:refs/heads/main", cwd=cwd)
            return r.returncode == 0, r.stderr

        subprocess.run(["git", "init", "-q", "--bare", self.tmp / "origin"], check=True)
        git("remote", "add", "origin", str(self.tmp / "origin"))
        git("config", "core.hooksPath", ".githooks")
        git("add", "-A")
        git("commit", "-qm", "feat: 시작")
        ok, err = push()
        self.assertTrue(ok, err)
        good = git("rev-parse", "HEAD").stdout.strip()
        note = self.root / "note.md"
        secret = "192.168" + ".0.7"
        word = "비밀" + "앱"

        with self.subTest("지운 비밀도 기록에 남는다"):
            note.write_text(secret, encoding="utf-8")
            git("add", "-A")
            git("commit", "-qm", "docs: 추가")
            note.unlink()
            git("commit", "-qam", "docs: 삭제")
            self.run_cli("check")
            ok, err = push()
            self.assertFalse(ok)
            self.assertNotIn(secret, err)
            git("reset", "-q", "--hard", good)
        with self.subTest("커밋 메시지"):
            git("commit", "-q", "--allow-empty", "-m", "docs: " + secret)
            self.assertFalse(push()[0])
            git("reset", "-q", "--hard", good)
        with self.subTest("작성자 이메일"):
            git("commit", "-q", "--allow-empty", "-m", "docs: x", GIT_AUTHOR_EMAIL="me" + "@example.com")
            self.assertFalse(push()[0])
            git("reset", "-q", "--hard", good)
        with self.subTest("워크트리에서도 원래 폴더의 단어 목록을 쓴다"):
            (self.root / "local").mkdir(exist_ok=True)
            (self.root / "local/private-words.txt").write_text(word + "\n", encoding="utf-8")
            tree = self.tmp / "tree"
            git("worktree", "add", "-q", str(tree))
            (tree / f"{word}.md").write_text("x", encoding="utf-8")
            git("add", "-A", cwd=tree)
            git("commit", "-qm", "docs: x", cwd=tree)
            self.assertFalse(push(tree)[0])
        with self.subTest("python3가 가짜여도 다른 Python으로 검사한다"):
            fake = self.tmp / "fake"
            fake.mkdir()
            for name, body in (("python3", "echo Python; exit 49"), ("python", f'exec "{Path(sys.executable).as_posix()}" "$@"')):
                (fake / name).write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
                (fake / name).chmod(0o755)
            env["PATH"] = f"{fake}{os.pathsep}{env['PATH']}"
            git("commit", "-q", "--allow-empty", "-m", "docs: " + secret)
            ok, err = push()
            self.assertFalse(ok)
            self.assertIn("사설 IP", err)
            git("reset", "-q", "--hard", good)
        with self.subTest("문제없는 커밋은 올라간다"):
            git("commit", "-q", "--allow-empty", "-m", "docs: 정상")
            ok, err = push()
            self.assertTrue(ok, err)

    def test_unfinished_skill_is_rejected(self):
        self.run_cli("new", "skill", "draft")
        self.run_cli("check", ok=False)
        self.run_cli("install", "draft", ok=False)


if __name__ == "__main__":
    unittest.main()
