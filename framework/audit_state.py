#!/usr/bin/env python3
"""Deterministic scientific audit overlay. No verdict is inferred from workflow.

Reference hashes bind UTF-8 Markdown section bytes (including heading), ending
immediately before the next heading of equal/higher level. ATX headings outside
fenced code are supported; exact heading text excludes the # prefix/closing #.
CLI: audit_state.py {validate,render,lookup} --epic PATH [--query TEXT]
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any
import yaml

class UniqueKeyLoader(yaml.SafeLoader):
    """Reject duplicate keys rather than silently changing scientific disposition."""


def _unique_mapping(loader, node, deep=False):
    loader.flatten_mapping(node)
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            duplicate = key in result
        except TypeError as exc:
            raise yaml.constructor.ConstructorError(None, None, 'unhashable mapping key', key_node.start_mark) from exc
        if duplicate:
            raise yaml.constructor.ConstructorError(None, None, f'duplicate mapping key: {key!r}', key_node.start_mark)
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


UniqueKeyLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _unique_mapping)

VERDICTS = {'established', 'refuted', 'conditional', 'open', 'superseded'}
RESOLUTIONS = {'answered', 'partial', 'open'}
CAUTION = ('Scientific verdicts are separate from card status/change_status. '
           'Done/deferred is not scientific resolution. NEEDS_REVIEW bindings '
           'are stale or invalid: do not reuse their last verdict as current. '
           'Conditional results retain their stated hypotheses; consult source sections. '
           'Claim edges are review prerequisites, not proof implications or automatic refutation propagation.')
BRIEF_LIMIT = 12


def _root(epic: Any) -> Path:
    return Path(epic if isinstance(epic, (str, Path)) else epic.root).resolve()


def _meta(card: Any) -> dict:
    return card.meta if hasattr(card, 'meta') else card


def normalize(value: Any) -> str:
    """F₂₁, F_21, F_{21}, F21 share a searchable canonical form."""
    return ''.join(c for c in unicodedata.normalize('NFKC', str(value)).casefold()
                   if c.isalnum())


def extract_section(epic: Any, ref: dict) -> str:
    root = _root(epic)
    name, wanted = ref.get('path'), ref.get('heading')
    if not isinstance(name, str) or not name or '\\' in name or ':' in name:
        raise ValueError('reference path must be an epic-relative local path')
    relative = Path(name)
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError('reference path escapes epic or is absolute')
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError('reference symlink escapes epic')
    if not isinstance(wanted, str) or not wanted:
        raise ValueError('reference heading must be nonempty exact heading text')
    # newline="" preserves CRLF as part of the bound section, not platform-dependent IO.
    with path.open(encoding='utf-8', newline='') as handle:
        text = handle.read()
    headings = []
    fence = None
    offset = 0
    for line in text.splitlines(keepends=True):
        fm = re.match(r'^ {0,3}(`{3,}|~{3,})', line)
        if fm:
            marker = fm.group(1)
            if fence is None:
                fence = (marker[0], len(marker))
            elif marker[0] == fence[0] and len(marker) >= fence[1] and not line[fm.end():].strip():
                fence = None
        elif fence is None:
            match = re.match(r'^ {0,3}(#{1,6})[ \t]+(.+?)[ \t]*(?:\r?\n)?$', line)
            if match:
                title = re.sub(r'[ \t]+#+[ \t]*$', '', match.group(2))
                headings.append((offset, len(match.group(1)), title))
        offset += len(line)
    found = [i for i, row in enumerate(headings) if row[2] == wanted]
    if len(found) != 1:
        raise ValueError(f'heading {wanted!r} must occur exactly once (found {len(found)})')
    pos = found[0]
    start, level, _ = headings[pos]
    end = next((at for at, depth, _ in headings[pos + 1:] if depth <= level), len(text))
    return text[start:end]


def section_hash(epic: Any, ref: dict) -> str:
    return hashlib.sha256(extract_section(epic, ref).encode('utf-8')).hexdigest()


def _string_list(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(x, str) and x for x in value)


def _empty(cards: dict, errors: list[str]) -> tuple[dict, list[str]]:
    issues = [{'id': cid, 'title': _meta(card).get('title', ''),
               'workflow_status': _meta(card).get('status'),
               'change_status': _meta(card).get('change_status'), 'claims': [],
               'disposition': 'scientific disposition not summarized',
               'path': f'_eos/work/{cid}.md'}
              for cid, card in sorted(cards.items()) if _meta(card).get('issue') is True]
    return {'schema_version': 1, 'updated': '', 'caution': CAUTION, 'claims': [],
            'issues': issues, 'validation_errors': errors}, errors


def _resolve_audit_dir(root: Path) -> Path:
    from claim_store import layout
    return layout(root)


def _load(epic: Any, cards: dict) -> tuple[dict, list[str]]:
    root = _root(epic)
    path = _resolve_audit_dir(root) / 'claims.yaml'
    errors = []
    try:
        from claim_store import read_registry
        data = read_registry(root)
    except (OSError, UnicodeError, yaml.YAMLError, ValueError) as exc:
        return _empty(cards, [f'{path}: {exc}'])
    if not isinstance(data, dict):
        return _empty(cards, ['audit claims document must be a mapping'])
    if type(data.get('schema_version')) is not int or data['schema_version'] != 1:
        errors.append('audit schema_version must be 1')
    if not data.get('updated'):
        errors.append('audit updated is required')
    if not isinstance(data.get('claims'), list):
        return _empty(cards, errors + ['audit claims must be a list'])
    claims = {}
    for index, raw in enumerate(data['claims']):
        if not isinstance(raw, dict) or not isinstance(raw.get('id'), str) or not raw['id']:
            errors.append(f'claim[{index}] requires a nonempty string id')
            continue
        cid = raw['id']
        if cid in claims:
            errors.append(f'duplicate claim id {cid}')
            claims[cid]['problems'].append('duplicate claim id')
            continue
        claim = dict(raw)
        claim['problems'] = []
        claims[cid] = claim
        bad = claim['problems']
        for key in ('title', 'summary', 'reuse', 'remaining'):
            if not isinstance(raw.get(key), str) or not raw[key].strip():
                bad.append(f'{key} must be a nonempty string')
        for key in ('aliases', 'owners', 'papers', 'depends_on'):
            if not _string_list(raw.get(key)):
                bad.append(f'{key} must be a list of nonempty strings')
                claim[key] = []
        if not isinstance(raw.get('verdict'), str) or raw['verdict'] not in VERDICTS:
            bad.append('invalid scientific verdict')
        if not isinstance(raw.get('resolution'), str) or raw['resolution'] not in RESOLUTIONS:
            bad.append('invalid scientific resolution')
        for owner in claim['owners']:
            if owner not in cards:
                bad.append(f'unknown owner card {owner}')
        refs = raw.get('refs')
        if not isinstance(refs, list) or not refs:
            bad.append('refs must be a nonempty list')
            claim['refs'] = []
        else:
            claim['refs'] = []
            for ref in refs:
                if not isinstance(ref, dict):
                    bad.append('reference must be a mapping')
                    continue
                row = dict(ref)
                claim['refs'].append(row)
                try:
                    actual = section_hash(root, ref)
                    row['actual_sha256'] = actual
                    if not isinstance(ref.get('sha256'), str) or not re.fullmatch(r'[0-9a-f]{64}', ref['sha256']):
                        bad.append(f'invalid sha256: {ref.get("path")} / {ref.get("heading")}')
                    elif actual != ref['sha256']:
                        bad.append(f'stale reference: {ref.get("path")} / {ref.get("heading")}')
                except (ValueError, OSError, UnicodeError) as exc:
                    bad.append(f'invalid reference: {exc}')
    for cid, claim in claims.items():
        for dep in claim['depends_on']:
            if dep not in claims:
                claim['problems'].append(f'unknown claim dependency {dep}')
    # DFS records every node on a cycle, without recursive calls for large registries.
    for start in sorted(claims):
        stack = [(start, [start])]
        seen = set()
        while stack:
            node, chain = stack.pop()
            if node in seen:
                continue
            seen.add(node)
            for dep in claims[node]['depends_on']:
                if dep in chain:
                    cycle = chain[chain.index(dep):]
                    for member in cycle:
                        problem = 'dependency cycle: ' + ' -> '.join(cycle + [dep])
                        if problem not in claims[member]['problems']:
                            claims[member]['problems'].append(problem)
                elif dep in claims:
                    stack.append((dep, chain + [dep]))
    for cid, claim in claims.items():
        errors.extend(f'{cid}: {problem}' for problem in claim['problems'])
    # An invalid registry header cannot grant current status to its contents.
    header_invalid = any(not error.startswith(tuple(c + ':' for c in claims)) for error in errors) if claims else bool(errors)
    for claim in claims.values():
        claim['binding_status'] = 'NEEDS_REVIEW' if claim['problems'] or header_invalid else 'CURRENT'
        claim['current_verdict'] = claim.get('verdict') if claim['binding_status'] == 'CURRENT' else None
        claim['current_resolution'] = claim.get('resolution') if claim['binding_status'] == 'CURRENT' else None
    # Dependency staleness propagates as a warning, not a fabricated refutation.
    for claim in claims.values():
        todo = list(claim['depends_on']); reached = set()
        while todo:
            dep = todo.pop()
            if dep in reached or dep not in claims:
                continue
            reached.add(dep); todo.extend(claims[dep]['depends_on'])
        claim['dependency_warnings'] = [
            {'id': dep, 'binding_status': claims[dep]['binding_status'],
             'verdict': claims[dep]['current_verdict'], 'resolution': claims[dep].get('resolution')}
            for dep in sorted(reached)
            if claims[dep]['binding_status'] != 'CURRENT' or claims[dep]['current_verdict'] != 'established'
            or claims[dep].get('resolution') != 'answered']
    overlay = {'schema_version': 1, 'updated': str(data.get('updated', '')), 'caution': CAUTION,
               'claims': [claims[k] for k in sorted(claims)], 'issues': [], 'validation_errors': sorted(set(errors))}
    for cid, card in sorted(cards.items()):
        meta = _meta(card)
        if meta.get('issue') is True:
            owned = [c['id'] for c in overlay['claims'] if cid in c['owners']]
            overlay['issues'].append({'id': cid, 'title': meta.get('title', ''),
                'workflow_status': meta.get('status'), 'change_status': meta.get('change_status'),
                'claims': owned, 'disposition': 'curated claims' if owned else 'scientific disposition not summarized',
                'path': f'_eos/work/{cid}.md'})
    return overlay, overlay['validation_errors']


def validate(epic: Any, cards: dict) -> list[str]:
    return _load(epic, cards)[1]


def evaluate_epic(epic: Any, cards: dict | None = None) -> list[dict[str, Any]]:
    """Evaluate all audit claims for ``epic`` and return binding status + problems.

    Returns ``[]`` if the epic has no audit registry (``claims.yaml`` / ``AUTHORITY.json``).
    Raises ``ValueError`` if the registry exists but is malformed so callers record a parse error
    instead of silently ignoring broken audit state.
    """
    root = _root(epic)
    audit_dir = _resolve_audit_dir(root)
    if not ((audit_dir / 'claims.yaml').is_file() or (audit_dir / 'AUTHORITY.json').is_file()):
        return []
    if cards is None:
        import epic as eos  # local import avoids circular startup import
        ep = eos.load_epic(root)
        loaded_cards, _ = eos.load_cards(ep)
        cards = {cid: c for cid, c in loaded_cards.items() if not c.error}
    overlay, errors = _load(root, cards)
    claims = overlay.get('claims') or []
    if not claims and errors:
        raise ValueError('; '.join(errors))
    evaluated: list[dict[str, Any]] = []
    for raw_claim in claims:
        row = dict(raw_claim)
        problems = list(row.get('problems') or [])
        if row.get('binding_status') == 'NEEDS_REVIEW' and not problems and errors:
            problems = list(errors)
        row['binding_problems'] = problems
        evaluated.append(row)
    return evaluated


def lookup(epic: Any, cards: dict, query: str = '', card: str | None = None,
           paper: str | None = None, verdict: str | None = None) -> dict:
    overlay, _ = _load(epic, cards)
    needle = normalize(query)
    related = {c['id'] for c in _relevant(overlay, card, cards)} if card in cards else set()
    overlay['claims'] = [c for c in overlay['claims'] if
        (not needle or any(needle in normalize(c.get(k, '')) for k in ('id', 'title', 'summary'))
         or any(needle in normalize(a) for a in c['aliases']))
        and (card is None or c['id'] in related)
        and (paper is None or paper in c['papers'])
        and (verdict is None or c['current_verdict'] == verdict or
             verdict == 'NEEDS_REVIEW' and c['binding_status'] == verdict)]
    selected = {c['id'] for c in overlay['claims']}
    overlay['issues'] = [i for i in overlay['issues'] if
        (card is None or i['id'] == card)
        and (not needle or needle in normalize(i['id']) or needle in normalize(i['title'])
             or bool(selected.intersection(i['claims'])))
        and (paper is None or paper in (_meta(cards[i['id']]).get('papers') or []))
        and (verdict is None or bool(selected.intersection(i['claims'])))]
    return overlay


def _relevant(overlay: dict, card: Any, cards: dict) -> list[dict]:
    meta = _meta(cards[card] if isinstance(card, str) else card)
    cid = card if isinstance(card, str) else meta.get('id')
    closure = {cid}; todo = list(meta.get('depends_on') or [])
    while todo:
        dep = todo.pop()
        if dep in closure:
            continue
        closure.add(dep)
        if dep in cards:
            todo.extend(_meta(cards[dep]).get('depends_on') or [])
    papers = set(meta.get('papers') or []) | set(meta.get('audit_papers') or [])
    if isinstance(cid, str) and re.fullmatch(r'PAP-P[0-9A-Za-z]+', cid):
        papers.add(cid.removeprefix('PAP-'))
    chosen = {c['id'] for c in overlay['claims'] if closure.intersection(c['owners']) or papers.intersection(c['papers'])}
    by_id = {c['id']: c for c in overlay['claims']}
    todo = list(chosen)
    while todo:
        cid = todo.pop()
        for dep in by_id[cid]['depends_on']:
            if dep in by_id and dep not in chosen:
                chosen.add(dep); todo.append(dep)
    # Dangerous reuse first, but never silently omit others.
    rank = {'refuted': 0, 'superseded': 1, 'conditional': 2, 'open': 3, 'established': 4}
    return sorted((by_id[c] for c in chosen), key=lambda c: (
        -1 if c['binding_status'] == 'NEEDS_REVIEW' else rank.get(c['current_verdict'], -1), c['id']))


def _claim_text(c: dict) -> str:
    state = c['current_verdict'] or f"NEEDS_REVIEW (last verdict: {c.get('verdict')}; NOT CURRENT)"
    resolution = 'resolution' if c['binding_status'] == 'CURRENT' else 'last resolution (NOT CURRENT)'
    return f"{c['id']} — {c.get('title', '')}: {state}; {resolution}={c.get('resolution')}"


def brief_section(epic: Any, card: Any, cards: dict, limit: int = BRIEF_LIMIT) -> str:
    overlay, errors = _load(epic, cards)
    rows = _relevant(overlay, card, cards)
    limit = max(0, limit)
    meta_name = '_cns' if (_root(epic) / '_cns').is_dir() else '_eos'
    out = ['## Scientific audit state', '', CAUTION, '',
           f'Full index: `{_root(epic)}/{meta_name}/generated/AUDIT_STATE.md`; '
           f'lookup: `audit_state.py lookup --epic {_root(epic)} --card {card if isinstance(card, str) else _meta(card).get("id")}`.',
           f'Relevant claims: {len(rows)}; showing {min(limit, len(rows))}; omitted {max(0, len(rows)-limit)}.']
    if errors:
        out.append(f'WARNING: registry has {len(errors)} validation error(s); validate before reuse.')
    for c in rows[:limit]:
        out.extend(['', '- ' + _claim_text(c), f"  Summary: {c.get('summary')}",
                    f"  Reuse: {c.get('reuse')}", f"  Remaining: {c.get('remaining')}"])
        for ref in c['refs']:
            out.append(f"  Source: {ref.get('path')} — {ref.get('heading')}")
        for warning in c['dependency_warnings']:
            out.append(f"  DEPENDENCY WARNING: {warning['id']} — {warning['binding_status']}; "
                       f"{warning['verdict']}; resolution={warning['resolution']}")
    if len(rows) > limit:
        # Compact complete ID/status inventory prevents hidden refuted dependencies.
        out.extend(['', 'TRUNCATED details. Omitted claims (read full index before reuse):'])
        out.extend(f"- {c['id']}: {c['binding_status']}; {c['current_verdict'] or 'last verdict NOT CURRENT'}; resolution={c.get('resolution')}" for c in rows[limit:])
    if not rows:
        out.append('No curated relevant claims; scientific disposition not summarized. Consult issue/source index; do not infer resolution.')
    return '\n'.join(out) + '\n'


def _anchor(cid: str) -> str:
    # Reversible UTF-8 encoding avoids slug collisions; stable across title edits.
    return 'audit-' + cid.encode('utf-8').hex()


def _compact(c: dict) -> str:
    title = ' '.join(str(c.get('title', '')).split())
    title = title[:87] + '…' if len(title) > 88 else title
    verdict = c['current_verdict'] or 'NEEDS_REVIEW (last verdict not current)'
    resolution = c.get('current_resolution') or 'NEEDS_REVIEW (last resolution not current)'
    return f"{title} — {verdict}; resolution={resolution}"


def text_lookup(overlay: dict) -> str:
    lines = [CAUTION, '', f"Matched claims: {len(overlay['claims'])}."]
    lines.extend(f"- {c['id']}: {_compact(c)}" for c in overlay['claims'])
    for c in overlay['claims']:
        for warning in c['dependency_warnings']:
            lines.append(f"  {c['id']} review prerequisite {warning['id']}: "
                         f"{warning['binding_status']}; {warning['verdict']}; {warning['resolution']}")
    lines.extend(f"- Issue {i['id']}: {i['disposition']}; workflow={i['workflow_status']} (not scientific verdict)"
                 for i in overlay['issues'])
    if overlay['validation_errors']:
        lines.extend(['', 'VALIDATION ERRORS:'] + ['- ' + e for e in overlay['validation_errors']])
    lines.append('Full scope, reuse limits and source sections: _eos/generated/AUDIT_STATE.md')
    return '\n'.join(lines) + '\n'


def generated_files(epic: Any, cards: dict) -> dict[str, str]:
    """Pure generation for EOS plugin staleness checks; no filesystem writes."""
    root = _root(epic); overlay, errors = _load(epic, cards)
    out = ['# Scientific audit state', '', CAUTION, '',
           f"Curated claims: {len(overlay['claims'])}; indexed issues: {len(overlay['issues'])}."]
    covered = sum(bool(issue['claims']) for issue in overlay['issues'])
    out += [f'Issue-owner coverage: {covered}/{len(overlay["issues"])}; '
            f'unsummarized issues: {len(overlay["issues"])-covered}. '
            'Curated coverage may be partial even for a linked owner; no whole-card or whole-paper clearance is implied.',
            '', '## Quick overview', '']
    out.extend(f"- [{c['id']}](#{_anchor(c['id'])}): {_compact(c)}" for c in overlay['claims'])
    if not overlay['claims']:
        out.append('No curated scientific claims available; consult the complete issue index below.')
    if errors:
        out += ['', '## Validation errors', ''] + ['- ' + e for e in errors]
    for c in overlay['claims']:
        out += ['', f'<a id="{_anchor(c["id"])}"></a>', '', '## ' + _claim_text(c), '', str(c.get('summary')), '',
                'Reuse: ' + str(c.get('reuse')), '', 'Remaining: ' + str(c.get('remaining')),
                '', 'Owners: ' + ', '.join(c['owners']), 'Papers: ' + (', '.join(c['papers']) or '(none)'), '']
        for ref in c['refs']:
            out.append(f"- Source: [{ref.get('path')}](../../{ref.get('path')}) — {ref.get('heading')}")
        for w in c['dependency_warnings']:
            out.append(f"- DEPENDENCY WARNING: {w['id']} — {w['binding_status']}; {w['verdict']}; {w['resolution']}")
    out += ['', '## Complete issue index', '']
    for issue in overlay['issues']:
        out.append(f"- [{issue['id']}](../work/{issue['id']}.md): {issue['disposition']}; "
                   f"claims={','.join(issue['claims']) or 'none'}; workflow={issue['workflow_status']}; "
                   f"change_status={issue['change_status']} (not scientific verdicts)")
    mermaid = ['%% Edges are review prerequisites, not proof implications or refutation propagation.', 'flowchart TD']
    ids = {c['id']: f'c{i}' for i, c in enumerate(overlay['claims'])}
    for c in overlay['claims']:
        label = _claim_text(c).replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;').replace('>', '&gt;').replace('\n', ' ')
        mermaid.append(f'  {ids[c["id"]]}["{label}"]')
        style = c['current_verdict'] or 'needs_review'
        mermaid.append(f'  class {ids[c["id"]]} {style}')
        for dep in c['depends_on']:
            if dep in ids:
                mermaid.append(f'  {ids[dep]} -->|review prerequisite| {ids[c["id"]]}')
    mermaid += ['  classDef refuted fill:#ffe0e0,stroke:#a00',
                '  classDef needs_review fill:#fff0c2,stroke:#a60,stroke-width:3px',
                '  classDef conditional fill:#fff7dc,stroke:#876',
                '  classDef established fill:#e0f4e6,stroke:#284',
                '  classDef open fill:#e7efff,stroke:#467',
                '  classDef superseded fill:#eee,stroke:#777,stroke-dasharray:5 5']
    files = {'AUDIT_STATE.md': '\n'.join(out) + '\n', 'AUDIT_DEPENDENCIES.mmd': '\n'.join(mermaid) + '\n',
             'AUDIT_OVERLAY.json': json.dumps(overlay, indent=2, ensure_ascii=False, sort_keys=True) + '\n'}
    return files


def render_files(epic: Any, cards: dict) -> list[Path]:
    files = generated_files(epic, cards)
    dest = _root(epic) / '_eos/generated'; dest.mkdir(parents=True, exist_ok=True)
    changed = []
    for name, content in files.items():
        p = dest / name
        if not p.exists() or p.read_text(encoding='utf-8') != content:
            p.write_text(content, encoding='utf-8'); changed.append(p)
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['lookup', 'validate', 'render'])
    parser.add_argument('--epic', required=True)
    parser.add_argument('query_text', nargs='?', default='')
    parser.add_argument('--query', default='')
    parser.add_argument('--format', choices=['json', 'text'], default='json')
    parser.add_argument('--card'); parser.add_argument('--paper')
    parser.add_argument('--verdict', choices=sorted(VERDICTS | {'NEEDS_REVIEW'}))
    args = parser.parse_intermixed_args()
    import epic as eos  # CLI only: avoid import cycles in brief/render integrations.
    ep = eos.load_epic(args.epic); cards, errors = eos.load_cards(ep)
    if args.command == 'lookup':
        result = lookup(ep, cards, args.query or args.query_text, args.card, args.paper, args.verdict)
        print(text_lookup(result) if args.format == 'text' else json.dumps(result, indent=2, ensure_ascii=False))
    elif args.command == 'render':
        print('\n'.join(str(p) for p in render_files(ep, cards)))
    errors += validate(ep, cards)
    if args.command != 'lookup':
        print('\n'.join(errors) if errors else 'Audit state valid.')
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
