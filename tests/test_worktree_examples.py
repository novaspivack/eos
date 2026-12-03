"""Real local Git fixtures for the optional, non-destructive worktree example.

No network, source project checkout, credential, or publication operation is used.
"""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'examples/worktrees/worktree_example.py'


class IsolatedEnvironment(dict):
    def __repr__(self):
        return '<isolated Git test environment>'


@pytest.fixture
def sandbox(tmp_path):
    global_config = tmp_path / 'empty-gitconfig'
    global_config.write_text('')
    hooks = tmp_path / 'disabled-hooks'
    hooks.mkdir()
    env = IsolatedEnvironment({**{k: v for k, v in os.environ.items() if not k.startswith('GIT_')},
           'GIT_CONFIG_GLOBAL': str(global_config),
           'GIT_CONFIG_NOSYSTEM': '1',
           'GIT_TERMINAL_PROMPT': '0',
           'GIT_CONFIG_COUNT': '3',
           'GIT_CONFIG_KEY_0': 'core.hooksPath', 'GIT_CONFIG_VALUE_0': str(hooks),
           'GIT_CONFIG_KEY_1': 'commit.gpgSign', 'GIT_CONFIG_VALUE_1': 'false',
           'GIT_CONFIG_KEY_2': 'tag.gpgSign', 'GIT_CONFIG_VALUE_2': 'false'})
    # Do not let a caller's Git plumbing redirect this synthetic repository.
    for key in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_COMMON_DIR',
                'GIT_OBJECT_DIRECTORY', 'GIT_ALTERNATE_OBJECT_DIRECTORIES'):
        env.pop(key, None)
    return tmp_path, env


def git(where, *args, env):
    result = subprocess.run(['git', '-C', str(where), *args], env=env,
                            capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def invoke(env, *args, code=0):
    result = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], env=env,
                            capture_output=True, text=True, timeout=20)
    assert result.returncode == code, (result.returncode, result.stdout, result.stderr)
    if code == 2:
        error = json.loads(result.stderr)
        assert isinstance(error, dict) and error
        return error
    return json.loads(result.stdout)


@pytest.fixture
def repo(sandbox):
    root, env = sandbox
    path = root / 'repository with spaces'
    path.mkdir()
    git(path, 'init', '-q', '-b', 'main', env=env)
    git(path, 'config', 'user.name', 'Example Tester', env=env)
    git(path, 'config', 'user.email', 'tester@example.invalid', env=env)
    (path / 'base.txt').write_text('original committed content\n')
    (path / '.gitignore').write_text('ignored-cache/\n')
    (path / '_eos').mkdir()
    (path / '_eos/STATE.md').write_text('Synthetic authority; tool must not edit.\n')
    git(path, 'add', '.', env=env)
    git(path, 'commit', '-q', '-m', 'Synthetic base', env=env)
    return path, env, git(path, 'rev-parse', 'HEAD', env=env)


def create_args(repo, destination, *, branch='agent/example', apply=False, expected=None):
    path, _, base = repo
    args = ['create', '--repo', path, '--path', destination, '--branch', branch,
            '--base', 'main', '--agent', 'example-agent']
    if apply:
        args += ['--apply']
        if expected is not None:
            args += ['--expected-base', expected]
    return args


def create(repo, destination, branch='agent/example'):
    _, env, base = repo
    result = invoke(env, *create_args(repo, destination, branch=branch,
                                    apply=True, expected=base))
    assert destination.is_dir()
    return result


def inspection(env, repo_path, destination, *, command='inspect', target=None, code=0):
    args = [command, '--repo', repo_path, '--path', destination, '--agent', 'example-agent']
    if target:
        args += ['--integration-ref', target]
    return invoke(env, *args, code=code)


def test_preview_does_not_write_or_create_branch(repo, tmp_path):
    path, env, _ = repo
    destination = tmp_path / 'planned checkout'
    before = git(path, 'show-ref', env=env)
    registered = git(path, 'worktree', 'list', '--porcelain', env=env)
    result = invoke(env, *create_args(repo, destination))
    assert result['status'] == 'planned'
    assert not destination.exists()
    assert git(path, 'show-ref', env=env) == before
    assert git(path, 'worktree', 'list', '--porcelain', env=env) == registered


def test_apply_requires_pin_and_rejects_base_that_changed_since_preview(repo, tmp_path):
    path, env, base = repo
    destination = tmp_path / 'race checkout'
    invoke(env, *create_args(repo, destination, apply=True), code=2)
    (path / 'base.txt').write_text('next committed content\n')
    git(path, 'commit', '-qam', 'Synthetic base advanced', env=env)
    invoke(env, *create_args(repo, destination, apply=True, expected=base), code=2)
    assert not destination.exists()
    assert 'refs/heads/agent/example' not in git(path, 'show-ref', env=env)


def test_create_uses_exact_committed_base_and_preserves_original_dirty_checkout(repo, tmp_path):
    path, env, base = repo
    (path / 'base.txt').write_text('uncommitted original change\n')
    (path / 'private-untracked.txt').write_text('synthetic untracked work\n')
    before = git(path, 'status', '--porcelain=v1', '--untracked-files=all', env=env)
    authority = (path / '_eos/STATE.md').read_bytes()
    destination = tmp_path / 'separate checkout'
    create(repo, destination)
    assert git(destination, 'rev-parse', 'HEAD', env=env) == base
    assert git(path, 'symbolic-ref', '--short', 'HEAD', env=env) == 'main'
    assert git(path, 'status', '--porcelain=v1', '--untracked-files=all', env=env) == before
    assert (path / '_eos/STATE.md').read_bytes() == authority
    assert (destination / 'base.txt').read_text() == 'original committed content\n'
    assert not (destination / 'private-untracked.txt').exists()


def test_repeated_matching_creation_is_a_noop_even_after_agent_commit(repo, tmp_path):
    path, env, base = repo
    destination = tmp_path / 'repeat checkout'
    create(repo, destination)
    (destination / 'agent.txt').write_text('agent work\n')
    git(destination, 'add', 'agent.txt', env=env)
    git(destination, 'commit', '-q', '-m', 'Synthetic agent work', env=env)
    head = git(destination, 'rev-parse', 'HEAD', env=env)
    refs = git(path, 'show-ref', env=env)
    authority = (destination / '_eos/STATE.md').read_bytes()
    again = create(repo, destination)
    assert again['status'] == 'exists_matching'
    assert git(destination, 'rev-parse', 'HEAD', env=env) == head
    assert git(path, 'show-ref', env=env) == refs
    assert (destination / '_eos/STATE.md').read_bytes() == authority


def test_existing_directory_and_branch_are_never_overwritten(repo, tmp_path):
    path, env, base = repo
    destination = tmp_path / 'occupied'
    destination.mkdir()
    (destination / 'keep.txt').write_text('keep exactly\n')
    invoke(env, *create_args(repo, destination, apply=True, expected=base), code=2)
    assert (destination / 'keep.txt').read_text() == 'keep exactly\n'
    git(path, 'branch', 'agent/existing', env=env)
    other = tmp_path / 'other'
    invoke(env, *create_args(repo, other, branch='agent/existing', apply=True, expected=base), code=2)
    assert not other.exists()


def test_matching_path_from_another_repository_is_rejected(repo, tmp_path):
    path, env, base = repo
    other = tmp_path / 'other repository'
    other.mkdir()
    git(other, 'init', '-q', '-b', 'agent/example', env=env)
    (other / 'keep.txt').write_text('another repository\n')
    invoke(env, *create_args(repo, other, apply=True, expected=base), code=2)
    assert (other / 'keep.txt').read_text() == 'another repository\n'
    assert git(other, 'symbolic-ref', '--short', 'HEAD', env=env) == 'agent/example'


@pytest.mark.parametrize('kind', ['final-symlink', 'inside-checkout', 'parent-of-checkout'])
def test_unsafe_destinations_are_rejected_without_mutation(repo, tmp_path, kind):
    path, env, base = repo
    if kind == 'final-symlink':
        target = tmp_path / 'actual location'; target.mkdir()
        destination = tmp_path / 'linked'; destination.symlink_to(target, target_is_directory=True)
    elif kind == 'inside-checkout':
        destination = path / 'nested-checkout'
    else:
        destination = path.parent
    before = git(path, 'show-ref', env=env)
    invoke(env, *create_args(repo, destination, apply=True, expected=base), code=2)
    assert git(path, 'show-ref', env=env) == before
    assert git(path, 'rev-parse', 'HEAD', env=env) == base


def test_invalid_branch_and_missing_base_fail_as_json(repo, tmp_path):
    path, env, base = repo
    destination = tmp_path / 'invalid'
    invoke(env, *create_args(repo, destination, branch='../bad', apply=True, expected=base), code=2)
    args = create_args(repo, destination)
    args[args.index('--base') + 1] = 'missing-ref'
    invoke(env, *args, code=2)
    assert not destination.exists()


def test_linked_checkout_lists_same_repository_identity(repo, tmp_path):
    path, env, base = repo
    destination = tmp_path / 'linked checkout'
    create(repo, destination)
    main = inspection(env, path, path)
    linked = inspection(env, path, destination)
    assert linked['head'] == base
    assert linked['branch'] in ('agent/example', 'refs/heads/agent/example')
    assert linked['common_dir'] == main['common_dir']
    assert linked['agent'] == 'example-agent'
    listed = invoke(env, 'list', '--repo', destination)
    paths = {str(Path(row['path']).resolve()) for row in listed['worktrees']}
    assert str(path.resolve()) in paths and str(destination.resolve()) in paths
    assert all({'path', 'head', 'branch', 'detached', 'bare'} <= row.keys() for row in listed['worktrees'])


def test_status_preserves_rename_and_unusual_paths_and_reports_ignored_files(repo, tmp_path):
    path, env, _ = repo
    destination = tmp_path / 'status checkout'
    create(repo, destination)
    renamed = 'renamed\tfile\nwith unicode λ.txt'
    git(destination, 'mv', 'base.txt', renamed, env=env)
    untracked = 'untracked\nfile.txt'
    (destination / untracked).write_text('new work\n')
    (destination / 'ignored-cache').mkdir()
    (destination / 'ignored-cache/keep.dat').write_text('ignored but valuable\n')
    result = inspection(env, path, destination)
    assert isinstance(result['changes'], list)
    rename = next(row for row in result['changes'] if row['path'] == renamed)
    assert rename['original_path'] == 'base.txt'
    assert 'R' in rename['status']
    assert any(row['path'] == untracked for row in result['changes'])
    assert any(row['path'].startswith('ignored-cache') for row in result['changes'])
    assert not result['git_check_passed']
    checked = inspection(env, path, destination, command='check', target='refs/heads/main', code=1)
    assert not checked['git_check_passed']


def test_check_requires_explicit_integration_target_and_never_changes_authority(repo, tmp_path):
    path, env, _ = repo
    destination = tmp_path / 'target checkout'
    create(repo, destination)
    before = (path / '_eos/STATE.md').read_bytes()
    inspection(env, path, destination, command='check', code=2)
    result = inspection(env, path, destination, command='check', target='refs/heads/main')
    assert result['git_check_passed']
    assert result['integration']['head_contained']
    assert result['integration']['commits_ahead'] == 0
    assert result['integration']['commits_behind'] == 0
    assert (path / '_eos/STATE.md').read_bytes() == before
    assert (destination / '_eos/STATE.md').read_bytes() == before
    assert not result.get('upstream')


def test_unintegrated_commit_fails_then_contained_commit_passes(repo, tmp_path):
    path, env, _ = repo
    destination = tmp_path / 'integration checkout'
    create(repo, destination)
    (destination / 'agent.txt').write_text('finished local change\n')
    git(destination, 'add', 'agent.txt', env=env)
    git(destination, 'commit', '-q', '-m', 'Synthetic new commit', env=env)
    result = inspection(env, path, destination, command='check', target='refs/heads/main', code=1)
    assert not result['git_check_passed']
    assert not result['integration']['head_contained']
    assert result['integration']['commits_ahead'] == 1
    commit = git(destination, 'rev-parse', 'HEAD', env=env)
    git(path, 'update-ref', 'refs/heads/accepted', commit, env=env)
    accepted = inspection(env, path, destination, command='check', target='refs/heads/accepted')
    assert accepted['git_check_passed'] and accepted['integration']['head_contained']
    assert accepted['integration']['commit'] == commit


def test_active_git_operation_is_reported_and_blocks_check(repo, tmp_path):
    path, env, base = repo
    destination = tmp_path / 'operation checkout'
    create(repo, destination)
    marker = Path(git(destination, 'rev-parse', '--git-path', 'CHERRY_PICK_HEAD', env=env))
    if not marker.is_absolute():
        marker = destination / marker
    marker.write_text(base + '\n')
    result = inspection(env, path, destination, command='check', target='refs/heads/main', code=1)
    assert result['active_operations']
    assert any('cherry' in op.lower() for op in result['active_operations'])
    assert not result['git_check_passed']
    assert marker.read_text() == base + '\n'


def test_detached_checkout_is_inspected_without_reattaching(repo, tmp_path):
    path, env, base = repo
    destination = tmp_path / 'detached checkout'
    git(path, 'worktree', 'add', '-q', '--detach', str(destination), base, env=env)
    result = inspection(env, path, destination)
    assert result['head'] == base and not result['branch']
    listed = invoke(env, 'list', '--repo', path)
    row = next(row for row in listed['worktrees'] if Path(row['path']).resolve() == destination.resolve())
    assert row['detached']


def test_bare_and_unborn_repositories_report_gracefully(sandbox):
    root, env = sandbox
    bare = root / 'bare.git'; bare.mkdir()
    git(bare, 'init', '-q', '--bare', '-b', 'main', env=env)
    result = invoke(env, 'list', '--repo', bare)
    assert any(row['bare'] for row in result['worktrees'])
    inspection(env, bare, bare, code=2)
    unborn = root / 'unborn'; unborn.mkdir()
    git(unborn, 'init', '-q', '-b', 'main', env=env)
    inspection(env, unborn, unborn, code=2)


def test_parent_alias_is_resolved_before_containment_checks(repo, tmp_path):
    path, env, base = repo
    actual = tmp_path / 'actual parent'; actual.mkdir()
    alias = tmp_path / 'parent alias'; alias.symlink_to(actual, target_is_directory=True)
    destination = alias / 'checkout'
    result = create(repo, destination)
    assert Path(result['path']) == (actual / 'checkout').resolve()
    assert git(actual / 'checkout', 'rev-parse', 'HEAD', env=env) == base
    into_repo = tmp_path / 'source alias'; into_repo.symlink_to(path, target_is_directory=True)
    invoke(env, *create_args(repo, into_repo / 'unsafe', branch='agent/unsafe',
                            apply=True, expected=base), code=2)
    assert not (path / 'unsafe').exists()


def test_clean_checkout_can_be_behind_an_explicit_containing_target(repo, tmp_path):
    path, env, _ = repo
    destination = tmp_path / 'behind checkout'
    create(repo, destination)
    (path / 'accepted.txt').write_text('later integration change\n')
    git(path, 'add', 'accepted.txt', env=env)
    git(path, 'commit', '-q', '-m', 'Synthetic integration advances', env=env)
    result = inspection(env, path, destination, command='check', target='refs/heads/main')
    assert result['git_check_passed']
    assert result['integration']['head_contained']
    assert result['integration']['commits_ahead'] == 0
    assert result['integration']['commits_behind'] == 1


def test_dirty_submodule_is_reported_and_blocks_check(repo, tmp_path):
    path, env, _ = repo
    destination = tmp_path / 'submodule checkout'
    create(repo, destination)
    local_source = tmp_path / 'local module source'
    local_source.mkdir()
    git(local_source, 'init', '-q', '-b', 'main', env=env)
    git(local_source, 'config', 'user.name', 'Example Tester', env=env)
    git(local_source, 'config', 'user.email', 'tester@example.invalid', env=env)
    (local_source / 'module.txt').write_text('module base\n')
    git(local_source, 'add', '.', env=env)
    git(local_source, 'commit', '-q', '-m', 'Synthetic module base', env=env)
    git(destination, '-c', 'protocol.file.allow=always', 'submodule', 'add', '-q',
        str(local_source), 'module', env=env)
    git(destination, 'commit', '-q', '-m', 'Synthetic module registration', env=env)
    new_head = git(destination, 'rev-parse', 'HEAD', env=env)
    git(path, 'update-ref', 'refs/heads/module-accepted', new_head, env=env)
    (destination / 'module/module.txt').write_text('uncommitted module edit\n')
    result = inspection(env, path, destination, command='check',
                        target='refs/heads/module-accepted', code=1)
    row = next(row for row in result['changes'] if row['path'] == 'module')
    assert row['submodule'].startswith('S')
    assert not result['git_check_passed']
    assert (destination / 'module/module.txt').read_text() == 'uncommitted module edit\n'


def init_distinct_repository(path, env, content):
    """Commit distinct content so sibling repositories cannot share an accidental tip."""
    path.mkdir()
    git(path, 'init', '-q', '-b', 'main', env=env)
    git(path, 'config', 'user.name', 'Example Tester', env=env)
    git(path, 'config', 'user.email', 'tester@example.invalid', env=env)
    (path / 'identity.txt').write_text(content)
    git(path, 'add', 'identity.txt', env=env)
    git(path, 'commit', '-q', '-m', 'Synthetic identity', env=env)
    return git(path, 'rev-parse', 'HEAD', env=env)


def test_newline_directory_suffix_never_selects_a_different_sibling_repository(sandbox):
    root, env = sandbox
    wrong = root / 'source'
    requested = root / 'source\n'
    wrong_head = init_distinct_repository(wrong, env, 'wrong sibling\n')
    requested_head = init_distinct_repository(requested, env, 'requested repository\n')
    assert requested_head != wrong_head
    wrong_refs = git(wrong, 'show-ref', env=env)
    wrong_trees = git(wrong, 'worktree', 'list', '--porcelain', env=env)
    requested_inspection = inspection(env, requested, requested)
    assert requested_inspection['head'] == requested_head
    assert requested_inspection['path'] == str(requested.resolve())
    assert requested_inspection['root'] == str(requested.resolve())
    assert requested_inspection['common_dir'] == str((requested / '.git').resolve())
    listed = invoke(env, 'list', '--repo', requested)
    assert listed['root'] == str(requested.resolve())
    assert any(row['path'] == str(requested.resolve()) and row['head'] == requested_head
               for row in listed['worktrees'])
    destination = root / 'agent checkout\n'
    result = create((requested, env, requested_head), destination)
    assert result['status'] == 'created'
    assert result['head'] == requested_head
    assert result['root'] == str(requested.resolve())
    assert (destination / 'identity.txt').read_text() == 'requested repository\n'
    linked = inspection(env, requested, destination)
    assert linked['path'] == str(destination.resolve())
    assert linked['head'] == requested_head
    assert linked['common_dir'] == requested_inspection['common_dir']
    assert git(wrong, 'rev-parse', 'HEAD', env=env) == wrong_head
    assert git(wrong, 'show-ref', env=env) == wrong_refs
    assert git(wrong, 'worktree', 'list', '--porcelain', env=env) == wrong_trees
    assert git(requested, 'symbolic-ref', '--short', 'HEAD', env=env) == 'main'


def test_git_environment_repository_overrides_cannot_redirect_explicit_repository(sandbox):
    root, env = sandbox
    requested = root / 'requested'
    decoy = root / 'decoy'
    requested_head = init_distinct_repository(requested, env, 'requested content\n')
    decoy_head = init_distinct_repository(decoy, env, 'decoy content\n')
    decoy_refs = git(decoy, 'show-ref', env=env)
    poisoned = IsolatedEnvironment(env)
    poisoned.update(GIT_DIR=str(decoy / '.git'), GIT_WORK_TREE=str(decoy),
                    GIT_COMMON_DIR=str(decoy / '.git'),
                    GIT_INDEX_FILE=str(decoy / '.git/index'),
                    GIT_OBJECT_DIRECTORY=str(decoy / '.git/objects'),
                    GIT_ALTERNATE_OBJECT_DIRECTORIES=str(decoy / '.git/objects'))
    listed = invoke(poisoned, 'list', '--repo', requested)
    assert listed['root'] == str(requested.resolve())
    assert listed['common_dir'] == str((requested / '.git').resolve())
    destination = root / 'override-proof checkout'
    result = invoke(poisoned, *create_args((requested, env, requested_head), destination,
                                         apply=True, expected=requested_head))
    assert result['status'] == 'created' and result['head'] == requested_head
    assert (destination / 'identity.txt').read_text() == 'requested content\n'
    assert git(decoy, 'show-ref', env=env) == decoy_refs
    assert git(decoy, 'rev-parse', 'HEAD', env=env) == decoy_head
