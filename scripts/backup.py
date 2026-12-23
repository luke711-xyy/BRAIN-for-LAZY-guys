#!/usr/bin/env python3
"""Export/verify a private vault checkpoint, and restore only to a new workspace."""
import argparse,hashlib,json,os,re,sqlite3,stat,tempfile,zipfile,shutil
from pathlib import Path,PurePosixPath
from datetime import datetime,timezone
from settings import DATA_HOME,VAULT,STATE
from onboard import require_workspace
FIXED={"settings.json","state/workspace.json","state/onboarding.json","state/memory-lifecycle.sqlite"}
LIMIT=1024*1024*1024
def digest(b):return hashlib.sha256(b).hexdigest()
def safe_name(n):
 p=PurePosixPath(n)
 return (not p.is_absolute() and len(p.parts)>0 and all(x not in ("",".","..") for x in p.parts)
  and "\\" not in n and ":" not in n and (n in FIXED or bool(re.fullmatch(r'state/discussions/[A-Za-z0-9_-]{1,100}\.json',n)) or (p.parts[0]=="vault" and len(p.parts)>1)))
def create(output):
 m=require_workspace()
 output=output.expanduser().resolve()
 if output.exists() or VAULT.resolve() in output.parents:raise ValueError("Backup destination must be a new file outside the vault")
 output.parent.mkdir(parents=True,exist_ok=True)
 files={}
 for p in sorted(VAULT.rglob("*")):
  if p.is_symlink():raise ValueError("Symlink in vault; inspect before backup")
  if p.is_file():
   rel=p.relative_to(DATA_HOME).as_posix()
   if not safe_name(rel):raise ValueError("Unsupported filename")
   files[rel]=p
 for n in ("settings.json","state/workspace.json","state/onboarding.json"):
  p=DATA_HOME/n
  if p.is_file() and not p.is_symlink():files[n]=p
 for p in sorted((STATE/'discussions').glob('*.json')):
  if p.is_symlink() or not safe_name(p.relative_to(DATA_HOME).as_posix()):raise ValueError('Unsafe discussion history')
  files[p.relative_to(DATA_HOME).as_posix()]=p
 with tempfile.TemporaryDirectory(dir=output.parent) as d:
  temp=Path(d)
  db=STATE/"memory-lifecycle.sqlite"
  if db.is_file() and not db.is_symlink():
   with sqlite3.connect(f"file:{db.resolve()}?mode=ro",uri=True) as src, sqlite3.connect(temp/"ledger.sqlite") as dest:src.backup(dest)
   files["state/memory-lifecycle.sqlite"]=temp/"ledger.sqlite"
  if sum(p.stat().st_size for p in files.values())>LIMIT:raise ValueError("Snapshot exceeds 1GiB safety limit")
  manifest={"schema":1,"workspace_id":m["workspace_id"],"created_at":datetime.now(timezone.utc).isoformat(),"files":{}}
  tmpzip=temp/"archive.zip"
  with zipfile.ZipFile(tmpzip,"w",zipfile.ZIP_DEFLATED) as z:
   for n,p in files.items():
    data=p.read_bytes();manifest["files"][n]={"sha256":digest(data),"bytes":len(data)}
    z.writestr(n,data)
   z.writestr("manifest.json",json.dumps(manifest,ensure_ascii=False,indent=2))
  os.chmod(tmpzip,0o600);os.replace(tmpzip,output)
 return {"workspace_id":m["workspace_id"],"file_count":len(files),"archive_sha256":digest(output.read_bytes()),"output":str(output),"note":"Private file; keep a durable independent copy through an owner-authorized destination."}
def verify(archive):
 with zipfile.ZipFile(archive) as z:
  names=z.namelist()
  if len(names)!=len(set(names)) or "manifest.json" not in names:raise ValueError("Invalid or duplicate members")
  if sum(x.file_size for x in z.infolist())>LIMIT+1024*1024:raise ValueError("Archive exceeds safety limit")
  m=json.loads(z.read("manifest.json"))
  if not isinstance(m,dict) or m.get("schema")!=1 or not m.get("workspace_id") or not isinstance(m.get("files"),dict):raise ValueError("Invalid manifest")
  expected=m["files"]
  if set(names)!=(set(expected)|{"manifest.json"}):raise ValueError("Manifest/member mismatch")
  for info in z.infolist():
   if info.filename=="manifest.json":continue
   if not safe_name(info.filename) or stat.S_ISLNK(info.external_attr>>16) or info.is_dir():raise ValueError("Unsafe archive member")
   b=z.read(info);v=expected[info.filename]
   if v.get("bytes")!=len(b) or v.get("sha256")!=digest(b):raise ValueError("Checksum mismatch")
  if not {"settings.json","state/workspace.json"}.issubset(expected) or not any(n.startswith("vault/knowledge/") for n in expected):raise ValueError("Incomplete vault checkpoint")
  marker=json.loads(z.read("state/workspace.json"))
  if marker.get("workspace_id")!=m["workspace_id"]:raise ValueError("Workspace ID mismatch")
 return m
def restore(archive,target):
 m=verify(archive)
 target=target.expanduser().resolve()
 if target.exists() and (not target.is_dir() or any(target.iterdir())):raise ValueError("Restore requires a new or empty workspace; never overwrite live vault")
 target.parent.mkdir(parents=True,exist_ok=True)
 stage=Path(tempfile.mkdtemp(prefix=".second-brain-restore-",dir=target.parent))
 try:
  with zipfile.ZipFile(archive) as z:
   for n in m["files"]:
    p=stage/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(n))
    if n.startswith("state/") or n=="settings.json":p.chmod(0o600)
  onboarding=stage/"state/onboarding.json"
  if onboarding.is_file():
   o=json.loads(onboarding.read_text(encoding="utf-8"))
   for entry in o.get("schedules",{}).values():
    if entry.get("status")=="created":
     entry["status"]="needs_reverify";entry["existing_task_id"]=entry.pop("task_id",None);entry.pop("verified",None)
   onboarding.write_text(json.dumps(o,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
  if target.exists():target.rmdir()
  os.replace(stage,target)
 except Exception:
  if stage.exists():shutil.rmtree(stage)
  raise
 return {"workspace_id":m["workspace_id"],"restored_files":len(m["files"]),"target":str(target),"note":"Verify any existing host scheduler receipts and rebuild local QMD; no external jobs were created."}
def main():
 p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest="cmd",required=True)
 c=s.add_parser("create");c.add_argument("--output",type=Path,required=True)
 v=s.add_parser("verify");v.add_argument("--archive",type=Path,required=True)
 r=s.add_parser("restore");r.add_argument("--archive",type=Path,required=True);r.add_argument("--target",type=Path,required=True)
 a=p.parse_args()
 try:
  if a.cmd=="create":out=create(a.output)
  elif a.cmd=="verify":
   m=verify(a.archive);out={"workspace_id":m["workspace_id"],"verified_files":len(m["files"]),"created_at":m["created_at"]}
  else:out=restore(a.archive,a.target)
  print(json.dumps(out,ensure_ascii=False,indent=2))
 except (ValueError,KeyError,TypeError,OSError,zipfile.BadZipFile) as e:p.error(str(e))
if __name__=="__main__":main()
