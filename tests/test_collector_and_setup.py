import os,sys,json,subprocess,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from collect_wechat import canonical,candidates,process_page
from import_candidates import intake
class CollectorTests(unittest.TestCase):
 def test_public_url_and_privacy(self):
  self.assertEqual(canonical("https://mp.weixin.qq.com/s/demo?utm_source=feed"),"https://mp.weixin.qq.com/s/demo")
  self.assertIsNone(canonical("https://mp.weixin.qq.com.evil.invalid/s/demo"))
  self.assertIsNone(canonical("https://mp.weixin.qq.com/s/demo?token=secret"))
  def row(id,kind,**kwargs):return {"id":{"talker":id},"is_from_me":True,"kind":kind,**kwargs}
  payload={"ok":True,"data":{"messages":[row("self","link",link={"title":"Sample article","url":"https://mp.weixin.qq.com/s/demo"}),row("self","text",text="https://mp.weixin.qq.com/s/demo"),row("other","link",link={"url":"https://mp.weixin.qq.com/s/private"}),row("self","image",images=[{"path":"/private/image"}])]}}
  self.assertEqual(candidates(payload,"self"),[{"title":"Sample article","url":"https://mp.weixin.qq.com/s/demo","kind":"WeChat article","status":"pending"}])
 def test_scope_requires_exact(self):
  p={"ok":True,"data":{"freshness":{"message_source":"live_message_db"},"query":{"cursor":{"next_after_message_token":"opaque"},"has_more":False},"messages":[{"id":{"talker":"other"},"is_from_me":True,"kind":"text","text":"private"}]}}
  with self.assertRaises(ValueError):process_page(p,"self",{"cursor":"old","candidates":[]})
 def test_candidate_import_and_duplicate(self):
  with tempfile.TemporaryDirectory() as d:
   v=Path(d)
   rows=[{"url":"https://example.org/sample","title":"Sample","status":"pending","kind":"reference"}]
   self.assertEqual(intake(v,rows)[0]['state'],'added')
   self.assertEqual(intake(v,rows)[0]['state'],'duplicate')
   with self.assertRaises(ValueError):intake(v,[{"url":"https://example.org/other","raw_chat":"not permitted"}])
class SetupTests(unittest.TestCase):
 def test_new_workspace_and_fts_fallback(self):
  with tempfile.TemporaryDirectory() as d:
   env={**os.environ,"SECOND_BRAIN_HOME":d}
   root=Path(__file__).resolve().parents[1]
   subprocess.run([sys.executable,str(root/'scripts/setup.py')],env=env,check=True,capture_output=True)
   self.assertTrue((Path(d)/'vault/knowledge/topics/Research.md').is_file())
   self.assertFalse(json.loads((Path(d)/'settings.json').read_text())['daily_report_enabled'])
   source={"title":"Example robot control","url":"https://example.org/control","status":"verified","summary":"A synthetic test statement about control.","topics":{"Research":"example"}}
   subprocess.run([sys.executable,str(root/'scripts/knowledge.py'),"add"],env=env,input=json.dumps(source),check=True,text=True,capture_output=True)
   x=subprocess.check_output([sys.executable,str(root/'scripts/hybrid_search.py'),"search","Example robot control"],env=env,text=True)
   result=json.loads(x)
   self.assertEqual(result["mode"],"fts-fallback")
   self.assertEqual(result["results"][0]["title"],source["title"])
if __name__=="__main__":unittest.main()
