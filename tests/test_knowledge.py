import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'framework'))
import copy,json,tempfile,unittest
from pathlib import Path
import claim_store as c
import knowledge as k
class Test(unittest.TestCase):
 def test_federation(self):
  with tempfile.TemporaryDirectory(prefix='eos-federation-') as tmp:
   root=Path(tmp)
   for name in ['a','b']:
    base=root/name;base.mkdir();(base/'papers').mkdir();(base/'papers/source.md').write_text('# Claim\noriginal\n')
    k.inventory(base,base/'index',['papers'])
   cfg={'repositories':[{'id':n,'root':str(root/n),'epic':'epic','inventory':'index'} for n in ['a','b']],'relation_files':['relations.yaml']}
   (root/'config.yaml').write_text(c.yaml.safe_dump(cfg));rel={'edges':[{'from':'a/file/papers/source.md','to':'b/file/papers/source.md','rel':'review_context'},{'from':'b/file/papers/source.md','to':'a/file/papers/source.md','rel':'review_context'}]}
   (root/'relations.yaml').write_text(c.yaml.safe_dump(rel));g=k.load(root/'config.yaml')
   for x in rel['edges']:x['observed']=g['records'][x['to']]['fingerprint']
   (root/'relations.yaml').write_text(c.yaml.safe_dump(rel));self.assertEqual(k.load(root/'config.yaml')['notices'],[])
   (root/'b/papers/source.md').write_text('# Claim\nchanged\n');g=k.load(root/'config.yaml')
   self.assertTrue(any(x['status']=='CONTEXT_CHANGED' and x['edge']['from'].startswith('a/') for x in g['notices']))
   self.assertEqual(k.impact(g,['b/file/papers/source.md']),['a/file/papers/source.md','b/file/papers/source.md'])
   k.inventory(root/'b',root/'b/index',['papers']);g=k.load(root/'config.yaml');self.assertEqual(g['problems'],[])
   self.assertTrue(g['notices']) # indexing does not acknowledge consumer review
   (root/'a/papers/source.md').write_text('changed A');g=k.load(root/'config.yaml');self.assertTrue(any(x['edge']['from'].startswith('b/') for x in g['notices']))
   cfg['repositories'][1]['root']=str(root/'missing');(root/'config.yaml').write_text(c.yaml.safe_dump(cfg));g=k.load(root/'config.yaml');self.assertTrue(g['problems']);self.assertTrue(any(x['status']=='MISSING_SOURCE' for x in g['notices']))
 def test_legacy_context(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);ep=root/'e';(ep/'_eos/audit').mkdir(parents=True);(ep/'report.md').write_text('# Bound\ntext\n')
   ref={'path':'report.md','heading':'Bound','sha256':c.sha(b'# Bound\ntext\n')}
   def rec(i,dep):return dict(id=i,title=i,verdict='conditional',resolution='partial',summary='scope',reuse='hypotheses',remaining='open',papers=[],owners=[],aliases=[],depends_on=dep,refs=[ref])
   reg={'schema_version':1,'updated':'2026-10-26','claims':[rec('A',[]),rec('B',['A'])]};(ep/'_eos/audit/claims.yaml').write_text(c.yaml.safe_dump(reg))
   cfg={'repositories':[{'id':'repo','root':str(root),'epic':'e','claims':True}]};(root/'cfg.yaml').write_text(c.yaml.safe_dump(cfg));g=k.load(root/'cfg.yaml')
   self.assertEqual(g['legacy_unversioned_review_context'],1);self.assertFalse(g['notices']);self.assertEqual(g['records']['repo/claim/B']['verdict'],'conditional')
   (ep/'report.md').write_text('# Bound\nchanged\n');g=k.load(root/'cfg.yaml');self.assertIsNone(g['records']['repo/claim/B']['verdict']);self.assertEqual(g['records']['repo/claim/B']['historical_verdict'],'conditional')
 def test_lexical_scope(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'src').mkdir();(root/'src/a.lean').write_text('import Foo\nnamespace N\ntheorem example : True := by trivial\n')
   result=k.inventory(root,root/'out',['src']);self.assertEqual(result['declarations'],1);self.assertEqual(result['edges'],1);self.assertIn('no scientific',result['coverage'])
if __name__=='__main__':unittest.main(verbosity=2)
