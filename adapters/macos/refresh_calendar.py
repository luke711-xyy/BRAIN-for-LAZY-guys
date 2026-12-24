#!/usr/bin/env python3
"""Only launch proven calendar-sync app when a new ledger revision exists; never prompt from launchd."""
import json,fcntl,subprocess,os
from pathlib import Path
BASE=Path(os.environ.get("SECOND_BRAIN_REMINDER_HOME",str(Path.home()/"Library/Application Support/SecondBrainReminders"))).expanduser()
def refresh():
    with (BASE/'calendar-refresh.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        data=json.loads((BASE/'calendar-agenda.json').read_text())
        status_path=BASE/'calendar-status.json'
        if not status_path.exists():return
        st=json.loads(status_path.read_text())
        if st.get('status')=='permission_required':return
        if st.get('status')=='synced' and st.get('revision')==data.get('revision'):return
        running=subprocess.run(['/usr/bin/pgrep','-x','SecondBrainCalendarSync'],capture_output=True)
        if running.returncode==0:return
        app=Path.home()/'Applications/Second Brain Calendar Sync.app'
        if not app.exists():return
        subprocess.run(['/usr/bin/open','-na',str(app),'--args','--sync'],capture_output=True,timeout=15)
if __name__=='__main__':
    try:refresh()
    except Exception:pass
