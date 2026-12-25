import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
from reminder_ledger import digest, digest_plan

NOW = "2027-01-02T22:00:00+08:00"
TZ = "Asia/Singapore"

def task(id, due, status="todo", **extra):
    return {"id": id, "title": f"Fixture {id}", "due": due, "status": status,
            "priority": "normal", "note": "", **extra}

class ReminderDigestTests(unittest.TestCase):
    def test_all_overdue_and_next_six_hours_across_midnight(self):
        ledger = {"tasks": [
            task("old", "2026-12-30T12:00:00+08:00"),
            task("yesterday", "2027-01-01T20:00:00+08:00"),
            task("today", "2027-01-02T08:00:00+08:00"),
            task("now", NOW, due_automation_id="verified-job"),
            task("edge", "2027-01-03T04:00:00+08:00"),
            task("later", "2027-01-03T04:01:00+08:00"),
            task("undated", None),
            task("done", "2026-12-31T08:00:00+08:00", "done"),
            task("cancelled", "2026-12-31T08:00:00+08:00", "cancelled"),
        ]}
        self.assertEqual([t["id"] for t in digest(ledger, NOW, TZ, independent_enabled=["verified-job"])],
                         ["old","yesterday","today","edge"])
        # No double delivery, but do not suppress the due job without a verified ID.
        self.assertIn("now", [t["id"] for t in digest(ledger, NOW, TZ)])
        self.assertIn("undated", [t["id"] for t in digest(ledger, NOW, TZ, daily=True)])
        self.assertEqual(ledger["tasks"][0]["status"], "todo")

    def test_owner_selected_heartbeat_even_when_empty(self):
        ledger = {"tasks": []}
        self.assertEqual(digest_plan(ledger, NOW, TZ, always_send=True),
                         {"send":True,"items":[],"reason":"no_overdue_or_upcoming"})
        self.assertEqual(digest_plan(ledger, NOW, TZ, always_send=False)["send"], False)

    def test_heartbeat_when_independent_due_is_suppressed(self):
        ledger = {"tasks":[task("now",NOW,due_automation_id="verified-job")]}
        plan = digest_plan(ledger, NOW, TZ, always_send=True, independent_enabled=["verified-job"])
        self.assertTrue(plan["send"])
        self.assertEqual(plan["items"], [])
        self.assertEqual(plan["reason"],"independent_due")
