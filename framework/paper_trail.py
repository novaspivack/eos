#!/usr/bin/env python3
"""Repository-neutral per-artifact lifecycle. Source-owned findings remain in claim_store.

Readiness is conservative workflow evidence, never proof of scientific truth.
Project identity and approval labels are configured locally.
"""
from __future__ import annotations
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from datetime import datetime, timezone
import audit_state
import claim_store

import eos_config
DEFAULT = None
REPO = eos_config.load_config().get('repo_id', 'example-project')
AUTHORITY = eos_config.load_config().get('approval_authority', 'Project Owner')

def canonical(x): return json.dumps(x, ensure_ascii=False, sort_keys=True, indent=2).encode() + b'\n'
def digest(x): return hashlib.sha256(x).hexdigest()
def root(epic): return Path(epic if isinstance(epic, (str, Path)) else epic.root).resolve()
def directory(epic): return root(epic) / '_eos/paper_changes'

def bind(path, **extra):
    p = Path(path).resolve()
    return {'path': str(p), 'sha256': digest(p.read_bytes()) if p.is_file() else None, **extra}

def check_binding(b):
    try:
        if b.get('heading'):
            current = audit_state.section_hash(Path(b['path']).parent, {'path': Path(b['path']).name, 'heading': b['heading']})
        else: current = digest(Path(b['path']).read_bytes())
    except (OSError, ValueError, KeyError): current = None
    return [] if current and current == b.get('sha256') else ['SOURCE_CHANGED_OR_MISSING: ' + b['path'] + (' / '+b['heading'] if b.get('heading') else '')]

def binding_problems(bindings): return sorted({p for b in bindings for p in check_binding(b)})
def receipt_shape(r):
    return isinstance(r, dict) and bool(r.get('by')) and bool(r.get('decision')) and bool(r.get('evidence')) and all(isinstance(b, dict) and b.get('path') and re.fullmatch('[0-9a-f]{64}', b.get('sha256') or '') for b in r['evidence'])
def receipt_ok(r): return receipt_shape(r) and not binding_problems(r['evidence'])
def approval_ok(r): return receipt_ok(r) and r.get('authorized_by') == AUTHORITY and bool(r.get('scope'))

def subject_hash(subject): return digest(canonical(subject))
def attested(receipt, subject, purpose):
    return receipt_ok(receipt) and receipt.get('purpose')==purpose and receipt.get('subject_sha256')==subject_hash(subject)
def authorized(receipt, subject, purpose): return approval_ok(receipt) and attested(receipt,subject,purpose)
def technical_subject(a):
    return {k:a.get(k) for k in ('id','proposal','impact','retained_hypotheses','acceptance','bindings','findings','targets','depends_on')} | {'author':a['technical']['author'],'review_kind':a['technical']['status']}
def instruction_subject(m): return {k:m.get(k) for k in ('paper','instruction','locator','source_inputs')} | {'disposition':'no-change' if m['status']=='not-needed' else 'edit'}
def verification_subject(m): return {'disposition':m['status'],'instruction':instruction_subject(m),'approval':m.get('approval'),'application':m.get('application')}
def coverage_subject(p, kind): return {'paper':p['id'],'kind':p['kind'],'sources':p['sources'],'review_kind':kind}
def case_subject(c): return {k:c.get(k) for k in ('id','source','text','text_sha256','routes','foreign_mentions','disposition')}
def gap_subject(g): return {k:g.get(k) for k in ('owner','text')}
def supersession_subject(a): return {'action':a['id'],'receivers':[m['paper'] for m in a['manuscripts']],'replacements':a['superseded_by']}
def publication_subject(m):
    pub=m['publication']
    return {'paper':m['paper'],'verification':m.get('verification'), **{k:pub.get(k) for k in ('status','version','identifier','final_sources','final_pdfs','surfaces')}}
def identity_subject(p):
    identity=p.get('publication_identity',{})
    return {'paper':p['id'],**{k:identity.get(k) for k in ('identifier','version','sources','pdfs')}}
def identity_ready(p):
    identity=p.get('publication_identity',{})
    return identity.get('status')=='reviewed' and attested(identity.get('receipt'),identity_subject(p),'publication-identity') and bool(identity.get('sources')) and not binding_problems(identity.get('sources',[])+identity.get('pdfs',[]))

def publication_ready(p, m):
    pub=m['publication'];subject=publication_subject(m)
    if not authorized(pub.get('receipt'),subject,'publication'): return False
    if pub['status']=='not-needed': return True
    identity=p.get('publication_identity',{})
    if identity.get('status')!='reviewed' or identity.get('identifier')!=pub.get('identifier') or identity.get('version')!=pub.get('version'):return False
    if not attested(pub.get('correspondence'),subject,'source-publication-correspondence'):return False
    if not identity_ready(p) or identity.get('sources')!=pub.get('final_sources') or identity.get('pdfs')!=pub.get('final_pdfs'):return False
    sources=pub.get('final_sources',[]);pdfs=pub.get('final_pdfs',[])
    expected=m.get('application',{}).get('after',[])
    if not sources or sources!=expected or {b['path'] for b in sources}!={b['path'] for b in p['sources']}:return False
    if p['kind'] in ('paper','formalization') and (not pdfs or any(Path(b['path']).suffix.lower()!='.pdf' for b in pdfs)):return False
    return not binding_problems(sources+pdfs)

def resolve(data, value):
    # Foreign namespaces NEVER fall through to a local numeric alias.
    v = value.strip()
    if '/' in v:
        matches = [p for p in data['papers'] if p['id'].casefold() == v.casefold()]
    else:
        matches = [p for p in data['papers'] if v.casefold() in {a.casefold() for a in p['aliases']}]
    if len(matches) != 1: raise ValueError(f'Unknown/ambiguous paper identity {value!r}; use an explicit namespace/artifact ID or a unique registered alias.')
    return matches[0]

def errors(data):
    out = []
    try:
        assert data['schema'] == 1 and data['repository'] == REPO
        assert data['finding_sources'].get(REPO), 'Explicit finding source namespace required'
        papers = {p['id']:p for p in data['papers']}; actions = {a['id']:a for a in data['actions']}
        assert len(papers)==len(data['papers']) and len(actions)==len(data['actions']), 'Duplicate IDs'
        aliases = [x.casefold() for p in papers.values() for x in p['aliases']]
        assert len(aliases)==len(set(aliases)), 'Ambiguous aliases'
        assert len({p['card'] for p in papers.values()})==len(papers)
        for p in papers.values():
            assert p['id'].startswith(REPO+'/') and p['sources'] and p['kind'] and p['owner']
            assert p['card'] in p['aliases']
            for k in ('coverage','reconciliation'):
                assert p[k]['status'] in ('unknown','partial','reviewed')
                if p[k]['status']=='reviewed': assert receipt_shape(p[k].get('receipt')) and p[k]['receipt'].get('subject_sha256')==subject_hash(coverage_subject(p,k)), 'Missing or wrong-subject coverage/reconciliation receipt'
        for a in actions.values():
            assert a['owners'] and a['proposal'] and a['impact'] and a['acceptance'] and a['retained_hypotheses']
            assert a['findings'] and a['bindings'] and a['manuscripts']
            for f in a['findings']:
                assert f['repository'] in data['finding_sources'] and Path(f['epic']).resolve()==Path(data['finding_sources'][f['repository']]).resolve(), 'Finding source/namespace mismatch'
            assert a['disposition'] in ('open','resolved','rejected','superseded')
            assert set(a['depends_on']) <= actions.keys()
            t=a['technical']; assert t['status'] in ('pending','implemented','reviewed','not-needed') and t['author']
            if t['status'] in ('reviewed','not-needed'):
                assert receipt_shape(t.get('receipt')) and t['receipt'].get('purpose')=='technical-review' and t['receipt'].get('subject_sha256')==subject_hash(technical_subject(a)), 'Missing or wrong-subject technical review'
                assert t['receipt']['by'] != t['author'], 'Independent technical reviewer required'
            if a['disposition'] in ('resolved','rejected'): assert t['status'] in ('reviewed','not-needed')
            assert len({m['paper'] for m in a['manuscripts']})==len(a['manuscripts'])
            for m in a['manuscripts']:
                assert m['paper'] in papers and m['instruction'] and m['locator'] and m['owner']
                assert m['status'] in ('pending','approved','applied','verified','not-needed')
                if m['status']!='pending':
                    assert receipt_shape(m.get('approval')) and m['approval'].get('authorized_by')==AUTHORITY and m['approval'].get('scope') and m['approval'].get('purpose')=='manuscript-instruction' and m['approval'].get('subject_sha256')==subject_hash(instruction_subject(m)), 'Missing or wrong-subject manuscript approval'
                if m['status'] in ('applied','verified'): assert m.get('application') and m['application']['by'] and m['application']['before'] and m['application']['after']
                if m['status'] in ('verified','not-needed'):
                    assert receipt_shape(m.get('verification')) and m['verification'].get('purpose')=='manuscript-verification' and m['verification'].get('subject_sha256')==subject_hash(verification_subject(m)), 'Missing or wrong-subject manuscript verification'
                    if m['status']=='verified': assert m['verification']['by'] != m['application']['by'], 'Independent manuscript reviewer required'
                pub=m['publication']; assert pub['status'] in ('held','pending','published','not-needed') and pub['owner']
                if pub['status'] in ('published','not-needed'):
                    assert receipt_shape(pub.get('receipt')) and pub['receipt'].get('authorized_by')==AUTHORITY and pub['receipt'].get('scope') and pub['receipt'].get('purpose')=='publication' and pub['receipt'].get('subject_sha256')==subject_hash(publication_subject(m)), 'Publication needs distinct subject-bound authorization receipt'
                    if pub['status']=='published':
                        assert m['status']=='verified' and pub.get('version') and pub.get('identifier') and pub.get('final_sources') and pub.get('surfaces'), 'Missing publication identity/artifacts/surfaces'
                        assert receipt_shape(pub.get('correspondence')), 'Missing source/publication correspondence review'
            for g in a['mapping_gaps']:
                assert g['status'] in ('pending','resolved') and g['owner'] and g['text']
                if g['status']=='resolved': assert receipt_shape(g.get('receipt'))
            for t in a['targets']:
                assert t['path'] and t['sha256'] and t['locator'] and t['correspondence'] in ('unreviewed','reviewed')
                r=t['repository']; assert r['root'] and r['head'] and r['files'] and r['dependencies']
                assert Path(t['path']).resolve().is_relative_to(Path(r['root']).resolve()), 'Target checkout mismatch'
                if t['correspondence']=='reviewed': assert receipt_shape(t.get('receipt'))
            if a['disposition']=='superseded':
                assert a['superseded_by'] and set(a['superseded_by'])<=actions.keys() and receipt_shape(a.get('supersession_receipt'))
                new={m['paper'] for j in a['superseded_by'] for m in actions[j]['manuscripts']}
                assert {m['paper'] for m in a['manuscripts']}<=new, 'Replacement must retain receivers (or explicit reviewed no-change receiver)'
        cases=data['historical_cases']; assert len({c['id'] for c in cases})==len(cases)
        for c in cases:
            assert c['owner'] and c['source'] and c['text'] and c['status'] in ('pending','resolved')
            assert set(c['routes'])=={'explicit','context','namespace_uncertain'}
            assert all(set(v)<=papers.keys() for v in c['routes'].values())
            if c['status']=='resolved': assert receipt_shape(c.get('receipt')) and c.get('disposition')
        visited=set()
        def visit(i, stack):
            assert i not in stack, 'Dependency/supersession cycle'
            if i in visited: return
            a=actions[i]
            for j in a['depends_on'] + a.get('superseded_by',[]): visit(j,stack|{i})
            visited.add(i)
        for i in actions: visit(i,set())
    except (AssertionError, KeyError, TypeError, ValueError) as e: out.append(str(e) or 'Invalid lifecycle schema')
    return out

def load(epic):
    d=directory(epic); tip=json.loads((d/'HEAD.json').read_text()); previous='absent'; data=None
    paths=sorted(d.glob('revision-*.json'))
    if len(paths)!=tip['revision']: raise ValueError('Missing history or uncommitted revision: inspect recovery; no automatic adoption')
    for n,path in enumerate(paths,1):
        raw=path.read_bytes(); item=json.loads(raw)
        if path.name!=f'revision-{n:06d}.json' or item['previous']!=previous: raise ValueError('Broken lifecycle history chain')
        data=item['ledger']; previous=digest(raw)
    if data is None or previous!=tip['sha256']: raise ValueError('Lifecycle tip mismatch')
    return data,previous

def commit(epic,data,expected,reason,actor):
    issues=errors(data)
    if issues: raise ValueError('; '.join(issues))
    if not reason.strip() or not actor.strip(): raise ValueError('Actor and reason required')
    d=directory(epic); d.mkdir(parents=True,exist_ok=True)
    with (d/'.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        paths=sorted(d.glob('revision-*.json'))
        if paths or (d/'HEAD.json').exists(): old,current=load(epic)
        else: old,current=None,'absent'
        if current!=expected: raise ValueError('Concurrent update / preimage mismatch')
        if old:
            for field,key in [('papers','id'),('actions','id'),('historical_cases','id')]:
                if not {x[key] for x in old[field]} <= {x[key] for x in data[field]}: raise ValueError('Records/history cannot be deleted')
            new={a['id']:a for a in data['actions']}
            for a in old['actions']:
                updated=new[a['id']]
                if not {m['paper'] for m in a['manuscripts']}<={m['paper'] for m in updated['manuscripts']}: raise ValueError('Receivers cannot be deleted')
                technical_fields=('proposal','impact','retained_hypotheses','acceptance','bindings','findings','targets','depends_on')
                if any(a.get(k)!=updated.get(k) for k in technical_fields) and updated['technical']['status'] in ('reviewed','not-needed') and a['technical'].get('receipt')==updated['technical'].get('receipt'):
                    raise ValueError('Changed technical scope requires new review or pending status')
                new_m={m['paper']:m for m in updated['manuscripts']}
                for m in a['manuscripts']:
                    n=new_m[m['paper']]
                    if any(m.get(k)!=n.get(k) for k in ('instruction','locator','source_inputs')) and n['status']!='pending' and m.get('approval')==n.get('approval'):
                        raise ValueError('Changed manuscript instruction requires new approval or pending status')
            new_cases={c['id']:c for c in data['historical_cases']}
            for c in old['historical_cases']:
                updated=new_cases[c['id']]
                old_receivers=set().union(*(set(v) for v in c['routes'].values()))
                new_receivers=set().union(*(set(v) for v in updated['routes'].values()))
                if not old_receivers<=new_receivers:raise ValueError('Historical receiver cannot disappear; retain as context with reviewed no-change disposition')
                if case_subject(c)!=case_subject(updated) and updated['status']=='resolved' and c.get('receipt')==updated.get('receipt'):raise ValueError('Changed historical subject requires new review or pending status')
            new_p={x['id']:x for x in data['papers']}
            for x in old['papers']:
                y=new_p[x['id']]
                if x['sources']!=y['sources'] and y['coverage']['status']=='reviewed' and x['coverage'].get('receipt')==y['coverage'].get('receipt'):
                    raise ValueError('Changed paper source requires renewed coverage review')
        raw=canonical({'previous':current,'reason':reason,'actor':actor,'at':datetime.now(timezone.utc).isoformat(),'ledger':data})
        tmp=d/f'.pending-{os.getpid()}'; dest=d/f'revision-{len(paths)+1:06d}.json'
        try:
            with tmp.open('xb') as f: f.write(raw); f.flush(); os.fsync(f.fileno())
            os.link(tmp,dest)
        finally: tmp.unlink(missing_ok=True)
        tip=d/f'.tip-{os.getpid()}'
        with tip.open('xb') as f:
            f.write(canonical({'revision':len(paths)+1,'sha256':digest(raw)})); f.flush(); os.fsync(f.fileno())
        os.replace(tip,d/'HEAD.json')
        fd=os.open(d,os.O_RDONLY)
        try: os.fsync(fd)
        finally: os.close(fd)
        return digest(raw)

def recovery_status(epic):
    """Read-only diagnosis. Never delete history or silently adopt a crashed write."""
    d=directory(epic)
    try: _,sha=load(epic); return {'state':'consistent','sha256':sha}
    except (ValueError,OSError,KeyError) as e:
        return {'state':'requires-review','error':str(e),'revisions':[p.name for p in sorted(d.glob('revision-*.json'))], 'instruction':'Preserve files. Inspect preimage, actor, reason and candidate; restore missing history from backup or explicitly accept a complete orphan revision after review. Never delete a committed tip to reset history.'}

def repository_problems(r):
    out=binding_problems(r['files']+r['dependencies'])
    try: current=subprocess.check_output(['git','-C',r['root'],'rev-parse','HEAD'],stderr=subprocess.DEVNULL,timeout=10).decode().strip()
    except (OSError,subprocess.SubprocessError): current=None
    if current!=r['head']: out.append('REPOSITORY_CHANGED: '+r['root'])
    return out

def context(epic,data):
    registries={}; results={}; repo_cache={}
    for a in data['actions']:
        issues=binding_problems(a['bindings'])
        for f in a['findings']:
            loc=f['epic']
            if loc not in registries:
                try: registries[loc]={c['id']:c for c in claim_store.read_registry(Path(loc))['claims']}
                except (ValueError,OSError): registries[loc]={}
            c=registries[loc].get(f['id'])
            if not c or digest(canonical(c))!=f['sha256']: issues.append('FINDING_CHANGED: '+f['repository']+'/'+f['id'])
            elif c:
                for ref in c.get('refs',[]):
                    try: okay=audit_state.section_hash(Path(loc),ref)==ref['sha256']
                    except (OSError,ValueError): okay=False
                    if not okay: issues.append('FINDING_SOURCE_CHANGED: '+f['id'])
        for t in a['targets']:
            issues+=check_binding(t); r=t['repository']; key=digest(canonical(r))
            if key not in repo_cache: repo_cache[key]=repository_problems(r)
            issues+=repo_cache[key]
            if t['correspondence']!='reviewed' or not attested(t.get('receipt'),{k:v for k,v in t.items() if k not in ('correspondence','receipt')},'formal-correspondence'): issues.append('FORMAL_CORRESPONDENCE_PENDING: '+t['path'])
        results[a['id']]=sorted(set(issues))
    return results

def registration_problems(epic,data):
    papers={p['id']:p for p in data['papers']}; out=[]
    claims=claim_store.read_registry(root(epic))['claims']
    for c in claims:
        receivers={m['paper'] for a in data['actions'] if any(f['repository']==REPO and f['id']==c['id'] and Path(f['epic']).resolve()==root(epic) for f in a['findings']) for m in a['manuscripts']}
        expected=set(c.get('papers',[]))|{o[4:] for o in c.get('owners',[]) if o.startswith('PAP-')}
        for short in expected:
            pid=REPO+'/'+short
            if pid not in papers or pid not in receivers: out.append(f'UNREGISTERED_RECEIVER: {c["id"]} -> {pid}')
    return out

def scope_problems(epic,data):
    # Coverage of whole source collections, including newly added legacy rows.
    try:
        from paper_reconcile import collection_ids
        current=set(collection_ids(root(epic)) or ())
    except ImportError:
        manifest=directory(epic)/'collection_ids.json'
        if manifest.is_file():
            try:
                loaded=json.loads(manifest.read_text(encoding='utf-8'))
                if isinstance(loaded,list):current={str(x) for x in loaded}
                elif isinstance(loaded,dict) and isinstance(loaded.get('ids'),list):current={str(x) for x in loaded['ids']}
                else:return ['INVALID_COLLECTION_IDS_MANIFEST: expected JSON list or {"ids": [...]}']
            except (OSError,ValueError) as exc:return [f'UNREADABLE_COLLECTION_IDS_MANIFEST: {exc}']
        else:current=set()
    saved={c['id'] for c in (data.get('historical_cases') or ())}
    return [f'UNRECONCILED_NEW_RECORD: {x}' for x in sorted(current-saved)]

def paper_view(epic,data,value,freshness=None,registration=None,scope=None,history_freshness=None):
    structural=errors(data)
    if structural: raise ValueError('; '.join(structural))
    p=resolve(data,value); acts={a['id']:a for a in data['actions']}
    fresh=context(epic,data) if freshness is None else freshness
    memo={}
    def complete(i):
        if i in memo: return memo[i]
        a=acts[i]
        good=not fresh[i] and not any(g['status']!='resolved' or not attested(g.get('receipt'),gap_subject(g),'mapping-resolution') for g in a['mapping_gaps'])
        if a['disposition']=='superseded': good=good and attested(a.get('supersession_receipt'),supersession_subject(a),'supersession') and all(complete(j) for j in a['superseded_by'])
        else: good=good and a['disposition'] in ('resolved','rejected') and a['technical']['status'] in ('reviewed','not-needed') and attested(a['technical'].get('receipt'),technical_subject(a),'technical-review')
        good=good and all(complete(j) for j in a['depends_on']); memo[i]=good;return good
    rows=[]
    for a in data['actions']:
        for m in a['manuscripts']:
            if m['paper']!=p['id']:continue
            active=a['disposition']!='superseded'
            current_sources=m.get('application',{}).get('after',m.get('source_inputs',p['sources'])) if m['status'] in ('applied','verified') else m.get('source_inputs',p['sources'])
            ready=active and complete(a['id']) and m['status']!='pending' and authorized(m.get('approval'),instruction_subject(m),'manuscript-instruction') and not binding_problems(current_sources)
            verified=ready and m['status'] in ('verified','not-needed') and attested(m.get('verification'),verification_subject(m),'manuscript-verification')
            if m['status']=='verified': verified=verified and not binding_problems(m['application']['after'])
            pub=m['publication']; pub_current=verified and pub['status'] in ('published','not-needed') and publication_ready(p,m)
            rows.append({'action':a,'manuscript':m,'active':active,'ready':ready,'verified':bool(verified),'publication_current':bool(pub_current),'problems':fresh[a['id']]})
    blockers=binding_problems(p['sources']+data['catalogue_bindings'])
    for key in ('coverage','reconciliation'):
        if p[key]['status']!='reviewed' or not attested(p[key].get('receipt'),coverage_subject(p,key),key+'-review'): blockers.append(key.upper()+'_NOT_REVIEWED')
    reg=registration_problems(epic,data) if registration is None else registration
    blockers += [x for x in reg if x.endswith('-> '+p['id'])]
    blockers += scope_problems(epic,data) if scope is None else scope
    cases=[]; global_pending=0
    for c in data['historical_cases']:
        routes=set().union(*(set(v) for v in c['routes'].values()))
        pending=c['status']!='resolved' or not attested(c.get('receipt'),case_subject(c),'historical-disposition') or bool(history_freshness[c['id']] if history_freshness is not None else check_binding(c['source']))
        if p['id'] in routes:
            cases.append(c)
            if pending: blockers.append('RECONCILIATION_PENDING: '+c['id'])
            stale=history_freshness[c['id']] if history_freshness is not None else check_binding(c['source'])
            if stale: blockers.append('HISTORICAL_SOURCE_CHANGED: '+c['id'])
        elif not routes and pending: global_pending+=1
    if global_pending:blockers.append(f'GLOBAL_SCOPE_PENDING: {global_pending} unrouted/global/foreign records')
    active=[r for r in rows if r['active']]
    unresolved_history=any(not complete(r['action']['id']) for r in rows if not r['active'])
    if unresolved_history:blockers.append('SUPERSESSION_REVIEW_OR_REPLACEMENT_PENDING')
    final=not blockers and all(r['ready'] for r in active)
    return {'paper':p,'rows':rows,'historical_cases':cases,'blockers':blockers,'final_punch_list_ready':final,'ready_for_publication_review':final and all(r['verified'] for r in active),'publication_blockers':([] if identity_ready(p) else ['Published version/source/PDF identity and correspondence not reviewed or stale']), 'publication_complete':final and identity_ready(p) and all(r['publication_current'] for r in active)}

def markdown(v,compact=False):
    p=v['paper']; yes=lambda b:'YES' if b else 'NO'
    lines=[f'# {p["id"]} — {p["title"]}', '',f'Card: {p["card"]}; kind: {p["kind"]}.',f'Final manuscript punch list: **{yes(v["final_punch_list_ready"])}**; publication review ready: **{yes(v["ready_for_publication_review"])}**; publication complete: **{yes(v["publication_complete"])}**.', '', 'Generated snapshot; use a live query for freshness. No status authorizes publication.', '', '## What remains', '',f'{sum(r["active"] and not r["ready"] for r in v["rows"])} active actions not ready; {len(v["historical_cases"])} historical/context records; {len(v["blockers"])} coverage/freshness/reconciliation blockers.']
    lines += ['- '+b for b in v['blockers'][:12]]
    if len(v['blockers'])>12:lines+=['- Additional individual blockers retained in live JSON and reconciliation queue.']
    lines+=['','## Publication identity (separate gate)','']+['- '+b for b in v['publication_blockers']]
    lines+=['','## Approved manuscript instructions (provisional until whole-paper gates pass)','']
    approved=[r for r in v['rows'] if r['ready'] and r['manuscript']['status']=='approved']
    lines += [f'- {r["action"]["id"]}: {r["manuscript"]["locator"]} — {r["manuscript"]["instruction"]}' for r in approved] or ['None currently approved and fresh.']
    lines+=['','## Findings and pending work','']
    for r in v['rows']:
        a=r['action'];m=r['manuscript'];state='HISTORICAL / SUPERSEDED' if not r['active'] else 'ACTIVE'
        lines += [f'### {a["id"]} — {state}: {a["title"]}', '', f'Technical **{a["technical"]["status"]}**; manuscript **{m["status"]}**; publication **{m["publication"]["status"]}** (receipt current: {yes(r["publication_current"])}).',f'Owners: {", ".join(a["owners"])}; manuscript {m["owner"]}; publication {m["publication"]["owner"]}.',f'Source finding: '+', '.join(f['repository']+'/'+f['id'] for f in a['findings']), '', '**Pending research/repair:** '+a['proposal'], '**Retained scope:** '+a['retained_hypotheses'], '**Validation:** '+a['acceptance'], '**Manuscript proposal:** '+m['locator']+' — '+m['instruction']]
        lines += ['- '+g['text']+' (owner '+g['owner']+')' for g in a['mapping_gaps'] if g['status']=='pending']
        lines += ['- '+x for x in r['problems']]
        if a.get('superseded_by'):lines+=['Replaced by: '+', '.join(a['superseded_by'])]
        if not compact:lines += ['- [Bound source](<'+b['path']+'>)'+(' — '+b['heading'] if b.get('heading') else '') for b in a['bindings']]
        lines+=['']
    lines+=['## Historical, supersession and scope reconciliation','', 'Explicit receivers are distinct from contextual/namespace-uncertain mentions. These are not instructions to execute.']
    for c in v['historical_cases']:
        kinds=', '.join(k for k,ids in c['routes'].items() if p['id'] in ids)
        lines += [f'- {c["id"]} ({kinds}; {c["status"]}; supersession mentioned: {c.get("reported_supersession",False)}; owner {c["owner"]}): [{c["source_id"]}](<{c["source"]["path"]}>) — '+ ' '.join(c['text'].split())[:220]]
    return '\n'.join(line.rstrip() for line in lines).rstrip()+'\n'

def summary(v):
    p=v['paper'];rows=v['rows']
    lines=[f"# What remains for {p['id']} ({p['card']})", '',
        f"{len(rows)} finding-linked actions; {len(v['historical_cases'])} historical/context records.",
        f"Final manuscript punch list: {v['final_punch_list_ready']}; publication review ready: {v['ready_for_publication_review']}; published lifecycle complete: {v['publication_complete']}.", '',
        "Coverage, mapping, review and publication are separate gates. Unknown is not clearance.", '', 'First active pending actions:']
    lines += [f"- {r['action']['id']}: {r['action']['title']} — technical {r['action']['technical']['status']}, manuscript {r['manuscript']['status']}, publication {r['manuscript']['publication']['status']}." for r in rows if r['active'] and not r['ready']][:8]
    approved=[r for r in rows if r['ready'] and r['manuscript']['status']=='approved']
    lines+=['',f"Approved/unapplied instructions: {len(approved)}. Applied/verified: {sum(r['manuscript']['status'] in ('applied','verified') for r in rows if r['active'])}.",f"Coverage/reconciliation blockers: {len(v['blockers'])}; publication identity blockers: {len(v['publication_blockers'])}.", '',
        'Full live details: add --full (or --json). Snapshot: _eos/generated/paper_changes/'+p['short_id']+'.md.',
        'Historical supersession mentions remain proposals for owner reconciliation, not active approved edits.']
    return '\n'.join(line.rstrip() for line in lines).rstrip()+'\n'

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('command',choices=['show','validate','export','commit','recover']);ap.add_argument('--epic',type=Path,required=True);ap.add_argument('--paper');ap.add_argument('--json',action='store_true');ap.add_argument('--full',action='store_true');ap.add_argument('--candidate',type=Path);ap.add_argument('--expected');ap.add_argument('--reason');ap.add_argument('--actor');args=ap.parse_args()
    try:
        if args.command=='recover': print(json.dumps(recovery_status(args.epic),indent=2));return
        if args.command=='commit':
            if not all([args.candidate,args.expected,args.reason,args.actor]):raise ValueError('commit needs candidate, expected revision, reason and actor')
            print(commit(args.epic,json.loads(args.candidate.read_text()),args.expected,args.reason,args.actor));return
        data,sha=load(args.epic)
        if args.command=='export':print(canonical(data).decode());return
        if args.command=='validate':
            structural=errors(data)+registration_problems(args.epic,data)+scope_problems(args.epic,data)
            fresh=context(args.epic,data)
            print(json.dumps({'revision':sha,'papers':len(data['papers']),'actions':len(data['actions']),'historical_cases':len(data['historical_cases']),'errors':structural,'action_freshness_issues':{k:v for k,v in fresh.items() if v},'note':'Pending coverage, mapping and scientific work is not clearance.'},indent=2));raise SystemExit(bool(structural))
        if not args.paper: raise ValueError('show requires --paper')
        v=paper_view(args.epic,data,args.paper);print(canonical(v).decode() if args.json else markdown(v) if args.full else summary(v).rstrip())
    except (ValueError,OSError,KeyError) as e:ap.exit(1,str(e)+'\n')
if __name__=='__main__':main()
