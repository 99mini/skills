import json
import os
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills/skill-audit/scripts"))
import remind  # noqa: E402

NOW = datetime.now().astimezone()


@unittest.skipIf(os.name == "nt", "macOS 전용 기능")
class RemindTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        (self.home / "projects/p").mkdir(parents=True)
        self.got, self.status = [], 204
        test = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                test.got.append(json.loads(self.rfile.read(int(self.headers["Content-Length"])))["content"])
                self.send_response(test.status)
                self.end_headers()

            def log_message(self, *_):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        for target, name, value in ((remind, "WEBHOOK", self.home / "hook"), (remind, "STATE", self.home / "state.json"),
                                    (remind.usage, "HOME", self.home)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.address = f"http://127.0.0.1:{server.server_port}/api/webhooks/1/secret"
        remind.WEBHOOK.write_text(self.address)
        self.state()

    def state(self, days=1, **kw):
        remind.save({"told": [], "checked": (NOW - timedelta(days=days)).isoformat(), "failed": False, **kw})

    def install(self, name, days):
        # 대상을 읽을 수 없는 링크: 외장 디스크에 있는 저장소와 같다.
        link = self.home / "skills" / name
        link.parent.mkdir(exist_ok=True)
        link.symlink_to("/nonexistent/skill")
        at = (NOW - timedelta(days=days)).timestamp()
        os.utime(link, (at, at), follow_symlinks=False)

    def use(self, name, days=1):
        line = {"type": "assistant", "uuid": name, "sessionId": "s", "cwd": "/work", "timestamp": (NOW - timedelta(days=days)).isoformat(),
                "message": {"content": [{"type": "tool_use", "name": "Skill", "input": {"skill": name}}]}}
        with (self.home / "projects/p/a.jsonl").open("a") as f:
            f.write(json.dumps(line) + "\n")

    def run_once(self):
        with mock.patch("builtins.print"):
            return remind.run(pause=0)

    def test_tells_new_idle_once_without_names(self):
        self.install("private-name", 20)
        self.install("just-added", 3)
        self.install("busy", 20)
        self.use("busy")
        self.run_once()
        self.run_once()
        self.assertEqual(len(self.got), 1)
        self.assertIn("새로 1개", self.got[0])
        self.assertNotIn("private-name", self.got[0])

    def test_reminds_when_audit_is_old_and_not_after_recent_one(self):
        self.state(days=29)
        self.use("skill-audit", days=2)
        self.run_once()
        self.assertEqual(self.got, [])
        (self.home / "projects/p/a.jsonl").unlink()
        self.state(days=29)
        self.run_once()
        self.run_once()
        self.assertEqual(len(self.got), 1)
        self.assertIn("29일", self.got[0])

    def test_undelivered_is_told_later_and_hides_address(self):
        self.install("idle", 20)
        self.status = 500
        self.assertEqual(self.run_once(), 1)
        self.assertEqual(len(self.got), 3)
        self.assertNotIn("secret", remind.STATE.read_text())
        self.status = 204
        self.assertEqual(self.run_once(), 0)
        self.assertIn("새로 1개", self.got[-1])

    def test_failure_is_told_once_and_then_that_it_is_over(self):
        with mock.patch.object(remind, "look", side_effect=OSError("/private/path")):
            self.run_once()
            self.run_once()
        self.run_once()
        self.assertEqual(self.got, ["⚠️ 스킬 점검: 실패", "✅ 스킬 점검: 해결됨"])

    def test_accepts_only_webhook_addresses(self):
        self.assertTrue(remind.ADDRESS.fullmatch("https://discord.com/api/webhooks/1/a-b_c"))
        for bad in ("https://example.com/api/webhooks/1/a", "https://discord.com/api/webhooks/1/a\nx", "http://discord.com/api/webhooks/1/a"):
            self.assertFalse(remind.ADDRESS.fullmatch(bad))


if __name__ == "__main__":
    unittest.main()
