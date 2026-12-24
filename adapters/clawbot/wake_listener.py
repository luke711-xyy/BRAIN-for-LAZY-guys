"""HTTPS-only wake transport. No message contents or credentials transit mail."""
import hashlib,hmac,json,os,secrets,tempfile,time
from pathlib import Path
from urllib.parse import urlparse
import requests
from bridge import BASE
CFG=BASE/"wake-config.json"
def load(f,default):
    if f.is_symlink():raise RuntimeError("unsafe_file")
    return json.loads(f.read_text()) if f.exists() else default
def save(f,value):
    with tempfile.NamedTemporaryFile("w",dir=BASE,delete=False) as fh:
        os.fchmod(fh.fileno(),0o600);json.dump(value,fh);fh.flush();os.fsync(fh.fileno());tmp=fh.name
    os.replace(tmp,f)
def signal(c):
    if c.get("transport")!="https":raise RuntimeError("unsupported_transport")
    u=urlparse(c["http_endpoint"])
    if u.scheme!="https" or u.hostname!="script.google.com" or u.port not in (None,443) or u.username or u.password or not u.path.startswith("/macros/s/") or not u.path.endswith("/exec") or u.query or u.fragment:raise RuntimeError("invalid_endpoint")
    key=c["http_signing_key"]
    if len(key)!=64 or any(ch not in "0123456789abcdef" for ch in key):raise RuntimeError("invalid_signing_key")
    ts=int(time.time());nonce=secrets.token_hex(16)
    sig=hmac.new(key.encode(),f"{ts}.{nonce}".encode(),hashlib.sha256).hexdigest()
    r=requests.post(c["http_endpoint"],json={"ts":ts,"nonce":nonce,"sig":sig},timeout=20,allow_redirects=False)
    # Apps Script ContentService returns a one-time Googleusercontent redirect.
    # Never resend signed JSON to another host or follow arbitrary redirects.
    if r.status_code in (302,303):
        target=r.headers.get("Location","");v=urlparse(target)
        if v.scheme!="https" or v.hostname!="script.googleusercontent.com" or v.port not in (None,443) or v.username or v.password:raise RuntimeError("untrusted_redirect")
        r=requests.get(target,timeout=15,allow_redirects=False)
    if r.status_code!=200 or not r.json().get("ok"):raise RuntimeError("https_wake_failed")
