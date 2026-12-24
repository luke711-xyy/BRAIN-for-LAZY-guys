#!/usr/bin/env python3
"""Write only the displayable task projection, not command text or credentials."""
import json,os,sys,tempfile,datetime
from pathlib import Path
p=Path(os.environ.get("SECOND_BRAIN_REMINDER_HOME",str(Path.home()/"Library/Application Support/SecondBrainReminders"))).expanduser()/'agenda.json'
p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
d=json.load(sys.stdin)
if not isinstance(d.get('revision'),int) or not isinstance(d.get('tasks'),list): raise SystemExit('invalid projection')
tasks=[]
for t in d['tasks']:
    if not isinstance(t,dict) or t.get('status')!='todo':continue
    title=t.get('title');due=t.get('due')
    if not isinstance(title,str) or not title or len(title)>1000:raise SystemExit('invalid title')
    if due is not None:
        if not isinstance(due,str):raise SystemExit('invalid due')
        try:parsed=datetime.datetime.fromisoformat(due)
        except ValueError: raise SystemExit('invalid due')
        if parsed.tzinfo is None:raise SystemExit('timezone required')
    note=t.get('note')
    if not isinstance(note,str) or len(note)>4000:raise SystemExit('invalid or missing note')
    tasks.append({'title':title,'due':due,'status':'todo','note':note})
out={'revision':d['revision'],'tasks':tasks}
old=json.loads(p.read_text()) if p.exists() else {'revision':-1}
if old['revision']>out['revision']:raise SystemExit('stale projection')
if old==out:print('unchanged');raise SystemExit(0)
if old['revision']==out['revision']:raise SystemExit('revision conflict')
with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=p.parent,delete=False) as f:
    os.fchmod(f.fileno(),0o600);json.dump(out,f,ensure_ascii=False);f.flush();os.fsync(f.fileno());tmp=f.name
os.replace(tmp,p)
print('projection saved')
