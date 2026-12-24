#!/usr/bin/env python3
"""Queue public link cards as pending evidence, without fetching or claiming to read them."""
import argparse,json
from pathlib import Path
from settings import VAULT
from collect_wechat import canonical as safe_candidate
from urllib.parse import urlsplit
import knowledge
def intake(vault,rows):
 if not isinstance(rows,list):raise ValueError("Expected a JSON array of public candidate cards")
 out=[]
 for r in rows:
  if not isinstance(r,dict) or set(r)-{"title","url","kind","status"} or r.get("status","pending")!="pending":raise ValueError("Only filtered public candidates allowed, no raw chat records")
  url=safe_candidate(r["url"])
  if not url or urlsplit(url).hostname=="weixin110.qq.com":raise ValueError("Confirm the public target locally; never import opaque wrappers, private or tokenized links")
  out.append(knowledge.add(vault,{"title":r.get("title") or "Public source — title to verify","url":url,"kind":r.get("kind","reference"),"status":"pending","summary":"","limits":"Candidate link only; primary content not yet verified.","topics":{},"provenance":"User-provided public link candidate"}))
 return out
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("file",type=Path);p.add_argument("--vault",type=Path,default=VAULT)
 a=p.parse_args()
 if not a.vault.is_dir():p.error("Initialize workspace first")
 if a.file.is_symlink() or a.file.stat().st_size>20*1024*1024:p.error("Only a bounded explicit candidate file is accepted")
 results=intake(a.vault,json.loads(a.file.read_text(encoding="utf-8")))
 counts={k:sum(x["state"]==k for x in results) for k in ("added","duplicate","upgraded")}
 print(json.dumps(counts))
if __name__=="__main__":main()
