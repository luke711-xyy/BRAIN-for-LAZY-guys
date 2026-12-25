"""Deterministic task data operations; an authorized agent parses natural language.
A host must persist/read back a revision transactionally, and schedule/send using
its own verified tools. No task text is treated as an instruction to execute.
"""
import argparse,calendar,copy,hashlib,json,re
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
STATUSES={"todo","done","cancelled"}
TOPICS={"生活","学习","娱乐","life","learning","leisure"}
PRIORITIES={"高","普通","低","high","normal","low"}
DAY={"mon":0,"tue":1,"wed":2,"thu":3,"fri":4,"sat":5,"sun":6}
def parse_due(v):
    if v is None:return None
    d=datetime.fromisoformat(v.replace("Z","+00:00"))
    if d.tzinfo is None:raise ValueError("Due requires timezone")
    return d
def next_due(value,repeat,timezone):
    if not repeat:return None
    if value is None:raise ValueError("Recurring task requires a dated first instance")
    d=parse_due(value).astimezone(ZoneInfo(timezone))
    if repeat=="daily":return (d+timedelta(days=1)).isoformat()
    if repeat=="weekdays":days=set(range(5))
    elif repeat.startswith("weekly:"):
        days={DAY[x] for x in repeat[7:].split(",")}
    elif repeat.startswith("monthly:"):
        n=int(repeat[8:])
        if not 1<=n<=31:raise ValueError("Invalid month day")
        y,m=d.year+(d.month==12),1 if d.month==12 else d.month+1
        return d.replace(year=y,month=m,day=min(n,calendar.monthrange(y,m)[1])).isoformat()
    elif repeat.startswith("interval:") and re.fullmatch(r"interval:[1-9][0-9]{0,3}d",repeat):
        return (d+timedelta(days=int(repeat[9:-1]))).isoformat()
    else:raise ValueError("Invalid repeat")
    for k in range(1,8):
        nxt=d+timedelta(days=k)
        if nxt.weekday() in days:return nxt.isoformat()
    raise ValueError("Invalid weekday set")
def stable(v):return hashlib.sha256(v.encode()).hexdigest()[:24]
def validate(fields,tz):
    if not isinstance(fields.get("title"),str) or not fields["title"].strip() or len(fields["title"])>1000:raise ValueError("Title required")
    if fields.get("topic") not in TOPICS or fields.get("priority") not in PRIORITIES:raise ValueError("Use confirmed category and priority")
    due=parse_due(fields.get("due"))
    if fields.get("repeat"):next_due(fields["due"],fields["repeat"],tz)
    for k in ("project","note"):
        if fields.get(k) is not None and (not isinstance(fields[k],str) or len(fields[k])>1000):raise ValueError("Invalid text")
    if fields.get("duration") is not None and (type(fields["duration"]) is not int or fields["duration"]<=0):raise ValueError("Duration in positive minutes")
    return due
def apply(ledger,command):
    l=copy.deepcopy(ledger)
    if l.get("version")!=1 or type(l["revision"]) is not int or not isinstance(l["tasks"],list) or not isinstance(l["receipts"],list):raise ValueError("Invalid ledger")
    sid=command.get("source_id")
    if not isinstance(sid,str) or not sid or len(sid)>160:raise ValueError("Stable source ID required")
    old=next((r for r in l["receipts"] if r["id"]==sid),None)
    if old:return {"ledger":l,"duplicate":True,"result":old}
    if l["revision"]!=command.get("expected_revision"):raise ValueError("Revision conflict; reload and re-evaluate")
    tz=command.get("timezone","UTC");ZoneInfo(tz)
    ts=command["now"];parse_due(ts)
    op=command["op"];f=command.get("fields",{})
    allowed={"title","topic","project","due","priority","note","duration","repeat"}
    if set(f)-allowed:raise ValueError("Unexpected task fields")
    scheduling=[]
    if op=="add":
        validate(f,tz)
        same=next((t for t in l["tasks"] if t["status"]=="todo" and all(t.get(k)==f.get(k) for k in ("title","project","due","repeat"))),None)
        if same:t=same;result="existing"
        else:
            t={**f,"id":stable(sid),"status":"todo","source_id":sid,"created_at":ts,"updated_at":ts}
            l["tasks"].append(t);result="added"
            if command.get("explicit_reminder") is True and t.get("due"):scheduling.append({"action":"create_or_update","task_id":t["id"],"due":t["due"]})
    elif op in ("complete","cancel","reopen","modify"):
        matches=[t for t in l["tasks"] if t["id"]==command.get("task_id")]
        if len(matches)!=1:raise ValueError("Select exactly one task")
        t=matches[0];before=dict(t)
        if op=="modify": t.update(f);validate(t,tz)
        else:t["status"]={"complete":"done","cancel":"cancelled","reopen":"todo"}[op]
        t["updated_at"]=ts;result=op
        if before.get("due_automation_id") and (t["status"]!="todo" or before.get("due")!=t.get("due")):scheduling.append({"action":"pause","task_id":t["id"],"automation_id":before["due_automation_id"]})
        if t["status"]=="todo" and t.get("due") and (command.get("explicit_reminder") is True or before.get("due_automation_id")):scheduling.append({"action":"create_or_update","task_id":t["id"],"due":t["due"]})
        if op=="complete" and before["status"]=="todo" and t.get("repeat"):
            due=next_due(t["due"],t["repeat"],tz);nid=stable(t["id"]+"|"+due)
            if not any(x["id"]==nid for x in l["tasks"]):
                n={**t,"id":nid,"due":due,"status":"todo","source_id":sid,"created_at":ts,"updated_at":ts};n.pop("due_automation_id",None);l["tasks"].append(n)
                if before.get("due_automation_id"):scheduling.append({"action":"create_or_update","task_id":nid,"due":due})
    else:raise ValueError("Unsupported mutation")
    l["revision"]+=1;receipt={"id":sid,"result":result,"task_id":t["id"],"schedule_actions":scheduling};l["receipts"].append(receipt)
    return {"ledger":l,"duplicate":False,"result":receipt}
def digest(ledger,now,timezone,*,daily=False,independent_enabled=()):
    t=parse_due(now).astimezone(ZoneInfo(timezone));end=t+timedelta(hours=6)
    items=[]
    for task in ledger["tasks"]:
        if task["status"]!="todo":continue
        due=parse_due(task.get("due"))
        if due is None:
            if daily:items.append(task)
            continue
        due=due.astimezone(t.tzinfo)
        if due==t and task.get("due_automation_id") and task["due_automation_id"] in independent_enabled:continue
        if due<=end or (daily and due.date()==t.date()):items.append(task)
    priority={"高":0,"high":0,"普通":1,"normal":1,"低":2,"low":2}
    return sorted(items,key=lambda x:(parse_due(x.get("due")) or datetime.max.replace(tzinfo=t.tzinfo),priority.get(x.get("priority"),1),x["id"]))
def digest_plan(ledger,now,timezone,*,daily=False,independent_enabled=(),always_send=False):
    """Host delivery plan, not a sender. A configured heartbeat is never an empty notification."""
    if type(always_send) is not bool:raise ValueError("Confirm the empty-digest policy")
    items=digest(ledger,now,timezone,daily=daily,independent_enabled=independent_enabled)
    if items:return {"send":True,"items":items,"reason":"tasks"}
    # Distinguish an empty summary due to a simultaneous independent reminder
    # from a genuinely empty window; no task is lost or completed here.
    suppressed=bool(digest(ledger,now,timezone,daily=daily))
    return {"send":always_send,"items":[],"reason":"independent_due" if suppressed else "no_overdue_or_upcoming"}
def projection(ledger):
    """Only display fields from verified owner tasks; never raw message text."""
    if ledger.get("version")!=1 or type(ledger.get("revision")) is not int or not isinstance(ledger.get("tasks"),list):
        raise ValueError("Invalid ledger")
    items=[]
    for t in ledger["tasks"]:
        if t.get("status")!="todo":continue
        note=t.get("note")
        if note is None:note=""
        if not isinstance(note,str) or len(note)>4000:raise ValueError("Invalid explicit task note")
        items.append({"id":t["id"],"title":t["title"],"due":t.get("due"),"status":"todo","note":note})
    return {"revision":ledger["revision"],"tasks":items}
def main():
    p=argparse.ArgumentParser();p.add_argument("action",choices=["apply","digest","digest-plan","project"]);a=p.parse_args()
    x=json.load(__import__("sys").stdin)
    try:
        if a.action=="apply":r=apply(x["ledger"],x["command"])
        elif a.action=="project":r=projection(x["ledger"])
        else:
            options={"daily":x.get("daily",False),"independent_enabled":x.get("independent_enabled",[])}
            if a.action=="digest-plan":r=digest_plan(x["ledger"],x["now"],x["timezone"],always_send=x.get("always_send",False),**options)
            else:r=digest(x["ledger"],x["now"],x["timezone"],**options)
    except (ValueError,KeyError,TypeError,AssertionError,IndexError) as e:p.error("Invalid command or revision; no external action performed")
    print(json.dumps(r,ensure_ascii=False))
if __name__=="__main__":main()
