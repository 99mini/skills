import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "skills/skill-audit/scripts/usage.py"


class UsageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.now = datetime.now(timezone.utc) - timedelta(days=1)
        self.n = 0

    def line(self, kind, content, cwd="/work/app", days=0, uuid=None):
        self.n += 1
        at = self.now + timedelta(seconds=self.n) - timedelta(days=days)
        return json.dumps({"type": kind, "uuid": uuid or str(self.n), "sessionId": "s1", "cwd": cwd,
                           "timestamp": at.isoformat().replace("+00:00", "Z"),
                           "message": {"content": content}}, ensure_ascii=False, separators=(",", ":"))

    def call(self, name, **kw):
        return self.line("assistant", [{"type": "tool_use", "name": "Skill", "input": {"skill": name}}], **kw)

    def usage(self, lines, *args, copies=1):
        for i in range(copies):
            f = self.home / f"projects/p/{i}.jsonl"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("\n".join(lines), encoding="utf-8")
        r = subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, encoding="utf-8",
                           env={**os.environ, "CLAUDE_CONFIG_DIR": str(self.home)})
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def row(self, out, name):
        rows = [line.split() for line in out.splitlines() if line.split()[-1:] == [name] and line.startswith("skill")]
        return rows[0][1:3] if rows else None

    def test_counts_direct_and_automatic_use_once(self):
        command = "<command-message>land</command-message> <command-name>/land</command-name> <command-args>12</command-args>"
        lines = [self.line("user", command), self.call("land"), self.line("user", "이제 13번도 병합해줘"), self.call("land")]
        # 이어받은 세션은 앞의 기록을 그대로 복사한다.
        self.assertEqual(self.row(self.usage(lines, copies=2), "land"), ["1", "1"])

    def test_ignores_old_temporary_and_built_in(self):
        lines = [self.call("old", days=60), self.call("trial", cwd="/private/tmp/x"),
                 self.call("trial", cwd="C:\\Users" + "\\me\\AppData\\Local\\Temp\\x"),
                 self.line("user", "<command-name>/model</command-name>"), self.line("user", "안녕")]
        out = self.usage(lines)
        for name in ("old", "trial", "model"):
            self.assertIsNone(self.row(out, name))

    def test_shows_unused_installed_skill_and_reaction(self):
        (self.home / "skills/idle").mkdir(parents=True)
        (self.home / "skills/idle/SKILL.md").write_text("x")
        lines = [self.line("user", "병합해줘"), self.call("land"), self.line("user", "아니 12번만 🙏")]
        self.assertIn("idle (설치", self.usage(lines))
        out = self.usage(lines, "--name", "land")
        self.assertIn("요청: 병합해줘", out)
        self.assertIn("직후: 아니 12번만 🙏", out)


if __name__ == "__main__":
    unittest.main()
