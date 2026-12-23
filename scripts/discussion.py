"""Distill knowledge-worthy discussions without treating agreement as evidence."""
import argparse,json,re,sys
from datetime import datetime,timezone
from pathlib import Path
import knowledge
from settings import STATE,VAULT
from onboard import require_workspace
TYPES={'verified_fact','inference','hypothesis','open_question','user_preference'}
def now():return datetime.now(timezone.utc).isoformat()
def identifier(s):
 if not isinstance(s,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}',s):raise ValueError('Invalid discussion ID')
 return s
def clean(s):
 if not isinstance(s,str) or not s.strip():raise ValueError('Nonempty text required')
 return s.strip()
def path(id):return STATE/'discussions'/(identifier(id)+'.json')
def read(id):
 p=path(id)
 if not p.is_file() or p.is_symlink():raise ValueError('Discussion missing')
 return json.loads(p.read_text())
def checked(d):
 sources={m.get('kg_id'):m for _,_,_,m in knowledge.docs(VAULT) if m.get('kg_id')}
 entries=d.get('entries')
 if not isinstance(entries,list) or not entries:raise ValueError('Entries required')
 result=[]
 for e in entries:
  kind=e.get('type'); text=clean(e.get('text')); ids=e.get('source_ids',[])
  if kind not in TYPES or not isinstance(ids,list) or any(x not in sources for x in ids):raise ValueError('Invalid entry type or unknown source')
  if kind=='verified_fact' and (not ids or any(sources[x]['status']!='verified' for x in ids)):raise ValueError('Verified facts require verified sources')
  result.append({'type':kind,'text':text,'source_ids':list(dict.fromkeys(ids))})
 topics=d.get('topics',[])
 if not isinstance(topics,list) or any(not isinstance(x,str) or not x.strip() or any(c in x for c in '[]|#\r\n\\/') or x.startswith('.') for x in topics):raise ValueError('Invalid topic')
 return {'question':clean(d.get('question')),'entries':result,'topics':topics}
def render(d):
 v=d['versions'][-1]; ident=d['id']; target=VAULT/'knowledge/discussions'/(ident+'.md')
 sources={m.get('kg_id'):(p,t,m) for p,t,_,m in knowledge.docs(VAULT) if m.get('kg_id')}
 ids=list(dict.fromkeys(x for e in v['entries'] for x in e['source_ids']))
 status='discussion_confirmed' if v['status']=='confirmed' else 'discussion_'+v['status']
 if v['status']=='confirmed' and any(e['type']=='verified_fact' and any(x not in sources or sources[x][2]['status']!='verified' for x in e['source_ids']) for e in v['entries']):status='review_required'
 m={'title':v['question'],'kind':'discussion','status':status,'discussion_id':ident,'discussion_version':v['version'],'derived_sources':ids,'relations':{t:'discussion' for t in v['topics']}}
 body='---\n'+''.join(f'{k}: {json.dumps(x,ensure_ascii=False)}\n' for k,x in m.items())+'---\n# '+v['question']+'\n\n'
 body+='Discussion and reasoning, **not primary evidence**. Status: '+v['status']+'\n\n'
 for e in v['entries']:
  body+='- **'+e['type']+'**: '+e['text']+'\n'
  for x in e['source_ids']:
   if x in sources:
    p,t,meta=sources[x];body+=f'  - [[{Path(p).stem}|{t}]] · {meta.get("source","")}\n'
 if v.get('owner_feedback'):body+='\nOwner feedback: '+v['owner_feedback']+'\n'
 for t in v['topics']:body+='\n- Topic: [['+t+']]\n'
 if target.is_symlink():raise ValueError('Unsafe projection')
 knowledge.atomic(target,body)
def save(d):
 p=path(d['id'])
 if p.is_symlink():raise ValueError('Unsafe history path')
 knowledge.atomic(p,json.dumps(d,ensure_ascii=False,indent=2)+'\n')
 render(d)
 return d['versions'][-1]
def change(action,id,data):
 require_workspace()
 if action=='draft':
  if path(id).exists():raise ValueError('Already exists; revise instead')
  d={'id':identifier(id),'versions':[]}; v=checked(data);v['status']='draft'
 else:
  d=read(id); last=d['versions'][-1]
  if action=='revise':
   v=checked(data);v['status']='draft'
  elif action=='confirm':
   if last['status']!='draft' or data.get('confirmed_by_owner') is not True:raise ValueError('Actual owner confirmation required for current draft')
   v=checked(last);v['status']='confirmed';v['owner_feedback']=clean(data.get('owner_feedback'))
  else:
   v={k:last[k] for k in ('question','entries','topics')};v['status']='withdrawn';v['owner_feedback']=clean(data.get('reason'))
 v.update(version=len(d['versions'])+1,recorded_at=now())
 d['versions'].append(v);return save(d)
def main():
 p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='cmd',required=True)
 for x in ('draft','confirm','revise','withdraw','show'):
  q=s.add_parser(x);q.add_argument('id')
  if x=='show':q.add_argument('--version',type=int)
 s.add_parser('render')
 a=p.parse_args()
 try:
  require_workspace()
  if a.cmd=='show':
   d=read(a.id);out=d if a.version is None else next(x for x in d['versions'] if x['version']==a.version)
  elif a.cmd=='render':
   for f in sorted((STATE/'discussions').glob('*.json')):render(read(f.stem))
   out={'rendered':True}
  else:out=change(a.cmd,a.id,json.load(sys.stdin))
  print(json.dumps(out,ensure_ascii=False,indent=2))
 except (ValueError,KeyError,TypeError,StopIteration,OSError) as e:p.error(str(e))
if __name__=='__main__':main()
