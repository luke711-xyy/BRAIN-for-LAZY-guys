#!/usr/bin/env python3
"""Read-only self-chat intake for explicitly addressed reminder commands.
No historical replay, no other chat reads or media resolution. Pending commands
are retained until the Dot confirms a durable result; cursor and queue commit together.
"""
import argparse, datetime, fcntl, hashlib, json, os, re, sys, tempfile
from pathlib import Path
import subprocess
from zoneinfo import ZoneInfo
from settings import DATA_HOME
from collect_wechat import read as read_config
BASE=DATA_HOME/'state'
STATE=BASE/'self-chat-reminders.json'
CONFIG=DATA_HOME/'wechat.json'
def query(*args):
    cfg=read_config(CONFIG,{})
    if cfg.get("owner_confirmed") is not True:raise RuntimeError("scope_not_confirmed")
    cli=Path(cfg["cli_path"]).expanduser()
    p=subprocess.run([str(cli),"--strict-read-only",*args],capture_output=True,text=True,timeout=35)
    data=json.loads(p.stdout)
    if data.get("ok") is not True:raise RuntimeError("query_failed")
    return data
def resolve_self():
    cfg=read_config(CONFIG,{})
    sid=cfg.get("self_chat_id");label=cfg.get("self_chat_label")
    if cfg.get("owner_confirmed") is not True or not sid or sid.endswith("@chatroom") or not label:raise RuntimeError("scope_not_confirmed")
    rows=query("resolve-chat",label)["data"].get("candidates",[])
    matches=[r for r in rows if r.get("display_name")==label and r.get("match")=="display_name_exact" and r.get("chat_type")=="private" and r.get("username")==sid]
    if len(matches)!=1:raise RuntimeError("scope_changed")
    return sid
PREFIX=re.compile(r'^(?:日程|待办|提醒|任务|schedule|todo|reminder|task)[：:]\s*',re.I)
DIRECT=re.compile(r'^(?:提醒我|帮我提醒|加入待办|添加待办|安排日程|查看日程|查询日程|今天有什么任务|明天有什么任务|未来\s*\d+\s*小时有什么任务|完成任务|重开任务|修改任务|取消任务)(?:[：:]\s*)?')

def command_text(row):
    if row.get('is_from_me') is not True or row.get('kind')!='text': return None
    value=row.get('text')
    if not isinstance(value,str): return None
    value=value.strip()
    if not value or len(value)>1500: return None
    m=PREFIX.match(value)
    if m: return value[m.end():].strip() or None
    return value if DIRECT.match(value) else None

def read_state():
    if STATE.is_symlink(): raise RuntimeError('state_invalid')
    if not STATE.exists(): return None
    s=json.loads(STATE.read_text());
    if s.get('version')!=1 or not isinstance(s.get('pending'),dict) or not s.get('cursor'): raise RuntimeError('state_invalid')
    return s

def save(s):
    with tempfile.NamedTemporaryFile('w',dir=BASE,encoding='utf-8',delete=False) as f:
        os.fchmod(f.fileno(),0o600); json.dump(s,f,ensure_ascii=False,indent=2); f.flush(); os.fsync(f.fileno()); tmp=f.name
    os.replace(tmp,STATE)

def page(sid,*args):
    d=query('timeline',sid,'--from-me','true','--include-media-paths','false',*args)['data']
    rows=d['messages']; q=d['query']
    if d.get('freshness',{}).get('message_source')!='live_message_db' or d.get('warnings'): raise RuntimeError('source_incomplete')
    if any(r.get('id',{}).get('talker')!=sid or r.get('is_from_me') is not True for r in rows): raise RuntimeError('scope_mismatch')
    token=q.get('cursor',{}).get('next_after_message_token')
    if rows and not token: raise RuntimeError('cursor_invalid')
    return rows,token,bool(q.get('has_more'))

def add_pending(s,rows):
    for row in rows:
        cmd=command_text(row)
        if cmd is None: continue
        token=row['id'].get('message_token'); ts=row.get('create_time')
        if not isinstance(token,str) or not token or not isinstance(ts,int): raise RuntimeError('message_identity_invalid')
        mid=hashlib.sha256(token.encode()).hexdigest()[:24]
        s['pending'].setdefault(mid,{'id':mid,'sent_at':datetime.datetime.fromtimestamp(ts,ZoneInfo(read_config(DATA_HOME/"settings.json",{}).get("timezone","UTC"))).isoformat(),'text':cmd})

def main():
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['init','poll','ack']); p.add_argument('ids',nargs='*'); a=p.parse_args()
    BASE.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (BASE/'self-chat-reminders.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        s=read_state()
        if a.action=='ack':
            if not s: raise RuntimeError('not_initialized')
            for mid in a.ids:
                if not re.fullmatch(r'[a-f0-9]{24}',mid): raise RuntimeError('bad_id')
                s['pending'].pop(mid,None)
            save(s); print(json.dumps({'ok':True,'pending_count':len(s['pending'])})); return
        sid=resolve_self()
        if a.action=='init':
            if s: raise RuntimeError('already_initialized')
            rows,token,_=page(sid,'--limit','1')
            if not rows or not token: raise RuntimeError('baseline_unavailable')
            save({'version':1,'self_chat_id':sid,'cursor':token,'pending':{}})
            print(json.dumps({'ok':True,'baseline_set':True,'historical_commands_imported':0})); return
        if not s: raise RuntimeError('not_initialized')
        if s['self_chat_id']!=sid: raise RuntimeError('scope_changed')
        scanned=0
        for _ in range(10):
            rows,token,more=page(sid,'--limit','100','--order','asc','--after-message-token',s['cursor'])
            if not rows: break
            if token==s['cursor']: raise RuntimeError('cursor_stalled')
            add_pending(s,rows); s['cursor']=token; scanned+=len(rows); save(s)
            if not more: break
        print(json.dumps({'ok':True,'scanned':scanned,'pending':list(s['pending'].values())},ensure_ascii=False))
if __name__=='__main__':
    try: main()
    except Exception as e:
        # No raw message output or credentials on failure.
        safe={'state_invalid','source_incomplete','scope_mismatch','cursor_invalid','message_identity_invalid','not_initialized','bad_id','already_initialized','baseline_unavailable','scope_changed','cursor_stalled','strict_read_only','chat_ambiguous','message_cursor_stale','message_cursor_invalid','message_cursor_source_incomplete','query_failed','tool_error'}
        print(json.dumps({'ok':False,'error':str(e) if str(e) in safe else 'intake_failed'})); sys.exit(1)
