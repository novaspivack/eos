#!/usr/bin/env python3
"""Install or safely upgrade a standalone EOS framework copy.

Fresh install (default) refuses to overwrite any existing file.
``--upgrade`` updates EOS framework code, templates, and site assets atomically
while strictly preserving project-owned config (``eos_repo_config.yaml``,
``eos_local_streams.yaml``, ``ENV_PREFIX``), custom footers, and ``AGENTS.md``.
"""
import argparse
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]

PRESERVED_ON_UPGRADE = frozenset({
    "eos_repo_config.yaml",
    "eos_local_streams.yaml",
    "ENV_PREFIX",
})


def _atomic_copy_bytes(dest: Path, data: bytes) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_raw = tempfile.mkstemp(prefix=".eos-install.", suffix=".tmp", dir=str(dest.parent))
    tmp = Path(tmp_raw)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        os.replace(tmp, dest)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def install_starter_epic(destination):
    """Scaffold a lightweight 4-card onboarding epic (``specs/EPIC_000_EOS``) and ``specs/EOS_HOME.md``."""
    destination = Path(destination).expanduser().resolve()
    specs_dir = destination / 'specs'
    starter_dir = specs_dir / 'EPIC_000_EOS'
    if starter_dir.exists() or starter_dir.is_symlink():
        raise FileExistsError(f'Refusing to overwrite existing starter epic {starter_dir}.')

    framework_dir = str(ROOT / 'framework')
    if framework_dir not in sys.path:
        sys.path.insert(0, framework_dir)
    import epic as epic_mod

    specs_dir.mkdir(parents=True, exist_ok=True)
    epic_mod.init_epic(
        starter_dir,
        'EPIC_000_EOS',
        'EOS Setup & Onboarding',
        light=False,
        scope='Four lightweight setup cards to configure EOS, wire agent rules, launch the dashboard, and start your first epic.',
    )
    ep = epic_mod.load_epic(starter_dir)
    epic_mod.new_card(
        ep,
        'S1-01',
        'Configure eos/eos_repo_config.yaml',
        'S1',
        depends_on=[],
        decisions=[],
        spec=[],
        evidence=['eos/eos_repo_config.yaml'],
        scope='Set repo_id, approval_authority, push_policy, and optional streams (plus gitignored eos/eos_local_streams.yaml for private streams).',
        status='todo',
        tags=['eos', 'onboarding', 'setup'],
    )
    epic_mod.set_card_priority(ep, 'S1-01', 1, note='Start here')
    epic_mod.new_card(
        ep,
        'S1-02',
        'Wire eos/EOS_AGENT_RULES.md into project agent instructions',
        'S1',
        depends_on=['S1-01'],
        decisions=[],
        spec=[],
        evidence=['eos/EOS_AGENT_RULES.md', 'AGENTS.eos.example.md'],
        scope='Localize Section 1 placeholders into AGENTS.md, CLAUDE.md, or .cursor/rules/eos.mdc so agents rehydrate from EOS files instead of chat memory.',
        status='todo',
        tags=['eos', 'onboarding', 'rules'],
    )
    epic_mod.set_card_priority(ep, 'S1-02', 2, note='Second step')
    epic_mod.new_card(
        ep,
        'S2-01',
        'Launch the local EOS Dashboard & optional chat model settings',
        'S2',
        depends_on=['S1-02'],
        decisions=[],
        spec=[],
        evidence=['eos/epic.py'],
        scope='Run `python eos/epic.py site serve --writable --port 8765`, inspect Kanban/DAG/Knowledge Graph, and optionally pick a local (Ollama/LM Studio) or cloud (OpenRouter/OpenAI/Anthropic/Gemini) chat model in Settings.',
        status='todo',
        tags=['eos', 'onboarding', 'dashboard'],
    )
    epic_mod.new_card(
        ep,
        'S2-02',
        'Initialize your first project epic & close onboarding',
        'S2',
        depends_on=['S2-01'],
        decisions=[],
        spec=[],
        evidence=['specs/EOS_HOME.md'],
        scope='Create specs/EPIC_001_<XXX> via `eos/epic.py init`, link it in specs/EOS_HOME.md, and run `eos/epic.py checkpoint`.',
        status='todo',
        tags=['eos', 'onboarding'],
    )
    epic_mod.render_epic(ep)

    home_path = specs_dir / 'EOS_HOME.md'
    if not home_path.exists():
        home_path.write_text(
            '# EOS Home\n\n'
            'Short entrypoint for humans and AI agents. Rehydrate from here and the active epic\'s `_eos/STATE.md`.\n\n'
            '## Active Epic\n\n'
            '- **Epic:** `specs/EPIC_000_EOS` — EOS Setup & Onboarding\n'
            '- **Next authorized action:** Complete `S1-01` → `S2-02`, then create your first real project epic.\n'
            '- **Dashboard:** `python eos/epic.py site serve --writable --port 8765`\n'
            '- **Gitignore reminder:** Keep `.eos-site/`, `.eos-chat/`, and `eos/eos_local_streams.yaml` in `.gitignore`.\n',
            encoding='utf-8',
        )
    return starter_dir


def install(destination, *, with_starter: bool = False):
    destination = Path(destination).expanduser().resolve()
    target = destination / 'eos'
    guide = destination / 'AGENTS.eos.example.md'
    for p in (target, guide):
        if p.exists() or p.is_symlink():
            raise FileExistsError(f'Refusing to overwrite {p}; inspect and merge deliberately.')
    if with_starter:
        starter_dir = destination / 'specs' / 'EPIC_000_EOS'
        if starter_dir.exists() or starter_dir.is_symlink():
            raise FileExistsError(f'Refusing to overwrite {starter_dir}; inspect before installing starter epic.')
    destination.mkdir(parents=True, exist_ok=True)
    target.mkdir()  # exclusive ownership: fails if another installer created it
    for source in sorted((ROOT / 'framework').rglob('*')):
        if '__pycache__' in source.parts or source.is_symlink():
            continue
        relative = source.relative_to(ROOT / 'framework')
        dest = target / relative
        if source.is_dir():
            dest.mkdir(exist_ok=True)
        elif source.is_file():
            with dest.open('xb') as output:
                output.write(source.read_bytes())
    config = target / 'eos_repo_config.yaml'
    config.write_text(config.read_text().replace('tool_path: framework/epic.py', 'tool_path: eos/epic.py'))
    rules_dest = target / 'EOS_AGENT_RULES.md'
    with rules_dest.open('xb') as output:
        output.write((ROOT / 'instructions/EOS_AGENT_RULES.md').read_bytes())
    disc_src = ROOT / 'instructions/EPIC_DEVELOPMENT_DISCIPLINE.md'
    if disc_src.is_file():
        with (target / 'EPIC_DEVELOPMENT_DISCIPLINE.md').open('xb') as output:
            output.write(disc_src.read_bytes())
    with guide.open('xb') as output:
        output.write((ROOT / 'instructions/AGENTS.example.md').read_bytes().replace(b'framework/', b'eos/'))
    if with_starter:
        install_starter_epic(destination)
    return target


def upgrade(destination, *, refresh_guide: bool = False, include_discipline: bool = True):
    """Upgrade an existing ``<destination>/eos`` copy without touching project config or AGENTS.md."""
    destination = Path(destination).expanduser().resolve()
    target = destination / 'eos'
    if not target.is_dir() or target.is_symlink():
        raise FileNotFoundError(f'Cannot upgrade: {target} does not exist. Run without --upgrade for a fresh install.')

    updated: list[str] = []
    preserved: list[str] = []

    for source in sorted((ROOT / 'framework').rglob('*')):
        if '__pycache__' in source.parts or source.is_symlink():
            continue
        relative = source.relative_to(ROOT / 'framework')
        rel_posix = relative.as_posix()
        dest = target / relative
        if source.is_dir():
            dest.mkdir(parents=True, exist_ok=True)
            continue
        if rel_posix in PRESERVED_ON_UPGRADE and dest.exists():
            preserved.append(rel_posix)
            continue
        # Preserve custom footers; only seed missing footers or update portable.md if unchanged?
        # Keep existing project footers intact when present unless it's not there yet.
        if relative.parts and relative.parts[0] == 'footers' and dest.exists():
            preserved.append(rel_posix)
            continue
        data = source.read_bytes()
        if dest.exists() and dest.read_bytes() == data:
            continue
        _atomic_copy_bytes(dest, data)
        updated.append(rel_posix)

    rules_src = ROOT / 'instructions/EOS_AGENT_RULES.md'
    if rules_src.is_file():
        rules_dest = target / 'EOS_AGENT_RULES.md'
        rules_data = rules_src.read_bytes()
        if not rules_dest.exists() or rules_dest.read_bytes() != rules_data:
            _atomic_copy_bytes(rules_dest, rules_data)
            updated.append('EOS_AGENT_RULES.md')

    # Install/update optional passive EPIC_DEVELOPMENT_DISCIPLINE.md by default on --upgrade
    # (0 always-on context cost; explicit precedence header ensures repo/global rules always win).
    disc_src = ROOT / 'instructions/EPIC_DEVELOPMENT_DISCIPLINE.md'
    disc_dest = target / 'EPIC_DEVELOPMENT_DISCIPLINE.md'
    if disc_src.is_file() and include_discipline:
        disc_data = disc_src.read_bytes()
        if not disc_dest.exists() or disc_dest.read_bytes() != disc_data:
            _atomic_copy_bytes(disc_dest, disc_data)
            updated.append('EPIC_DEVELOPMENT_DISCIPLINE.md')

    for rel_preserved in sorted(PRESERVED_ON_UPGRADE):
        if (target / rel_preserved).exists() and rel_preserved not in preserved:
            preserved.append(rel_preserved)

    if refresh_guide:
        guide = destination / 'AGENTS.eos.example.md'
        guide_data = (ROOT / 'instructions/AGENTS.example.md').read_bytes().replace(b'framework/', b'eos/')
        _atomic_copy_bytes(guide, guide_data)
        updated.append('AGENTS.eos.example.md')

    return {'target': target, 'updated': updated, 'preserved': preserved}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--destination', type=Path, required=True)
    p.add_argument('--with-starter', action='store_true', help='on fresh install, also scaffold a 4-card onboarding epic at specs/EPIC_000_EOS and specs/EOS_HOME.md')
    p.add_argument('--upgrade', action='store_true', help='atomically upgrade existing <destination>/eos while preserving project config and AGENTS.md')
    p.add_argument('--refresh-guide', action='store_true', help='with --upgrade, also update AGENTS.eos.example.md (never touches AGENTS.md)')
    p.add_argument('--with-discipline', action='store_true', help='deprecated no-op (EPIC_DEVELOPMENT_DISCIPLINE.md is now installed/updated by default on --upgrade)')
    p.add_argument('--skip-discipline', action='store_true', help='with --upgrade, do not install or update eos/EPIC_DEVELOPMENT_DISCIPLINE.md')
    args = p.parse_args()
    try:
        if args.upgrade:
            res = upgrade(args.destination, refresh_guide=args.refresh_guide, include_discipline=not args.skip_discipline)
            print(
                f"Upgraded {res['target']}: {len(res['updated'])} updated, "
                f"{len(res['preserved'])} project files preserved ({', '.join(res['preserved']) or 'none'})."
            )
        else:
            result = install(args.destination, with_starter=args.with_starter)
            extra = ' and starter onboarding epic specs/EPIC_000_EOS' if args.with_starter else ''
            print(f'Installed {result}{extra}; review AGENTS.eos.example.md and eos/EOS_AGENT_RULES.md to wire into project instructions.')
            dest_resolved = Path(args.destination).expanduser().resolve()
            if not any((p / '.git').exists() for p in (dest_resolved, *dest_resolved.parents)):
                print('WARNING: Target directory is not inside a Git repository. EOS requires Git—run `git init` before using EOS in production.')
    except (OSError, ValueError) as exc:
        p.exit(1, str(exc) + '\n')
