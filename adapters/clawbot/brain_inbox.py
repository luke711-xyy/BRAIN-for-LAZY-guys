#!/usr/bin/env python3
"""Owner-only ClawBot knowledge intake; durable handoff to private Second Brain.
No credentials or CDN URLs/keys are written to the inbox. Task text is preserved by bridge.poll.
"""
import bridge as b
import base64, contextlib, fcntl, hashlib, io, json, os, re, sys, tempfile, time
from pathlib import Path
from urllib.parse import urlparse
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import padding
from PIL import Image
import requests
ROOT=b.BASE/'brain-inbox'; META=ROOT/'pending'; MEDIA=ROOT/'media'; DONE=ROOT/'archived'
for d in (ROOT,META,MEDIA,DONE):
 d.mkdir(mode=0o700,exist_ok=True)
 if d.is_symlink():raise RuntimeError('unsafe inbox')
MAX=100*1024*1024
URL=re.compile(r'https?://[^\s<>\"\'，。！？；、]+',re.I)
TASK=re.compile(r'^(?:请(?:帮我)?|帮我)?\s*(?:提醒(?:我)?|新增(?:日程|待办|任务)|添加(?:日程|待办|任务)|查看(?:今天|明天|日程|待办|任务)|查询(?:日程|待办|任务)|完成(?:任务|待办)|取消(?:日程|待办|任务)|修改(?:日程|任务|待办))')
KNOW=re.compile(r'(?:第二大脑|知识图谱|知识库|收藏|归档|收录|保存资料)')
def write(path,obj):
 with tempfile.NamedTemporaryFile('w',dir=path.parent,encoding='utf8',delete=False) as f:
  os.fchmod(f.fileno(),0o600);json.dump(obj,f,ensure_ascii=False);f.flush();os.fsync(f.fileno());name=f.name
 os.replace(name,path)
def exists(key):return (META/(key+'.json')).exists() or (DONE/(key+'.json')).exists()
def valid_link(u):
 try:
  p=urlparse(u);return p.scheme in ('https','http') and bool(p.hostname) and not(p.username or p.password) and not p.hostname.endswith(('.local','.localhost','.internal')) and '.' in p.hostname and not re.match(r'^[\d.:]+$',p.hostname)
 except ValueError:return False
def record(key,base):
 if exists(key):return
 write(META/(key+'.json'),{'id':key,**base})
def extract(item):
 if item.get('type') in (1,2,3,4,5):yield item
 ref=item.get('ref_msg')
 if isinstance(ref,dict) and isinstance(ref.get('message_item'),dict):
  nested=ref['message_item']
  if nested.get('type') in (1,2,3,4,5):yield nested

def get_media(item,key):
 kind={2:'image',3:'voice',4:'file',5:'video'}[item['type']];d=item.get(kind+'_item') or {};m=d.get('media') or {};full=m.get('full_url');query=m.get('encrypt_query_param');aes=m.get('aes_key');out={'kind':kind,'status':'pending_media','original_name':None}
 if kind=='voice' and isinstance(d.get('text'),str) and d['text'].strip():out['transcript']=d['text'][:3000]
 if kind=='file':out['original_name']=Path(str(d.get('file_name','file'))).name[:160]
 if not (full or query):return {**out,'reason':'missing_media_reference'}
 try:
  if full:
   u=urlparse(full);host=u.hostname or ''
   if u.scheme!='https' or not host.endswith('.weixin.qq.com') or u.username or u.password or u.port not in (443,None):return {**out,'reason':'unverified_cdn_host'}
   url=full;params=None
  else:url='https://novac2c.cdn.weixin.qq.com/c2c/download';params={'encrypted_query_param':query}
  with requests.get(url,params=params,timeout=(8,30),stream=True,allow_redirects=False) as r:
   if r.status_code!=200:return {**out,'reason':f'cdn_http_{r.status_code}'}
   chunks=[];size=0
   for chunk in r.iter_content(65536):
    size+=len(chunk)
    if size>MAX+16:return {**out,'reason':'too_large'}
    chunks.append(chunk)
  data=b''.join(chunks)
  if kind=='image' and d.get('aeskey'):raw=bytes.fromhex(d['aeskey'])
  elif aes:
   raw=base64.b64decode(aes,validate=True)
   if len(raw)==32 and re.fullmatch(b'[0-9a-fA-F]{32}',raw):raw=bytes.fromhex(raw.decode('ascii'))
  else:raw=None
  if kind!='image' and not raw:return {**out,'reason':'missing_media_key'}
  if raw:
   if len(raw)!=16:return {**out,'reason':'invalid_key_format'}
   dec=Cipher(algorithms.AES(raw),modes.ECB()).decryptor();plain=dec.update(data)+dec.finalize();unpad=padding.PKCS7(128).unpadder();data=unpad.update(plain)+unpad.finalize()
  if len(data)>MAX:return {**out,'reason':'too_large'}
  if kind=='image':
   im=Image.open(io.BytesIO(data));im.verify();out.update(width=im.width,height=im.height,format=im.format);ext={'JPEG':'.jpg','PNG':'.png','WEBP':'.webp','GIF':'.gif'}.get(im.format,'.img')
  elif kind=='video':
   if len(data)<12 or data[4:8]!=b'ftyp':return {**out,'reason':'unrecognized_video_container'}
   ext='.mp4'
  elif kind=='voice':
   ext={1:'.pcm',2:'.adpcm',3:'.bin',4:'.speex',5:'.amr',6:'.silk',7:'.mp3',8:'.ogg'}.get(d.get('encode_type'),'.silk')
  else:
   ext=Path(out['original_name']).suffix.lower();ext=ext if re.fullmatch(r'\.[a-z0-9]{1,8}',ext) else '.bin'
  sha=hashlib.sha256(data).hexdigest();p=MEDIA/(sha+ext)
  if not p.exists():
   with tempfile.NamedTemporaryFile('wb',dir=MEDIA,delete=False) as f:
    os.fchmod(f.fileno(),0o600);f.write(data);f.flush();os.fsync(f.fileno());name=f.name
   os.replace(name,p)
  return {**out,'status':'received','bytes':len(data),'sha256':sha,'file':str(p)}
 except Exception as ex:return {**out,'reason':type(ex).__name__}
def capture(response,owner,state):
 count=0
 for m in response.get('msgs',[]):
  if m.get('from_user_id')!=owner or m.get('group_id') or m.get('message_type')!=1 or m.get('delete_time_ms') or m.get('message_state') not in (None,2):continue
  mid=m.get('message_id') or m.get('client_id')
  if not mid:continue
  msgkey=hashlib.sha256(str(mid).encode()).hexdigest()[:24]
  if msgkey in state.get('seen',[]) or msgkey in state.get('pending',{}):continue
  stamp=m.get('create_time_ms');stamp=min(time.time(),stamp/1000) if isinstance(stamp,(int,float)) and stamp else time.time()
  items=[i for original in m.get('item_list',[]) for i in extract(original)]
  text='\n'.join(str(i.get('text_item',{}).get('text','')) for i in items if i.get('type')==1).strip()
  is_task=bool(TASK.match(text)) and not KNOW.search(text)
  base={'source':'wechat-clawbot','message_id':msgkey,'sent_at':stamp}
  direct='\n'.join(str(i.get('text_item',{}).get('text','')) for i in m.get('item_list',[]) if i.get('type')==1).strip()
  quoted=bool(any(i.get('ref_msg') for i in m.get('item_list',[])))
  if text:
   k=hashlib.sha256((msgkey+'|text').encode()).hexdigest()[:32]
   if not exists(k):record(k,{**base,'kind':'text','status':'received','text':(direct or text)[:3000],'quoted_context':text[:3000] if quoted else None,'route_hint':'possible_task' if is_task else 'classify'});count+=1
  for n,i in enumerate(items):
   typ=i.get('type')
   if typ==1 and not is_task:
    t=str(i.get('text_item',{}).get('text',''))
    for u in sorted(set(match.rstrip('.,!?;:，。！？；、)]}）】') for match in URL.findall(t))):
     if not valid_link(u):continue
     k=hashlib.sha256((msgkey+'|url|'+u).encode()).hexdigest()[:32]
     if not exists(k):record(k,{**base,'kind':'url','status':'received','url':u,'title_hint':t[:400]});count+=1
   elif typ in (2,3,4,5):
    k=hashlib.sha256(f'{msgkey}|media|{n}|{typ}'.encode()).hexdigest()[:32]
    if not exists(k):record(k,{**base,**get_media(i,k)});count+=1
 return count

def pending():
 return [json.loads(p.read_text()) for p in sorted(META.glob('*.json')) if not p.is_symlink()]
def poll():
 original=b.api;new=0
 def hook(*args,**kwargs):
  nonlocal new
  r=original(*args,**kwargs)
  if len(args)>1 and args[1]=='ilink/bot/getupdates' and r.get('ret',0)==0 and r.get('errcode',0)==0:new+=capture(r,b.load(b.CRED)['owner'],b.load(b.STATE))
  return r
 b.api=hook
 with contextlib.redirect_stdout(io.StringIO()) as s:b.poll()
 result=json.loads(s.getvalue());result['brain_new']=new;result['brain_pending_count']=len(pending());print(json.dumps(result,ensure_ascii=False))
def ack(ids):
 for k in ids:
  if not re.fullmatch(r'[0-9a-f]{32}',k):raise ValueError('invalid id')
  src=META/(k+'.json');dst=DONE/(k+'.json')
  if src.exists() and not dst.exists():os.replace(src,dst)
 print(json.dumps({'status':'ok','pending_count':len(pending())}))
def mark_reported(channel,ids):
 if channel not in ('wechat','dot','filtered','uncertain'):raise ValueError('invalid channel')
 for k in ids:
  if not re.fullmatch(r'[0-9a-f]{32}',k):raise ValueError('invalid id')
  p=META/(k+'.json')
  if p.exists():
   v=json.loads(p.read_text())
   if not v.get('reported_at'):
    v['reported_at']=time.time();v['reported_channel']=channel;write(p,v)
 print(json.dumps({'status':'ok'}))
def main():
 cmd=sys.argv[1]
 if cmd=='poll':
  # One receiver at a time. The launchd long-poller releases bridge.lock while
  # waiting on the network; fallback ticks can read its durable inbox immediately.
  with (b.BASE/'receiver.lock').open('a') as receiver:
   try:fcntl.flock(receiver,fcntl.LOCK_EX|fcntl.LOCK_NB)
   except BlockingIOError:
    with (b.BASE/'bridge.lock').open('a') as f:
     fcntl.flock(f,fcntl.LOCK_EX)
     s=b.load(b.STATE,{})
     print(json.dumps({'status':'ok','pending':list(s.get('pending',{}).values()),'brain_new':0,'brain_pending_count':len(pending()),'local_receiver_active':True},ensure_ascii=False))
    return
   with (b.BASE/'bridge.lock').open('a') as f:
    fcntl.flock(f,fcntl.LOCK_EX);poll()
  return
 with (b.BASE/'bridge.lock').open('a') as f:
  fcntl.flock(f,fcntl.LOCK_EX)
  if cmd=='list':print(json.dumps({'status':'ok','pending':pending()},ensure_ascii=False))
  elif cmd=='ack':ack(sys.argv[2:])
  elif cmd=='report':mark_reported(sys.argv[2],sys.argv[3:])
  else:raise ValueError('invalid command')
if __name__=='__main__':
 try:main()
 except Exception as e:print(json.dumps({'status':'error','error_type':type(e).__name__}));sys.exit(1)
