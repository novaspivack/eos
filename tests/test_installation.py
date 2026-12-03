import importlib.util
from pathlib import Path
import subprocess
import sys
import pytest
ROOT=Path(__file__).resolve().parents[1]

def module(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/f'{name}.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def test_install_preserves_existing_agent_rules_and_refuses_second_install(tmp_path):
    rules=tmp_path/'AGENTS.md';rules.write_text('Existing project rules.\n')
    target=module('install').install(tmp_path)
    assert rules.read_text()=='Existing project rules.\n'
    assert (target/'epic.py').is_file()
    with pytest.raises(FileExistsError):module('install').install(tmp_path)

def test_preflight_existing_example_leaves_framework_absent(tmp_path):
    (tmp_path/'AGENTS.eos.example.md').write_text('Existing example')
    with pytest.raises(FileExistsError):module('install').install(tmp_path)
    assert not (tmp_path/'eos').exists()

def test_clean_example_validates_and_second_creation_preserves_it(tmp_path):
    output=tmp_path/'EPIC_001_DEM';creator=module('create_example');creator.create(output)
    before={str(p.relative_to(output)):p.read_bytes() for p in output.rglob('*') if p.is_file()}
    result=subprocess.run([sys.executable,str(ROOT/'framework/epic.py'),'validate','--strict','--epic',str(output)],capture_output=True,text=True)
    assert result.returncode==0,result.stdout+result.stderr
    with pytest.raises(Exception,match='already exists'):creator.create(output)
    assert before=={str(p.relative_to(output)):p.read_bytes() for p in output.rglob('*') if p.is_file()}
