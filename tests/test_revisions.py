"""Run with python tests/test_revisions.py. No live hub or real pitches required."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/project-blenz/scripts"))
import hub


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state = patch.object(hub, "STATE", Path(tmp.name) / "hub")
        state.start()
        self.addCleanup(state.stop)
        self.board = hub.Hub()
        self.pitch = {"title": "Doors", "project_path": tmp.name,
                      "options": [{"id": "old", "text": "Oak"}, {"id": "new", "text": "Pine"}]}

    def test_revision_and_follow_up(self):
        self.pitch["id"] = "x" * 60
        parent = self.board.add_pitch(self.pitch)
        for bad in ("   ", None, []):
            with self.assertRaises(ValueError):
                self.board.decide({"pitch_id": parent, "action": "revise", "feedback": bad})
        decision = self.board.decide({"pitch_id": parent, "action": "revise", "feedback": " Try ash "})
        self.assertEqual(decision["action"], "revise")
        self.assertIsNone(decision["approved"])
        self.assertEqual(decision["feedback"], "Try ash")
        self.assertEqual(len(decision["rejected"]), 2)
        with self.assertRaises(FileExistsError):
            self.board.decide({"pitch_id": parent, "option_id": "old"})
        child = self.board.add_pitch(dict(self.pitch, parent_id=parent))
        self.assertNotEqual(parent, child)
        self.assertEqual(self.board.decide({"pitch_id": child, "option_id": "new"})["approved"]["id"], "new")
        rounds = {p["id"]: p for p in self.board.pitches()}
        self.assertEqual(rounds[child]["parent_id"], parent)
        self.assertEqual(rounds[parent]["decision"], decision)

    def test_parent_must_exist_in_project(self):
        root = Path(self.pitch["project_path"])
        for repo in ("first", "other"):
            subprocess.run(["git", "init", "-q", str(root / repo)], check=True)
        parent = self.board.add_pitch(dict(self.pitch, project_path=str(root / "first")))
        self.board.add_pitch(dict(self.pitch, project_path=str(root / "first"), parent_id=parent))
        for bad in (parent, "missing", "../" + parent, ""):
            with self.assertRaises(ValueError):
                self.board.add_pitch(dict(self.pitch, project_path=str(root / "other"), parent_id=bad))

    def test_selection_order_and_validation(self):
        for mode in ("multiple", "rank"):
            pid = self.board.add_pitch(dict(self.pitch, mode=mode))
            for ids in (None, [], ["old", "old"], ["x"], [[]], "new"):
                with self.assertRaises(ValueError):
                    self.board.decide({"pitch_id": pid, "option_ids": ids})
            if mode == "rank":
                with self.assertRaises(ValueError):
                    self.board.decide({"pitch_id": pid, "option_ids": ["old"]})
            ids = ["new", "old"] if mode == "rank" else ["new"]
            d = self.board.decide({"pitch_id": pid, "option_ids": ids})
            self.assertEqual([o["id"] for o in d["selected"]], ids)
            self.assertEqual(d["approved"]["id"], "new")
            self.assertEqual(len(d["rejected"]), 2 - len(ids))
        for extra in ({"agent": "x" * 101}, {"mode": "bad"}, {"blind": "true"}):
            with self.assertRaises(ValueError):
                self.board.add_pitch(dict(self.pitch, **extra))

    def test_blind_reveal(self):
        model = Path(self.pitch["project_path"]) / "secret.glb"
        model.touch()
        self.pitch["options"][0].update(label="Secret", file=str(model), note="Old one", current=True)
        del self.pitch["options"][0]["text"]
        pid = self.board.add_pitch(dict(self.pitch, blind=True, agent="Codex", task="door", branch="secret"))
        pending = self.board.pitches()[0]
        self.assertEqual(pending, self.board.pitches()[0])
        self.assertFalse({"agent", "task", "branch", "worktree", "project_name"} & pending.keys())
        candidates = {o["kind"]: o for o in pending["options"]}
        self.assertEqual(candidates["text"]["text"], "Pine")
        item = candidates["model"]
        self.assertEqual(set(item), {"id", "label", "kind", "name"})
        self.assertNotEqual(item["id"], "old")
        self.assertEqual(self.board.pitch_file(pid, item["id"]), model)
        self.assertTrue(item["name"].endswith(".glb"))
        self.assertNotIn("secret", item["name"])
        self.assertNotEqual(item["label"], "Secret")
        d = self.board.decide({"pitch_id": pid, "option_id": item["id"]})
        self.assertEqual(d["approved"]["original_id"], "old")
        self.assertEqual(d["approved"]["file"], str(model))
        self.assertEqual(self.board.pitches()[0]["agent"], "Codex")


if __name__ == "__main__":
    unittest.main()
