"""Disposable lifecycle tests. No scientific result or live source is modified."""
import copy
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'framework'))
import paper_trail as p

class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.e=Path(self.tmp.name)
        self.src=self.e/'source.md';self.src.write_text('Reviewed fixture evidence, not science.\n')
        self.b=p.bind(self.src);self.receipt={'by':'reviewer','decision':'accepted fixture','evidence':[self.b]}
        self.approval={**self.receipt,'authorized_by':'Project Owner','scope':'fixture paper instruction only'}
        self.data={'schema':1,'repository':'example-project','finding_sources':{'example-project':str(self.e)},'papers':[],'actions':[],'historical_cases':[],'catalogue_bindings':[self.b]}
        for short,kind in [('P02','paper'),('P48','paper'),('SIM-KINK','simulator')]:
            self.data['papers'].append({'id':'example-project/'+short,'short_id':short,'card':'PAP-'+short,'aliases':[short,'PAP-'+short]+([str(int(short[1:]))] if kind=='paper' else []),'title':short,'kind':kind,'sources':[self.b],'owner':'PAP-'+short,'coverage':{'status':'unknown'},'reconciliation':{'status':'unknown'}})
        a={'id':'CHG-A','title':'fixture','disposition':'open','owners':['OWNER'],'proposal':'repair','impact':'impact','retained_hypotheses':'hypotheses','acceptance':'independent proof','bindings':[self.b],
           'findings':[{'repository':'example-project','epic':str(self.e),'id':'AUD-TEST','sha256':'0'*64}], 'depends_on':[],'technical':{'status':'pending','author':'author'},'targets':[],'mapping_gaps':[],'superseded_by':[],
           'manuscripts':[{'paper':'example-project/'+short,'owner':'PAP-'+short,'status':'pending','instruction':'exact correction','locator':'section 1','source_inputs':[self.b],'publication':{'status':'held','owner':'publisher'}} for short in ['P02','P48']]}
        self.data['actions']=[a];self.a=a
        self.addCleanup(patch.stopall)
        patch.object(p,'registration_problems',return_value=[]).start();patch.object(p,'scope_problems',return_value=[]).start()
    def attest(self,subject,purpose,authorized=False):
        result={**copy.deepcopy(self.receipt),'purpose':purpose,'subject_sha256':p.subject_hash(subject)}
        if authorized:result.update(authorized_by='Project Owner',scope='fixture '+purpose)
        return result
    def cover(self):
        for paper in self.data['papers']:
            for key in ['coverage','reconciliation']:paper[key]={'status':'reviewed','receipt':self.attest(p.coverage_subject(paper,key),key+'-review')}
    def tech(self):
        self.a.update(disposition='resolved');self.a['technical']['status']='reviewed';self.a['technical']['receipt']=self.attest(p.technical_subject(self.a),'technical-review')
    def approve(self,paper='P02',status='approved'):
        m=next(m for m in self.a['manuscripts'] if m['paper']=='example-project/'+paper)
        m.update(status=status,application={'by':'writer','before':[self.b],'after':[self.b]})
        m['approval']=self.attest(p.instruction_subject(m),'manuscript-instruction',True)
        m['verification']=self.attest(p.verification_subject(m),'manuscript-verification')
        return m
    def view(self,paper='P02',fresh=None):return p.paper_view(self.e,self.data,paper,fresh if fresh is not None else {a['id']:[] for a in self.data['actions']})
    def ready(self):self.cover();self.tech();self.approve()
    def test_identity_resolver_not_card_arithmetic(self):
        self.assertEqual(p.resolve(self.data,'2')['card'],'PAP-P02')
        self.assertEqual(p.resolve(self.data,'example-project/P02')['card'],'PAP-P02')
        for wrong in ['PAP-002','PAP-02','other-project/P02','foreign-project-P02']:
            with self.assertRaises(ValueError):p.resolve(self.data,wrong)
        self.assertEqual(p.resolve(self.data,'SIM-KINK')['kind'],'simulator')
    def test_no_actions_is_not_clearance(self):
        self.data['actions']=[];self.assertFalse(self.view()['final_punch_list_ready'])
    def test_reviewed_technical_not_manuscript_approval(self):
        self.cover();self.tech();self.assertFalse(self.view()['final_punch_list_ready'])
    def test_partial_instruction_and_final_distinct(self):
        self.tech();self.approve();v=self.view();self.assertTrue(v['rows'][0]['ready']);self.assertFalse(v['final_punch_list_ready'])
    def test_paper_receivers_independent(self):
        self.ready();self.approve(status='verified')
        self.assertTrue(self.view()['ready_for_publication_review']);self.assertFalse(self.view('P48')['final_punch_list_ready']);self.assertFalse(self.view()['publication_complete'])
    def test_publication_needs_own_receipt_and_version(self):
        self.ready();m=self.approve(status='verified');m['publication'].update(status='published',receipt=self.receipt)
        self.assertTrue(p.errors(self.data))
        pdf=self.e/'paper.pdf';pdf.write_bytes(b'%PDF fixture')
        m['publication'].update(version='v2',identifier='fixture:doi',final_sources=[self.b],final_pdfs=[p.bind(pdf)],surfaces=['abstract','PDF'])
        pub=m['publication'];pub['receipt']=self.attest(p.publication_subject(m),'publication',True);pub['correspondence']=self.attest(p.publication_subject(m),'source-publication-correspondence')
        paper=self.data['papers'][0];paper['publication_identity']={'status':'reviewed','identifier':pub['identifier'],'version':pub['version'],'sources':pub['final_sources'],'pdfs':pub['final_pdfs'],'receipt':self.attest({'paper':paper['id'],'identifier':pub['identifier'],'version':pub['version'],'sources':pub['final_sources'],'pdfs':pub['final_pdfs']},'publication-identity')}
        self.assertFalse(p.errors(self.data));self.assertTrue(self.view()['publication_complete'])
    def test_source_drift(self):
        self.ready();self.src.write_text('changed');self.assertFalse(self.view()['final_punch_list_ready'])
    def test_stale_review(self):
        self.ready();self.a['technical']['receipt']=copy.deepcopy(self.a['technical']['receipt']);self.a['technical']['receipt']['evidence'][0]['sha256']='0'*64
        self.assertFalse(self.view()['rows'][0]['ready'])
    def test_independent_review(self):
        self.tech();self.a['technical']['author']='reviewer';self.assertTrue(p.errors(self.data))
    def test_pending_prerequisite_and_cycle(self):
        self.ready();b=copy.deepcopy(self.a);b['id']='CHG-B';b['disposition']='open';b['technical']['status']='pending';self.data['actions'].append(b);self.a['depends_on']=['CHG-B'];self.a['technical']['receipt']=self.attest(p.technical_subject(self.a),'technical-review')
        self.assertFalse(self.view()['rows'][0]['ready']);b['depends_on']=['CHG-A'];self.assertTrue(p.errors(self.data))
    def test_supersession_pending_and_receivers(self):
        self.cover();b=copy.deepcopy(self.a);b['id']='CHG-B';self.data['actions'].append(b)
        self.a.update(disposition='superseded',superseded_by=['CHG-B'],supersession_receipt=self.receipt)
        self.assertFalse(p.errors(self.data));self.assertFalse(self.view()['rows'][0]['active']);self.assertFalse(self.view()['final_punch_list_ready'])
        b['manuscripts'].pop();self.assertTrue(p.errors(self.data))
    def test_individual_reconciliation_not_hidden_by_aggregate(self):
        self.ready();self.data['historical_cases']=[{'id':'old','source_id':'old','text':'DONE in old checkout','source':self.b,'owner':'OWNER','status':'pending','routes':{'explicit':['example-project/P02'],'context':[],'namespace_uncertain':[]}}]
        self.assertFalse(self.view()['final_punch_list_ready'])
    def test_global_scope_explicit(self):
        self.ready();self.data['historical_cases']=[{'id':'old','source_id':'old','text':'foreign record','source':self.b,'owner':'OWNER','status':'pending','routes':{'explicit':[],'context':[],'namespace_uncertain':[]}}]
        self.assertTrue(any('GLOBAL_SCOPE' in b for b in self.view()['blockers']))
    def test_formal_mapping_unknown(self):
        self.ready();self.a['mapping_gaps']=[{'status':'pending','owner':'OWNER','text':'correspondence unknown'}]
        self.assertFalse(self.view()['rows'][0]['ready'])

    def test_journal_conflict_deletion_and_tamper(self):
        sha=p.commit(self.e,self.data,'absent','first','writer')
        with self.assertRaises(ValueError):p.commit(self.e,self.data,'absent','stale','writer')
        d=copy.deepcopy(self.data);d['actions']=[]
        with self.assertRaises(ValueError):p.commit(self.e,d,sha,'erase','writer')
        d=copy.deepcopy(self.data);d['actions'][0]['manuscripts'].pop()
        with self.assertRaises(ValueError):p.commit(self.e,d,sha,'erase receiver','writer')
        p.commit(self.e,self.data,sha,'next','writer');(p.directory(self.e)/'revision-000002.json').unlink()
        with self.assertRaises(ValueError):p.load(self.e)
        self.assertEqual(p.recovery_status(self.e)['state'],'requires-review')
    def test_concurrent_writers_only_one_wins(self):
        sha=p.commit(self.e,self.data,'absent','first','writer')
        def write(n):
            try:return p.commit(self.e,self.data,sha,str(n),'writer')
            except ValueError:return 'conflict'
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(write,[1,2]))
        self.assertEqual(results.count('conflict'),1);self.assertEqual(len(list(p.directory(self.e).glob('revision-*.json'))),2)
    def test_crash_orphan_fails_closed(self):
        sha=p.commit(self.e,self.data,'absent','first','writer')
        (p.directory(self.e)/'revision-000002.json').write_bytes(p.canonical({'previous':sha,'ledger':self.data}))
        with self.assertRaises(ValueError):p.load(self.e)
    def test_finding_drift(self):
        with patch.object(p.claim_store,'read_registry',return_value={'claims':[{'id':'AUD-TEST','refs':[]}]}):
            self.assertIn('FINDING_CHANGED',p.context(self.e,self.data)['CHG-A'][0])
    def test_repository_head_and_dirty_dependency_drift(self):
        repo=self.e/'repo';repo.mkdir();subprocess.run(['git','init','-q',str(repo)],check=True)
        f=repo/'lean-toolchain';f.write_text('v1');t=repo/'T.lean';t.write_text('theorem real : True := by trivial')
        identity={'root':str(repo),'head':'not-a-head','files':[p.bind(t)],'dependencies':[p.bind(f)]}
        self.assertTrue(any('REPOSITORY_CHANGED' in x for x in p.repository_problems(identity)))
        f.write_text('v2');self.assertTrue(any('SOURCE_CHANGED' in x for x in p.repository_problems(identity)))
    def test_new_receiver_cannot_be_hidden(self):
        self.ready()
        with patch.object(p,'registration_problems',return_value=['UNREGISTERED_RECEIVER: NEW -> example-project/P02']):self.assertFalse(self.view()['final_punch_list_ready'])
    def test_rejected_action_retains_no_change_receivers(self):
        self.ready();self.a['disposition']='rejected';self.a['technical']['status']='not-needed';self.a['technical']['receipt']=self.attest(p.technical_subject(self.a),'technical-review');self.approve(status='not-needed')
        self.assertTrue(self.view()['ready_for_publication_review']);self.assertFalse(self.view()['publication_complete'])
    def test_changed_verified_output_requires_new_review(self):
        self.ready();m=self.approve(status='verified');sha=p.commit(self.e,self.data,'absent','first','writer')
        other=self.e/'other.tex';other.write_text('unreviewed output');m['application']['after']=[p.bind(other)]
        with self.assertRaises(ValueError):p.commit(self.e,self.data,sha,'change output','writer')
        with self.assertRaises(ValueError):self.view()
    def test_historical_route_cannot_drop_receiver(self):
        self.ready();self.data['historical_cases']=[{'id':'old','source_id':'old','text':'P02 repair','source':self.b,'owner':'OWNER','status':'pending','routes':{'explicit':['example-project/P02'],'context':[],'namespace_uncertain':[]}}]
        sha=p.commit(self.e,self.data,'absent','first','writer');self.data['historical_cases'][0]['routes']['explicit']=['example-project/P48']
        with self.assertRaises(ValueError):p.commit(self.e,self.data,sha,'hide receiver','writer')
    def test_manuscript_approval_cannot_authorize_publication(self):
        self.ready();m=self.approve(status='verified');m['publication'].update(status='published',receipt=m['approval'],version='v2',identifier='doi',final_sources=[self.b],final_pdfs=[],surfaces=['PDF'],correspondence=self.receipt)
        self.assertTrue(p.errors(self.data))
    def test_publication_requires_pdf_and_reconciled_identity(self):
        self.ready();m=self.approve(status='verified');pub=m['publication'];pub.update(status='published',version='v2',identifier='doi',final_sources=[self.b],final_pdfs=[self.b],surfaces=['PDF'])
        pub['receipt']=self.attest(p.publication_subject(m),'publication',True);pub['correspondence']=self.attest(p.publication_subject(m),'source-publication-correspondence')
        self.assertFalse(self.view()['publication_complete'])
    def test_approved_instruction_cannot_change_under_old_receipt(self):
        self.ready();self.a['manuscripts'][0]['instruction']='different repair'
        with self.assertRaises(ValueError):self.view()
    def test_case_rebinding_cannot_reuse_disposition(self):
        self.ready();c={'id':'old','source_id':'old','text':'P02 repair','source':self.b,'owner':'OWNER','status':'resolved','disposition':'no-change','routes':{'explicit':['example-project/P02'],'context':[],'namespace_uncertain':[]}}
        c['receipt']=self.attest(p.case_subject(c),'historical-disposition');self.data['historical_cases']=[c]
        self.assertTrue(self.view()['final_punch_list_ready']);c['text']='new unreviewed repair';self.assertFalse(self.view()['final_punch_list_ready'])
    def test_no_publication_disposition_cannot_turn_into_published(self):
        self.ready();m=self.approve(status='verified');pub=m['publication'];pub.update(status='not-needed',version='v2',identifier='doi',final_sources=[self.b],final_pdfs=[self.b],surfaces=['PDF'])
        pub['receipt']=self.attest(p.publication_subject(m),'publication',True);pub['correspondence']=self.attest(p.publication_subject(m),'source-publication-correspondence')
        before=p.subject_hash(p.publication_subject(m));pub['status']='published';self.assertNotEqual(before,p.subject_hash(p.publication_subject(m)));self.assertTrue(p.errors(self.data))
    def test_no_change_review_cannot_turn_into_implemented_review(self):
        self.tech();self.a['technical']['status']='not-needed'
        self.assertTrue(p.errors(self.data))
    def test_invalid_schema_fails_query(self):
        self.a['technical']['status']='magic'
        with self.assertRaises(ValueError):self.view()

if __name__=='__main__':unittest.main()
