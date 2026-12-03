"""Scientific disposition is explicitly curated, source-bound, never workflow-derived."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace
import pytest
import yaml
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'framework'))
import audit_state as audit


@pytest.fixture
def setup(tmp_path):
    ep = SimpleNamespace(root=tmp_path)
    (tmp_path / '_eos/audit').mkdir(parents=True)
    (tmp_path / 'report.md').write_text('# Report\n\n## Finding\nEvidence.\n\n### Subproof\nProof.\n\n## Later\nOther.\n')
    cards = {'S2-A': {'id': 'S2-A', 'title': 'A', 'issue': True, 'status': 'done',
                      'change_status': 'definitive', 'papers': ['P01'], 'depends_on': []},
             'S2-B': {'id': 'S2-B', 'issue': True, 'status': 'deferred', 'depends_on': []},
             'S1-C': {'id': 'S1-C', 'issue': False, 'status': 'todo', 'depends_on': ['S2-A']}}
    ref = {'path': 'report.md', 'heading': 'Finding'}
    ref['sha256'] = audit.section_hash(ep, ref)
    claim = dict(id='C1', title='F₂₁ symmetry', aliases=['F_21', 'theorem_f21'], verdict='refuted',
                 resolution='answered', summary='Wrong at stated scope.', reuse='Do not reuse.',
                 remaining='Physical bridge open.', owners=['S2-A'], papers=['P01'], depends_on=[], refs=[ref])
    def save(claims=None, **extra):
        data = dict(schema_version=1, updated='2026-10-23', claims=[claim] if claims is None else claims)
        data.update(extra)
        (tmp_path / '_eos/audit/claims.yaml').write_text(yaml.safe_dump(data, allow_unicode=True))
    save()
    return ep, cards, claim, save


def test_binding_and_later_append(setup):
    ep, cards, _, _ = setup
    assert audit.validate(ep, cards) == []
    p = ep.root/'report.md'
    p.write_text(p.read_text()+'\n## Unrelated\nNew.\n')
    assert audit.validate(ep, cards) == []
    p.write_text(p.read_text().replace('Evidence.', 'Changed.'))
    assert any('stale reference' in e for e in audit.validate(ep, cards))
    c = audit.lookup(ep, cards)['claims'][0]
    assert c['binding_status'] == 'NEEDS_REVIEW' and c['current_verdict'] is None
    assert audit.lookup(ep, cards, verdict='refuted')['claims'] == []
    assert 'NOT CURRENT' in audit.brief_section(ep, 'S2-A', cards)


def test_renamed_duplicate_heading_and_code_fence(setup):
    ep, cards, _, _ = setup
    p=ep.root/'report.md'; original=p.read_text()
    p.write_text(original.replace('## Finding', '## Renamed'))
    assert any('found 0' in e for e in audit.validate(ep, cards))
    p.write_text(original+'\n## Finding\nDuplicate\n')
    assert any('found 2' in e for e in audit.validate(ep, cards))
    p.write_text(original+'\n```md\n## Finding\n```\n')
    assert not audit.validate(ep, cards)


def test_workflow_is_not_science_and_all_issues(setup):
    ep, cards, _, _ = setup
    overlay=audit.lookup(ep, cards)
    assert overlay['claims'][0]['current_verdict']=='refuted'
    assert overlay['claims'][0]['resolution']=='answered'
    issues={x['id']:x for x in overlay['issues']}
    assert set(issues)=={'S2-A','S2-B'}
    assert issues['S2-A']['workflow_status']=='done'
    assert issues['S2-B']['disposition']=='scientific disposition not summarized'
    assert 'scientific disposition not summarized' in audit.brief_section(ep,'S2-B',cards)


@pytest.mark.parametrize('query',['F₂₁','F_21','F21','F_{21}','theorem_f21'])
def test_aliases(setup,query):
    ep,cards,_,_=setup
    assert len(audit.lookup(ep,cards,query)['claims'])==1
    assert len(audit.lookup(ep,cards,paper='P01')['claims'])==1
    assert not audit.lookup(ep,cards,paper='P99')['claims']


def test_cycle_unknown_and_stale_dependency(setup):
    ep,cards,c,save=setup
    b=dict(c,id='C2',title='Dependent',verdict='established',owners=['S2-B'],depends_on=['C1'])
    save([c,b]); (ep.root/'report.md').write_text('# Report\n## Finding\nChanged\n')
    result=next(c for c in audit.lookup(ep,cards,card='S2-B')['claims'] if c['id']=='C2')
    assert result['dependency_warnings'][0]['binding_status']=='NEEDS_REVIEW'
    c['depends_on']=['C2'];save([c,b])
    assert any('dependency cycle' in e for e in audit.validate(ep,cards))
    c['depends_on']=['MISSING'];c['owners']=['NO_CARD'];save()
    assert any('unknown owner' in e for e in audit.validate(ep,cards))
    assert any('unknown claim dependency' in e for e in audit.validate(ep,cards))


def test_brief_relevance_closure_and_omissions(setup):
    ep,cards,c,save=setup
    claims=[dict(c,id=f'C{i:02}',depends_on=[] if i==0 else ['C00']) for i in range(16)]
    save(claims)
    text=audit.brief_section(ep,'S1-C',cards,limit=2)
    assert 'Relevant claims: 16; showing 2; omitted 14' in text
    assert 'TRUNCATED' in text and 'AUDIT_STATE.md' in text
    assert all(x['id'] in text for x in claims)
    assert 'DEPENDENCY WARNING' in text
    # Appended body words must not create relevance.
    cards['S2-B']['body']='F21 P01 C00'
    assert 'Relevant claims: 0' in audit.brief_section(ep,'S2-B',cards)


@pytest.mark.parametrize('path',['../outside.md','/tmp/external.md','https://example.com/a','file:///tmp/a','foo\\bar'])
def test_external_and_traversal_rejected(setup,path):
    ep,cards,c,save=setup;c['refs'][0]['path']=path;save()
    assert any('invalid reference' in e for e in audit.validate(ep,cards))


def test_symlink_escape(setup,tmp_path):
    ep,cards,c,save=setup
    outside=tmp_path.parent/'outside-audit.md';outside.write_text('## Finding\nText\n')
    (ep.root/'link.md').symlink_to(outside)
    c['refs'][0]['path']='link.md';save()
    assert any('symlink escapes' in e for e in audit.validate(ep,cards))


def test_determinism_render_and_no_write_generation(setup):
    ep,cards,c,save=setup
    b=dict(c,id='C2',depends_on=['C1']);save([b,c])
    files=audit.generated_files(ep,cards)
    assert not (ep.root/'_eos/generated').exists()
    assert files==audit.generated_files(ep,cards)
    overlay=json.loads(files['AUDIT_OVERLAY.json'])
    assert overlay['claims'][1]['depends_on']==['C1']
    assert 'c0 -->|review prerequisite| c1' in files['AUDIT_DEPENDENCIES.mmd']
    assert len(audit.render_files(ep,cards))==3
    assert audit.render_files(ep,cards)==[]


@pytest.mark.parametrize('bad',[None,{'claims':'bad'}, {'schema_version':2,'updated':'now','claims':[]}])
def test_malformed_document_and_full_fallback(setup,bad):
    ep,cards,_,_=setup
    (ep.root/'_eos/audit/claims.yaml').write_text(yaml.safe_dump(bad))
    assert audit.validate(ep,cards)
    assert len(audit.lookup(ep,cards)['issues'])==2
    assert audit.generated_files(ep,cards)


def test_duplicate_ids_and_missing_registry(setup):
    ep,cards,c,save=setup;save([c,c])
    assert any('duplicate claim' in e for e in audit.validate(ep,cards))
    assert audit.lookup(ep,cards)['claims'][0]['current_verdict'] is None
    (ep.root/'_eos/audit/claims.yaml').unlink()
    assert len(audit.lookup(ep,cards)['issues'])==2
    assert audit.validate(ep,cards)


def test_invalid_enum_types_fail_closed(setup):
    ep,cards,c,save=setup
    c['verdict']=['established'];c['resolution']={'answered':True};save()
    assert audit.validate(ep,cards)
    assert audit.lookup(ep,cards)['claims'][0]['current_verdict'] is None
    assert 'NEEDS_REVIEW' in audit.brief_section(ep,'S2-A',cards)
    assert audit.generated_files(ep,cards)


def test_paper_relevance_and_no_unrelated_search_issues(setup):
    ep,cards,_,_=setup
    cards['S2-B']['papers']=['P01']
    assert 'C1' in audit.brief_section(ep,'S2-B',cards)
    assert not audit.lookup(ep,cards,query='nonexistent')['issues']


@pytest.mark.parametrize('order',['before','after'])
def test_cli_positional_query_and_real_card_objects(setup,order):
    import subprocess
    ep,cards,_,_=setup
    work=ep.root/'_eos/work';work.mkdir()
    for cid,meta in cards.items():
        (work/f'{cid}.md').write_text('---\n'+yaml.safe_dump(meta)+'---\nBody\n')
    script=Path(audit.__file__)
    args=['lookup','F21','--epic',str(ep.root)] if order=='before' else ['lookup','--epic',str(ep.root),'F21']
    result=subprocess.run([sys.executable,str(script),*args],capture_output=True,text=True,timeout=15)
    assert result.returncode==0,result.stderr+result.stdout
    assert json.loads(result.stdout)['claims'][0]['id']=='C1'


def test_audit_papers_and_paper_card_relevance_matches_lookup(setup):
    ep,cards,c,save=setup
    cards['S1-C']['depends_on']=[]
    cards['S1-C']['audit_papers']=['P01']
    cards['PAP-P01']={'id':'PAP-P01','status':'todo','depends_on':[]}
    extra=dict(c,id='PREREQ',owners=['S2-B'],papers=[],depends_on=[])
    c['depends_on']=['PREREQ'];save([c,extra])
    for cid in ('S1-C','PAP-P01'):
        found=audit.lookup(ep,cards,card=cid)['claims']
        assert {x['id'] for x in found}=={'C1','PREREQ'}
        brief=audit.brief_section(ep,cid,cards)
        assert all(x['id'] in brief for x in found)
        assert 'not proof implications' in brief


def test_card_lookup_transitive_card_dependencies(setup):
    ep,cards,_,_=setup
    assert [c['id'] for c in audit.lookup(ep,cards,card='S1-C')['claims']]==['C1']
    assert not audit.lookup(ep,cards,card='UNKNOWN')['claims']


def test_duplicate_yaml_keys_fail_closed(setup):
    ep,cards,_,_=setup
    p=ep.root/'_eos/audit/claims.yaml'
    original=p.read_text()
    p.write_text(original.replace('verdict: refuted','verdict: refuted\n  verdict: established'))
    assert any('duplicate mapping key' in e for e in audit.validate(ep,cards))
    assert not audit.lookup(ep,cards)['claims']
    assert len(audit.lookup(ep,cards)['issues'])==2
    p.write_text(original.replace('heading: Finding','heading: Finding\n    heading: Later'))
    assert any('duplicate mapping key' in e for e in audit.validate(ep,cards))


def test_invalid_utf8_registry_fails_closed(setup):
    ep,cards,_,_=setup
    (ep.root/'_eos/audit/claims.yaml').write_bytes(b'\xff')
    assert audit.validate(ep,cards)
    assert not audit.lookup(ep,cards)['claims']
    assert len(audit.lookup(ep,cards)['issues'])==2
    assert audit.generated_files(ep,cards)


def test_overview_stable_links_coverage_and_stale_status(setup):
    ep,cards,c,save=setup
    text=audit.generated_files(ep,cards)['AUDIT_STATE.md']
    assert 'Issue-owner coverage: 1/2; unsummarized issues: 1' in text
    assert 'Curated coverage may be partial' in text
    assert '[C1](#audit-4331)' in text and '<a id="audit-4331"></a>' in text
    assert text.index('## Quick overview') < text.index('<a id=')
    c['title']='Different title';save()
    assert '[C1](#audit-4331)' in audit.generated_files(ep,cards)['AUDIT_STATE.md']
    (ep.root/'report.md').write_text('## Finding\nChanged\n')
    overview=audit.generated_files(ep,cards)['AUDIT_STATE.md'].split('## Validation errors')[0]
    assert 'NEEDS_REVIEW (last verdict not current)' in overview
    assert 'resolution=NEEDS_REVIEW' in overview


def test_cli_text_output(setup):
    import subprocess
    ep,cards,_,_=setup
    work=ep.root/'_eos/work';work.mkdir()
    for cid,meta in cards.items():
        (work/f'{cid}.md').write_text('---\n'+yaml.safe_dump(meta)+'---\nBody\n')
    result=subprocess.run([sys.executable,audit.__file__,'lookup','F21','--epic',str(ep.root),'--format','text'],capture_output=True,text=True,timeout=15)
    assert result.returncode==0,result.stderr
    assert 'C1: F₂₁ symmetry — refuted; resolution=answered' in result.stdout
    assert 'Matched claims: 1' in result.stdout
