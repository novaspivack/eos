#!/usr/bin/env python3
"""Legacy paper-change lifecycle compatibility source; not loaded by default.

Append-only, hash-linked ledger revisions; evidence freshness is checked at query
time. This is workflow metadata, never scientific authority or permission to edit.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import subprocess
import fcntl
from datetime import datetime, timezone
import audit_state
import claim_store

DEFAULT = None

def digest(value):
    return hashlib.sha256(value).hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2).encode() + b'\n'

def root(epic):
    return Path(epic if isinstance(epic, (str, Path)) else epic.root).resolve()

def directory(epic):
    return root(epic) / '_eos/paper_changes'

def load(epic):
    files = sorted(directory(epic).glob('revision-*.json'))
    previous = 'absent'
    data = None
    for number, path in enumerate(files, 1):
        raw = path.read_bytes()
        item = json.loads(raw)
        if path.name != f'revision-{number:06d}.json' or item['previous'] != previous:
            raise ValueError(f'Broken paper-change history: {path}')
        data = item['ledger']
        previous = digest(raw)
    if data is None:
        raise ValueError('No paper-change ledger installed')
    return data, previous

def resolve(data, value):
    value = value.strip().upper()
    if re.fullmatch(r'\d+[Bb]?', value):
        value = 'P' + value
    if re.fullmatch(r'P\d+[Bb]?', value):
        m = re.fullmatch(r'P(\d+)([Bb]?)', value)
        value = f'P{int(m[1]):02d}{m[2].lower()}'
    matches = [p for p in data['papers'] if value in (p['paper'], p['card'])]
    if len(matches) != 1:
        raise ValueError(f'Unknown or ambiguous paper {value!r}; use P02 or PAP-004 explicitly')
    return matches[0]

def binding_problems(bindings):
    problems = []
    for b in bindings:
        path = Path(b['path'])
        try:
            current = digest(path.read_bytes())
        except OSError:
            current = 'missing'
        if current != b['sha256']:
            problems.append(f"SOURCE_CHANGED: {path}")
    return problems

def recorded_receipt(receipt):
    return (isinstance(receipt, dict) and bool(receipt.get('by'))
            and bool(receipt.get('decision')) and bool(receipt.get('evidence'))
            and all(isinstance(b, dict) and b.get('path') and re.fullmatch(r'[0-9a-f]{64}', b.get('sha256', '')) for b in receipt['evidence']))

def valid_receipt(receipt):
    return recorded_receipt(receipt) and not binding_problems(receipt['evidence'])

def errors(data):
    """Structural checks; no inference of scientific truth from a receipt."""
    out = []
    try:
        assert data['schema'] == 1
        papers = {p['paper']: p for p in data['papers']}
        actions = {a['id']: a for a in data['actions']}
        assert len(papers) == len(data['papers'])
        assert len(actions) == len(data['actions'])
        assert len({p['card'] for p in papers.values()}) == len(papers)
        for p in papers.values():
            assert p['coverage'] in ('unknown', 'partial', 'reviewed')
            assert p['legacy_reconciliation'] in ('pending', 'reviewed')
            assert p['sources'] and p['owner']
            for field in ('coverage', 'legacy_reconciliation'):
                if p[field] == 'reviewed':
                    assert recorded_receipt(p[field + '_review']), f"{p['paper']} missing {field} review"
        for a in actions.values():
            assert a['disposition'] in ('open', 'resolved', 'superseded')
            assert a['findings'] and a['owners'] and a['proposal'] and a['impact'] and a['acceptance']
            assert a['bindings'] and a['manuscripts'] and a['formal_scope']
            assert set(a['depends_on']) <= actions.keys() and a['id'] not in a['depends_on']
            assert len({m['paper'] for m in a['manuscripts']}) == len(a['manuscripts'])
            assert a['technical']['status'] in ('pending', 'implemented', 'reviewed', 'not-needed')
            assert a['technical']['author']
            if a['technical']['status'] in ('reviewed', 'not-needed'):
                assert recorded_receipt(a['technical']['review']), f"{a['id']} missing technical review"
                assert a['technical']['review']['by'] != a['technical']['author'], 'Independent reviewer required'
            if a['disposition'] == 'resolved':
                assert a['technical']['status'] in ('reviewed', 'not-needed')
            if a['disposition'] == 'superseded':
                assert a['superseded_by'] and set(a['superseded_by']) <= actions.keys()
                assert a['id'] not in a['superseded_by'] and recorded_receipt(a['supersession_review'])
                old_papers = {m['paper'] for m in a['manuscripts']}
                new_papers = {m['paper'] for i in a['superseded_by'] for m in actions[i]['manuscripts']}
                assert old_papers <= new_papers, 'Supersession must retain every paper receiver'
            for m in a['manuscripts']:
                assert m['paper'] in papers and m['instruction']
                assert m['status'] in ('pending', 'approved', 'applied', 'verified', 'not-needed')
                if m['status'] != 'pending':
                    assert recorded_receipt(m['approval']), f"{a['id']} missing manuscript disposition approval"
                if m['status'] in ('verified', 'not-needed'):
                    assert recorded_receipt(m['review']), f"{a['id']} missing manuscript verification"
                assert m['publication']['status'] in ('held', 'pending', 'published', 'not-needed')
                if m['publication']['status'] in ('published', 'not-needed'):
                    assert recorded_receipt(m['publication']['receipt'])
            for gap in a.get('mapping_gaps', []):
                assert gap['status'] in ('pending', 'resolved') and gap['owner'] and gap['text']
                if gap['status'] == 'resolved': assert recorded_receipt(gap['review'])
        cases = data.get('historical_cases', [])
        assert len({c['id'] for c in cases}) == len(cases)
        for c in cases:
            assert c['status'] in ('pending', 'resolved') and c['owner']
            assert set(c['routes']) == {'explicit', 'context', 'namespace_uncertain'}
            assert all(set(ids) <= papers.keys() for ids in c['routes'].values())
            if c['status'] == 'resolved': assert recorded_receipt(c['review'])
        def visit(i, seen):
            assert i not in seen, 'Cyclic dependency/supersession'
            a = actions[i]
            for j in a['depends_on'] + (a['superseded_by'] if a['disposition'] == 'superseded' else []):
                visit(j, seen | {i})
        for i in actions:
            visit(i, set())
    except (AssertionError, KeyError, TypeError, ValueError) as e:
        out.append(str(e) or 'Invalid paper-change schema')
    return out

def action_problems(epic, action, claims):
    problems = binding_problems(action['bindings'])
    for fid in action['findings']:
        c = claims.get(fid)
        if c is None:
            problems.append(f'Missing finding {fid}')
            continue
        if digest(canonical(c)) != action['finding_fingerprints'].get(fid):
            problems.append(f'FINDING_CHANGED: {fid}; reconcile the change record')
        for ref in c['refs']:
            try:
                if audit_state.section_hash(epic, ref) != ref['sha256']:
                    problems.append(f'FINDING_SOURCE_CHANGED: {fid}')
            except (ValueError, OSError):
                problems.append(f'FINDING_SOURCE_MISSING: {fid}')
    return problems

def context(epic, data):
    claims = {c['id']: c for c in claim_store.read_registry(root(epic))['claims']}
    repo_problems = {}
    for a in data['actions']:
        for t in a['formal_targets']:
            repo = t.get('repository')
            if not repo or repo['root'] in repo_problems: continue
            problems = binding_problems([repo[k] for k in ('toolchain', 'manifest') if repo.get(k)])
            try:
                current = subprocess.check_output(['git', '-C', repo['root'], 'rev-parse', 'HEAD'], stderr=subprocess.DEVNULL, timeout=10).decode().strip()
            except (OSError, subprocess.SubprocessError): current = 'unavailable'
            if current != repo['head']: problems.append('REPOSITORY_CHANGED: ' + repo['root'])
            repo_problems[repo['root']] = problems
    return {a['id']: action_problems(epic, a, claims) + sorted({problem for t in a['formal_targets'] if t.get('repository') for problem in repo_problems[t['repository']['root']]}) for a in data['actions']}

def registration_problems(epic, data):
    """Every source-owned paper receiver must have a lifecycle entry."""
    by_card = {p['card']: p['paper'] for p in data['papers']}
    problems = []
    for c in claim_store.read_registry(root(epic))['claims']:
        registered = {m['paper'] for a in data['actions'] if c['id'] in a['findings'] for m in a['manuscripts']}
        for owner in c['owners']:
            if owner.startswith('PAP-') and (owner not in by_card or by_card[owner] not in registered):
                problems.append(f"UNREGISTERED_RECEIVER: {c['id']} -> {owner}")
    return problems

def reconciliation_cases(data, paper):
    relevant, unrouted = [], []
    for case in data.get('historical_cases', []):
        routes = set().union(*map(set, case['routes'].values()))
        if paper in routes: relevant.append(case)
        if not routes: unrouted.append(case)
    return relevant, unrouted

def reconciliation_problems(data, paper):
    relevant, unrouted = reconciliation_cases(data, paper)
    pending = lambda c: c['status'] != 'resolved' or not valid_receipt(c.get('review'))
    out = []
    count = sum(pending(c) for c in relevant)
    global_count = sum(pending(c) for c in unrouted)
    if count: out.append(f'{count} historical paper/context/namespace dispositions remain unresolved')
    if global_count: out.append(f'{global_count} unrouted or foreign/global historical records require scope disposition')
    return out

def paper_view(epic, data, paper, freshness=None):
    p = resolve(data, paper)
    actions = {a['id']: a for a in data['actions']}
    freshness = freshness if freshness is not None else context(epic, data)
    def complete(i):
        a = actions[i]
        if freshness[i]:
            return False
        if any(g['status'] != 'resolved' or not valid_receipt(g.get('review')) for g in a.get('mapping_gaps', [])):
            return False
        if a['disposition'] == 'superseded':
            return valid_receipt(a['supersession_review']) and all(complete(j) for j in a['superseded_by'])
        return (a['disposition'] == 'resolved' and a['technical']['status'] in ('reviewed', 'not-needed')
                and valid_receipt(a['technical']['review']) and all(complete(j) for j in a['depends_on']))
    rows = []
    for a in data['actions']:
        for m in a['manuscripts']:
            if m['paper'] != p['paper']:
                continue
            active = a['disposition'] != 'superseded'
            ready = active and complete(a['id']) and m['status'] != 'pending' and valid_receipt(m['approval'])
            rows.append({'action': a, 'manuscript': m, 'problems': freshness[a['id']], 'active': active,
                         'ready': ready, 'complete': ready and m['status'] in ('verified', 'not-needed') and valid_receipt(m['review'])})
    blockers = errors(data) + binding_problems(p['sources']) + binding_problems(data['catalogue_bindings'])
    blockers += [issue for issue in registration_problems(epic, data) if issue.endswith('-> ' + p['card'])]
    blockers += reconciliation_problems(data, p['paper'])
    if p['coverage'] != 'reviewed' or not valid_receipt(p.get('coverage_review')):
        blockers.append('Whole-paper audit coverage not reviewed')
    if p['legacy_reconciliation'] != 'reviewed' or not valid_receipt(p.get('legacy_reconciliation_review')):
        blockers.append('Historical findings/dependents still require paper-by-paper reconciliation')
    active = [r for r in rows if r['active']]
    final_ready = not blockers and all(r['ready'] for r in active)
    return {'paper': p, 'rows': rows, 'blockers': blockers,
            'historical_cases': reconciliation_cases(data, p['paper'])[0],
            'final_punch_list_ready': final_ready,
            'ready_for_publication_review': final_ready and all(r['complete'] for r in active)}

def markdown(view):
    p = view['paper']
    lines = [f"# {p['paper']} — {p['title']} ({p['card']})", '',
             f"Final manuscript punch list ready: **{'YES' if view['final_punch_list_ready'] else 'NO'}**.",
             f"Ready for publication review: **{'YES' if view['ready_for_publication_review'] else 'NO'}**. Publication requires separate authorization.", '',
             '## Coverage and source identity', '', *['- ' + b for b in view['blockers']], '',
             *[f"- [{Path(b['path']).name}](<{b['path']}>) — SHA256 `{b['sha256']}`" for b in p['sources']], '',
             '## Approved manuscript punch list', '']
    decision = p.get('manuscript_completion_review')
    if decision:
        active = [row for row in view['rows'] if row['active']]
        signed = (valid_receipt(decision) and not binding_problems(p['sources']) and active
                  and all(row['manuscript']['status'] in ('verified', 'not-needed')
                          and valid_receipt(row['manuscript']['review']) for row in active))
        issues = {problem for row in active for problem in row['problems']}
        if signed and not issues:
            status = f"**Manuscript revision independently verified.** {decision['decision']}"
        elif signed and all(issue.startswith('REPOSITORY_CHANGED: ') for issue in issues):
            status = ("**Signed manuscript edition independently verified.** "
                      + decision['decision']
                      + " Historical repository revisions differ from the current checkout. "
                      + "The technical checks below still track that difference.")
        else:
            status = "**Manuscript revision requires rechecking against its signed evidence.**"
        lines[2:2] = [status, '', 'The portfolio checks below also include shared technical actions and historical records.', '']
    approved = [r for r in view['rows'] if r['ready'] and r['manuscript']['status'] == 'approved']
    if approved:
        for r in approved:
            lines += [f"- {r['action']['id']}: {r['manuscript']['instruction']}"]
    else:
        lines += ['No approved, unapplied changes yet. Pending proposals below are not final instructions.']
    lines += ['', '## Applied or verified manuscript changes', '']
    applied = [r for r in view['rows'] if r['active'] and r['manuscript']['status'] in ('applied', 'verified')]
    lines += [f"- {r['action']['id']}: {r['manuscript']['status']}; current evidence {'ready' if r['ready'] else 'requires review'}." for r in applied] or ['None registered.']
    lines += ['', '## Registered actions and manuscript instructions', '']
    if not view['rows']:
        lines += ['No new scoped actions registered. This does not establish clearance.', '']
    for r in view['rows']:
        a, m = r['action'], r['manuscript']
        state = 'SUPERSEDED' if not r['active'] else ('APPROVED CHANGE' if r['ready'] else 'PENDING')
        lines += [f"### {a['id']} — {state}: {a['title']}", '',
                  f"Findings: {', '.join(a['findings'])}. Owners: {', '.join(a['owners'])}.",
                  f"Technical: {a['technical']['status']}; manuscript: {m['status']}; publication: {m['publication']['status']}.", '',
                  '**Proposed work:** ' + a['proposal'], '', '**Impact / retained limits:** ' + a['impact'], '',
                  '**Validation required:** ' + a['acceptance'], '', '**This paper:** ' + m['instruction'], '',
                  '**Formal scope:** ' + a['formal_scope'], '',
                  *[f"- Lean/source target: [{Path(b['path']).name}](<{b['path']}>) — {b.get('locator', 'read bound source')}" for b in a['formal_targets']],
                  *[f"- Evidence/context: [{Path(b['path']).name}](<{b['path']}>)" for b in a['bindings']],
                  *['- ' + x for x in r['problems']], '']
        for gap in a.get('mapping_gaps', []):
            lines += [f"- Mapping disposition {gap['id']} ({gap['status']}, {gap['owner']}): {gap['text']}"]
        if not r['active']:
            lines += ['Replaced by: ' + ', '.join(a['superseded_by']), '']
    lines += ['## Historical work awaiting reconciliation', '',
              'These are preserved source records, not newly verified repairs or an unlocked queue. Read downstream lists in the originals; routing below covers explicit recorded receivers only.', '']
    for h in p['legacy']:
        lines += [f"- {h['id']}: {h['summary']} — [source record](<{h['source']}>)."]
    lines += ['', 'Historical/dependency routing may remain; consult the named owners for reconciliation and publication handoff.', '']
    lines += ['## Reconciled historical reference inventory', '',
              'Explicit receivers, context mentions and namespace-uncertain references are distinct. A mention is not a confirmed dependency or an instruction to edit. Full source rows are retained in the ledger and linked crosswalk.', '']
    for c in view.get('historical_cases', []):
        kinds = [k for k,v in c['routes'].items() if p['paper'] in v]
        excerpt = ' '.join(c['text'].split())[:300]
        lines += [f"- **{c['source_id']}** — {', '.join(kinds)}; {c['status']}. {excerpt}… [source, record {c['source_index']}](<{c['source']['path']}>)."]
    return '\n'.join(lines)

def reconciliation_markdown(data):
    cases = data.get('historical_cases', [])
    lines = ['# Historical and formal mapping reconciliation', '',
             f'{len(cases)} source records retained. Routing is metadata; pending dispositions are not scientific repair results.', '',
             '## Repository identity', '']
    for r in data.get('formal_repository_inventory', []):
        lines += [f"- {r['name']}: {r['preferred_checkout'] or 'MISSING'}; {r['status']}; other catalogued candidates: {len(r['other_candidates'])}."]
    lines += ['', '## Historical scope queue', '', 'Every row retains its original source, status text and owner. No old queue execution is authorized.', '']
    for c in cases:
        routes = '; '.join(k + '=' + ','.join(v) for k,v in c['routes'].items() if v) or 'unrouted/global/foreign — scope disposition required'
        lines += [f"- {c['id']}: {routes}; {c['status']}; [record {c['source_index']}](<{c['source']['path']}>)."]
    return '\n'.join(lines) + '\n'

def commit(epic, data, expected, reason, actor):
    problems = errors(data)
    if problems:
        raise ValueError('; '.join(problems))
    d = directory(epic)
    d.mkdir(parents=True, exist_ok=True)
    with (d / '.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        files = sorted(d.glob('revision-*.json'))
        old, current = load(epic) if files else (None, 'absent')
        if current != expected:
            raise ValueError('Concurrent update: expected revision hash does not match')
        if old:
            for key, identity in [('papers', 'paper'), ('actions', 'id')]:
                if not {x[identity] for x in old[key]} <= {x[identity] for x in data[key]}:
                    raise ValueError('Records cannot be deleted; preserve history and use supersession')
            if not {x['id'] for x in old.get('historical_cases', [])} <= {x['id'] for x in data.get('historical_cases', [])}:
                raise ValueError('Historical reconciliation cases cannot be deleted')
            current_actions = {a['id']: a for a in data['actions']}
            for a in old['actions']:
                if not {m['paper'] for m in a['manuscripts']} <= {m['paper'] for m in current_actions[a['id']]['manuscripts']}:
                    raise ValueError('Paper receivers cannot be deleted; use a reviewed not-needed disposition')
        payload = canonical({'previous': current, 'reason': reason, 'actor': actor,
                             'recorded_at': datetime.now(timezone.utc).isoformat(), 'ledger': data})
        dest = d / f'revision-{len(files)+1:06d}.json'
        tmp = d / f'.pending-{os.getpid()}'
        try:
            with tmp.open('xb') as f:
                f.write(payload); f.flush(); os.fsync(f.fileno())
            os.link(tmp, dest)  # atomic, refuses to replace a concurrent revision
        finally:
            tmp.unlink(missing_ok=True)
        return digest(payload)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['show', 'export', 'commit', 'validate', 'reconcile'])
    parser.add_argument('--epic', type=Path, required=True)
    parser.add_argument('--paper')
    parser.add_argument('--candidate', type=Path)
    parser.add_argument('--expected')
    parser.add_argument('--reason')
    parser.add_argument('--actor')
    args = parser.parse_args()
    try:
        if args.command == 'commit':
            if not all([args.candidate, args.expected, args.reason, args.actor]):
                raise ValueError('commit requires --candidate --expected --reason --actor')
            print(commit(args.epic, json.loads(args.candidate.read_text()), args.expected, args.reason, args.actor)); return
        data, version = load(args.epic)
        if args.command == 'export':
            print(json.dumps(data, indent=2)); print('Revision SHA256: ' + version, file=sys.stderr)
        elif args.command == 'reconcile':
            print(reconciliation_markdown(data))
        elif args.command == 'validate':
            problems = errors(data) + registration_problems(args.epic, data)
            problems += [p for values in context(args.epic, data).values() for p in values]
            problems += binding_problems(data['catalogue_bindings'])
            problems += [issue for paper in data['papers'] for issue in binding_problems(paper['sources'])]
            print(json.dumps({'revision': version, 'papers': len(data['papers']), 'actions': len(data['actions']), 'problems': problems}, indent=2))
            if problems: sys.exit(1)
        else:
            if not args.paper: raise ValueError('show requires --paper P02 (or PAP-004)')
            if errors(data): raise ValueError('; '.join(errors(data)))
            print(markdown(paper_view(args.epic, data, args.paper)))
    except (ValueError, OSError, KeyError) as e:
        parser.exit(1, str(e) + '\n')

if __name__ == '__main__':
    main()
