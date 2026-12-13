"""Database-free federated EOS queries and lexical source inventory.
Scientific claims and legacy documents remain owned by their source repository.
"""
import argparse,collections,hashlib,json,os,re,time
from pathlib import Path
import claim_store as cs
VERSION='1.0.0'
def hashfile(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def dump(p,d):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name(p.name+'.pending')
    with tmp.open('w') as f:json.dump(d,f,ensure_ascii=False,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    os.replace(tmp,p)
def inventory(root,out,include):
    root=Path(root).resolve();out=Path(out);out.mkdir(parents=True,exist_ok=True)
    rows=[];links=[];errors=[];start=time.monotonic();suffixes={'.tex','.md','.lean','.py','.bib','.mdc'}
    skip={'.git','.lake','.venv','venv','node_modules','__pycache__','_private','_build','build','generated','generations','.cns-local','.cns-board','.cns-chat','.cns-site','.eos-local','.eos-board','.eos-chat','.eos-site','.private-provenance'}
    for name in include:
        source=root/name
        if source.is_symlink():errors.append({'path':name,'reason':'external/symlink root excluded; requires explicit audited source registration'});continue
        if not source.exists():errors.append({'path':name,'reason':'missing configured root'});continue
        walk = [(str(source.parent),[],[source.name])] if source.is_file() else os.walk(source,followlinks=False)
        for base,dirs,files in walk:
            dirs[:]=sorted(d for d in dirs if d not in skip and not (Path(base)/d).is_symlink())
            for f in sorted(files):
                p=Path(base)/f
                if p.suffix not in suffixes or p.is_symlink():continue
                rel=str(p.relative_to(root));before=p.stat();sha=hashfile(p)
                row={'id':'file/'+rel,'path':rel,'sha256':sha,'bytes':before.st_size,'kind':'file','coverage':'indexed-not-audited'}
                rows.append(row)
                if before.st_size>2*1024**2:
                    errors.append({'path':rel,'reason':'large file indexed but lexical extraction skipped'});continue
                text=p.read_text(errors='replace')
                if p.suffix=='.lean':
                    # Lexical inventory only; no inference about kernel verification.
                    for m in re.finditer(r'(?m)^\s*(?:private\s+|protected\s+|noncomputable\s+)*(theorem|lemma|def|axiom|structure|class|inductive)\s+([^\s:(\[{]+)',text):
                        rows.append({'id':'decl/'+rel+':'+str(text.count('\n',0,m.start())+1),'kind':'declaration','name':m[2],'declaration_kind':m[1],'path':rel,'line':text.count('\n',0,m.start())+1,'source_sha256':sha,'coverage':'lexical-not-kernel-checked'})
                    for m in re.finditer(r'(?m)^\s*import\s+([^\n]+)',text):links.append({'from':'file/'+rel,'rel':'lexical_import','target_text':m[1].strip(),'resolved':False})
                if p.suffix=='.tex':
                    for m in re.finditer(r'\\(cite\w*|ref|eqref|label)\s*(?:\[[^\]]*\]\s*)?\{([^}]+)\}',text):
                        links.append({'from':'file/'+rel,'rel':'lexical_'+m[1],'target_text':m[2],'resolved':False})
                after=p.stat()
                if (before.st_mtime_ns,before.st_size)!=(after.st_mtime_ns,after.st_size) or hashfile(p)!=sha:raise ValueError('source changed during inventory: '+rel)
            if time.monotonic()-start>180:raise TimeoutError('inventory deadline')
    # Fixed-size generated shards, never editable authorities; manifest chooses active set.
    generation='inventory-'+str(time.time_ns());folder=out/generation;folder.mkdir()
    files=[]
    for label,data in [('nodes',rows),('edges',links)]:
        for k in range(0,len(data),1000):
            p=folder/f'{label}-{k//1000:05}.jsonl';p.write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in data[k:k+1000]));files.append({'path':str(p.relative_to(out)),'sha256':hashfile(p)})
    manifest={'schema':1,'core':VERSION,'root':str(root),'include':include,'nodes':len(rows),'files_count':sum(r['kind']=='file' for r in rows),'declarations':sum(r['kind']=='declaration' for r in rows),'edges':len(links),'coverage':'lexical inventory only; no scientific or kernel audit','exclusions':errors,'shards':files}
    dump(out/'CURRENT.json',manifest);return manifest

def load(config):
    config=Path(config);d=cs.parse(config.read_text());records={};edges=[];problems=[];legacy_count=0;source_cache={};section_cache={};file_cache={}
    for repo in d['repositories']:
        root=Path(repo['root']);name=repo['id'];ep=root/repo['epic']
        if not root.is_dir():problems.append({'repo':name,'status':'UNAVAILABLE'});continue
        if repo.get('claims'):
            reg=cs.read_registry(ep)
            for c in reg['claims']:
                cid=name+'/claim/'+c['id'];binding=[]
                for ref in c['refs']:
                    try:
                        path=cs.safe(ep,ref['path']);key=(str(path),ref['heading'])
                        if key not in section_cache:
                            if str(path) not in source_cache:source_cache[str(path)]=path.read_bytes().decode()
                            section_cache[key]=cs.sha(cs.section(source_cache[str(path)],ref['heading']).encode())
                        if section_cache[key]!=ref['sha256']:binding.append('stale: '+ref['path']+' / '+ref['heading'])
                    except (OSError,ValueError,KeyError) as ex:binding.append(str(ex))
                r={'id':cid,'kind':'claim','owner_repo':name,'title':c['title'],'verdict':c['verdict'],'resolution':c['resolution'],'summary':c['summary'],'reuse':c['reuse'],'remaining':c['remaining'],'papers':c['papers'],'owners':c['owners'],'refs':c['refs'],'source':str(ep),'fingerprint':cs.sha(cs.yaml.safe_dump(c,sort_keys=True).encode())}
                r['historical_verdict']=r['verdict'];r['binding_status']='NEEDS_REVIEW' if binding else 'CURRENT';r['binding_problems']=binding
                if binding:r['verdict']=None;problems.append({'id':cid,'status':'NEEDS_REVIEW','reasons':binding})
                records[cid]=r
                for target in c['depends_on']:edges.append({'from':cid,'to':name+'/claim/'+target,'rel':'legacy_review_context'});legacy_count+=1
        index=repo.get('inventory')
        if index:
            base=root/index
            try:manifest=json.loads((base/'CURRENT.json').read_text())
            except OSError:problems.append({'repo':name,'status':'INVENTORY_MISSING'});continue
            for shard in manifest['shards']:
                p=cs.safe(base,shard['path'])
                if hashfile(p)!=shard['sha256']:raise ValueError('inventory shard corrupt')
                if '/nodes-' not in shard['path']:
                    for line in p.read_text().splitlines():
                        item=json.loads(line);target=name+'/unresolved/'+cs.sha(item['target_text'].encode())[:24]
                        records.setdefault(target,{'id':target,'kind':'unresolved_reference','owner_repo':name,'text':item['target_text'],'coverage':'lexical-unresolved'})
                        edges.append({'from':name+'/'+item['from'],'to':target,'rel':item['rel'],'resolved':False})
                    continue
                for line in p.read_text().splitlines():
                    item=json.loads(line);cid=name+'/'+item['id']
                    source=cs.safe(root,item['path'])
                    if str(source) not in file_cache:
                        file_cache[str(source)]=hashfile(source) if source.is_file() else None
                    current=file_cache[str(source)];expected=item.get('sha256',item.get('source_sha256'))
                    item['index_status']='CURRENT_INDEX' if current==expected else 'SOURCE_CHANGED' if current else 'SOURCE_MISSING'
                    if item['kind']=='file' and current!=expected:problems.append({'id':cid,'status':item['index_status']})
                    item['actual_source_sha256']=current
                    records[cid]={**item,'id':cid,'owner_repo':name,'source_root':str(root),'fingerprint':current}
        for card in sorted((ep/'_eos/work').glob('*.md')):
            meta=cs.front(card.read_bytes());cid=name+'/card/'+meta['id']
            records[cid]={'id':cid,'kind':'card','owner_repo':name,'title':meta.get('title'),'status':meta.get('status'),'source':str(card),'fingerprint':hashfile(card)}
    for relfile in d.get('relation_files',[]):
        p=(config.parent/relfile).resolve()
        relations=cs.parse(p.read_text())
        edges.extend(relations.get('edges',[]))
    notices=[]
    for x in edges:
        if x['from'] not in records or x['to'] not in records:notices.append({'edge':x,'status':'MISSING_SOURCE'});continue
        if x['rel']=='legacy_review_context':continue
        if records[x['to']].get('binding_status')=='NEEDS_REVIEW' or records[x['to']].get('index_status') in {'SOURCE_CHANGED','SOURCE_MISSING'}:notices.append({'edge':x,'status':'SOURCE_REVIEW_REQUIRED'})
        if x.get('observed') and x['observed']!=records[x['to']]['fingerprint']:notices.append({'edge':x,'status':'CONTEXT_CHANGED' if x['rel']=='review_context' else 'REVIEW_REQUIRED'})
        if x['rel'] in {'mathematical_premise','physical_premise'} and x.get('accepted')!=records[x['to']]['fingerprint']:notices.append({'edge':x,'status':'REVIEW_REQUIRED'})
    return {'records':records,'edges':edges,'problems':problems,'notices':notices,'legacy_unversioned_review_context':legacy_count,'caution':'Context links are not proof implications; inventory is not an audit. No publication approval.'}

def impact(graph,roots):
    reverse=collections.defaultdict(list)
    for x in graph['edges']:reverse[x['to']].append(x['from'])
    seen=set(roots);q=collections.deque(roots)
    while q:
        for n in reverse[q.popleft()]:
            if n not in seen:seen.add(n);q.append(n)
    return sorted(seen)

def brief(g,query,offset=0,limit=10):
    matched=[r for r in g['records'].values() if query.casefold() in json.dumps(r,ensure_ascii=False).casefold()]
    matched.sort(key=lambda r:r['id']);rows=matched[offset:offset+limit]
    return {'caution':g['caution'],'matches':len(matched),'shown':len(rows),'offset':offset,'next_offset':offset+len(rows) if offset+len(rows)<len(matched) else None,'records':rows,'problem_count':len(g['problems']),'problems':g['problems'][:20],'problems_truncated':len(g['problems'])>20,'targeted_notices':[n for n in g['notices'] if any(n['edge']['from']==r['id'] for r in rows)],'legacy_context_notice':f"{g['legacy_unversioned_review_context']} preserved unversioned review links; no inferred logical dependency or blanket review failure."}

def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['inventory','query','impact','validate']);p.add_argument('--config');p.add_argument('--root');p.add_argument('--out');p.add_argument('--include',nargs='*');p.add_argument('--query',default='');p.add_argument('--offset',type=int,default=0);p.add_argument('--limit',type=int,default=10);a=p.parse_args()
    if a.offset<0 or not 1<=a.limit<=50:raise ValueError('offset >= 0 and limit 1..50 required')
    if a.command=='inventory':r=inventory(a.root,a.out,a.include)
    else:
        g=load(a.config)
        if a.command=='query':r=brief(g,a.query,a.offset,a.limit)
        elif a.command=='impact':r={'affected':impact(g,[a.query]),'caution':g['caution']}
        else:r={'records':len(g['records']),'edges':len(g['edges']),'problems':g['problems'],'notices':g['notices'],'legacy_context_links':g['legacy_unversioned_review_context']}
    print(json.dumps(r,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
