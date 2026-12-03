"""Repository-neutral paper lifecycle adapter; pinned shared core is unchanged."""
import paper_trail as p
PluginError=ValueError

def installed(epic): return (p.directory(epic)/'HEAD.json').exists()

def run(epic,cards,rep):
    if not installed(epic):
        if 'X-PAPER-TRAIL' in cards:rep.errors.append('paper lifecycle: missing installed authority')
        return
    try:
        d,_=p.load(epic)
        rep.errors.extend('paper lifecycle: '+e for e in p.errors(d)+p.registration_problems(epic,d)+p.scope_problems(epic,d))
        for row in d['papers']:
            if row['card'] not in cards:rep.errors.append('Missing paper lifecycle receiver '+row['card'])
        for a in d['actions']:
            for owner in a['owners']:
                if owner not in cards:rep.errors.append('Missing lifecycle owner '+owner)
    except (ValueError,OSError,KeyError) as e:rep.errors.append('paper lifecycle: '+str(e))

def generated_files(epic,cards):
    if not installed(epic):return {}
    data,sha=p.load(epic);problems=p.errors(data)
    if problems:raise ValueError('; '.join(problems))
    fresh=p.context(epic,data);reg=p.registration_problems(epic,data);scope=p.scope_problems(epic,data)
    historical={c['id']:p.check_binding(c['source']) for c in data['historical_cases']}
    out={};index=['# Per-paper findings-to-publication lifecycle','','Live: `python3 framework/paper_trail.py show --paper P02`. Empty lists and DONE cards are not clearance.', '', 'Ledger revision SHA256: `'+sha+'`','']
    for row in data['papers']:
        v=p.paper_view(epic,data,row['id'],fresh,reg,scope,historical)
        path='paper_changes/'+row['short_id']+'.md';out[path]=p.markdown(v)
        index.append(f'- [{row["id"]}]({path}) / {row["card"]}: {len(v["rows"])} actions; final punch list {v["final_punch_list_ready"]}; publication review {v["ready_for_publication_review"]}.')
    out['PAPER_CHANGES.md']='\n'.join(index)+'\n'
    lines=['# Historical reconciliation queue','','Every record retains original wording and status in the immutable ledger. Mapping is not scientific acceptance.','']
    for c in data['historical_cases']:
        route='; '.join(k+'='+','.join(ids) for k,ids in c['routes'].items() if ids) or 'unrouted/global/foreign'
        lines.append(f'- {c["id"]} / {c["source_id"]}: {route}; {c["status"]}; owner {c["owner"]}; [source](<{c["source"]["path"]}>).')
    out['PAPER_RECONCILIATION.md']='\n'.join(lines)+'\n';return out

def brief_section(epic,card,cards):
    if not installed(epic):return ''
    data,_=p.load(epic);found=[x for x in data['papers'] if x['card']==card.id]
    if not found:return ''
    v=p.paper_view(epic,data,found[0]['id'])
    lines=['## Paper findings-to-publication lifecycle','',f'{len(v["rows"])} actions; {len(v["historical_cases"])} historical/context records. Final manuscript punch list: {v["final_punch_list_ready"]}. Publication review ready: {v["ready_for_publication_review"]}.', '','Live full query: `python3 framework/paper_trail.py show --paper '+found[0]['short_id']+' --full`.', 'Generated details: `_eos/generated/paper_changes/'+found[0]['short_id']+'.md`.','']
    lines += ['- '+b for b in v['blockers'][:6]]
    lines+=['','First pending actions (complete inventory at the link above):']
    lines += [f'- {r["action"]["id"]}: {r["action"]["title"]}; technical {r["action"]["technical"]["status"]}, manuscript {r["manuscript"]["status"]}, publication {r["manuscript"]["publication"]["status"]}.' for r in v['rows'][:8]]
    return '\n'.join(lines)+'\n'
