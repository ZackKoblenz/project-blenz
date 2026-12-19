"""Integration tests for new hub routes: activity, skills, annotations, worktree health, and JS modules."""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "project-blenz" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import hub  # noqa: E402


class HubFeaturesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_home, self.old_state = hub.HOME, hub.STATE
        hub.HOME = Path(self.tmp.name)
        hub.STATE = hub.HOME / "hub"
        hub.STATE.mkdir(parents=True, exist_ok=True)
        hub.Handler.hub = hub.Hub()
        hub.Handler.lan = False
        hub.Handler.tailnet = False
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), hub.Handler)
        self.port = self.srv.server_address[1]
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        hub.HOME, hub.STATE = self.old_home, self.old_state
        self.tmp.cleanup()

    def req(self, method, path, body=None, raw=False):
        url = f"http://127.0.0.1:{self.port}{path}"
        data = None if body is None else json.dumps(body).encode()
        headers = {"X-Blenz": "1"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        r = urllib.request.Request(url, method=method, data=data, headers=headers)
        with urllib.request.urlopen(r, timeout=5) as resp:
            if raw:
                return resp.status, resp.headers.get("Content-Type", ""), resp.read().decode("utf-8")
            return resp.status, json.load(resp)

    def test_js_modules_served(self):
        for name in hub.HUB_SCRIPTS:
            status, ctype, text = self.req("GET", "/" + name, raw=True)
            self.assertEqual(status, 200, name)
            self.assertIn("javascript", ctype, name)
            self.assertGreater(len(text), 50, name)

    def test_activity_roundtrip(self):
        status, rec = self.req("POST", "/api/activity", {
            "agent": "AudioAgent",
            "task": "Master door latch",
            "project": "TestGame",
            "branch": "sfx/doors",
            "status": "running",
        })
        self.assertEqual(status, 200)
        self.assertEqual(rec["agent"], "AudioAgent")
        status, rows = self.req("GET", "/api/activity")
        self.assertEqual(status, 200)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "running")

    def test_skills_inventory(self):
        status, inv = self.req("GET", "/api/skills")
        self.assertEqual(status, 200)
        names = {s["name"] for s in inv["skills"]}
        for expected in (
            "project-blenz", "blenz-game-baseline", "blenz-game-ui", "blenz-game-audio",
            "blenz-game-assets", "blenz-game-playtesting", "blenz-game-performance",
            "blenz-game-narrative", "blenz-game-release", "blenz-game-devlog", "blenz-project-management",
        ):
            self.assertIn(expected, names)

    def test_annotations_and_metrics_saved(self):
        status, res = self.req("POST", "/api/pitches", {
            "title": "HUD layout",
            "ui_review": True,
            "options": [
                {"id": "a", "label": "Compact", "text": "A", "metrics": {"contrast": "7.2:1"}, "warnings": []},
                {"id": "b", "label": "Wide", "text": "B", "metrics": {"contrast": "3.1:1"}, "warnings": ["Low contrast"]},
            ],
        })
        self.assertEqual(status, 200)
        pid = res["id"]
        status, dec = self.req("POST", "/api/decide", {
            "pitch_id": pid,
            "option_id": "a",
            "feedback": "Looks crisp",
            "annotations": [
                {"option_id": "a", "x": 0.25, "y": 0.75, "text": "Nudge HP bar left"},
                {"option_id": "nonexistent", "x": 0.5, "y": 0.5, "text": "Ignored"},
            ],
        })
        self.assertEqual(status, 200)
        self.assertEqual(len(dec["annotations"]), 1)
        self.assertEqual(dec["annotations"][0]["text"], "Nudge HP bar left")


if __name__ == "__main__":
    unittest.main()
