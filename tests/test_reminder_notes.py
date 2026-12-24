import json,os,pathlib,shutil,subprocess,sys,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from reminder_ledger import projection
NOW="2027-04-05T09:00:00+08:00"
NOTE="Choose three courses: EX101, EX102, EX103\nBring the checklist."
class TaskNoteTests(unittest.TestCase):
    def test_projection_explicit_note_only(self):
        ledger={"version":1,"revision":4,"tasks":[
            {"id":"one","title":"Example","due":NOW,"status":"todo","note":NOTE,"raw_chat":"DO NOT EXPORT"},
            {"id":"two","title":"Other","due":None,"status":"todo","note":None},
            {"id":"three","title":"Done","due":NOW,"status":"done","note":"not projected"},
        ],"receipts":[{"id":"private-receipt"}]}
        p=projection(ledger)
        self.assertEqual(p["revision"],4)
        self.assertEqual(p["tasks"][0],{"id":"one","title":"Example","due":NOW,"status":"todo","note":NOTE})
        self.assertEqual(p["tasks"][1]["note"],"")
        self.assertEqual(len(p["tasks"]),2)
        self.assertNotIn("private-receipt",json.dumps(p))
    def test_note_only_update_and_stale_protection(self):
        with tempfile.TemporaryDirectory() as d:
            env={**os.environ,"SECOND_BRAIN_REMINDER_HOME":d}
            for script,output in (("project_agenda.py","agenda.json"),("project_calendar.py","calendar-agenda.json")):
                with self.subTest(script=script):
                    path=pathlib.Path(d)/output
                    def run(p):return subprocess.run([sys.executable,str(ROOT/"adapters/macos"/script)],env=env,input=json.dumps(p),capture_output=True,text=True)
                    before={"revision":5,"tasks":[{"id":"one","title":"Example","due":NOW,"status":"todo"}]}
                    path.write_text(json.dumps(before)) # simulate previous schema
                    self.assertNotEqual(run(before).returncode,0)
                    note={"revision":6,"tasks":[{**before["tasks"][0],"note":NOTE}]}
                    self.assertEqual(run(note).returncode,0)
                    self.assertEqual(json.loads(path.read_text())["tasks"][0]["note"],NOTE)
                    self.assertIn("unchanged",run(note).stdout)
                    # Never let an old sender or same-revision conflicting note clear a saved note.
                    self.assertNotEqual(run(before|{"revision":7}).returncode,0)
                    self.assertNotEqual(run(note|{"revision":5}).returncode,0)
                    self.assertNotEqual(run({"revision":6,"tasks":[{**note["tasks"][0],"note":""}]}).returncode,0)
                    self.assertEqual(json.loads(path.read_text())["tasks"][0]["note"],NOTE)
                    # A deliberate new-revision clear is valid.
                    self.assertEqual(run({"revision":7,"tasks":[{**note["tasks"][0],"note":""}]}).returncode,0)
                    self.assertEqual(json.loads(path.read_text())["tasks"][0]["note"],"")
    @unittest.skipUnless(shutil.which("node"),"Node unavailable")
    def test_atoll_note_descriptor_uses_one_row_per_task(self):
        p={"revision":6,"tasks":[{"id":str(i),"title":"Example","due":NOW,"status":"todo","note":NOTE} for i in range(7)]}
        uri=(ROOT/"adapters/macos/agenda_descriptor.mjs").as_uri()
        js=f"import {{agendaDescriptor}} from {json.dumps(uri)}; const data={json.dumps(p)}; console.log(JSON.stringify(agendaDescriptor(data,{{bundleIdentifier:'org.example',experienceID:'test',timeZone:'Asia/Singapore'}})));"
        result=subprocess.run(["node","--input-type=module","-e",js],capture_output=True,text=True,check=True)
        desc=json.loads(result.stdout);rows=desc["descriptor"]["tab"]["sections"][0]["elements"]
        self.assertEqual(len(rows),6);self.assertEqual(desc["count"],7)
        self.assertIn(NOTE,rows[0]["text"])
        self.assertLessEqual(desc["descriptor"]["tab"]["preferredHeight"],380)
    def test_undated_note_only_in_atoll(self):
        p={"revision":1,"tasks":[{"id":"one","title":"Example","due":None,"status":"todo","note":NOTE}]}
        with tempfile.TemporaryDirectory() as td:
            for script,output,want in (("project_agenda.py","agenda.json",1),("project_calendar.py","calendar-agenda.json",0)):
                r=subprocess.run([sys.executable,str(ROOT/"adapters/macos"/script)],env={**os.environ,"SECOND_BRAIN_REMINDER_HOME":td},input=json.dumps(p),capture_output=True,text=True)
                self.assertEqual(r.returncode,0);self.assertEqual(len(json.loads((pathlib.Path(td)/output).read_text())["tasks"]),want)
