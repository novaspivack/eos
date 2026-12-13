"""Single-authority text claim store, with preserved legacy API and recovery.
No scientific verdict, evidence binding or review-prerequisite meaning is inferred.
"""
import contextlib, hashlib, json, os, re, time, uuid
from pathlib import Path
import yaml

class StoreError(ValueError): pass
class Loader(getattr(yaml, "CSafeLoader", yaml.SafeLoader)): pass
def unique(loader,node,deep=False):
    loader.flatten_mapping(node);out={}
    for k,v in node.value:
        key=loader.construct_object(k,deep=deep)
        if key in out:raise StoreError('duplicate mapping key '+str(key))
        out[key]=loader.construct_object(v,deep=deep)
    return out
Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,unique)
def parse(raw):return yaml.load(raw,Loader=Loader)
def sha(b):return hashlib.sha256(b).hexdigest()
def json_bytes(d):return (json.dumps(d,sort_keys=True,indent=2)+'\n').encode()
def syncdir(p):
    fd=os.open(p,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
def put(p,b):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    if p.is_symlink():raise StoreError('symlink write refused')
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    syncdir(p.parent)
def safe(base,rel):
    p=Path(rel)
    if p.is_absolute() or '..' in p.parts:raise StoreError('unsafe relative path')
    cur=Path(base)
    for part in p.parts:
        cur=cur/part
        if cur.is_symlink():raise StoreError('symlink refused')
    return cur

def layout(epic):
    ep = Path(epic)
    for meta_name in ('_cns', '_eos'):
        aud = ep / meta_name / 'audit'
        if (aud / 'claims.yaml').is_file() or (aud / 'AUTHORITY.json').is_file():
            return aud
    for meta_name in ('_cns', '_eos'):
        aud = ep / meta_name / 'audit'
        if aud.is_dir():
            return aud
    for meta_name in ('_cns', '_eos'):
        cand = ep / meta_name
        if cand.is_dir():
            return cand / 'audit'
    return ep / '_cns/audit'
def pointer(base):
    p=base/'AUTHORITY.json'
    return p.read_bytes() if p.exists() else b''
def marker(raw):
    if not raw:return None
    d=json.loads(raw)
    if set(d)!={'schema','generation','manifest_sha256'} or d['schema']!=1:raise StoreError('ambiguous authority marker')
    if not re.fullmatch('[a-zA-Z0-9_-]+',d['generation']):raise StoreError('invalid generation')
    return d

def front(raw):
    p=re.split(br'^---[ \t]*\r?$',raw,maxsplit=2,flags=re.M)
    if len(p)!=3 or p[0].strip():raise StoreError('invalid claim front matter')
    d=parse(p[1]);
    if not isinstance(d,dict):raise StoreError('claim mapping required')
    return d

def section(text, wanted):
    headings=[]; fence=None; offset=0
    for line in text.splitlines(keepends=True):
        fm=re.match(r'^ {0,3}(`{3,}|~{3,})',line)
        if fm:
            mark=fm[1]
            if fence is None: fence=(mark[0],len(mark))
            elif mark[0]==fence[0] and len(mark)>=fence[1] and not line[fm.end():].strip(): fence=None
        elif fence is None:
            m=re.match(r'^ {0,3}(#{1,6})[ \t]+(.+?)[ \t]*(?:\r?\n)?$',line)
            if m: headings.append((offset,len(m[1]),re.sub(r'[ \t]+#+[ \t]*$','',m[2])))
        offset+=len(line)
    found=[i for i,h in enumerate(headings) if h[2]==wanted]
    if len(found)!=1: raise StoreError('heading missing or ambiguous: '+wanted)
    i=found[0]; start,level,_=headings[i]
    end=next((at for at,depth,_ in headings[i+1:] if depth<=level),len(text))
    return text[start:end]


def read_registry(epic):
    base=layout(epic);raw=pointer(base);legacy=safe(base,'claims.yaml').read_bytes()
    m=marker(raw)
    if m is None:return parse(legacy)
    gen=safe(base,'generations/'+m['generation']);mb=(gen/'manifest.json').read_bytes()
    if sha(mb)!=m['manifest_sha256']:raise StoreError('manifest tampered')
    manifest=json.loads(mb)
    if sha(legacy)!=manifest['legacy_sha256']:raise StoreError('frozen legacy registry changed; resolve competing authorities')
    original=parse(legacy);old={c['id']:c for c in original['claims']}
    out=[]
    for cid in manifest['order']:
        rel=manifest['claims'].get(cid)
        if rel is None:
            if cid not in old:raise StoreError('missing legacy claim '+cid)
            out.append(old[cid]);continue
        p=safe(gen,rel);data=p.read_bytes()
        if sha(data)!=manifest['files'][rel]:raise StoreError('claim file changed outside transaction: '+cid)
        c=front(data)
        if c['id']!=cid:raise StoreError('claim ID mismatch')
        out.append(c)
    if len(set(manifest['order']))!=len(out):raise StoreError('duplicate claim order')
    # Header is frozen in original source, preserving exact YAML types/unknown fields.
    result={k:v for k,v in original.items() if k!='claims'};result['claims']=out
    if pointer(base)!=raw:raise StoreError('authority changed during read; retry')
    return result

@contextlib.contextmanager
def writer(base):
    base.mkdir(parents=True,exist_ok=True);p=base/'WRITE_LOCK.json'
    token={'pid':os.getpid(),'nonce':uuid.uuid4().hex,'started':time.time()}
    put(p,json_bytes(token))
    try:yield token
    finally:
        if p.exists() and p.read_bytes()==json_bytes(token):p.unlink();syncdir(base)

def inject(point):
    if os.environ.get('CNS_TEST_CRASH')==point:os._exit(97)

def switch(base,expected,new):
    if pointer(base)!=expected:raise StoreError('authority preimage conflict')
    tmp=base/('authority-'+uuid.uuid4().hex+'.pending');put(tmp,new)
    inject('before_switch')
    os.replace(tmp,base/'AUTHORITY.json');syncdir(base)
    inject('after_switch')

def migrate(epic,selected=None,expected_digest=None,update=None,expected_claim=None):
    base=layout(epic)
    with writer(base):
        active=pointer(base);original=read_registry(epic);registry=original;legacy=(base/'claims.yaml').read_bytes()
        if update is not None:
            registry={**original,'claims':[dict(c) for c in original['claims']]}
            previous=next((c for c in original['claims'] if c['id']==update['id']),None)
            actual=sha(yaml.safe_dump(previous,sort_keys=True).encode()) if previous else 'absent'
            if expected_claim!=actual:raise StoreError('claim preimage conflict')
            if previous is None:registry['claims'].append(update)
            else:registry['claims']=[update if c['id']==update['id'] else c for c in registry['claims']]
        if expected_digest and sha(legacy)!=expected_digest:raise StoreError('legacy preimage conflict')
        ids=[c['id'] for c in registry['claims']]
        if len(set(ids))!=len(ids):raise StoreError('duplicate claim IDs')
        chosen=set(ids if selected is None else selected)
        if not chosen<=set(ids):raise StoreError('unknown selected IDs')
        previous=marker(active)
        if previous:
            old=json.loads((base/'generations'/previous['generation']/'manifest.json').read_text())
            chosen.update(old['claims'])
        generation='g-'+uuid.uuid4().hex;gen=base/'generations'/generation
        files={};claims={}
        for c in registry['claims']:
            if c['id'] not in chosen:continue
            if not re.fullmatch('[A-Za-z0-9_-]+',c['id']):raise StoreError('unsafe claim ID')
            rel='claims/'+c['id']+'.md'
            raw=('---\n'+yaml.safe_dump(c,allow_unicode=True,sort_keys=False)+'---\n').encode()
            if front(raw)!=c:raise StoreError('lossy serialization')
            put(gen/rel,raw);files[rel]=sha(raw);claims[c['id']]=rel
        manifest={'schema':1,'legacy_sha256':sha(legacy),'order':ids,'claims':claims,'files':files,
                  'legacy_relation_semantics':'review prerequisite, not logical implication',
                  'previous_authority':active.decode(),'phase':'full' if len(chosen)==len(ids) else 'pilot'}
        mb=json_bytes(manifest);put(gen/'manifest.json',mb);syncdir(gen.parent)
        if (base/'claims.yaml').read_bytes()!=legacy:raise StoreError('legacy changed during staging')
        if read_registry(epic)!=original:raise StoreError('active claims changed during staging')
        new=json_bytes({'schema':1,'generation':generation,'manifest_sha256':sha(mb)})
        switch(base,active,new)
        if read_registry(epic)!=registry:raise StoreError('post-switch semantic mismatch')
        return {'phase':manifest['phase'],'claims':len(ids),'migrated':len(chosen),'generation':generation,'legacy_sha256':sha(legacy),'semantic_equality':True,'authority_sha256':sha(new)}

def recover(epic):
    base=layout(epic);p=base/'WRITE_LOCK.json';state={'current_readable':True,'lock':'none'}
    read_registry(epic)
    if p.exists():
        raw=p.read_bytes();lock=json.loads(raw)
        try:os.kill(lock['pid'],0)
        except ProcessLookupError:
            if p.read_bytes()!=raw:raise StoreError('lock changed during recovery')
            # Only exact abandoned lock metadata is removed; no process is killed.
            p.unlink();syncdir(base);state['lock']='removed dead-owner lock'
        else:raise StoreError('lock owner alive or PID reused; no automatic unlock')
    return state

def rollback(epic,expected_authority):
    base=layout(epic)
    with writer(base):
        if sha(pointer(base))!=expected_authority:raise StoreError('rollback preimage conflict')
        read_registry(epic) # refuse tampered generation/frozen source
        m=marker(pointer(base));gen=base/'generations'/m['generation']
        prev=json.loads((gen/'manifest.json').read_text())['previous_authority'].encode()
        if prev:switch(base,pointer(base),prev)
        else:
            (base/'AUTHORITY.json').unlink();syncdir(base)
        read_registry(epic)
        return {'restored_previous_authority':True}

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('command',choices=['read','migrate','recover','rollback','update']);p.add_argument('--epic',required=True);p.add_argument('--ids',nargs='*');p.add_argument('--expected');p.add_argument('--input');a=p.parse_args()
    if a.command=='read':print(yaml.safe_dump(read_registry(a.epic),allow_unicode=True,sort_keys=False))
    elif a.command=='migrate':print(json.dumps(migrate(a.epic,a.ids,a.expected),indent=2))
    elif a.command=='recover':print(json.dumps(recover(a.epic)))
    elif a.command=='update':
        b=Path(a.input).read_bytes();c=front(b) if b.startswith(b'---') else parse(b)
        print(json.dumps(migrate(a.epic,update=c,expected_claim=a.expected),indent=2))
    else:print(json.dumps(rollback(a.epic,a.expected)))
