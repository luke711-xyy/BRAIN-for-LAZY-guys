import sys, tempfile, unittest, json, subprocess
from pathlib import Path
from datetime import date
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from memory_layer import MemoryLedger
class MemoryLayerTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.db=self.root/'mem.sqlite'
  self.ledger=MemoryLedger(self.db)
  self.vault=self.root/'vault';self.vault.mkdir()
  self.insert('source1','2026-01-01','verified')
  self.insert('source2','2026-01-02','pending')
  self.insert('source3','2026-01-03','verified')
  self.ledger.sync(self.vault)
 def tearDown(self):self.ledger.close();self.tmp.cleanup()
 def insert(self,id,added,status):
  meta={'kg_id':id,'title':id,'status':status,'source':'https://example.org/'+id,'added':added,'relations':{'触觉仿真':'相关'}}
  (self.vault/(id+'.md')).write_text('---\n'+''.join(k+': '+json.dumps(v,ensure_ascii=False)+'\n' for k,v in meta.items())+'---\n# '+id,encoding='utf-8')
 def test_archive_is_reversible_and_preserves_source(self):
  before=(self.vault/'source1.md').read_bytes()
  self.ledger.set_tier('source1','cold','重复内容已巩固')
  self.assertEqual(self.ledger.get('source1')['tier'],'cold')
  self.assertEqual((self.vault/'source1.md').read_bytes(),before)
  self.ledger.record_access('source1','回答真实问题')
  self.assertEqual(self.ledger.get('source1')['tier'],'warm')
  self.ledger.sync(self.vault)
  self.assertEqual(self.ledger.get('source1')['access_count'],1)
 def test_pin_and_evidence_safety(self):
  self.ledger.pin('source1',True)
  with self.assertRaises(ValueError):self.ledger.set_tier('source1','cold','归档')
  with self.assertRaises(ValueError):self.ledger.add_claim('a','topic','status','x','source2','2026-01-01')
 def test_time_versioning_and_scope(self):
  self.ledger.add_claim('a','module','version','v1','source1','2026-01-10',scope='robot A')
  old_recorded=self.ledger.claims_as_of('2026-01-31')[0]['recorded_at']
  with self.assertRaises(ValueError):self.ledger.add_claim('b','module','version','v2','source3','2026-02-01',scope='robot B',supersedes='a')
  self.ledger.add_claim('b','module','version','v2','source3','2026-02-01',scope='robot A',supersedes='a')
  self.assertEqual([x['value'] for x in self.ledger.claims_as_of('2026-01-31')],['v1'])
  self.assertEqual([x['value'] for x in self.ledger.claims_as_of('2026-02-01')],['v2'])
  self.assertEqual([x['value'] for x in self.ledger.claims_as_of('2026-02-01', known_at=old_recorded)],['v1'])
 def test_observations_require_sources(self):
  with self.assertRaises(ValueError): self.ledger.observe('o','触觉仿真','not verified',['source2'])
  self.ledger.observe('o','触觉仿真','verified observation',['source1','source3'])
  self.assertEqual(len(self.ledger.observations()),1)
 def test_observe_cli(self):
  payload={'id':'cli','topic':'触觉仿真','text':'observation','source_ids':['source1']}
  p=subprocess.run([sys.executable,str(Path(__file__).resolve().parents[1]/'scripts/memory_layer.py'),'--vault',str(self.vault),'--db',str(self.db),'observe'],input=json.dumps(payload),text=True,capture_output=True)
  self.assertEqual(p.returncode,0,p.stderr)
 def test_maintenance_apply_and_reverse(self):
  r=self.ledger.maintain(date(2026,12,23),set(),apply=False)
  self.assertTrue(r['proposals'])
  self.assertEqual(self.ledger.get('source1')['tier'],'hot')
  r=self.ledger.maintain(date(2026,12,23),set(),apply=True)
  self.assertEqual(self.ledger.get('source1')['tier'],'warm')
  self.ledger.record_access('source1','used')
  self.assertEqual(self.ledger.get('source1')['tier'],'hot')
 def test_proposals_only(self):
  p=self.ledger.propose(date(2026,12,23),set())
  self.assertTrue(p)
  self.assertEqual(self.ledger.get('source1')['tier'],'hot')
if __name__=='__main__':unittest.main()
