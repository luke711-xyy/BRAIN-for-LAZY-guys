#!/usr/bin/env python3
"""Initialize one private, portable workspace and optionally install local QMD."""
import argparse,json,subprocess,os,uuid
from datetime import datetime,timezone
from settings import DATA_HOME,VAULT,STATE,RUNTIME
def init(adopt_existing=False):
 marker=STATE/"workspace.json"
 if marker.exists():
  if not (VAULT/"knowledge").is_dir() or not (DATA_HOME/"settings.json").is_file():
   raise SystemExit("Workspace marker exists but vault/settings are missing. Stop; restore the expected workspace instead.")
  return
 if VAULT.exists() and any(VAULT.iterdir()) and not adopt_existing:
  raise SystemExit("An existing vault has no marker. Review it, then explicitly choose --adopt-existing; do not reinitialize automatically.")
 if adopt_existing and not (VAULT/"knowledge").is_dir():
  raise SystemExit("Cannot adopt: no known vault layout")
 for folder in [VAULT/'knowledge/sources',VAULT/'knowledge/pending',VAULT/'knowledge/topics',VAULT/'knowledge/observations',VAULT/'reports/daily',VAULT/'reports/weekly',VAULT/'reports/sample',VAULT/'workflow',STATE]:
  folder.mkdir(parents=True,exist_ok=True)
 config=DATA_HOME/'settings.json'
 if not config.exists():
  config.write_text(json.dumps({"timezone":"UTC","daily_time":"19:00","weekly_day":"Sunday","weekly_time":"17:00","active_topics":[],"daily_report_enabled":False,"weekly_report_enabled":False},indent=2)+"\n",encoding="utf-8")
 topic=VAULT/'knowledge/topics/Research.md'
 if not topic.exists():topic.write_text("# Research\n\nAdd your own research questions and link evidence here.\n",encoding="utf-8")
 profile=VAULT/'workflow/interest-profile.md'
 if not profile.exists():profile.write_text("# Research focus\n\nAdd user-confirmed interests, current projects, and active questions with dates.\n",encoding="utf-8")
 readme=VAULT/'workflow/README.md'
 if not readme.exists():readme.write_text("# Private knowledge vault\n\nThis folder contains your own data. Never publish this folder or its indexes.\n",encoding="utf-8")
 marker.write_text(json.dumps({"workspace_id":str(uuid.uuid4()),"created_at":datetime.now(timezone.utc).isoformat(),"schema":1},indent=2)+"\n",encoding="utf-8")
 marker.chmod(0o600)
def install():
 RUNTIME.mkdir(parents=True,exist_ok=True)
 cache=STATE/'npm-cache';cache.mkdir(exist_ok=True)
 subprocess.run(["npm","--cache",str(cache),"--prefix",str(RUNTIME),"install","@tobilu/qmd@2.9.0","--omit=dev","--no-audit","--no-fund"],check=True)
 subprocess.run([str(RUNTIME/'node_modules/.bin/qmd'),"--version"],check=True)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--with-qmd",action="store_true",help="Download and install the pinned public package. Models are downloaded on first refresh.")
 p.add_argument("--adopt-existing",action="store_true",help="Explicitly add a marker to an inspected legacy vault without replacing its files.")
 args=p.parse_args();init(args.adopt_existing)
 if args.with_qmd:install()
 print(f"Private workspace initialized: {DATA_HOME}")
 print("Edit settings.json for local preferences; no scheduler or social-account access is activated by setup.")
if __name__=="__main__":main()
