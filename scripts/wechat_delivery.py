"""Local delivery receipts and resolution of official WeChat confirmation pages.
Opaque wrapper URLs remain in the owner's local cursor store, never the public export.
An agent reads the normal visible confirmation page and submits only its verified target.
"""
import argparse,fcntl,hashlib,json,re,subprocess,sys
from pathlib import Path
from urllib.parse import urlsplit
from collect_wechat import canonical,read,atomic
from settings import DATA_HOME
STATE=DATA_HOME/"state/wechat-cursor.json";RECEIPTS=DATA_HOME/"state/wechat-delivery.json";EXPORT=DATA_HOME/"public-candidates.json";CONFIG=DATA_HOME/"wechat.json"
def key(url):return hashlib.sha256(("url:"+url).encode()).hexdigest()[:24]
def entries(state):
    return [{**c,"id":key(c["url"])} for c in state.get("candidates",[]) if canonical(c.get("url"))==c.get("url")]+state.get("media_candidates",[])
def pending(state,receipts):
    return [c for c in entries(state) if receipts.get(c["id"],{}).get("status") not in ("delivered","filtered","uncertain","resolved")]
def resolve(state,receipts,ident,target):
    row=next((c for c in entries(state) if c["id"]==ident and c.get("kind")=="WeChat external confirmation"),None)
    u=canonical(target)
    if not row or not u or urlsplit(u).hostname=="weixin110.qq.com":raise ValueError("A verified public target is required")
    # Idempotent resolution. Never overwrite an already-verified different destination.
    prev=state.get("resolved_wrappers",{}).get(ident) or receipts.get(ident,{})
    if prev.get("target") not in (None,u):raise ValueError("Target conflict")
    if not any(c["url"]==u for c in state["candidates"]):
        state["candidates"].append({"url":u,"title":"","kind":"public web candidate","status":"pending"})
    # Remove the opaque wrapper after successful resolution; retain only its hashed ID.
    state["candidates"]=[c for c in state["candidates"] if c.get("url")!=row["url"]]
    state.setdefault("resolved_wrappers",{})[ident]={"status":"resolved","target":u}
    receipts[ident]={"status":"resolved","target":u}
    return u
def main():
    p=argparse.ArgumentParser();p.add_argument("action",choices=["list","report","resolve","image"]);p.add_argument("args",nargs="*");a=p.parse_args()
    if not STATE.is_file():p.error("Run scoped collection first")
    with (STATE.parent/"wechat-intake.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        s=read(STATE,{});r=read(RECEIPTS,{})
        if a.action=="list":print(json.dumps(pending(s,r),ensure_ascii=False));return
        if a.action=="resolve":
            if len(a.args)!=2:p.error("resolve WRAPPER_ID VERIFIED_PUBLIC_TARGET")
            ident,target=a.args
            # Retry after state was committed: receipt or previously stored target is enough.
            previous=s.get("resolved_wrappers",{}).get(ident) or r.get(ident,{})
            if previous.get("status")=="resolved":
                if previous["target"]!=canonical(target):p.error("Target conflict")
                r[ident]=previous;atomic(RECEIPTS,r)
                atomic(EXPORT,[c for c in s["candidates"] if urlsplit(c["url"]).hostname!="weixin110.qq.com"])
                print(json.dumps({"status":"resolved","duplicate":True}));return
            u=resolve(s,r,ident,target);atomic(STATE,s);atomic(RECEIPTS,r)
            atomic(EXPORT,[c for c in s["candidates"] if urlsplit(c["url"]).hostname!="weixin110.qq.com"])
            print(json.dumps({"status":"resolved","target":u}));return
        if a.action=="image":
            if len(a.args)!=1:p.error("image ID")
            c=next((x for x in entries(s) if x["id"]==a.args[0] and x["kind"]=="image"),None)
            if not c:p.error("Unknown image")
            cfg=read(CONFIG,{})
            if cfg.get("owner_confirmed") is not True or cfg.get("self_chat_id")!=s.get("self_chat_id"):p.error("Scope mismatch")
            cli=Path(cfg["cli_path"]).expanduser();sid=cfg["self_chat_id"]
            def query(*args):
                v=json.loads(subprocess.run([str(cli),"--strict-read-only",*args],capture_output=True,text=True,timeout=35,check=True).stdout)
                if v.get("ok") is not True:raise ValueError("Read-only access failed")
                return v["data"]
            rows=query("resolve-chat",cfg["self_chat_label"]).get("candidates",[])
            matches=[x for x in rows if x.get("display_name")==cfg["self_chat_label"] and x.get("match")=="display_name_exact" and x.get("chat_type")=="private" and x.get("username")==sid]
            if len(matches)!=1:p.error("Scope mismatch")
            paths=[]
            for row in query("media",sid,"--local-id",str(c["local_id"])).get("media",[]):
                if row.get("id",{}).get("talker")!=sid or row.get("id",{}).get("local_id")!=c["local_id"] or row.get("is_from_me") is not True or row.get("kind")!="image":continue
                for resource in row.get("resources",[]):
                    for k in ("path","local_path","decoded_path"):
                        v=resource.get(k)
                        if isinstance(v,str):
                            f=Path(v)
                            if f.is_absolute() and f.is_file() and not f.is_symlink():paths.append(v)
            print(json.dumps({"status":"readable" if paths else "not_directly_readable","paths":list(dict.fromkeys(paths))}));return
        if len(a.args)<2 or a.args[0] not in ("delivered","filtered","uncertain","blocked_notified"):p.error("report STATUS SOURCE_ID...")
        ids={c["id"] for c in entries(s)}
        for ident in a.args[1:]:
            if ident not in ids or not re.fullmatch("[a-f0-9]{24}",ident):p.error("Unknown source")
            if r.get(ident,{}).get("status") not in ("delivered","filtered","uncertain"):r[ident]={"status":a.args[0]}
        atomic(RECEIPTS,r);print(json.dumps({"status":"ok"}))
if __name__=="__main__":main()
