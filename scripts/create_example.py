#!/usr/bin/env python3
"""Create a new synthetic demonstration; never overwrite an existing epic."""
import argparse
from pathlib import Path
import sys
import yaml
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'framework'))
import epic
import audit_state

def create(destination):
    destination=Path(destination).resolve()
    epic.init_epic(destination,'EPIC_001_DEM','Synthetic document review',scope='Demonstrate dependency, evidence and checkpoint workflows with invented data')
    ep=epic.load_epic(destination)
    for cid,title,stage,deps in [('S1-01','Draft an example document','S1',[]),('S2-01','Review the example document','S2',['S1-01'])]:
        epic.new_card(ep,cid,title,stage,depends_on=deps,scope='Synthetic work only; inspect the local example document.')
        path=ep.work/(cid+'.md');text=path.read_text().replace(epic.PLACEHOLDER_ACCEPTANCE,'The example document exists and a named reviewer records a source-bound disposition.')
        path.write_text(text)
    (ep.eos/'EPIC.md').write_text((ep.eos/'EPIC.md').read_text().replace('## Standing rules\n','## Standing rules\n\n- Demonstration only; no external actions are authorized.\n'))
    (destination/'evidence').mkdir()
    (destination/'evidence/example.md').write_text('# Example evidence\n\n## Demonstration finding\nThis is invented workflow data. It is not a scientific or commercial claim.\n')
    audit=ep.eos/'audit';audit.mkdir()
    ref={'path':'evidence/example.md','heading':'Demonstration finding'};ref['sha256']=audit_state.section_hash(ep,ref)
    registry={'schema_version':1,'updated':epic.today_et(),'claims':[{'id':'DEMO-001','title':'Synthetic example finding','aliases':['example'],'verdict':'open','resolution':'open','summary':'Illustrates a bound evidence section.','reuse':'Use only to learn the tool.','remaining':'Human review remains required.','owners':['S2-01'],'papers':[],'depends_on':[],'refs':[ref]}]}
    (audit/'claims.yaml').write_text(yaml.safe_dump(registry,sort_keys=False))
    code,lines=epic.run_checkpoint(ep)
    if code:raise RuntimeError('\n'.join(lines))
    return destination

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    print(create(a.output))
