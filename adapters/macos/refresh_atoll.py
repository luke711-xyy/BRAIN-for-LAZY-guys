#!/usr/bin/env python3
"""Refresh the approved local Atoll agenda only when the data or Atoll process changes."""
import hashlib,json,os,subprocess,tempfile,fcntl
from pathlib import Path
BASE=Path(os.environ.get("SECOND_BRAIN_REMINDER_HOME",str(Path.home()/"Library/Application Support/SecondBrainReminders"))).expanduser()
NODE=os.environ.get('SECOND_BRAIN_NODE','/opt/homebrew/bin/node')
STATE=BASE/'atoll-refresh.json'

def refresh():
    with (BASE/'atoll-refresh.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        p=subprocess.run(['/usr/sbin/lsof','-nP','-t','-iTCP:9020','-sTCP:LISTEN'],capture_output=True,text=True,timeout=5)
        pids=sorted(set(p.stdout.split()))
        if len(pids)!=1 or not pids[0].isdigit(): return
        agenda=BASE/'agenda.json'
        raw=agenda.read_bytes(); d=json.loads(raw)
        if not isinstance(d.get('tasks'),list) or not isinstance(d.get('revision'),int): return
        sig={'pid':pids[0],'hash':hashlib.sha256(raw).hexdigest()}
        if STATE.exists() and json.loads(STATE.read_text())==sig:return
        res=subprocess.run([NODE,str(Path(__file__).resolve().with_name('atoll.mjs')),'show',str(agenda)],capture_output=True,text=True,timeout=15)
        if res.returncode: return
        if not json.loads(res.stdout).get('ok'): return
        with tempfile.NamedTemporaryFile('w',dir=BASE,delete=False) as f:
            os.fchmod(f.fileno(),0o600);json.dump(sig,f);tmp=f.name
        os.replace(tmp,STATE)
if __name__=='__main__':
    try:refresh()
    except Exception: pass # no task text or credentials in service logs
