#!/usr/bin/env python3
"""Optional wx-cli adapter. No credentials, bootstrap, raw export or unauthorized chats."""
import argparse,json,os,re,subprocess,tempfile,ipaddress,hashlib,fcntl
from pathlib import Path
from urllib.parse import urlsplit,parse_qsl,urlencode
from settings import DATA_HOME
TRACKING = {"scene","from","isappinstalled","subscene","clicktime","enterid","share_token","share_source","xsec_source","xsec_token","app_version","app_platform","ignoreEngage","pass_ticket","exportkey","chksm","sessionid"}
TRACKING |= {"poc_token","mpshare","srcid","sharer_shareinfo","sharer_shareinfo_first","share_from_user_hidden","type","author_share","commentAnchorType","commentFeaturesOpt","xhsshare","shareRedId","apptime","share_id","share_channel","track_code"}
WECHAT_KEYS={"__biz","mid","idx","sn"}
HOSTS={"mp.weixin.qq.com":"WeChat article","xhslink.com":"Xiaohongshu","www.xiaohongshu.com":"Xiaohongshu","xiaohongshu.com":"Xiaohongshu","arxiv.org":"paper","weixin.qq.com":"WeChat Channels","weixin110.qq.com":"WeChat external confirmation","github.com":"GitHub project","huggingface.co":"Hugging Face","openreview.net":"paper"}
URL_RE=re.compile(r'https://[^\s<>「」“”"\'，。；、）】]+')

def canonical(value):
    if not isinstance(value,str) or len(value)>4096: return None
    try:
        u=urlsplit(value.strip())
        if u.scheme!="https" or u.username or u.password or u.port not in (None,443): return None
        host=u.hostname or ""
        # Public names only. Do not mistake a spoofed known hostname for the real one.
        try: ipaddress.ip_address(host); return None
        except ValueError: pass
        if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}",host):return None
        if host.endswith((".local",".localhost",".test",".invalid",".example",".internal",".lan",".home",".onion")):return None
        if any(host.startswith(k+".") for k in HOSTS):return None
        if host=="weixin110.qq.com":
            # Only preserve the exact, ordinary WeChat external-page confirmation locally.
            # Never archive this wrapper itself; the agent reads the displayed public target.
            expected={"click","bankey","midpagecode","bancode"}
            qs=parse_qsl(u.query,keep_blank_values=True,max_num_fields=4)
            if u.path!="/cgi-bin/mmspamsupport-bin/newredirectconfirmcgi" or len(qs)!=4 or {k for k,v in qs}!=expected or any(not re.fullmatch(r"[a-f0-9]{16,1024}",v,re.I) for k,v in qs) or u.fragment not in ("","wechat_redirect"):return None
            return "https://"+host+u.path+"?"+u.query+("#"+u.fragment if u.fragment else "")

        if chr(92) in u.path or "%" in u.path: return None
        items=parse_qsl(u.query,keep_blank_values=True,max_num_fields=64)
        allowed=WECHAT_KEYS if host=="mp.weixin.qq.com" and u.path=="/s" else {"id"} if host=="openreview.net" and u.path in ("/forum","/pdf") else set()
        # Unknown query parameters can contain credentials or private access tokens.
        if any(k not in allowed and k not in TRACKING and not k.startswith("utm_") for k,v in items): return None
        if len({k for k,v in items if k in allowed}) != len([k for k,v in items if k in allowed]): return None
        params={k:v for k,v in items if k in allowed}
        path=u.path.rstrip("/")
        host=u.hostname or ""
        if host=="mp.weixin.qq.com":
            if path=="/s":
                if set(params)!=WECHAT_KEYS or not all(re.fullmatch(r'[A-Za-z0-9_+=/-]+',v) for v in params.values()): return None
            elif not re.fullmatch(r"/s/[A-Za-z0-9_-]+",path): return None
        elif host=="weixin.qq.com":
            if not re.fullmatch(r"/sph/[A-Za-z0-9_-]+",path): return None
        elif host=="xhslink.com":
            if not re.fullmatch(r"/(?:o/|a/)?[A-Za-z0-9_-]+",path): return None
        elif host in {"www.xiaohongshu.com","xiaohongshu.com"}:
            if not re.fullmatch(r"/(?:explore|discovery/item)/[0-9a-fA-F]{24}",path): return None
            host="www.xiaohongshu.com"
        elif host=="arxiv.org":
            if not re.fullmatch(r"/(?:abs|pdf|html)/\d{4}\.\d{4,5}(?:v\d+)?(?:\.pdf)?",path): return None
            path="/abs/"+path.split("/")[-1].removesuffix(".pdf")
        elif host=="openreview.net":
            if path not in ("/forum","/pdf") or set(params)!={"id"} or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",params["id"]):return None
        else:
            # Unknown public sites become review candidates, not verified sources.
            # Login/authorization or token-like path segments are not collected.
            if re.search(r"(?:^|/)(?:login|signin|oauth|auth|reset-password|invite|token|session)(?:/|$)",path,re.I):return None
            if not path:path="/"
        return "https://"+host+path+("?"+urlencode(sorted(params.items())) if params else "")
    except (ValueError,TypeError): return None

def candidates(payload,self_id):
    if not isinstance(self_id,str) or not self_id.strip() or self_id.endswith("@chatroom"):
        raise ValueError("A verified self-chat ID is required")
    if not isinstance(payload,dict) or payload.get("ok") is not True:
        raise ValueError("No successful wx-cli timeline response")
    data=payload.get("data")
    if not isinstance(data,dict) or not isinstance(data.get("messages"),list):
        raise ValueError("Unrecognized wx-cli timeline response")
    results={}
    for row in data["messages"]:
        if not isinstance(row,dict): continue
        mid=row.get("id")
        if not isinstance(mid,dict) or mid.get("talker")!=self_id or row.get("is_from_me") is not True: continue
        links=[]
        link=row.get("link")
        if isinstance(link,dict) and row.get("kind") in {"link","image","appmsg","app","webpage"}:
            links.append((link.get("url"),link.get("title")))
        if row.get("kind")=="text" and isinstance(row.get("text"),str):
            links.extend((url.rstrip(".)]"),None) for url in URL_RE.findall(row["text"]))
        for url,title in links:
            url=canonical(url)
            if not url: continue
            title=" ".join(title.split())[:200] if isinstance(title,str) else ""
            candidate={"url":url,"title":title,"kind":HOSTS.get(urlsplit(url).netloc,"public web candidate"),"status":"pending"}
            if url not in results or (title and not results[url]["title"]):
                results[url]=candidate
    return list(results.values())

def merge(old,new):
 out={x["url"]:x for x in old}
 for x in new:
  if x["url"] not in out or (x["title"] and not out[x["url"]].get("title")):out[x["url"]]=x
 return list(out.values())
def process_page(payload,sid,state):
 d=payload["data"]; q=d["query"];rows=d["messages"]
 if d.get("freshness",{}).get("message_source")!="live_message_db" or d.get("warnings"):raise ValueError("Incomplete source: do not advance cursor")
 if any(not isinstance(r.get("id"),dict) or r["id"].get("talker")!=sid for r in rows):raise ValueError("Self-chat scope violation")
 token=q.get("cursor",{}).get("next_after_message_token")
 if rows and not isinstance(token,str):raise ValueError("Cursor missing")
 if rows and token==state.get("cursor"):raise ValueError("Cursor stalled")
 media={x["id"]:x for x in state.get("media_candidates",[])}
 for row in rows:
  rid=row.get("id",{})
  if row.get("is_from_me") is not True or row.get("kind")!="image" or type(rid.get("local_id")) is not int:continue
  identity=rid.get("server_id_str") or rid.get("message_token") or rid["local_id"]
  key=hashlib.sha256(("image:"+str(identity)).encode()).hexdigest()[:24]
  media.setdefault(key,{"id":key,"kind":"image","local_id":rid["local_id"],"status":"pending_local_media"})
 return {**state,"self_chat_id":sid,"cursor":token if rows else state.get("cursor"),"candidates":merge(state.get("candidates",[]),candidates(payload,sid)),"media_candidates":list(media.values())},len(rows),bool(q.get("has_more"))
def atomic(path,value):
 path.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile("w",encoding="utf-8",dir=path.parent,delete=False) as f:
  json.dump(value,f,ensure_ascii=False,indent=2);f.write("\n");n=f.name
 os.chmod(n,0o600);os.replace(n,path)
def read(path,default):
 if path.is_symlink():raise ValueError("Symlink input refused")
 return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default
def _collect(config,statepath,outpath):
 required={"cli_path","self_chat_label","self_chat_id","owner_confirmed"}
 if set(config)!=required or config["owner_confirmed"] is not True:raise ValueError("Only an explicitly confirmed owner self-chat is supported")
 sid=config["self_chat_id"]; label=config["self_chat_label"]
 if not isinstance(sid,str) or not sid or sid.endswith("@chatroom") or not isinstance(label,str) or not label:raise ValueError("Missing explicit self-chat scope")
 cli=Path(config["cli_path"]).expanduser()
 if not cli.is_file():raise ValueError("Install and authorize wx-cli yourself before connecting this optional adapter")
 def query(*args):
  p=subprocess.run([str(cli),"--strict-read-only",*args],capture_output=True,text=True,timeout=35)
  d=json.loads(p.stdout)
  if d.get("ok") is not True:raise ValueError("Strict read-only access failed; no automatic key refresh")
  return d
 matches=[x for x in query("resolve-chat",label)["data"].get("candidates",[]) if x.get("display_name")==label and x.get("match")=="display_name_exact" and x.get("chat_type")=="private"]
 if len(matches)!=1 or matches[0].get("username")!=sid:raise ValueError("Not uniquely matched to confirmed self-chat. Stop.")
 state=read(statepath,{"self_chat_id":sid,"cursor":None,"candidates":[]})
 if state["self_chat_id"]!=sid:raise ValueError("Account or self-chat changed: stop")
 n=0; old=len(state["candidates"]);first=not state["cursor"]
 for _ in range(5):
  args=["timeline",sid,"--limit","100"]
  if state["cursor"]:args+=["--after-message-token",state["cursor"]]
  state,count,more=process_page(query(*args),sid,state);n+=count
  atomic(statepath,state)
  if first or not more or count==0:break
 safe=[x for x in state["candidates"] if canonical(x.get("url"))==x.get("url") and urlsplit(x["url"]).hostname!="weixin110.qq.com"]
 # public-candidates.json intentionally excludes private state, IDs, timestamps and cursor.
 atomic(outpath,safe)
 return {"scanned":n,"new_candidates":len(state["candidates"])-old,"total_candidates":len(safe),"local_confirmations":sum(x.get("kind")=="WeChat external confirmation" for x in state["candidates"]),"local_media":len(state.get("media_candidates",[]))}
def collect(config,statepath,outpath):
 statepath.parent.mkdir(parents=True,exist_ok=True)
 with (statepath.parent/"wechat-intake.lock").open("a") as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  return _collect(config,statepath,outpath)
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--config",type=Path,default=DATA_HOME/"wechat.json")
 p.add_argument("--state",type=Path,default=DATA_HOME/"state/wechat-cursor.json")
 p.add_argument("--output",type=Path,default=DATA_HOME/"public-candidates.json")
 a=p.parse_args()
 if len({a.config.resolve(),a.state.resolve(),a.output.resolve()})!=3:p.error("Config, private state and shareable candidates must differ")
 try: print(json.dumps(collect(read(a.config,{}),a.state,a.output),ensure_ascii=False))
 except (OSError,ValueError,KeyError,TypeError,subprocess.TimeoutExpired):p.error("Local collection failed safely. Verify the owner-selected chat and strict read-only setup. No raw results or credentials were exported.")
if __name__=="__main__":main()
