"""Subprocess crash, ownership and tamper checks on synthetic local storage."""
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'framework'))
import claim_store as store

@pytest.fixture
def registry(tmp_path):
    base=tmp_path/'_eos/audit';base.mkdir(parents=True)
    data={'schema_version':1,'updated':'2026-11-24','claims':[{'id':'DEMO','title':'Synthetic claim','unknown_extension':{'keep':[1,True,None]}}]}
    (base/'claims.yaml').write_text(store.yaml.safe_dump(data))
    return tmp_path,data

@pytest.mark.parametrize('point',['before_switch','after_switch'])
def test_process_crash_has_readable_authority_and_recoverable_dead_lock(registry,point):
    epic,data=registry
    result=subprocess.run([sys.executable,str(Path(store.__file__)),'migrate','--epic',str(epic)],env={**os.environ,'EOS_TEST_CRASH':point},capture_output=True)
    assert result.returncode==97
    assert store.read_registry(epic)==data
    assert store.recover(epic)['lock']=='removed dead-owner lock'
    assert not (store.layout(epic)/'WRITE_LOCK.json').exists()
    assert store.migrate(epic)['semantic_equality']

def test_exclusive_writer_refuses_overlap_and_preserves_owner(registry):
    epic,_=registry;base=store.layout(epic)
    with store.writer(base):
        before=(base/'WRITE_LOCK.json').read_bytes()
        child=subprocess.run([sys.executable,str(Path(store.__file__)),'migrate','--epic',str(epic)],capture_output=True)
        assert child.returncode!=0
        assert (base/'WRITE_LOCK.json').read_bytes()==before
        with pytest.raises(store.StoreError,match='alive or PID reused'):store.recover(epic)
    assert not (base/'WRITE_LOCK.json').exists()

def test_update_preimage_and_rollback_are_checked(registry):
    epic,data=registry;store.migrate(epic)
    old=data['claims'][0];new={**old,'title':'Reviewed synthetic update'}
    digest=store.sha(store.yaml.safe_dump(old,sort_keys=True).encode())
    result=store.migrate(epic,update=new,expected_claim=digest)
    assert store.read_registry(epic)['claims']==[new]
    with pytest.raises(store.StoreError,match='preimage'):store.migrate(epic,update=new,expected_claim=digest)
    with pytest.raises(store.StoreError,match='preimage'):store.rollback(epic,'0'*64)
    store.rollback(epic,result['authority_sha256'])
    assert store.read_registry(epic)==data

def test_tampered_generation_refuses_read(registry):
    epic,_=registry;r=store.migrate(epic)
    path=store.layout(epic)/'generations'/r['generation']/'claims/DEMO.md'
    path.write_text(path.read_text()+'\nchanged\n')
    with pytest.raises(store.StoreError,match='outside transaction'):store.read_registry(epic)

def test_frozen_legacy_file_refuses_competing_authority(registry):
    epic,_=registry;store.migrate(epic)
    path=store.layout(epic)/'claims.yaml';path.write_text(path.read_text()+'# drift\n')
    with pytest.raises(store.StoreError,match='competing authorities'):store.read_registry(epic)

def test_duplicate_keys_and_path_escape_rejected(tmp_path):
    with pytest.raises(store.StoreError):store.parse('id: first\nid: second\n')
    with pytest.raises(store.StoreError):store.safe(tmp_path,'../outside')
    p=tmp_path/'link';p.symlink_to(tmp_path.parent)
    with pytest.raises(store.StoreError):store.safe(tmp_path,'link/outside')
