import json, subprocess, sys, tempfile, unittest
from pathlib import Path
CLI=Path(__file__).resolve().parents[1]/'scripts/knowledge.py'
class Workflow(unittest.TestCase):
 def test_intake_search_and_relation(self):
  with tempfile.TemporaryDirectory() as tmp:
   v=Path(tmp)/'vault'; v.mkdir()
   (v/'触觉仿真.md').write_text('# 触觉仿真\n')
   def run(*args, payload=None):
    p=subprocess.run([sys.executable,str(CLI),'--vault',str(v),*args],input=json.dumps(payload) if payload else None,text=True,capture_output=True)
    self.assertEqual(p.returncode,0,p.stderr)
    return json.loads(p.stdout)
   d=dict(title='指尖接触测量',url='https://example.org/paper?utm_source=feed',kind='论文',summary='比较触觉仿真和参考力',topics={'触觉仿真':'用于验证'},status='verified')
   first=run('add',payload=d)
   d['url']='https://example.org/paper'
   self.assertEqual(run('add',payload=d)['state'],'duplicate')
   found=run('search','触觉仿真')
   self.assertTrue(any(x['path']==first['path'] for x in found))
   self.assertTrue(any(x['relation']=='用于验证' for x in run('related','触觉仿真')))
   self.assertEqual(len(list(v.rglob('指尖接触测量*.md'))),1)
 def test_pending_and_no_made_up_summary(self):
  with tempfile.TemporaryDirectory() as tmp:
   v=Path(tmp)
   bad=dict(title='未读来源',url='https://example.org/article',kind='公众号',status='pending',summary='不能放这段')
   p=subprocess.run([sys.executable,str(CLI),'--vault',tmp,'add'],input=json.dumps(bad),text=True,capture_output=True)
   self.assertNotEqual(p.returncode,0)
   self.assertEqual(list(v.rglob('*.md')),[])
   bad['summary']=''
   p=subprocess.run([sys.executable,str(CLI),'--vault',tmp,'add'],input=json.dumps(bad),text=True,capture_output=True)
   self.assertEqual(p.returncode,0,p.stderr)
   self.assertIn('pending',(v / json.loads(p.stdout)['path']).read_text())
if __name__=='__main__': unittest.main()
