import json,os,sys,subprocess,tempfile,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class BackupTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.base=Path(self.tmp.name);self.home=self.base/'brain'
  self.env={**os.environ,'SECOND_BRAIN_HOME':str(self.home)}
  self.cli('setup.py')
 def tearDown(self):self.tmp.cleanup()
 def cli(self,script,*args,ok=True,env=None):
  p=subprocess.run([sys.executable,str(ROOT/'scripts'/script),*args],text=True,capture_output=True,env=env or self.env)
  if ok:self.assertEqual(p.returncode,0,p.stderr)
  else:self.assertNotEqual(p.returncode,0)
  return p
 def test_private_backup_restore(self):
  (self.home/'vault/knowledge/sources/demo.md').write_text('# Example evidence\nlocal only')
  (self.home/'wechat.json').write_text('do not copy')
  (self.home/'state/wechat-cursor.json').write_text('private cursor')
  (self.home/'state/qmd').mkdir()
  (self.home/'state/qmd/private-index').write_text('derived')
  out=self.base/'snapshot.zip'
  self.cli('backup.py','create','--output',str(out))
  with zipfile.ZipFile(out) as z:
   self.assertIn('vault/knowledge/sources/demo.md',z.namelist())
   self.assertNotIn('wechat.json',z.namelist())
   self.assertNotIn('state/wechat-cursor.json',z.namelist())
   self.assertFalse(any('qmd/' in x for x in z.namelist()))
  restored=self.base/'restored'
  self.cli('backup.py','restore','--archive',str(out),'--target',str(restored))
  self.assertEqual((restored/'vault/knowledge/sources/demo.md').read_text(),'# Example evidence\nlocal only')
  wid=json.loads((self.home/'state/workspace.json').read_text())['workspace_id']
  self.cli('onboard.py','guard','--workspace-id',wid,env={**self.env,'SECOND_BRAIN_HOME':str(restored)})
  self.cli('backup.py','restore','--archive',str(out),'--target',str(restored),ok=False)
 def test_corrupt_or_path_escape_backup_rejected(self):
  f=self.base/'bad.zip'
  with zipfile.ZipFile(f,'w') as z:
   z.writestr('manifest.json','{}');z.writestr('../escape','no')
  target=self.base/'nope'
  self.cli('backup.py','restore','--archive',str(f),'--target',str(target),ok=False)
  self.assertFalse((self.base/'escape').exists())
if __name__=='__main__':unittest.main()
