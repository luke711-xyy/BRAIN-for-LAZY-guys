"""Local QMD hybrid retrieval plus exact FTS and auditable lifecycle ranking."""
import argparse,json,os,re,subprocess,sys,tempfile
from datetime import date
from pathlib import Path
from urllib.parse import unquote
import knowledge
from memory_layer import MemoryLedger
from settings import DATA_HOME as ROOT, VAULT, STATE as DATA_STATE, RUNTIME
STATE=DATA_STATE/'qmd'
QMD=RUNTIME/'node_modules/.bin/qmd'
MODEL='hf:Qwen/Qwen3-Embedding-0.6B-GGUF/Qwen3-Embedding-0.6B-Q8_0.gguf'
CORPUS=STATE/'corpus'
COLLECTION='second-brain'
def env():
 return {**os.environ,'QMD_CONFIG_DIR':str(STATE/'config'),'XDG_CACHE_HOME':str(STATE/'cache'),'QMD_FORCE_CPU':'1','QMD_EMBED_MODEL':MODEL}
def qmd(args,timeout=150):
 r=subprocess.run([str(QMD),*args],capture_output=True,text=True,env=env(),timeout=timeout)
 if r.returncode:raise RuntimeError("QMD command failed")
 return r.stdout
def is_operational(path,title):
 return (path.startswith(('reports/','workflow/')) or '/晚报/' in path or '/周报/' in path or '研究追踪说明' in title or '研究关注主题' in title or '知识图谱导航' in title or '知识生命周期与检索架构调研' in title or 'SOP' in title or '第一批' in title or '研究解读' in title)
def docmap(vault,ledger):
 states={x['id']:x for x in ledger.all()}
 out={}
 for path,title,_,m in knowledge.docs(vault):
  s=states.get(m.get('kg_id'),{})
  kind='operational' if is_operational(path,title) else m.get('kind','笔记')
  out[path]={'title':title,'status':m.get('status','reference'),'source':m.get('source',''),'kind':kind,'tier':s.get('tier','hot'),'pinned':bool(s.get('pinned')),'id':m.get('kg_id',''),'topics':list(m.get('relations',{})),'derived_sources':m.get('derived_sources',[])}
 return out
def sync_projection(vault,docs):
 CORPUS.mkdir(parents=True,exist_ok=True)
 known=set()
 for rel,d in docs.items():
  if d['kind']=='operational' or d['status'] in {'discussion_draft','discussion_withdrawn','review_required'}:continue
  p=CORPUS/rel
  src=vault/rel
  if src.is_symlink() or p.is_symlink():raise ValueError("Symlink rejected")
  known.add(rel);p.parent.mkdir(parents=True,exist_ok=True)
  data=src.read_bytes()
  if not p.exists() or p.read_bytes()!=data:
   with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
    f.write(data);n=f.name
   os.replace(n,p)
 # Only remove derived projection entries absent from the source vault.
 for p in CORPUS.rglob('*.md'):
  if p.is_file() and not p.is_symlink() and p.relative_to(CORPUS).as_posix() not in known:p.unlink()
 return len(known)
def merge_ranked(query,lex,vec,docs,k,include_pending=False,history=False,include_operational=False):
 lex=list(dict.fromkeys(lex));vec=list(dict.fromkeys(vec))
 lr={x:i+1 for i,x in enumerate(lex)};vr={x:i+1 for i,x in enumerate(vec)};out=[]
 q=query.strip().casefold()
 for p in set(lr)|set(vr):
  d=docs.get(p)
  if not d or d['status'] in {'discussion_draft','discussion_withdrawn'} or (d['kind']=='operational' and not include_operational) or (d['status'] in {'pending','review_required'} and not include_pending):continue
  l=lr.get(p);v=vr.get(p)
  score=(1/(25+l) if l else 0)+(1.6/(25+v) if v else 0)
  # Strong exact paper-name or URL match survives archive age.
  title=d['title'].casefold()
  exact=bool(q and (title==q or (title.startswith(q) and (len(title)==len(q) or title[len(q)] in ':： -｜|（(')) or d.get('source','').casefold()==q))
  if exact:score+=0.12
  if not history and not exact:score*= {'hot':1.0,'warm':0.96,'cold':0.88}.get(d.get('tier'),1)
  if d['status']=='verified':score*=1.08
  if d['status']=='pending':score*=0.6
  out.append({'path':p,**d,'rank_score':round(score,5),'exact':exact,'retrieval':{'lex':l,'qmd':v}})
 return sorted(out,key=lambda x:(-x['rank_score'],x['path']))[:k]
def result_path(h,collection):
 f=h.get('file','')
 pref='qmd://'+collection+'/'
 if f.startswith(pref):return unquote(f[len(pref):])
 return None
def search(vault,ledger,query,k,collection=COLLECTION,history=False,include_pending=False,deep=False,as_of=None,known_at=None):
 docs=docmap(vault,ledger)
 con,entries=knowledge.build(vault)
 try:lex=[x['path'] for x in knowledge.search(con,query)]
 finally:con.close()
 query=' '.join(query.split()).replace('"','').replace('“','').replace('”','')[:1000]
 if not query:return {'mode':'none','results':[]}
 try:
  owner=STATE/'vault-root.txt'
  if not owner.is_file() or owner.read_text().strip()!=str(vault.resolve()):raise RuntimeError('QMD index is not bound to this vault')
  args=['query','lex: '+query+'\nvec: '+query,'-c',collection,'-n',str(max(20,k*4)),'--format','json']
  if not deep:args.append('--no-rerank')
  results=json.loads(qmd(args,timeout=180))
  v=[result_path(x,collection) for x in results];v=[x for x in v if x in docs]
  mode='qmd-hybrid' if not deep else 'qmd-hybrid-rerank'
 except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired):
  v=[];mode='fts-fallback'
 merged=merge_ranked(query,lex,v,docs,k,include_pending,history or bool(as_of))
 for r in merged:
  src=vault/r['path']
  if src.is_file():
   # Read prompt-ready excerpt from actual source, not derived index.
   text=src.read_text(encoding='utf-8-sig')
   r['excerpt']=(text.split('## Summary and evidence',1)[-1].split('## Graph relations',1)[0])[:950]
 ids={r.get('id') for r in merged}|{i for r in merged for i in r.get('derived_sources',[])}
 claims=[c for c in ledger.claims_as_of(as_of or date.today().isoformat(),known_at) if c['source_id'] in ids]
 for c in claims:
  src=ledger.get(c['source_id'])
  c['source_url']=src['url'];c['source_status']=src['status']
 # Graph expansion is returned separately so a topic association never counts as direct evidence.
 topics={t for r in merged[:3] for t in r.get('topics',[])}
 matched={r['path'] for r in merged}
 adjacent=[{'path':p,**d,'shared_topics':sorted(topics.intersection(d.get('topics',[])))} for p,d in docs.items() if p not in matched and d['status']=='verified' and topics.intersection(d.get('topics',[]))]
 adjacent.sort(key=lambda d:(-len(d['shared_topics']),d['tier']!='hot',d['path']))
 return {'mode':mode,'results':merged,'related_claims':claims,'related_context':adjacent[:3]}
def main():
 p=argparse.ArgumentParser();p.add_argument('--vault',type=Path,default=VAULT);p.add_argument('--db',type=Path,default=DATA_STATE/'memory-lifecycle.sqlite')
 sp=p.add_subparsers(dest='action',required=True);s=sp.add_parser('search');s.add_argument('query');s.add_argument('-n',type=int,default=5);s.add_argument('--history',action='store_true');s.add_argument('--include-pending',action='store_true');s.add_argument('--deep',action='store_true');s.add_argument('--collection',default=COLLECTION);s.add_argument('--as-of');s.add_argument('--known-at')
 sp.add_parser('refresh');a=p.parse_args()
 if not a.vault.is_dir():p.error("Vault missing")
 ledger=MemoryLedger(a.db)
 try:
  ledger.sync(a.vault)
  if a.action=='refresh':
   STATE.mkdir(parents=True,exist_ok=True)
   owner=STATE/'vault-root.txt'; resolved=str(a.vault.resolve())
   if owner.exists() and owner.read_text().strip()!=resolved:raise ValueError('Use separate SECOND_BRAIN_HOME for each vault')
   owner.write_text(resolved+'\n')
   n=sync_projection(a.vault,docmap(a.vault,ledger))
   try:qmd(['collection','add',str(CORPUS),'--name',COLLECTION,'--mask','**/*.md'])
   except RuntimeError:
    # Existing collection must already point to the expected local projection.
    output=qmd(['collection','show',COLLECTION])
    if str(CORPUS) not in output:raise
   qmd(['update','-c',COLLECTION],timeout=180)
   # QMD builds incremental embeddings of only new/changed content.
   qmd(['embed','-c',COLLECTION],timeout=1800)
   result={'indexed_files':n,'mode':'qmd-local-refresh'}
  else:result=search(a.vault,ledger,a.query,a.n,a.collection,a.history,a.include_pending,a.deep,a.as_of,a.known_at)
  print(json.dumps(result,ensure_ascii=False,indent=2))
 finally:ledger.close()
if __name__=='__main__':main()
