#!/usr/bin/env python3
"""Owner-only iLink transport, based on Tencent's official openclaw-weixin 2.4.10 API.
Uses the documented bot protocol; never modifies personal WeChat or captures its UI.
"""
import base64,fcntl,hashlib,json,os,random,re,secrets,sys,tempfile,time
from pathlib import Path
from urllib.parse import urlparse
import requests
BASE=Path(os.environ.get("SECOND_BRAIN_CLAWBOT_HOME",str(Path.home()/".local/share/second-brain-clawbot"))).expanduser().resolve()
BASE.mkdir(mode=0o700,parents=True,exist_ok=True)
if BASE.stat().st_mode&0o077:raise RuntimeError("ClawBot state directory must be private (chmod 700)")
sys.path.insert(0,str(BASE/'python-deps'))
ROOT='https://ilinkai.weixin.qq.com'
CRED=BASE/'credentials.json'; PAIR=BASE/'pairing.json'; STATE=BASE/'state.json'
VERSION='2.4.10'; AGENT='SecondBrain/1.0.0'

def save(p,data):
 with tempfile.NamedTemporaryFile('w',dir=BASE,encoding='utf-8',delete=False) as f:
  os.fchmod(f.fileno(),0o600); json.dump(data,f,ensure_ascii=False);f.flush();os.fsync(f.fileno()); tmp=f.name
 os.replace(tmp,p)
def load(p,default=None):
 if not p.exists():return default
 if p.is_symlink():raise RuntimeError('unsafe_file')
 return json.loads(p.read_text())
def validated_base(base):
 p=urlparse(base);host=p.hostname or ''
 if p.scheme!='https' or not (host=='ilinkai.weixin.qq.com' or host.endswith('.weixin.qq.com')) or p.username or p.password or p.port not in (443,None) or p.path not in ('','/') or p.query or p.fragment:raise RuntimeError('unexpected_api_host')
 return f'https://{host}'
def api(method,path,body=None,token=None,base=ROOT,params=None,timeout=20):
 base=validated_base(base)
 hdr={'iLink-App-Id':'bot','iLink-App-ClientVersion':str((2<<16)|(4<<8)|10)}
 if method=='POST':hdr.update({'Content-Type':'application/json','AuthorizationType':'ilink_bot_token','X-WECHAT-UIN':base64.b64encode(str(secrets.randbits(32)).encode()).decode()})
 if token:hdr['Authorization']='Bearer '+token
 res=requests.request(method,base+'/'+path,params=params,json=body,headers=hdr,timeout=timeout,allow_redirects=False)
 if res.status_code!=200:raise RuntimeError('http_error_'+str(res.status_code))
 try: data=res.json()
 except ValueError:raise RuntimeError('invalid_response')
 if not isinstance(data,dict):raise RuntimeError('invalid_response')
 return data
def start():
 if CRED.exists():raise RuntimeError('already_bound')
 p=load(PAIR,{})
 if p and time.time()-p.get('created',0)<120:print(json.dumps({'status':'pairing_already_pending','image':str(BASE/'clawbot-qr.png')}));return
 d=api('POST','ilink/bot/get_bot_qrcode',{'local_token_list':[]},params={'bot_type':'3'})
 q,img=d.get('qrcode'),d.get('qrcode_img_content')
 if not isinstance(q,str) or not isinstance(img,str) or not q or not img:raise RuntimeError('qr_not_issued')
 # QR content kept local, sent only to the verified owner as a QR image. No raw token in stdout.
 import qrcode
 im=qrcode.make(img); out=BASE/'clawbot-qr.png';im.save(out);os.chmod(out,0o600)
 save(PAIR,{'qrcode':q,'base':ROOT,'created':time.time()});print(json.dumps({'status':'scan_required','image':str(out)}))
def status(pin=None):
 if CRED.exists():print(json.dumps({'status':'bound'}));return
 p=load(PAIR)
 if not p or time.time()-p['created']>300:raise RuntimeError('no_fresh_qr')
 params={'qrcode':p['qrcode']}
 if pin:params['verify_code']=pin
 try:d=api('GET','ilink/bot/get_qrcode_status',base=p['base'],params=params,timeout=35)
 except requests.Timeout:print(json.dumps({'status':'wait'}));return
 s=d.get('status')
 if s=='scaned_but_redirect' and d.get('redirect_host'):
  p['base']=validated_base('https://'+d['redirect_host']);save(PAIR,p);print(json.dumps({'status':'scaned'}));return
 if s=='confirmed':
  token,owner,bot=d.get('bot_token'),d.get('ilink_user_id'),d.get('ilink_bot_id')
  if not all(isinstance(v,str) and v for v in (token,owner,bot)):raise RuntimeError('owner_not_verified')
  save(CRED,{'token':token,'owner':owner,'bot':bot,'base':validated_base(d.get('baseurl') or p['base'])});save(STATE,{'cursor':'','pending':{},'seen':[],'context_token':None,'last_inbound':0,'sent':{}});PAIR.unlink(missing_ok=True);(BASE/'clawbot-qr.png').unlink(missing_ok=True)
 print(json.dumps({'status':s if s in ['wait','scaned','confirmed','expired','need_verifycode','confirmed_but_need_verifycode','verify_code_blocked','binded_redirect'] else 'unknown_pair_status'}))
def base_info():return {'channel_version':VERSION,'bot_agent':AGENT}
def poll():
 c=load(CRED);s=load(STATE)
 if not c or not s:raise RuntimeError('not_bound')
 try:d=api('POST','ilink/bot/getupdates',{'get_updates_buf':s['cursor'],'base_info':base_info()},token=c['token'],base=c['base'],timeout=35)
 except requests.Timeout:print(json.dumps({'status':'ok','pending':list(s['pending'].values()),'longpoll_timeout':True},ensure_ascii=False));return
 if d.get('ret',0)!=0 or d.get('errcode',0)!=0:print(json.dumps({'status':'api_error','code':d.get('errcode') or d.get('ret')}));return
 for m in d.get('msgs',[]):
  if m.get('from_user_id')!=c['owner'] or m.get('group_id') or m.get('message_type')!=1 or m.get('delete_time_ms'):continue
  mid=m.get('message_id') or m.get('client_id')
  if not mid:continue
  k=hashlib.sha256(str(mid).encode()).hexdigest()[:24]
  if k in s['seen'] or k in s['pending']:continue
  now=time.time(); ts=m.get('create_time_ms')
  if not isinstance(ts,(int,float)) or not ts:ts=int(now*1000)
  stamp=min(now,ts/1000)
  if m.get('context_token') and stamp>=s.get('last_inbound',0):s['context_token']=m['context_token'];s['last_inbound']=stamp;s['window_sent']=0
  items=m.get('item_list',[])
  # Forwarded, quoted, non-text, external instructions are not treated as owner commands.
  if not items or any(i.get('type')!=1 or i.get('ref_msg') for i in items):s['seen'].append(k);continue
  msg='\n'.join(str(i.get('text_item',{}).get('text','')) for i in items).strip()
  if msg and len(msg)<=1500:s['pending'][k]={'id':k,'sent_at':stamp,'text':msg}
  else:s['seen'].append(k)
 s['cursor']=d.get('get_updates_buf') or s['cursor'];s['seen']=s['seen'][-2000:];save(STATE,s);print(json.dumps({'status':'ok','pending':list(s['pending'].values()),'window_open':bool(s['context_token'] and time.time()-s['last_inbound']<86400)},ensure_ascii=False))
def ack(ids):
 s=load(STATE)
 for mid in ids:
  if not re.fullmatch('[a-f0-9]{24}',mid):raise RuntimeError('invalid_id')
  if s['pending'].pop(mid,None) is not None:s['seen'].append(mid)
 s['seen']=s['seen'][-2000:];save(STATE,s);print(json.dumps({'status':'ok'}))
def send():
 c=load(CRED);s=load(STATE);p=json.load(sys.stdin);key=p.get('key');msg=p.get('body')
 if not isinstance(key,str) or not re.fullmatch(r'[a-zA-Z0-9_.:-]{1,100}',key) or not isinstance(msg,str) or not msg.strip() or len(msg)>1800:raise RuntimeError('invalid_message')
 if not c or not s:raise RuntimeError('not_bound')
 mid=hashlib.sha256(key.encode()).hexdigest()[:24]
 # A previous receipt remains authoritative even after the reply window closes.
 if mid in s['sent']:print(json.dumps({'status':s['sent'][mid],'duplicate':True}));return
 if not s.get('context_token') or time.time()-s['last_inbound']>=86400:print(json.dumps({'status':'window_closed'}));return
 if s.get('window_sent',0)>=10:print(json.dumps({'status':'window_quota'}));return
 s['sent'][mid]='unknown';s['window_sent']=s.get('window_sent',0)+1;save(STATE,s)
 req={'msg':{'from_user_id':'','to_user_id':c['owner'],'client_id':'second-brain-'+mid,'message_type':2,'message_state':2,'item_list':[{'type':1,'text_item':{'text':msg}}],'context_token':s['context_token']},'base_info':base_info()}
 try:
  d=api('POST','ilink/bot/sendmessage',req,token=c['token'],base=c['base'],timeout=15)
  state='accepted' if d.get('ret',0)==0 and d.get('message_id') else 'rejected' if d.get('ret',0)!=0 or d.get('errcode',0)!=0 else 'unknown'
 except Exception:state='unknown'
 s['sent'][mid]=state;save(STATE,s);print(json.dumps({'status':state}))
def main():
 with (BASE/'bridge.lock').open('a') as f:
  fcntl.flock(f,fcntl.LOCK_EX)
  cmd=sys.argv[1]
  if cmd=='start':start()
  elif cmd=='status':status(sys.stdin.readline().strip() if len(sys.argv)>2 and sys.argv[2]=='pin' else None)
  elif cmd=='poll':poll()
  elif cmd=='ack':ack(sys.argv[2:])
  elif cmd=='send':send()
  else:raise RuntimeError('unknown_command')
if __name__=='__main__':
 try:main()
 except RuntimeError as e:print(json.dumps({'status':'error','code':str(e)}));sys.exit(1)
 except Exception:print(json.dumps({'status':'error','code':'transport_or_local_failure'}));sys.exit(1)
