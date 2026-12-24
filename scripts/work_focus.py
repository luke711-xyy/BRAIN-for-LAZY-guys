"""Plan daily incremental work-context updates without collecting raw chats.
The agent supplies only authorized source identities, hash and mtime, then
writes a concise work-focus page and commits cursors after private checkpoint.
"""
import argparse,copy,json,re,sys
from datetime import datetime
from settings import STATE
from onboard import require_workspace,read,save
FILE=STATE/"work-focus-sync.json"
def plan(old,sources):
    active=[];offline=[];unchanged=[]
    known=set()
    for s in sources:
        ident=s["id"]
        if ident in known or not isinstance(ident,str) or not ident or len(ident)>200:raise ValueError("Unique opaque source IDs required")
        known.add(ident)
        if s.get("online") is not True:offline.append(ident);continue
        if not re.fullmatch(r"[a-f0-9]{64}",s.get("sha256","")) or not datetime.fromisoformat(s["mtime"].replace("Z","+00:00")).tzinfo:raise ValueError("Hash and timezone-aware mtime required")
        v={"id":ident,"sha256":s["sha256"],"mtime":s["mtime"]}
        if old.get(ident,{}).get("sha256")==v["sha256"]:unchanged.append(ident)
        else:active.append(v)
    return {"changed":active,"offline":offline,"unchanged":unchanged,"not_observed":sorted(set(old)-known)}
def commit(old,updates,checkpoint_verified):
    if checkpoint_verified is not True:raise ValueError("Never advance source cursor before successful private checkpoint")
    new=copy.deepcopy(old)
    for u in updates:
        ident=u["id"]
        if u.get("expected_previous_sha256")!=old.get(ident,{}).get("sha256"):raise ValueError("Concurrent change; reconcile")
        if not re.fullmatch(r"[a-f0-9]{64}",u["sha256"]) or not datetime.fromisoformat(u["mtime"].replace("Z","+00:00")).tzinfo:raise ValueError("Invalid source descriptor")
        new[ident]={"sha256":u["sha256"],"mtime":u["mtime"]}
    return new
def main():
    p=argparse.ArgumentParser();p.add_argument("action",choices=["plan","commit"]);a=p.parse_args()
    require_workspace();old=read(FILE,{})
    x=json.load(sys.stdin)
    if a.action=="plan":v=plan(old,x["sources"])
    else:v=commit(old,x["updates"],x.get("checkpoint_verified"));save(FILE,v)
    print(json.dumps(v,ensure_ascii=False))
if __name__=="__main__":main()
