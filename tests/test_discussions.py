import os,sys,json,tempfile,subprocess,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class DiscussionTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.base=Path(self.tmp.name);self.home=self.base/'brain'
  self.env={**os.environ,'SECOND_BRAIN_HOME':str(self.home)}
  self.cli('setup.py')
  self.cli('knowledge.py','add',data={'title':'Illustrative evidence','url':'https://example.org/evidence','status':'verified','summary':'Example fixture only'})
  import hashlib
  self.sid=hashlib.sha256(b'https://example.org/evidence').hexdigest()[:14]
  self.d={'question':'What follows from this evidence?','topics':['Research'],'entries':[{'type':'verified_fact','text':'An example fact','source_ids':[self.sid]},{'type':'hypothesis','text':'A conjecture'}]}
 def tearDown(self):self.tmp.cleanup()
 def cli(self,script,*args,data=None,ok=True):
  p=subprocess.run([sys.executable,str(ROOT/'scripts'/script),*args],input=json.dumps(data) if data is not None else '',text=True,capture_output=True,env=self.env)
  if ok:self.assertEqual(p.returncode,0,p.stderr)
  else:self.assertNotEqual(p.returncode,0)
  return p
 def test_owner_agreement_history_and_withdrawal(self):
  self.cli('discussion.py','draft','demo',data=self.d)
  self.cli('discussion.py','confirm','demo',data={'owner_feedback':'yes'},ok=False)
  self.cli('discussion.py','confirm','demo',data={'confirmed_by_owner':True,'owner_feedback':'I agree with this interpretation'})
  self.cli('discussion.py','revise','demo',data=self.d)
  self.cli('discussion.py','withdraw','demo',data={'reason':'Not supported'})
  h=json.loads(self.cli('discussion.py','show','demo').stdout)
  self.assertEqual([v['status'] for v in h['versions']],['draft','confirmed','draft','withdrawn'])
  self.assertIn('discussion_withdrawn',(self.home/'vault/knowledge/discussions/demo.md').read_text())
 def test_invalid_fact_and_pending_rejected(self):
  self.d['entries'][0]['source_ids']=['unknown']
  self.cli('discussion.py','draft','demo',data=self.d,ok=False)
  self.d['entries'][0]['source_ids']=[]
  self.cli('discussion.py','draft','demo',data=self.d,ok=False)
 def test_draft_is_not_default_retrieval_and_backup_has_history(self):
  self.cli('discussion.py','draft','demo',data=self.d)
  r=json.loads(self.cli('hybrid_search.py','search','What follows from this evidence?').stdout)
  self.assertNotIn('discussion',[x['kind'] for x in r['results']])
  out=self.base/'checkpoint.zip';self.cli('backup.py','create','--output',str(out))
  with zipfile.ZipFile(out) as z:self.assertIn('state/discussions/demo.json',z.namelist())
  self.cli('discussion.py','confirm','demo',data={'confirmed_by_owner':True,'owner_feedback':'Agreed'})
  r=json.loads(self.cli('hybrid_search.py','search','What follows from this evidence?').stdout)
  self.assertEqual(r['results'][0]['status'],'discussion_confirmed')
if __name__=='__main__':unittest.main()
