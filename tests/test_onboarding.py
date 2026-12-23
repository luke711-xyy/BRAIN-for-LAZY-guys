import json,os,sys,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class WizardTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.home=Path(self.tmp.name)/"brain"
  self.env={**os.environ,"SECOND_BRAIN_HOME":str(self.home)}
 def tearDown(self):self.tmp.cleanup()
 def runcli(self,script,*args,payload=None,ok=True):
  p=subprocess.run([sys.executable,str(ROOT/"scripts"/script),*args],text=True,input=json.dumps(payload) if payload is not None else None,capture_output=True,env=self.env)
  if ok:self.assertEqual(p.returncode,0,p.stderr)
  else:self.assertNotEqual(p.returncode,0)
  return json.loads(p.stdout) if p.returncode==0 and p.stdout.strip().startswith("{") else p.stdout
 def setup_brain(self):self.runcli("setup.py")
 def profile(self,daily=True,weekly=True):
  return {"interests":["Robotics","Digital fabrication"],"active_topics":["Robotics"],"timezone":"Asia/Singapore","source":"manual","qmd_requested":False,"daily":{"enabled":daily,"time":"19:00"},"weekly":{"enabled":weekly,"day":"Sunday","time":"17:00"}}
 def sources(self):
  ids=[]
  for i in range(3):
   self.runcli("knowledge.py","add",payload={"title":f"Synthetic article {i}","url":f"https://example.org/paper{i}","kind":"paper","status":"verified","summary":"Synthetic evidence.","topics":{"Research":"test"}})
  for f in (self.home/"vault/knowledge/sources").glob("*.md"):
   ids.append(f.stem.split()[-1])
  return ids
 def test_first_run_asks_and_never_claims_scheduler(self):
  a=self.runcli("onboard.py","status")
  self.assertEqual(a["next_step"],"choose_workspace")
  self.setup_brain()
  b=self.runcli("onboard.py","status")
  self.assertEqual(b["next_step"],"ask_profile")
  self.runcli("onboard.py","profile",payload=self.profile())
  c=self.runcli("onboard.py","status")
  self.assertEqual(c["next_step"],"research_seed_sources")
  self.assertFalse(c["ready"])
  self.assertEqual(c["schedules"]["daily"]["status"],"requested")
 def test_seed_sample_and_verified_schedule(self):
  self.setup_brain();self.runcli("onboard.py","profile",payload=self.profile())
  ids=self.sources()
  self.runcli("onboard.py","seed",payload={"source_ids":ids})
  s=self.runcli("onboard.py","status");self.assertEqual(s["next_step"],"deliver_sample_report")
  report=self.home/"vault/reports/sample/first.md"
  report.parent.mkdir(exist_ok=True)
  report.write_text("# Sample\n"+"\n".join(ids),encoding="utf-8")
  self.runcli("onboard.py","sample",payload={"path":"reports/sample/first.md","delivered":True})
  s=self.runcli("onboard.py","status");self.assertFalse(s["ready"]);self.assertEqual(s["next_step"],"register_or_verify_schedules")
  self.runcli("onboard.py","schedule",payload={"kind":"daily","status":"created","task_id":"fake-host-id","next_run":"2026-12-23T19:00:00+08:00","verified":True})
  self.runcli("onboard.py","schedule",payload={"kind":"weekly","status":"unsupported","reason":"No weekly scheduler on this host"})
  self.assertTrue(self.runcli("onboard.py","status")["ready"])
  self.runcli("onboard.py","profile",payload=self.profile())
  self.assertEqual(self.runcli("onboard.py","status")["schedules"]["daily"]["task_id"],"fake-host-id")
 def test_pause_resume_and_remove_recreate(self):
  self.setup_brain();self.runcli("onboard.py","profile",payload=self.profile())
  ids=self.sources();self.runcli("onboard.py","seed",payload={"source_ids":ids})
  report=self.home/"vault/reports/sample/first.md";report.write_text("# Sample\n"+"\n".join(ids),encoding="utf-8")
  self.runcli("onboard.py","sample",payload={"path":"reports/sample/first.md","delivered":True})
  receipt={"kind":"daily","status":"created","task_id":"ABC","next_run":"2026-12-24T19:00:00+08:00","verified":True}
  self.runcli("onboard.py","schedule",payload=receipt)
  self.runcli("onboard.py","profile",payload=self.profile(daily=False))
  self.runcli("onboard.py","schedule",payload={"kind":"daily","status":"disabled","verified":False,"disposition":"removed"},ok=False)
  s=self.runcli("onboard.py","schedule",payload={"kind":"daily","status":"disabled","verified":True,"disposition":"paused"})
  self.assertEqual(s["schedules"]["daily"]["existing_task_id"],"ABC")
  s=self.runcli("onboard.py","profile",payload=self.profile())
  self.assertEqual(s["schedules"]["daily"]["existing_task_id"],"ABC")
  self.runcli("onboard.py","schedule",payload={**receipt,"task_id":"duplicate"},ok=False)
  self.runcli("onboard.py","schedule",payload=receipt)
  self.runcli("onboard.py","profile",payload=self.profile(daily=False))
  s=self.runcli("onboard.py","schedule",payload={"kind":"daily","status":"disabled","verified":True,"disposition":"removed"})
  self.assertNotIn("existing_task_id",s["schedules"]["daily"])
  self.runcli("onboard.py","profile",payload=self.profile())
  self.runcli("onboard.py","schedule",payload={**receipt,"task_id":"replacement"})
 def test_documented_clone_target_matches_skill(self):
  for filename in ("README.md","README.zh-CN.md"):
   doc=(ROOT/filename).read_text(encoding="utf-8")
   self.assertIn("git clone https://github.com/luke711-xyy/BRAIN-for-LAZY-guys.git second-brain-skill\ncd second-brain-skill",doc)
  self.assertIn("\nname: second-brain-skill\n",(ROOT/"SKILL.md").read_text(encoding="utf-8"))
 def test_pending_not_seed_and_receipt_required(self):
  self.setup_brain();self.runcli("onboard.py","profile",payload=self.profile())
  self.runcli("onboard.py","seed",payload={"source_ids":["missing"]},ok=False)
  self.runcli("onboard.py","schedule",payload={"kind":"daily","status":"created","task_id":"fake","next_run":"tomorrow","verified":False},ok=False)
  self.runcli("onboard.py","schedule",payload={"kind":"daily","status":"created","task_id":"fake","next_run":"2026-12-23T19:00:00+08:00","verified":True},ok=False)
 def test_missing_vault_fails_closed(self):
  self.setup_brain();s=self.runcli("onboard.py","status")
  wid=s["workspace_id"]
  (self.home/"vault").rename(self.home/"vault-away")
  self.runcli("onboard.py","guard","--workspace-id",wid,ok=False)
  self.runcli("setup.py",ok=False)
  self.assertFalse((self.home/"vault").exists())
 def test_partial_sample_must_be_refreshed_after_more_seed_sources(self):
  self.setup_brain();self.runcli("onboard.py","profile",payload=self.profile())
  ids=self.sources()
  self.runcli("onboard.py","seed",payload={"source_ids":ids[:1]})
  report=self.home/"vault/reports/sample/partial.md"
  report.parent.mkdir(exist_ok=True);report.write_text("# Partial\n"+ids[0],encoding="utf-8")
  self.runcli("onboard.py","sample",payload={"path":"reports/sample/partial.md","delivered":True})
  self.runcli("onboard.py","seed",payload={"source_ids":ids[1:]})
  self.assertEqual(self.runcli("onboard.py","status")["next_step"],"deliver_sample_report")
 def test_fallback_needs_explicit_acceptance_when_qmd_requested(self):
  self.setup_brain();p=self.profile();p["qmd_requested"]=True;self.runcli("onboard.py","profile",payload=p)
  self.runcli("onboard.py","retrieval",payload={"mode":"fts-fallback","verified":True,"query":"test"},ok=False)
  self.runcli("onboard.py","retrieval",payload={"mode":"fts-fallback","verified":True,"query":"test","fallback_accepted":True})
 def test_scheduler_opt_out_and_change_reuse(self):
  self.setup_brain();self.runcli("onboard.py","profile",payload=self.profile(daily=False,weekly=False))
  self.assertEqual(self.runcli("onboard.py","status")["schedules"]["daily"]["status"],"disabled")
  self.runcli("onboard.py","schedule",payload={"kind":"daily","status":"created","task_id":"fake","next_run":"2026-12-23T19:00:00+08:00","verified":True},ok=False)
if __name__=="__main__":unittest.main()
