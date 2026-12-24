"""Private registration receipts: explicit message channels and real scheduler IDs.
Never claims success from file presence. Only record verifiable host results.
"""
import argparse,json,sys
from datetime import datetime,timezone
from settings import STATE
from onboard import require_workspace,read,save
MODES={"self_chat_hourly","clawbot_event","clawbot_fallback","reminder_digest","apple_calendar","atoll","work_focus_daily"}
FILE=STATE/"runtime-receipts.json"
def record(state,payload):
    kind=payload.get("kind");status=payload.get("status")
    if kind not in MODES or status not in {"verified","disabled","blocked","unsupported"}:raise ValueError("Invalid integration receipt")
    if set(payload)-{"kind","status","verification","registration_id","next_run","reason"}:raise ValueError("No raw credentials or arbitrary fields")
    prev=state.get(kind,{})
    rid=payload.get("registration_id")
    if prev.get("registration_id") and rid and prev["registration_id"]!=rid:raise ValueError("Update existing host registration; do not duplicate")
    if status=="verified":
        if not isinstance(payload.get("verification"),str) or not payload["verification"].strip():raise ValueError("Observed end-to-end verification required")
        if kind in {"self_chat_hourly","clawbot_event","clawbot_fallback","reminder_digest","work_focus_daily"} and not rid:raise ValueError("Actual host registration ID required")
        if kind in {"self_chat_hourly","clawbot_fallback","reminder_digest","work_focus_daily"}:
            d=datetime.fromisoformat(payload["next_run"].replace("Z","+00:00"))
            if d.tzinfo is None:raise ValueError("Verified schedule with timezone required")
    elif not payload.get("reason"):raise ValueError("State why not verified")
    out=dict(state);out[kind]={**payload,"registration_id":rid or prev.get("registration_id"),"checked_at":datetime.now(timezone.utc).isoformat()}
    return out
def main():
    p=argparse.ArgumentParser();p.add_argument("action",choices=["status","record"]);a=p.parse_args()
    require_workspace();s=read(FILE,{})
    if a.action=="record":s=record(s,json.load(sys.stdin));save(FILE,s)
    print(json.dumps(s,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
