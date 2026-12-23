"""Local lifecycle and evidence ledger. The Markdown vault is authoritative."""
import argparse, json, sqlite3, sys, re
from pathlib import Path
from datetime import date, datetime, timezone
import knowledge

from settings import DATA_HOME as ROOT, VAULT, STATE
TIERS={"hot","warm","cold"}
def now(): return datetime.now(timezone.utc).isoformat()
def day(v): return date.fromisoformat(v)
def asdict(x): return dict(x) if x is not None else None
class MemoryLedger:
 def __init__(self, path):
  Path(path).parent.mkdir(parents=True,exist_ok=True)
  self.c=sqlite3.connect(path,timeout=20)
  self.c.row_factory=sqlite3.Row
  self.c.execute('PRAGMA foreign_keys=ON')
  self.c.executescript("""
  CREATE TABLE IF NOT EXISTS sources(id TEXT PRIMARY KEY,path TEXT NOT NULL,title TEXT NOT NULL,url TEXT,status TEXT,added TEXT,topics TEXT,tier TEXT DEFAULT 'hot',pinned INTEGER DEFAULT 0,last_access TEXT,access_count INTEGER DEFAULT 0,reason TEXT DEFAULT '',last_review TEXT,available INTEGER DEFAULT 1);
  CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY,source_id TEXT,event TEXT,old_value TEXT,new_value TEXT,reason TEXT,recorded_at TEXT);
  CREATE TABLE IF NOT EXISTS claims(id TEXT PRIMARY KEY,subject TEXT,predicate TEXT,value TEXT,scope TEXT,source_id TEXT REFERENCES sources(id),valid_from TEXT,valid_until TEXT,recorded_at TEXT,supersedes TEXT REFERENCES claims(id));
  CREATE TABLE IF NOT EXISTS observations(id TEXT PRIMARY KEY,topic TEXT,text TEXT,source_ids TEXT,recorded_at TEXT);
  """)
  if "invalidated_recorded_at" not in {x[1] for x in self.c.execute("PRAGMA table_info(claims)")}:
   self.c.execute("ALTER TABLE claims ADD COLUMN invalidated_recorded_at TEXT")
   self.c.commit()
 def close(self): self.c.close()
 def sync(self, vault):
  entries=[(p,t,m) for p,t,s,m in knowledge.docs(vault) if m.get('kg_id')]
  ids=[m['kg_id'] for p,t,m in entries]
  if len(ids)!=len(set(ids)):raise ValueError("Duplicate kg_id, refuse sync")
  with self.c:
   self.c.execute("UPDATE sources SET available=0")
   for p,t,m in entries:
    self.c.execute("""INSERT INTO sources(id,path,title,url,status,added,topics,available) VALUES(?,?,?,?,?,?,?,1)
     ON CONFLICT(id) DO UPDATE SET path=excluded.path,title=excluded.title,url=excluded.url,status=excluded.status,added=excluded.added,topics=excluded.topics,available=1""",
      (m['kg_id'],p,t,m.get('source',''),m.get('status','pending'),m.get('added',''),json.dumps(list(m.get('relations',{})),ensure_ascii=False)))
  return len(entries)
 def get(self,id):
  return asdict(self.c.execute("SELECT * FROM sources WHERE id=?",(id,)).fetchone())
 def all(self):
  return [dict(r) for r in self.c.execute("SELECT * FROM sources WHERE available=1 ORDER BY id")]
 def audit(self,id,event,old,new,reason):
  self.c.execute("INSERT INTO audit(source_id,event,old_value,new_value,reason,recorded_at) VALUES (?,?,?,?,?,?)",(id,event,old,new,reason,now()))
 def pin(self,id,flag=True):
  s=self.get(id)
  if not s:raise ValueError("Unknown source")
  with self.c:
   self.c.execute("UPDATE sources SET pinned=?,tier=CASE WHEN ? THEN 'hot' ELSE tier END WHERE id=?",(int(flag),int(flag),id))
   self.audit(id,"pin",str(s['pinned']),str(int(flag)),"Explicit pin decision")
 def set_tier(self,id,tier,reason):
  s=self.get(id)
  if not s or not s['available'] or tier not in TIERS or not reason.strip():raise ValueError("Invalid tier action")
  if s['pinned'] and tier!="hot":raise ValueError("Pinned source cannot be demoted")
  with self.c:
   self.c.execute("UPDATE sources SET tier=?,reason=?,last_review=? WHERE id=?",(tier,reason,now(),id))
   self.audit(id,"tier",s['tier'],tier,reason)
 def record_access(self,id,reason):
  s=self.get(id)
  if not s or not s['available'] or not reason.strip():raise ValueError("Meaningful access requires an existing source and reason")
  tier='warm' if s['tier']=='cold' else 'hot' if s['tier']=='warm' else s['tier']
  with self.c:
   self.c.execute("UPDATE sources SET last_access=?,access_count=access_count+1,tier=? WHERE id=?",(now(),tier,id))
   self.audit(id,"access",s['tier'],tier,reason)
 def propose(self, today, active_topics):
  out=[]
  for s in self.all():
   if s['pinned'] or set(json.loads(s['topics']))&active_topics:continue
   try:
    base=day((s['last_access'] or s['added'])[:10]); age=(today-base).days
   except (ValueError,TypeError):continue
   if s['tier']=='hot' and age>=30:
    out.append({"id":s['id'],"title":s["title"],"from":"hot","to":"warm","reason":f"{age} days since addition or meaningful access; outside active topics"})
   elif s['tier']=='warm' and age>=90:
    # Cold is reviewed only. Verified unique evidence requires a grounded observation.
    observed=any(s['id'] in o['source_ids'] for o in self.observations())
    if s['status']=='pending' or observed:
     out.append({"id":s['id'],"title":s["title"],"from":"warm","to":"cold","reason":f"{age} days inactive; {'unverified' if s['status']=='pending' else 'covered by sourced observation'}; review before applying"})
  return out
 def maintain(self,today,active_topics,apply=False):
  proposals=self.propose(today,active_topics); applied=[]
  if apply:
   for p in proposals:
    # Every action is reversible and audited; no source text is modified.
    if self.get(p["id"])["tier"]!=p["from"]:continue
    self.set_tier(p["id"],p["to"],"Scheduled lifecycle review: "+p["reason"])
    applied.append(p)
  return {"proposals":proposals,"applied":applied}
 def require_verified(self,id):
  s=self.get(id)
  if not s or not s['available'] or s['status']!='verified': raise ValueError("Claim/observation requires verified source")
 def add_claim(self,id,subject,predicate,value,source_id,valid_from,scope='',supersedes=None):
  self.require_verified(source_id); day(valid_from)
  if not all(isinstance(x,str) and x.strip() for x in (id,subject,predicate,value)):raise ValueError("Missing claim fields")
  recorded=now()
  with self.c:
   if supersedes:
    old=self.c.execute("SELECT * FROM claims WHERE id=?",(supersedes,)).fetchone()
    if not old or old['valid_until'] or (old['subject'],old['predicate'],old['scope'])!=(subject,predicate,scope) or old['valid_from']>=valid_from:
     raise ValueError("Supersession requires same subject, predicate, scope, and a later evidence-backed date")
    self.c.execute("UPDATE claims SET valid_until=?, invalidated_recorded_at=? WHERE id=?",(valid_from,recorded,supersedes))
   self.c.execute("INSERT INTO claims(id,subject,predicate,value,scope,source_id,valid_from,valid_until,recorded_at,supersedes) VALUES(?,?,?,?,?,?,?,?,?,?)",(id,subject,predicate,value,scope,source_id,valid_from,None,recorded,supersedes))
 def claims_as_of(self, when, known_at=None):
  day(when)
  if known_at is None:return [dict(r) for r in self.c.execute("SELECT * FROM claims WHERE valid_from<=? AND (valid_until IS NULL OR valid_until>?) ORDER BY id",(when,when))]
  dt=datetime.fromisoformat(known_at.replace("Z","+00:00"))
  if dt.tzinfo is None:raise ValueError("known_at must include timezone")
  known=dt.astimezone(timezone.utc).isoformat()
  return [dict(r) for r in self.c.execute("SELECT * FROM claims WHERE recorded_at<=? AND valid_from<=? AND (valid_until IS NULL OR valid_until>? OR invalidated_recorded_at>?) ORDER BY id",(known,when,when,known))]
 def observe(self,id,topic,text,source_ids):
  if not text.strip() or not topic.strip() or not source_ids:raise ValueError("Observation needs topic, text and source IDs")
  for s in source_ids:self.require_verified(s)
  with self.c:
   self.c.execute("INSERT INTO observations VALUES(?,?,?,?,?)",(id,topic,text,json.dumps(list(dict.fromkeys(source_ids))),now()))
 def observations(self):
  res=[dict(r) for r in self.c.execute("SELECT * FROM observations ORDER BY recorded_at")]
  for r in res:r['source_ids']=json.loads(r['source_ids'])
  return res

 def render_observations(self,vault):
  folder=vault/'knowledge/observations'
  out=[]
  for obs in self.observations():
   if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',obs['id']):raise ValueError("Unsafe observation id")
   sources=[self.get(i) for i in obs['source_ids']]
   valid=all(x and x['available'] and x['status']=='verified' for x in sources)
   meta={'observation_id':obs['id'],'title':obs['topic']+' · consolidated observation','kind':'observation','status':'derived' if valid else 'review_required','derived_sources':obs['source_ids'],'recorded_at':obs['recorded_at']}
   text='---\n'+''.join(f'{k}: {json.dumps(v,ensure_ascii=False)}\n' for k,v in meta.items())+'---\n# '+meta['title']+'\n\n'
   text+='This is a cross-source synthesis, not a new experiment. ' + ('Sources verified.' if valid else 'Some evidence needs review; do not treat as an established result.')+'\n\n'+obs['text']+'\n\n## Primary evidence\n'
   for x in sources:
    if x:
     text+=f'- [[{Path(x["path"]).stem}|{x["title"]}]] · {x["url"]}\n'
   for topic in obs['topic'].split('/'):
    topic=topic.strip()
    if topic and (vault/'knowledge/topics'/f'{topic}.md').is_file():text+=f'\n- Topic: [[{topic}]]\n'
   dest=folder/(obs['id']+'.md')
   if dest.is_symlink():raise ValueError("Symlink rejected")
   knowledge.atomic(dest,text);out.append(str(dest.relative_to(vault)))
  return out

def main():
 p=argparse.ArgumentParser(); p.add_argument('--vault',type=Path,default=VAULT);p.add_argument('--db',type=Path,default=STATE/'memory-lifecycle.sqlite')
 sp=p.add_subparsers(dest='cmd',required=True)
 for x in ['sync','status','observe','claim','observations','render']:sp.add_parser(x)
 plan=sp.add_parser('plan');plan.add_argument('--active',action='append',default=[])
 maintain=sp.add_parser('maintain');maintain.add_argument('--active',action='append',default=[]);maintain.add_argument('--apply',action='store_true')
 tier=sp.add_parser('tier');tier.add_argument('id');tier.add_argument('tier',choices=sorted(TIERS));tier.add_argument('reason')
 pin=sp.add_parser('pin');pin.add_argument('id');pin.add_argument('--unpin',action='store_true')
 access=sp.add_parser('access');access.add_argument('id');access.add_argument('reason')
 hist=sp.add_parser('as-of');hist.add_argument('date');hist.add_argument('--known-at')
 a=p.parse_args()
 if not a.vault.is_dir():p.error("Vault missing")
 l=MemoryLedger(a.db)
 try:
  l.sync(a.vault)
  if a.cmd in ('sync','status'):
   r=l.all();result={'sources':len(r),'tiers':{t:sum(x['tier']==t for x in r) for t in sorted(TIERS)},'pending':sum(x['status']=='pending' for x in r),'observations':len(l.observations())}
  elif a.cmd=='plan':result=l.propose(date.today(),set(a.active))
  elif a.cmd=='maintain':
   if a.apply and not a.active:p.error('Explicit active topic list required for apply')
   result=l.maintain(date.today(),set(a.active),a.apply)
  elif a.cmd=='tier':l.set_tier(a.id,a.tier,a.reason);result=l.get(a.id)
  elif a.cmd=='pin':l.pin(a.id,not a.unpin);result=l.get(a.id)
  elif a.cmd=='access':l.record_access(a.id,a.reason);result=l.get(a.id)
  elif a.cmd=='claim':l.add_claim(**json.load(sys.stdin));result={'added':True}
  elif a.cmd=='observe':l.observe(**json.load(sys.stdin));result={'added':True}
  elif a.cmd=='as-of': result=l.claims_as_of(a.date,a.known_at)
  elif a.cmd=='render': result={'rendered':l.render_observations(a.vault)}
  else:result=l.observations()
  print(json.dumps(result,ensure_ascii=False,indent=2))
 except (ValueError,KeyError,sqlite3.IntegrityError) as e:p.error(str(e))
 finally:l.close()
if __name__=='__main__': main()
