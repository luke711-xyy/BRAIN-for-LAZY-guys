import contextlib,io,json,os,pathlib,subprocess,sys,tempfile,time,unittest
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from collect_wechat import canonical,candidates,process_page
from import_candidates import intake
from wechat_delivery import key,resolve
from reminder_ledger import apply,digest
from work_focus import plan,commit
from runtime_receipts import record
from self_chat_reminders import command_text
NOW="2026-01-01T12:00:00+08:00"
def wrapper():
    return "https://weixin110.qq.com/cgi-bin/mmspamsupport-bin/newredirectconfirmcgi?click="+"a"*32+"&bankey="+"b"*32+"&midpagecode="+"c"*64+"&bancode="+"d"*32+"#wechat_redirect"
class WorkflowTests(unittest.TestCase):
    def test_confirmation_local_then_verified_target(self):
        u=wrapper();target="https://example.org/project"
        self.assertEqual(canonical(u),u)
        self.assertIsNone(canonical("https://example.org/project?access_token=private"))
        self.assertEqual(canonical("https://weixin.qq.com/sph/example"),"https://weixin.qq.com/sph/example")
        state={"candidates":[{"url":u,"title":"","kind":"WeChat external confirmation","status":"pending"}]};receipts={}
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):intake(pathlib.Path(td),state["candidates"])
            self.assertEqual(resolve(state,receipts,key(u),target),target)
            self.assertNotIn(u,json.dumps(state))
            self.assertEqual(intake(pathlib.Path(td),state["candidates"])[0]["state"],"added")
            self.assertEqual(intake(pathlib.Path(td),state["candidates"])[0]["state"],"duplicate")
    def test_media_local_only_and_cursor_stall(self):
        row={"id":{"talker":"owner","local_id":1,"message_token":"fixture"},"is_from_me":True,"kind":"image","images":[{"path":"/private/image"}]}
        p={"ok":True,"data":{"freshness":{"message_source":"live_message_db"},"query":{"cursor":{"next_after_message_token":"new"},"has_more":False},"messages":[row]}}
        s,n,more=process_page(p,"owner",{"cursor":"old","candidates":[]})
        self.assertEqual(len(s["media_candidates"]),1);self.assertNotIn("/private",json.dumps(s));self.assertEqual(s["candidates"],[])
        with self.assertRaises(ValueError):process_page(p,"owner",s)
    def test_event_and_fallback_task_exactly_once(self):
        ledger={"version":1,"revision":0,"tasks":[],"receipts":[]}
        c={"op":"add","source_id":"owner-message-fixture","expected_revision":0,"timezone":"Asia/Singapore","now":NOW,"fields":{"title":"Fixture","topic":"life","priority":"normal","due":"2026-01-01T18:00:00+08:00","repeat":"daily"},"explicit_reminder":True}
        a=apply(ledger,c);self.assertEqual(len(a["ledger"]["tasks"]),1)
        b=apply(a["ledger"],c);self.assertTrue(b["duplicate"]);self.assertEqual(b["ledger"],a["ledger"])
        with self.assertRaises(ValueError):apply(a["ledger"],{**c,"source_id":"other"})
        t=a["ledger"]["tasks"][0];t["due_automation_id"]="fixture-reminder"
        self.assertEqual(digest(a["ledger"],NOW,"Asia/Singapore"),[t])
        self.assertEqual(digest(a["ledger"],t["due"],"Asia/Singapore",independent_enabled=["fixture-reminder"]),[])
        z=apply(a["ledger"],{"op":"complete","source_id":"complete-fixture","expected_revision":1,"timezone":"Asia/Singapore","now":NOW,"task_id":t["id"]})
        self.assertEqual([x["status"] for x in z["ledger"]["tasks"]],["done","todo"])
        self.assertEqual(z["ledger"]["tasks"][1]["due"],"2026-01-02T18:00:00+08:00")
    def test_explicit_self_chat_task_command_only(self):
        r={"kind":"text","is_from_me":True,"text":"提醒我明天拿快递"}
        self.assertIsNotNone(command_text(r))
        self.assertIsNone(command_text(r|{"is_from_me":False}))
        self.assertIsNone(command_text(r|{"text":"https://example.org/project"}))
        self.assertIsNone(command_text(r|{"kind":"image"}))
    def test_incremental_focus_checkpoint_only(self):
        v={"id":"device","online":True,"sha256":"a"*64,"mtime":NOW}
        self.assertEqual(len(plan({},[v])["changed"]),1)
        with self.assertRaises(ValueError):commit({},[{**v,"expected_previous_sha256":None}],False)
        old=commit({},[v|{"expected_previous_sha256":None}],True)
        self.assertEqual(plan(old,[v])["unchanged"],["device"])
        self.assertEqual(plan(old,[{"id":"device","online":False}])["offline"],["device"])
        self.assertEqual(plan(old,[])["not_observed"],["device"])
    def test_real_runtime_receipts_no_duplicates(self):
        p={"kind":"clawbot_event","status":"verified","registration_id":"fixture-event","verification":"Actual owner test observed"}
        prior=record({},p)
        with self.assertRaises(ValueError):record(prior,p|{"registration_id":"another"})
        with self.assertRaises(ValueError):record({},{"kind":"self_chat_hourly","status":"verified","verification":"plan"})
        self.assertEqual(record(prior,{"kind":"clawbot_event","status":"disabled","reason":"owner opt out"})["clawbot_event"]["registration_id"],"fixture-event")
    def test_projection_revision_and_completion_only_fixture(self):
        with tempfile.TemporaryDirectory() as d:
            env={**os.environ,"SECOND_BRAIN_REMINDER_HOME":d}
            v={"revision":2,"tasks":[{"id":"test","title":"Fixture","due":NOW,"status":"todo","note":""}]}
            for script in ("project_agenda.py","project_calendar.py"):
                def run(x):return subprocess.run([sys.executable,str(ROOT/"adapters/macos"/script)],env=env,input=json.dumps(x),capture_output=True,text=True)
                self.assertEqual(run(v).returncode,0)
                self.assertIn("unchanged",run(v).stdout)
                self.assertNotEqual(run(v|{"revision":1}).returncode,0)
                self.assertNotEqual(run(v|{"tasks":[]}).returncode,0)
                self.assertEqual(run({"revision":3,"tasks":[]}).returncode,0)
if __name__=="__main__":unittest.main()
