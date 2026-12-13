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
    (tmp_path/'AGENTS.cns.example.md').write_text('Existing example')
    with pytest.raises(FileExistsError):module('install').install(tmp_path)
    assert not (tmp_path/'cns').exists()

def test_clean_example_validates_and_second_creation_preserves_it(tmp_path):
    output=tmp_path/'EPIC_001_DEM';creator=module('create_example');creator.create(output)
    before={str(p.relative_to(output)):p.read_bytes() for p in output.rglob('*') if p.is_file()}
    result=subprocess.run([sys.executable,str(ROOT/'framework/epic.py'),'validate','--strict','--epic',str(output)],capture_output=True,text=True)
    assert result.returncode==0,result.stdout+result.stderr
    with pytest.raises(Exception,match='already exists'):creator.create(output)
    assert before=={str(p.relative_to(output)):p.read_bytes() for p in output.rglob('*') if p.is_file()}


def test_install_and_upgrade_never_copy_examples_or_showcase_demo(tmp_path):
    """Fresh install (with and without --with-starter) and --upgrade must strictly exclude examples/."""
    assert (ROOT / 'examples' / 'showcase-demo' / 'generate_demo.py').is_file()
    installer = module('install')

    # 1. Fresh install without starter
    dest_plain = tmp_path / 'plain_repo'
    installer.install(dest_plain, with_starter=False)
    for forbidden in (
        dest_plain / 'examples',
        dest_plain / 'cns' / 'examples',
        dest_plain / 'eos',
        dest_plain / 'showcase-demo',
        dest_plain / 'cns' / 'showcase-demo',
        dest_plain / 'specs' / 'EPIC_016_OBS',
    ):
        assert not forbidden.exists(), f'Unexpected example leak: {forbidden}'
    all_names = [str(p.relative_to(dest_plain)) for p in dest_plain.rglob('*')]
    assert not any('showcase-demo' in n or 'EPIC_016_OBS' in n or 'generate_demo.py' in n for n in all_names)

    # 2. Fresh install with --with-starter
    dest_starter = tmp_path / 'starter_repo'
    installer.install(dest_starter, with_starter=True)
    assert (dest_starter / 'specs' / 'EPIC_000_CNS').is_dir()
    starter_names = [str(p.relative_to(dest_starter)) for p in dest_starter.rglob('*')]
    assert not any(
        'examples' in Path(n).parts or 'showcase-demo' in n or 'EPIC_016_OBS' in n or 'EPIC_001_COR' in n
        for n in starter_names
    )

    # 3. --upgrade over an existing install must also never copy examples/
    upgrade_res = installer.upgrade(dest_starter, refresh_guide=True)
    assert upgrade_res['target'] == (dest_starter / 'cns').resolve()
    after_upgrade_names = [str(p.relative_to(dest_starter)) for p in dest_starter.rglob('*')]
    assert not any(
        'examples' in Path(n).parts or 'showcase-demo' in n or 'EPIC_016_OBS' in n or 'EPIC_001_COR' in n
        for n in after_upgrade_names
    )


def test_showcase_demo_has_zero_stale_evidence_and_zero_parse_errors():
    """The bundled Meridian showcase demo must stay 100% clean under stale --strict and snapshot parsing."""
    demo_root = ROOT / 'examples' / 'showcase-demo'
    assert demo_root.is_dir()
    result = subprocess.run(
        [sys.executable, str(ROOT / 'framework/epic.py'), 'stale', '--strict', '--repo', str(demo_root)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr

    framework_dir = str(ROOT / 'framework')
    if framework_dir not in sys.path:
        sys.path.insert(0, framework_dir)
    import streams

    snap = streams.collect_repo_snapshot(
        demo_root,
        config_path=demo_root / 'eos' / 'cns_repo_config.yaml',
    )
    assert snap['audit']['parse_errors'] == []
    assert snap['audit']['stale_evidence'] == []
    counts = snap['meta']['counts']
    assert counts['streams'] == 5  # built-in #1 Inbox + 4 configured showcase streams
    assert counts['epics'] == 16
    assert 140 <= counts['cards'] <= 165
    assert counts['decisions'] >= 30
    assert counts['knowledge_nodes'] >= 350

