#!/usr/bin/env python3
"""Resumable first-use state. The host agent performs research, delivery and scheduler calls."""
import argparse,json,re,sys,sqlite3,subprocess
from pathlib import Path
from datetime import datetime,timezone
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError
from settings import DATA_HOME,VAULT,STATE,RUNTIME
import knowledge
MARKER=STATE/"workspace.json"
WIZARD=STATE/"onboarding.json"
SCHEDULES=("daily","weekly")
DAYS=("Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday")
def now():return datetime.now(timezone.utc).isoformat()
def read(p,default=None):
 if p.is_symlink():raise ValueError("Refuse symlinked config")
 if not p.exists():return default
 return json.loads(p.read_text(encoding="utf-8"))
def save(p,x):
 knowledge.atomic(p,json.dumps(x,ensure_ascii=False,indent=2)+"\n")
 p.chmod(0o600)
def require_workspace(expected=None):
 m=read(MARKER)
 if not isinstance(m,dict) or not m.get("workspace_id") or not (VAULT/"knowledge").is_dir() or not (DATA_HOME/"settings.json").is_file():
  raise ValueError("Workspace missing or incomplete. Stop and recover expected vault, never initialize a replacement automatically.")
 if expected and expected!=m["workspace_id"]:raise ValueError("Workspace identity mismatch. Stop.")
 return m
def load():
 m=require_workspace()
 s=read(WIZARD,{"workspace_id":m["workspace_id"],"profile":None,"seed_ids":[],"sample":None,"schedules":{}})
 if s.get("workspace_id")!=m["workspace_id"]:raise ValueError("Onboarding state belongs to a different vault")
 return s
def status():
 if not MARKER.exists():
  state="inspect_existing_workspace" if VAULT.exists() and any(VAULT.iterdir()) else "choose_workspace"
  return {"workspace_id":None,"next_step":state,"ready":False,"schedules":{}}
 m=require_workspace();s=load();p=s.get("profile")
 seed_complete=len(s.get("seed_ids",[]))>=3
 sample_complete=bool(s.get("sample",{}).get("delivered")) and set(s.get("seed_ids",[])).issubset(set(s["sample"].get("covered_seed_ids",[]))) if s.get("sample") else False
 schedules_complete=all(s.get("schedules",{}).get(k,{}).get("status") in {"created","disabled","unsupported"} for k in SCHEDULES)
 qmd_ready=(not p or not p.get("qmd_requested") or (s.get("retrieval",{}).get("verified") is True and s.get("retrieval",{}).get("mode") in {"qmd-hybrid","fts-fallback"}))
 if not p:step="ask_profile"
 elif not seed_complete:step="research_seed_sources"
 elif not qmd_ready:step="verify_retrieval"
 elif not sample_complete:step="deliver_sample_report"
 elif not schedules_complete:step="register_or_verify_schedules"
 else:step="ready"
 return {"workspace_id":m["workspace_id"],"next_step":step,"ready":step=="ready","profile_configured":bool(p),"seed_count":len(s.get("seed_ids",[])),"sample":s.get("sample"),"retrieval":s.get("retrieval"),"schedules":s.get("schedules",{})}
def safe_topics(vals):
 if not isinstance(vals,list) or not 1<=len(vals)<=12:raise ValueError("Supply 1–12 explicit topics")
 result=[]
 for s in vals:
  if not isinstance(s,str) or not s.strip() or len(s)>120 or any(c in s for c in "/\\[]|#\r\n") or s.startswith(".") or s in {".",".."}:raise ValueError("Use short topic names, not paths/instructions")
  if s not in result:result.append(s)
 return result
def profile(inp):
 allowed={"interests","active_topics","timezone","source","qmd_requested","daily","weekly"}
 if set(inp)!=allowed:raise ValueError("Profile fields differ from schema; do not include credentials")
 interests=safe_topics(inp["interests"]);active=safe_topics(inp["active_topics"])
 try:ZoneInfo(inp["timezone"])
 except (ZoneInfoNotFoundError,TypeError,ValueError):raise ValueError("Use an IANA time zone")
 if inp["source"] not in {"manual","wechat","mixed"} or type(inp["qmd_requested"]) is not bool:raise ValueError("Choose source and retrieval preference")
 for key in SCHEDULES:
  d=inp[key]; fields={"enabled","time"}|({"day"} if key=="weekly" else set())
  if not isinstance(d,dict) or set(d)!=fields or type(d["enabled"]) is not bool or not isinstance(d["time"],str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",d["time"]):raise ValueError("Explicit enabled flag and HH:MM required")
  if key=="weekly" and d["day"] not in DAYS:raise ValueError("Choose a weekday")
 s=load();old=s.get("profile") or {}
 inp["interests"]=interests;inp["active_topics"]=active
 for key in SCHEDULES:
  e=s["schedules"].get(key,{});old_config=old.get(key)
  if old_config==inp[key] and old.get("timezone")==inp["timezone"] and e:continue
  task_id=e.get("task_id") or e.get("existing_task_id")
  state="requested" if inp[key]["enabled"] else ("needs_disable" if task_id else "disabled")
  s["schedules"][key]={"status":state}
  if task_id:s["schedules"][key]["existing_task_id"]=task_id
 s["profile"]=inp
 cfg=read(DATA_HOME/"settings.json",{})
 cfg.update({"timezone":inp["timezone"],"active_topics":active,"data_source":inp["source"],"daily_report_enabled":inp["daily"]["enabled"],"daily_time":inp["daily"]["time"],"weekly_report_enabled":inp["weekly"]["enabled"],"weekly_day":inp["weekly"]["day"],"weekly_time":inp["weekly"]["time"]})
 save(DATA_HOME/"settings.json",cfg)
 # Record owner-confirmed interests without overwriting existing research notes.
 p=VAULT/"workflow/interest-profile.md"
 prior=p.read_text(encoding="utf-8") if p.is_file() else "# Research interests\n"
 block="\n## Owner-confirmed profile\n"+f"Updated: {now()}\n\nInterests: "+", ".join(interests)+"\n\nActive topics: "+", ".join(active)+"\n"
 if old!=inp:knowledge.atomic(p,prior+block)
 for topic in active:
  p=VAULT/"knowledge/topics"/(topic+".md")
  if not p.exists():knowledge.atomic(p,"# "+topic+"\n\nOwner-confirmed active topic. Attach verified source cards and open questions.\n")
 save(WIZARD,s);return status()
def seed(payload):
 if set(payload)!={"source_ids"} or not isinstance(payload["source_ids"],list):raise ValueError("Use actual vault source IDs")
 s=load()
 if not s.get("profile"):raise ValueError("Confirm owner interests first")
 known={m.get("kg_id"):m for _,_,_,m in knowledge.docs(VAULT) if m.get("kg_id")}
 ids=list(dict.fromkeys(payload["source_ids"]))
 if not ids or len(ids)>12 or any(id not in known or known[id].get("status") not in {"verified","abstract_only"} or not known[id].get("source") for id in ids):
  raise ValueError("Seed reference must point to existing verified/abstract-only evidence")
 s["seed_ids"]=list(dict.fromkeys(s.get("seed_ids",[])+ids))
 save(WIZARD,s);return status()
def sample(payload):
 s=load()
 if set(payload)!={"path","delivered"} or payload.get("delivered") is not True:raise ValueError("Record a sample only after confirmed private delivery")
 rel=Path(payload["path"]);root=VAULT/"reports/sample";p=VAULT/rel
 if root.resolve() not in p.resolve().parents or p.is_symlink() or not p.is_file() or p.suffix!=".md":raise ValueError("Save sample separately under reports/sample")
 text=p.read_text(encoding="utf-8")
 source_docs={m.get("kg_id"):m for _,_,_,m in knowledge.docs(VAULT) if m.get("kg_id")}
 if not s.get("seed_ids") or not all(x in text or source_docs.get(x,{}).get("source","<missing>") in text for x in s["seed_ids"]):raise ValueError("Sample must reference all recorded seed IDs or source URLs")
 s["sample"]={"path":rel.as_posix(),"delivered":True,"recorded_at":now(),"partial":len(s["seed_ids"])<3,"covered_seed_ids":s["seed_ids"][:]}
 save(WIZARD,s);return status()
def schedule(payload):
 s=load();p=s.get("profile") or {}
 k=payload.get("kind");st=payload.get("status")
 if k not in SCHEDULES or not p or st not in {"created","unsupported","disabled"}:raise ValueError("Invalid schedule receipt")
 e=s["schedules"].get(k,{})
 if st=="created":
  if not p[k]["enabled"] or not (s.get("sample") or {}).get("delivered") or not set(s.get("seed_ids",[])).issubset(set((s.get("sample") or {}).get("covered_seed_ids",[]))) or len(s.get("seed_ids",[]))<3:
   raise ValueError("Owner must opt in and sample report must be sent before schedule activation")
  if p.get("qmd_requested") and not (s.get("retrieval") or {}).get("verified"):raise ValueError("Verify requested retrieval or obtain owner acceptance of fallback")
  if set(payload)!={"kind","status","task_id","next_run","verified"} or payload.get("verified") is not True or not str(payload.get("task_id","")).strip():
   raise ValueError("Record actual host scheduler ID and verified next run, not a plan")
  v=datetime.fromisoformat(payload["next_run"].replace("Z","+00:00"))
  if not v.tzinfo:raise ValueError("Next run requires timezone")
  existing=e.get("task_id") or e.get("existing_task_id")
  if existing and existing!=payload["task_id"]:raise ValueError("Update existing registered task; do not create duplicates")
 elif st=="unsupported":
  if set(payload)!={"kind","status","reason"} or not str(payload.get("reason","")).strip():raise ValueError("Give real host scheduler limitation")
  if not p[k]["enabled"]:raise ValueError("Use disabled for an owner opt-out")
  if e.get("task_id") or e.get("existing_task_id"):raise ValueError("A registered task exists; verify its state before marking unsupported")
 elif st=="disabled":
  if p[k]["enabled"]:raise ValueError("Owner has requested this schedule")
  existing=e.get("task_id") or e.get("existing_task_id")
  if existing:
   if payload.get("verified") is not True:raise ValueError("Verify host task was paused or removed")
  if set(payload)-{"kind","status","verified","disposition"}:raise ValueError("Unexpected receipt fields")
  if "disposition" in payload and (not existing or payload.get("disposition") not in {"paused","removed"}):raise ValueError("A disposition requires a registered task and verified pause or removal")
 receipt={x:y for x,y in payload.items() if x!="kind"}
 # Retain a paused (or legacy unspecified) registration for later resume.
 # Only an explicitly verified removal permits a fresh registration.
 if st=="disabled" and existing and payload.get("disposition")!="removed":receipt["existing_task_id"]=existing
 s["schedules"][k]=receipt
 save(WIZARD,s);return status()
def retrieval(payload):
 s=load()
 if not {"mode","verified","query"}.issubset(set(payload)) or set(payload)-{"mode","verified","query","fallback_accepted"} or payload["mode"] not in {"qmd-hybrid","qmd-hybrid-rerank","fts-fallback"} or payload["verified"] is not True or not str(payload["query"]).strip():raise ValueError("Record actual successful query; disclose fallback")
 if payload["mode"]=="fts-fallback" and (s.get("profile") or {}).get("qmd_requested") and payload.get("fallback_accepted") is not True:raise ValueError("Owner acceptance required for requested QMD fallback")
 s["retrieval"]={"mode":"qmd-hybrid" if payload["mode"]=="qmd-hybrid-rerank" else payload["mode"],"verified":True,"query":payload["query"],"fallback_accepted":payload.get("fallback_accepted",False),"recorded_at":now()}
 save(WIZARD,s);return status()
def doctor(smoke_query=None,expect_title=None):
 d={"python":sys.version.split()[0],"workspace":str(DATA_HOME),"workspace_marker":MARKER.is_file(),"vault_present":(VAULT/"knowledge").is_dir(),"qmd_binary":(RUNTIME/"node_modules/.bin/qmd").is_file(),"qmd_index_marker":(STATE/"qmd/vault-root.txt").is_file(),"wechat_config_present":(DATA_HOME/"wechat.json").is_file()}
 try:
  with sqlite3.connect(":memory:") as c:c.execute('CREATE VIRTUAL TABLE f USING fts5(t,tokenize="trigram")')
  d["fts5_trigram"]=True
 except sqlite3.Error:d["fts5_trigram"]=False
 if smoke_query:
  require_workspace()
  r=subprocess.run([sys.executable,str(Path(__file__).with_name("hybrid_search.py")),"search",smoke_query,"-n","5"],capture_output=True,text=True,timeout=240)
  if r.returncode: d["retrieval_smoke"]={"success":False,"reason":"Search command failed"}
  else:
   v=json.loads(r.stdout);titles=[x["title"] for x in v.get("results",[])]
   d["retrieval_smoke"]={"success":bool(titles) and (not expect_title or any(expect_title.casefold() in t.casefold() for t in titles)),"mode":v.get("mode"),"result_count":len(titles),"expected_title_found":bool(expect_title and any(expect_title.casefold() in t.casefold() for t in titles))}
 d["note"]="File presence is not functional proof. Run a real retrieval/collector smoke test; scheduler receipts require host verification."
 return d
def main():
 p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest="cmd",required=True)
 for cmd in ["status","profile","seed","sample","schedule","retrieval"]:s.add_parser(cmd)
 doc=s.add_parser("doctor");doc.add_argument("--smoke-query");doc.add_argument("--expect-title")
 g=s.add_parser("guard");g.add_argument("--workspace-id",required=True)
 a=p.parse_args()
 try:
  if a.cmd=="guard":m=require_workspace(a.workspace_id);r={"workspace_id":m["workspace_id"],"guard":"ok"}
  elif a.cmd=="status":r=status()
  elif a.cmd=="doctor":r=doctor(a.smoke_query,a.expect_title)
  else:r=globals()[a.cmd](json.load(sys.stdin))
  print(json.dumps(r,ensure_ascii=False,indent=2))
 except (ValueError,TypeError,KeyError,OSError) as e:p.error(str(e))
if __name__=="__main__":main()
