#!/usr/bin/env python3
"""Official owner-bound ClawBot receiver; no WeChat database or UI access.
The receiver lock prevents competing long polls, while bridge.lock is free
during network waits so reminders and replies can be sent.
"""
import contextlib,fcntl,hashlib,io,json,time
from pathlib import Path
import requests
import bridge as b
import brain_inbox as inbox
from wake_listener import CFG, load, save, signal
STATE=b.BASE/'official-wake-state.json'; HEALTH=b.BASE/'listener-health.json'
def health(status):
    save(HEALTH,{'status':status,'checked_at':time.time()})
def locked(name):
    @contextlib.contextmanager
    def guard():
        with (b.BASE/name).open('a') as f:
            fcntl.flock(f,fcntl.LOCK_EX)
            yield
    return guard()
def receive():
    # Only one receiver, but send/ack may proceed independently while waiting.
    with locked('receiver.lock'):
        with locked('bridge.lock'):
            c=b.load(b.CRED); s=b.load(b.STATE); cursor=s['cursor']
        try:
            r=b.api('POST','ilink/bot/getupdates',{'get_updates_buf':cursor,'base_info':b.base_info()},token=c['token'],base=c['base'],timeout=35)
        except requests.Timeout:return 'timeout'
        if r.get('ret',0)!=0 or r.get('errcode',0)!=0:return 'api_error'
        with locked('bridge.lock'):
            latest=b.load(b.STATE); current=b.load(b.CRED)
            if latest['cursor']!=cursor or current['owner']!=c['owner'] or current['bot']!=c['bot']:return 'changed'
            # Apply the exact response to the existing verified capture and state
            # machine, preserving all sends and acknowledgements made during wait.
            original=b.api
            def replay(*args,**kwargs):
                if args[1]!='ilink/bot/getupdates':raise RuntimeError('unexpected_replay')
                return r
            b.api=replay
            try:
                with contextlib.redirect_stdout(io.StringIO()): inbox.poll()
            finally:b.api=original
        return 'ok'
def pending_ids():
    with locked('bridge.lock'):
        return {x['message_id'] for x in inbox.pending() if not x.get('reported_at')}
def new_digest():
    ids=sorted(pending_ids())
    return hashlib.sha256('|'.join(ids).encode()).hexdigest() if ids else None
def wake_once(cfg,st,now=None):
    """Acks may shrink the queue without causing a spurious new wake.
    Failure never drops pending records and does not stall the receiver."""
    now=time.time() if now is None else now
    ids=pending_ids()
    already=set(st.get('signaled_ids',[])) & ids
    unsignaled=ids-already
    if not unsignaled:
        if already!=set(st.get('signaled_ids',[])):
            st={'signaled_ids':sorted(already),'signaled_at':st.get('signaled_at',0)};save(STATE,st)
        return st,'idle'
    if now-st.get('failed_at',0)<15:return st,'backoff'
    try:
        signal(cfg)
        st={'signaled_ids':sorted(ids),'signaled_at':now};save(STATE,st)
        return st,'signal_accepted'
    except Exception as e:
        st={'signaled_ids':sorted(already),'signaled_at':st.get('signaled_at',0),'failed_at':now};save(STATE,st)
        return st,'wake_error_'+type(e).__name__
def loop():
    cfg=load(CFG,{})
    if not cfg.get('enabled'):health('disabled');return
    st=load(STATE,{})
    while True:
        try:
            st,wake_status=wake_once(cfg,st)
            if wake_status!='idle':health(wake_status)
            result=receive()
            # Report wake failure separately to keep it visible alongside receiver heartbeat.
            health(wake_status if wake_status.startswith('wake_error') else ('receiving' if result in ('ok','timeout') else result))
            if result not in ('ok','timeout'):time.sleep(15)
        except Exception as e:
            health('error_'+type(e).__name__);time.sleep(15)
if __name__=='__main__':loop()
