#!/usr/bin/env python3
"""One-way calendar projection: only stable ID, title, due timestamp and explicit task note; never other calendar data."""
import datetime,json,os,re,sys,tempfile
from pathlib import Path
p=Path(os.environ.get("SECOND_BRAIN_REMINDER_HOME",str(Path.home()/"Library/Application Support/SecondBrainReminders"))).expanduser()/'calendar-agenda.json'
p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
d=json.load(sys.stdin)
if type(d.get('revision')) is not int or not isinstance(d.get('tasks'),list):raise SystemExit('invalid projection')
items=[];ids=set()
for t in d['tasks']:
    if t.get('status')!='todo' or t.get('due') is None:continue
    ident,title,due=t.get('id'),t.get('title'),t.get('due')
    if not isinstance(ident,str) or not re.fullmatch(r'[A-Za-z0-9._:-]{1,120}',ident) or ident in ids or not isinstance(title,str) or not title or len(title)>1000:raise SystemExit('invalid item')
    if not isinstance(due,str) or datetime.datetime.fromisoformat(due).tzinfo is None:raise SystemExit('invalid date')
    note=t.get('note')
    if not isinstance(note,str) or len(note)>4000:raise SystemExit('invalid or missing note')
    ids.add(ident);items.append(dict(id=ident,title=title,due=due,status='todo',note=note))
out=dict(revision=d['revision'],tasks=items)
old=json.loads(p.read_text()) if p.exists() else {'revision':-1}
if old['revision']>out['revision']:raise SystemExit('stale revision')
if old==out:print('unchanged');raise SystemExit(0)
if old['revision']==out['revision']:raise SystemExit('revision conflict')
with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=p.parent,delete=False) as f:
    os.fchmod(f.fileno(),0o600);json.dump(out,f,ensure_ascii=False);f.flush();os.fsync(f.fileno());tmp=f.name
os.replace(tmp,p);print('calendar projection saved')
