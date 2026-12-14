"""append_many 的回归：序号、保留窗口、终态与空批。"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.services.event_journal import EventJournal  # noqa: E402


class BatchAppendTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(__file__).resolve().parent / "_batch_tmp"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.db = self.dir / (self.id().replace(".", "_") + ".db")
        if self.db.exists():
            self.db.unlink()

    def tearDown(self):
        try:
            self.db.unlink()
        except FileNotFoundError:
            pass

    def test_batch_keeps_order_and_sequence(self):
        j = EventJournal(self.db, max_events=100)
        j.create("job")
        self.assertEqual(j.append_many("job", [{"i": i} for i in range(5)]), 5)
        rows = j.read_after("job", 0)
        self.assertEqual([s for s, _ in rows], [1, 2, 3, 4, 5])
        self.assertEqual([p["i"] for _, p in rows], [0, 1, 2, 3, 4])

    def test_batch_retention_keeps_window(self):
        j = EventJournal(self.db, max_events=4)
        j.create("job")
        j.append_many("job", [{"i": i} for i in range(10)])
        self.assertEqual([s for s, _ in j.read_after("job", 0)], [7, 8, 9, 10])

    def test_batch_rejected_after_terminal(self):
        j = EventJournal(self.db, max_events=10)
        j.create("job")
        j.transition("job", {"status": "failed", "error": "boom"})
        with self.assertRaises(ValueError):
            j.append_many("job", [{"i": 1}])

    def test_empty_batch_is_noop(self):
        j = EventJournal(self.db, max_events=10)
        j.create("job")
        self.assertIsNone(j.append_many("job", []))
        self.assertEqual(j.read_after("job", 0), [])

    def test_batch_is_atomic_on_bad_payload(self):
        j = EventJournal(self.db, max_events=10, max_bytes=64)
        j.create("job")
        with self.assertRaises(ValueError):
            j.append_many("job", [{"ok": 1}, {"big": "x" * 200}])
        self.assertEqual(j.read_after("job", 0), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
