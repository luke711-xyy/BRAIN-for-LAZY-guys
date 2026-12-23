"""Portable vault index and human-curated ingestion. No fetching or plugins."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
from datetime import date
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from settings import DATA_HOME as ROOT, VAULT, STATE
RES=Path('knowledge')
WIKI=re.compile(r'\[\[([^\]|#]+)(?:[^\]]*)\]\]')
TRACK={'fbclid','gclid','igshid','mkt_tok'}
STATES={'verified','pending','abstract_only'}
def canonical(s, retain_anchor=False):
    u=urlsplit(s.strip())
    if u.scheme not in {'http','https'} or not u.hostname or u.username or u.password:
        raise ValueError('来源链接必须是公开 HTTP(S) URL；请勿提交含登录凭据的地址')
    if u.hostname in {'localhost','127.0.0.1','::1'} or u.hostname.endswith('.local'):
        raise ValueError('Use a local source ID for private/local material')
    if any(k.lower() in {'token','access_token','auth','authorization','password','api_key','session','sessionid','signature'} for k,v in parse_qsl(u.query,keep_blank_values=True)):
        raise ValueError('Credential-like query parameters are not allowed')
    params=[(k,v) for k,v in parse_qsl(u.query,keep_blank_values=True)
            if not k.lower().startswith('utm_') and k.lower() not in TRACK]
    # Preserve substantive parameters; never fetch URLs from this engine.
    return urlunsplit((u.scheme,u.netloc.lower(),u.path or '/',urlencode(params),u.fragment if retain_anchor else ''))
def line(s):
    return ' '.join(str(s).split())
def atomic(path, content):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as f:
        f.write(content)
    os.replace(f.name,path)
def metadata(body):
    if not body.startswith('---\n'): return {}
    try: front=body.split('\n---\n',1)[0][4:]
    except IndexError: return {}
    out={}
    for row in front.splitlines():
        k,sep,value=row.partition(': ')
        if sep:
            try: out[k]=json.loads(value)
            except json.JSONDecodeError: pass
    return out
def docs(root):
    for p in sorted(root.rglob('*.md')):
        if p.is_symlink() or p.stat().st_size>2_000_000: continue
        rel=p.relative_to(root)
        if any(x.startswith('.') for x in rel.parts) or p.name in {'AGENTS.md','GEMINI.md','CLAUDE.md'}: continue
        try: src=p.read_text(encoding='utf-8-sig')
        except UnicodeError: continue
        m=metadata(src)
        title=m.get('title') or next((l[2:].strip() for l in src.splitlines() if l.startswith('# ')),p.stem)
        yield rel.as_posix(),title,src,m
def add(root,d):
    title=line(d.get('title',''))
    kind=line(d.get('kind','reference'))
    status=d.get('status','pending')
    summary=str(d.get('summary','')).strip()
    url=canonical(d['url'], retain_anchor=True) if d.get('url') else ''
    source_id=line(d.get('source_id',''))
    if not title or not (url or source_id) or status not in STATES:
        raise ValueError('需要标题、链接或附件引用、有效状态')
    if status=='pending' and summary: raise ValueError('无法读取正文时不得填未经核实的摘要')
    if status!='pending' and not summary: raise ValueError('已阅读条目需要摘要')
    topic_map=d.get('topics',{})
    if not isinstance(topic_map,dict): raise ValueError('topics 应为主题到关系的对象')
    for k in topic_map:
        if any(c in k for c in '[]|#\r\n\\') or k.startswith(('/','.')) or '..' in Path(k).parts:
            raise ValueError('主题链接含不安全字符')
    key=hashlib.sha256((canonical(url) if url else source_id).encode()).hexdigest()[:14]
    existing=next(((p,m) for p,_,_,m in docs(root) if m.get('kg_id')==key),None)
    if existing and not ((existing[1].get('status')=='pending' and status!='pending') or (existing[1].get('status')=='abstract_only' and status=='verified')):
        return {'state':'duplicate','path':existing[0]}
    clean=re.sub(r'[^\w\u3400-\u9fff -]+','-',title).strip(' _-')[:65] or 'sources'
    dest=Path(existing[0]) if existing else RES/('pending' if status=='pending' else 'sources')/f'{clean} {key}.md'
    meta={'kg_id':key,'title':title,'kind':kind,'status':status,'source':url or source_id,
          'added':existing[1].get('added') if existing else str(date.today()),
          'published':line(d.get('published','')), 'provenance':line(d.get('provenance','User-selected or verified public source')),
          'relations':{k:line(v) or '相关' for k,v in topic_map.items()}}
    fm='---\n'+''.join(f'{k}: {json.dumps(v,ensure_ascii=False)}\n' for k,v in meta.items())+'---\n'
    body=f'# {title}\n\n- Source: {url or source_id}\n- Status: {status}\n\n'
    body+=f'## Summary and evidence\n\n{summary or "Not yet read or verified; do not cite as evidence."}\n\n'
    if d.get('limits'): body+=f'## Limits and open questions\n\n{str(d["limits"]).strip()}\n\n'
    if topic_map: body+='## Graph relations\n\n'+''.join(f'- {line(v)} → [[{k}]]\n' for k,v in topic_map.items())
    atomic(root/dest,fm+body)
    return {'state':'upgraded' if existing else 'added','path':dest.as_posix()}
def build(root):
    entries=list(docs(root))
    db=root.parent/f'.{root.name}-search.sqlite'
    c=sqlite3.connect(db,timeout=15)
    with c:
        c.execute('CREATE VIRTUAL TABLE IF NOT EXISTS notes USING fts5(path UNINDEXED,title,body,status UNINDEXED,source UNINDEXED,tokenize="trigram")')
        c.execute('DELETE FROM notes')
        c.executemany('INSERT INTO notes VALUES (?,?,?,?,?)',[(p,t,s,m.get('status','reference'),m.get('source','')) for p,t,s,m in entries])
    return c,entries
def search(c,q):
    q=q.strip()
    if not q: return []
    if len(q)>=3:
        sql='SELECT path,title,status,source,snippet(notes,2,"",""," … ",28) FROM notes WHERE notes MATCH ? ORDER BY bm25(notes,0,5,1) LIMIT 15'
        rows=c.execute(sql,('"'+q.replace('"','""')+'"',)).fetchall()
    else: rows=[]
    if not rows:
        tokens=list(dict.fromkeys(re.findall(r'[\w\u3400-\u9fff]+',q.casefold())))[:10] or [q.casefold()]
        clauses=['instr(lower(title || " " || body),?) > 0' for _ in tokens]
        rows=c.execute('SELECT path,title,status,source,substr(body,1,400) FROM notes WHERE '+' AND '.join(clauses)+' ORDER BY instr(lower(title),?) DESC LIMIT 15',[*tokens,q.casefold()]).fetchall()
    return [dict(zip(('path','title','status','source','excerpt'),r)) for r in rows]
def related(entries,query):
    q=query.strip().casefold()
    if not q: return []
    out=[]
    for p,t,s,m in entries:
        rels=m.get('relations',{})
        for target in dict.fromkeys(WIKI.findall(s)):
            alias=target.casefold().split('/')[-1]
            if q==alias or q in t.casefold() or q==target.casefold():
                out.append(dict(path=p,title=t,target=target,relation=rels.get(target,'note link'),status=m.get('status','reference')))
    return out[:80]
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--vault',type=Path,default=VAULT)
    s=p.add_subparsers(dest='action',required=True)
    for cmd in ['search','related']: s.add_parser(cmd).add_argument('query')
    for cmd in ['add','reindex','stats']: s.add_parser(cmd)
    a=p.parse_args(); root=a.vault.resolve()
    if not root.is_dir(): p.error('笔记库不存在；勿在错误位置初始化')
    try:
        if a.action=='add': result=add(root,json.load(sys.stdin))
        else:
            c,entries=build(root)
            try:
                if a.action=='search': result=search(c,a.query)
                elif a.action=='related': result=related(entries,a.query)
                else: result=dict(notes=len(entries),managed=sum('kg_id' in m for _,_,_,m in entries),wiki_links=sum(len(WIKI.findall(s)) for _,_,s,_ in entries))
            finally: c.close()
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (ValueError,TypeError) as e: p.error(str(e))
if __name__=='__main__': main()
