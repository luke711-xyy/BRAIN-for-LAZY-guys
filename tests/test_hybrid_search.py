import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from hybrid_search import merge_ranked
class HybridPolicyTests(unittest.TestCase):
 def setUp(self):
  self.docs={
    'a.md':{'title':'ALPHA: closed-loop control','status':'verified','source':'https://example.org/a','kind':'论文','tier':'cold'},
    'b.md':{'title':'BETA: control','status':'verified','source':'https://example.org/b','kind':'论文','tier':'hot'},
    'c.md':{'title':'unverified story','status':'pending','source':'https://example.org/c','kind':'公众号','tier':'hot'},
    'research.md':{'title':'operational note','status':'reference','source':'','kind':'operational','tier':'hot'},
  }
 def test_exact_cold_cannot_be_hidden(self):
  result=merge_ranked('ALPHA',['a.md','b.md'],['b.md','a.md','c.md'],self.docs,5)
  self.assertEqual(result[0]['path'],'a.md')
  self.assertNotIn('c.md',[x['path'] for x in result])
 def test_pending_and_operational_separate(self):
  self.assertEqual(merge_ranked('sensor',['research.md','c.md'],[],self.docs,5),[])
  self.assertEqual(merge_ranked('sensor',['c.md'],[],self.docs,5,include_pending=True)[0]['path'],'c.md')
 def test_semantic_only_and_history(self):
  result=merge_ranked('how to hold a changing object',[],['a.md'],self.docs,5,history=True)
  self.assertEqual(result[0]['path'],'a.md')
  self.assertEqual(result[0]['tier'],'cold')
if __name__=='__main__':unittest.main()
