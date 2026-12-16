"""Database-free federated CNS queries, lexical source inventory, and provenance coverage.
Scientific claims and legacy documents remain owned by their source repository.
"""
from __future__ import annotations

import argparse
import collections
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time
from typing import Any
from zoneinfo import ZoneInfo

try:
    import claim_store as cs
except ImportError:  # pragma: no cover - package-relative fallback
    from . import claim_store as cs  # type: ignore[no-redef]

try:
    import cns_board
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_board  # type: ignore[no-redef]

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config  # type: ignore[no-redef]

try:
    import cns_mcp
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_mcp  # type: ignore[no-redef]

try:
    import cns_privacy
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_privacy  # type: ignore[no-redef]

try:
    import cns_review
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_review  # type: ignore[no-redef]

try:
    import cns_security
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_security  # type: ignore[no-redef]

try:
    import epic as epic_mod
except ImportError:  # pragma: no cover - package-relative fallback
    from . import epic as epic_mod  # type: ignore[no-redef]

VERSION = "1.0.0"
_ET_TZ = ZoneInfo("America/New_York")
_OUTPUT_DONE_STATUSES = frozenset({"done", "complete", "shipped"})
_OUTPUT_CARD_KINDS = frozenset({"claim", "ledger"})
_EXCLUDED_CARD_STATUSES = frozenset({"dropped", "rejected", "archived", "trashed"})
_EXCLUDED_DECISION_STATUSES = frozenset({
    "dropped",
    "rejected",
    "superseded",
    "failed",
    "deprecated",
    "withdrawn",
    "archived",
    "trashed",
})
_STALE_FLAG_TOKENS = frozenset({"SOURCE_CHANGED", "SOURCE_MISSING", "NEEDS_REVIEW"})
_PRIVATE_VISIBILITIES = frozenset({"private", "local_private", "repo_private", "tracked"})
_SEVERITY_RANK = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
_TIER_DONE_DECISION_UNLINKED = 0
_TIER_STALE_BINDING = 1
_TIER_OPEN_CLAIM = 2
_TIER_LABELS = {
    _TIER_DONE_DECISION_UNLINKED: "done_or_decision_unlinked",
    _TIER_STALE_BINDING: "stale_binding",
    _TIER_OPEN_CLAIM: "open_claim",
}
_EMPTY_VALUES = frozenset({"", "none", "null", "n/a", "na", "-", "[]", "{}"})
_COVERAGE_SKIP_DIRS = frozenset(cns_board._SCAN_SKIP_DIRS) | {"examples", "_cns", "_eos"}
_EPIC_DIR_RE = re.compile(r"^EPIC_\d+(?:_|$)", re.IGNORECASE)
def hashfile(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def dump(p,d):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name(p.name+'.pending')
    with tmp.open('w') as f:json.dump(d,f,ensure_ascii=False,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    os.replace(tmp,p)
def inventory(root,out,include):
    root=Path(root).resolve();out=Path(out);out.mkdir(parents=True,exist_ok=True)
    rows=[];links=[];errors=[];start=time.monotonic();suffixes={'.tex','.md','.lean','.py','.bib','.mdc'}
    skip={'.git','.lake','.venv','venv','node_modules','__pycache__','_private','_build','build','generated','generations','.cns-local','.cns-board','.cns-chat','.cns-site','.eos-local','.eos-board','.eos-chat','.eos-site','.private-provenance'}
    for name in include:
        source=root/name
        if source.is_symlink():errors.append({'path':name,'reason':'external/symlink root excluded; requires explicit audited source registration'});continue
        if not source.exists():errors.append({'path':name,'reason':'missing configured root'});continue
        walk = [(str(source.parent),[],[source.name])] if source.is_file() else os.walk(source,followlinks=False)
        for base,dirs,files in walk:
            dirs[:]=sorted(d for d in dirs if d not in skip and not (Path(base)/d).is_symlink())
            for f in sorted(files):
                p=Path(base)/f
                if p.suffix not in suffixes or p.is_symlink():continue
                rel=str(p.relative_to(root));before=p.stat();sha=hashfile(p)
                row={'id':'file/'+rel,'path':rel,'sha256':sha,'bytes':before.st_size,'kind':'file','coverage':'indexed-not-audited'}
                rows.append(row)
                if before.st_size>2*1024**2:
                    errors.append({'path':rel,'reason':'large file indexed but lexical extraction skipped'});continue
                text=p.read_text(errors='replace')
                if p.suffix=='.lean':
                    # Lexical inventory only; no inference about kernel verification.
                    for m in re.finditer(r'(?m)^\s*(?:private\s+|protected\s+|noncomputable\s+)*(theorem|lemma|def|axiom|structure|class|inductive)\s+([^\s:(\[{]+)',text):
                        rows.append({'id':'decl/'+rel+':'+str(text.count('\n',0,m.start())+1),'kind':'declaration','name':m[2],'declaration_kind':m[1],'path':rel,'line':text.count('\n',0,m.start())+1,'source_sha256':sha,'coverage':'lexical-not-kernel-checked'})
                    for m in re.finditer(r'(?m)^\s*import\s+([^\n]+)',text):links.append({'from':'file/'+rel,'rel':'lexical_import','target_text':m[1].strip(),'resolved':False})
                if p.suffix=='.tex':
                    for m in re.finditer(r'\\(cite\w*|ref|eqref|label)\s*(?:\[[^\]]*\]\s*)?\{([^}]+)\}',text):
                        links.append({'from':'file/'+rel,'rel':'lexical_'+m[1],'target_text':m[2],'resolved':False})
                after=p.stat()
                if (before.st_mtime_ns,before.st_size)!=(after.st_mtime_ns,after.st_size) or hashfile(p)!=sha:raise ValueError('source changed during inventory: '+rel)
            if time.monotonic()-start>180:raise TimeoutError('inventory deadline')
    # Fixed-size generated shards, never editable authorities; manifest chooses active set.
    generation='inventory-'+str(time.time_ns());folder=out/generation;folder.mkdir()
    files=[]
    for label,data in [('nodes',rows),('edges',links)]:
        for k in range(0,len(data),1000):
            p=folder/f'{label}-{k//1000:05}.jsonl';p.write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in data[k:k+1000]));files.append({'path':str(p.relative_to(out)),'sha256':hashfile(p)})
    manifest={'schema':1,'core':VERSION,'root':str(root),'include':include,'nodes':len(rows),'files_count':sum(r['kind']=='file' for r in rows),'declarations':sum(r['kind']=='declaration' for r in rows),'edges':len(links),'coverage':'lexical inventory only; no scientific or kernel audit','exclusions':errors,'shards':files}
    dump(out/'CURRENT.json',manifest);return manifest

def load(config):
    config=Path(config);d=cs.parse(config.read_text());records={};edges=[];problems=[];legacy_count=0;source_cache={};section_cache={};file_cache={}
    for repo in d['repositories']:
        root=Path(repo['root']);name=repo['id'];ep=root/repo['epic']
        if not root.is_dir():problems.append({'repo':name,'status':'UNAVAILABLE'});continue
        if repo.get('claims'):
            reg=cs.read_registry(ep)
            for c in reg['claims']:
                cid=name+'/claim/'+c['id'];binding=[]
                for ref in c['refs']:
                    try:
                        path=cs.safe(ep,ref['path']);key=(str(path),ref['heading'])
                        if key not in section_cache:
                            if str(path) not in source_cache:source_cache[str(path)]=path.read_bytes().decode()
                            section_cache[key]=cs.sha(cs.section(source_cache[str(path)],ref['heading']).encode())
                        if section_cache[key]!=ref['sha256']:binding.append('stale: '+ref['path']+' / '+ref['heading'])
                    except (OSError,ValueError,KeyError) as ex:binding.append(str(ex))
                r={'id':cid,'kind':'claim','owner_repo':name,'title':c['title'],'verdict':c['verdict'],'resolution':c['resolution'],'summary':c['summary'],'reuse':c['reuse'],'remaining':c['remaining'],'papers':c['papers'],'owners':c['owners'],'refs':c['refs'],'source':str(ep),'fingerprint':cs.sha(cs.yaml.safe_dump(c,sort_keys=True).encode())}
                r['historical_verdict']=r['verdict'];r['binding_status']='NEEDS_REVIEW' if binding else 'CURRENT';r['binding_problems']=binding
                if binding:r['verdict']=None;problems.append({'id':cid,'status':'NEEDS_REVIEW','reasons':binding})
                records[cid]=r
                for target in c['depends_on']:edges.append({'from':cid,'to':name+'/claim/'+target,'rel':'legacy_review_context'});legacy_count+=1
        index=repo.get('inventory')
        if index:
            base=root/index
            try:manifest=json.loads((base/'CURRENT.json').read_text())
            except OSError:problems.append({'repo':name,'status':'INVENTORY_MISSING'});continue
            for shard in manifest['shards']:
                p=cs.safe(base,shard['path'])
                if hashfile(p)!=shard['sha256']:raise ValueError('inventory shard corrupt')
                if '/nodes-' not in shard['path']:
                    for line in p.read_text().splitlines():
                        item=json.loads(line);target=name+'/unresolved/'+cs.sha(item['target_text'].encode())[:24]
                        records.setdefault(target,{'id':target,'kind':'unresolved_reference','owner_repo':name,'text':item['target_text'],'coverage':'lexical-unresolved'})
                        edges.append({'from':name+'/'+item['from'],'to':target,'rel':item['rel'],'resolved':False})
                    continue
                for line in p.read_text().splitlines():
                    item=json.loads(line);cid=name+'/'+item['id']
                    source=cs.safe(root,item['path'])
                    if str(source) not in file_cache:
                        file_cache[str(source)]=hashfile(source) if source.is_file() else None
                    current=file_cache[str(source)];expected=item.get('sha256',item.get('source_sha256'))
                    item['index_status']='CURRENT_INDEX' if current==expected else 'SOURCE_CHANGED' if current else 'SOURCE_MISSING'
                    if item['kind']=='file' and current!=expected:problems.append({'id':cid,'status':item['index_status']})
                    item['actual_source_sha256']=current
                    records[cid]={**item,'id':cid,'owner_repo':name,'source_root':str(root),'fingerprint':current}
        for card in sorted((ep/'_eos/work').glob('*.md')):
            meta=cs.front(card.read_bytes());cid=name+'/card/'+meta['id']
            records[cid]={'id':cid,'kind':'card','owner_repo':name,'title':meta.get('title'),'status':meta.get('status'),'source':str(card),'fingerprint':hashfile(card)}
    for relfile in d.get('relation_files',[]):
        p=(config.parent/relfile).resolve()
        relations=cs.parse(p.read_text())
        edges.extend(relations.get('edges',[]))
    notices=[]
    for x in edges:
        if x['from'] not in records or x['to'] not in records:notices.append({'edge':x,'status':'MISSING_SOURCE'});continue
        if x['rel']=='legacy_review_context':continue
        if records[x['to']].get('binding_status')=='NEEDS_REVIEW' or records[x['to']].get('index_status') in {'SOURCE_CHANGED','SOURCE_MISSING'}:notices.append({'edge':x,'status':'SOURCE_REVIEW_REQUIRED'})
        if x.get('observed') and x['observed']!=records[x['to']]['fingerprint']:notices.append({'edge':x,'status':'CONTEXT_CHANGED' if x['rel']=='review_context' else 'REVIEW_REQUIRED'})
        if x['rel'] in {'mathematical_premise','physical_premise'} and x.get('accepted')!=records[x['to']]['fingerprint']:notices.append({'edge':x,'status':'REVIEW_REQUIRED'})
    return {'records':records,'edges':edges,'problems':problems,'notices':notices,'legacy_unversioned_review_context':legacy_count,'caution':'Context links are not proof implications; inventory is not an audit. No publication approval.'}

def impact(graph,roots):
    reverse=collections.defaultdict(list)
    for x in graph['edges']:reverse[x['to']].append(x['from'])
    seen=set(roots);q=collections.deque(roots)
    while q:
        for n in reverse[q.popleft()]:
            if n not in seen:seen.add(n);q.append(n)
    return sorted(seen)

def brief(g,query,offset=0,limit=10):
    matched=[r for r in g['records'].values() if query.casefold() in json.dumps(r,ensure_ascii=False).casefold()]
    matched.sort(key=lambda r:r['id']);rows=matched[offset:offset+limit]
    return {'caution':g['caution'],'matches':len(matched),'shown':len(rows),'offset':offset,'next_offset':offset+len(rows) if offset+len(rows)<len(matched) else None,'records':rows,'problem_count':len(g['problems']),'problems':g['problems'][:20],'problems_truncated':len(g['problems'])>20,'targeted_notices':[n for n in g['notices'] if any(n['edge']['from']==r['id'] for r in rows)],'legacy_context_notice':f"{g['legacy_unversioned_review_context']} preserved unversioned review links; no inferred logical dependency or blanket review failure."}

def _truthy(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    return str(val or "").strip().lower() in ("true", "yes", "1")


def _clean_nonempty(val: Any) -> str:
    s = str(val or "").strip().strip("*_`")
    return "" if s.lower() in _EMPTY_VALUES else s


def _norm_sha256_prefixed(raw: Any) -> str:
    s = str(raw or "").strip().lower()
    if s.startswith("sha256:"):
        return s
    if re.fullmatch(r"[0-9a-f]{64}", s):
        return f"sha256:{s}"
    return s


def _parse_output_epoch(raw: Any, *, fallback: float = 0.0) -> float:
    if raw is None:
        return fallback
    s = str(raw).strip().strip("*_`")
    if not s:
        return fallback
    tz_match = re.search(r"\s+(ET|EST|EDT|UTC)$", s, flags=re.IGNORECASE)
    tz_tag = tz_match.group(1).upper() if tz_match else ""
    s_norm = s[: tz_match.start()].strip() if tz_match else s
    if s_norm.endswith("Z"):
        s_norm = s_norm[:-1] + "+00:00"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s_norm):
        try:
            d = datetime.strptime(s_norm, "%Y-%m-%d")
            return datetime(d.year, d.month, d.day, 0, 0, 0, tzinfo=_ET_TZ).timestamp()
        except ValueError:
            return fallback
    for candidate in (s_norm, s_norm[:19], s_norm[:16]):
        if not candidate:
            continue
        try:
            dt = datetime.fromisoformat(candidate)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc if tz_tag == "UTC" else _ET_TZ)
            return dt.timestamp()
        except ValueError:
            pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            dt = datetime.strptime(s_norm[:19], fmt)
            dt = dt.replace(tzinfo=timezone.utc if tz_tag == "UTC" else _ET_TZ)
            return dt.timestamp()
        except ValueError:
            continue
    return fallback


def _is_safe_path_in_root(cand: Path, *, root: Path, real_root: Path) -> bool:
    try:
        cur = cand
        for _ in range(64):
            if os.path.islink(str(cur)) or cur.is_symlink():
                return False
            if cur == root:
                break
            parent = cur.parent
            if parent == cur:
                break
            cur = parent
        resolved = Path(os.path.realpath(str(cand)))
        return resolved == real_root or resolved.is_relative_to(real_root)
    except OSError:
        return False


def _rel_matches_private_prefix(rel_path: str, priv_rels: list[str], policy: dict[str, Any]) -> bool:
    norm = cns_board.normalize_owned_path(rel_path)
    if not norm:
        return False
    priv_storage = cns_board.normalize_owned_path(
        str(policy.get("private_storage_root") or cns_privacy.DEFAULT_PRIVATE_STORAGE_ROOT)
    )
    prefixes = [*priv_rels, priv_storage, ".cns-local/streams", ".cns-local/private", ".eos-local/streams", ".eos-local/private", "internal/founder-private"]
    for pref in prefixes:
        p = cns_board.normalize_owned_path(pref)
        if p and (norm == p or norm.startswith(p + "/")):
            return True
    return False


def _discover_epics_for_coverage(root: Path, real_root: Path, priv_dirs: set[Path], priv_rels: list[str], all_streams: list[dict[str, Any]]) -> list[Any]:
    epics: list[Any] = []
    seen: set[Path] = set()

    def _has_epic_content(ep_dir: Path) -> bool:
        for m in ("_cns", "_eos"):
            md = ep_dir / m
            if not md.is_dir():
                continue
            if (md / "work").is_dir() or (md / "DECISIONS.md").is_file() or (md / "audit" / "claims.yaml").is_file() or (md / "audit" / "AUTHORITY.json").is_file():
                return True
        return False

    def _try_add(ep_dir: Path) -> None:
        if os.path.islink(str(ep_dir)) or ep_dir.is_symlink() or not ep_dir.is_dir():
            return
        if not _is_safe_path_in_root(ep_dir, root=root, real_root=real_root):
            return
        res = Path(os.path.realpath(str(ep_dir)))
        if res in seen or not _has_epic_content(res):
            return
        try:
            ep = epic_mod.load_epic(res, repo_root=root)
        except Exception:  # noqa: BLE001
            return
        seen.add(res)
        epics.append(ep)

    if _has_epic_content(root):
        _try_add(root)

    try:
        for ep in epic_mod._iter_repo_epics_for_board(root):
            _try_add(ep.root)
    except Exception:  # noqa: BLE001
        pass

    for pdir in sorted(priv_dirs):
        _try_add(pdir)

    scan_bases: list[Path] = []
    rel_cands: list[str] = ["specs", "internal/specs", *priv_rels]
    for st_def in all_streams:
        if isinstance(st_def, dict):
            rel_cands.extend(cns_privacy._stream_paths(st_def, root))
    try:
        with os.scandir(str(root)) as it:
            for de in it:
                if de.is_dir(follow_symlinks=False) and _EPIC_DIR_RE.match(de.name):
                    rel_cands.append(de.name)
    except OSError:
        pass
    for rel in rel_cands:
        norm = str(rel or "").replace("\\", "/").strip("/")
        if not norm or ".." in norm.split("/"):
            continue
        base = root / norm
        if base.is_dir() and not base.is_symlink() and _is_safe_path_in_root(base, root=root, real_root=real_root):
            if base not in scan_bases:
                scan_bases.append(base)
    for base in scan_bases:
        for dirpath, dirnames, _files in os.walk(str(base), followlinks=False):
            cur = Path(dirpath)
            if _has_epic_content(cur):
                _try_add(cur)
            dirnames[:] = [
                d for d in sorted(dirnames)
                if d not in _COVERAGE_SKIP_DIRS and not (cur / d).is_symlink()
            ]

    epics.sort(key=lambda ep: str(ep.root))
    return epics


def _epic_is_private(
    root: Path,
    ep: Any,
    *,
    policy: dict[str, Any],
    all_streams: list[dict[str, Any]],
    priv_names: set[str],
    priv_dirs: set[Path],
    priv_rels: list[str],
) -> bool:
    ep_real = Path(os.path.realpath(str(ep.root)))
    real_root = Path(os.path.realpath(str(root)))
    try:
        ep_rel = ep_real.relative_to(real_root).as_posix()
    except ValueError:
        ep_rel = ep.name
    owning_stream = cns_privacy._resolve_stream_for_epic(ep.root, root, all_streams)
    owning_vis = str((owning_stream or {}).get("_normalized_visibility") or (owning_stream or {}).get("visibility") or "").strip().lower()
    ep_fm = cns_config._read_epic_front_matter(ep.root)
    ep_vis = str(ep_fm.get("visibility") or "").strip().lower()
    return bool(
        ep_real in priv_dirs
        or ep.name in priv_names
        or owning_vis in _PRIVATE_VISIBILITIES
        or ep_vis in _PRIVATE_VISIBILITIES
        or _truthy(ep_fm.get("private"))
        or _rel_matches_private_prefix(ep_rel, priv_rels, policy)
        or cns_privacy.is_epic_in_private_stream(root, ep.root, policy=policy, configured_streams=all_streams)
    )


def _extract_str_list(val: Any) -> list[str]:
    if isinstance(val, list):
        return [str(x).strip() for x in val if x is not None and str(x).strip()]
    if isinstance(val, str):
        clean = val.strip()
        return [clean] if clean else []
    return []


def _epic_matches_filter(ep: Any, ep_rel: str, epic_filter: str | None) -> bool:
    if not epic_filter:
        return True
    flt = str(epic_filter).strip().replace("\\", "/").strip("/")
    if not flt:
        return True
    flt_low = flt.lower()
    return (
        ep.name.lower() == flt_low
        or ep.root.name.lower() == flt_low
        or ep_rel.lower() == flt_low
        or ep_rel.lower().endswith("/" + flt_low)
    )


def _card_stale_reasons(card: Any, ep: Any, *, root: Path, real_root: Path) -> list[str]:
    reasons: list[str] = []
    for key in ("binding_status", "index_status", "provenance_status"):
        val = str(card.opt(key) or "").strip().upper()
        if val in _STALE_FLAG_TOKENS:
            reasons.append(f"{key}:{val}")
    if _truthy(card.meta.get("stale")):
        reasons.append("stale_flag")
    for tag in card.lst("tags"):
        tu = str(tag).strip().upper()
        if tu in _STALE_FLAG_TOKENS:
            reasons.append(f"tag:{tu}")
    for raw_ref, expected_sha in (card.evidence_hashes or {}).items():
        cand = epic_mod.parse_evidence_ref(str(raw_ref))
        if not cand:
            reasons.append(f"SOURCE_MISSING:{raw_ref}")
            continue
        resolved = epic_mod.resolve_evidence_path(ep, cand, repo_root=root)
        if resolved is None or not _is_safe_path_in_root(resolved, root=root, real_root=real_root):
            reasons.append(f"SOURCE_MISSING:{cand}")
            continue
        try:
            actual = epic_mod.hash_evidence_target(resolved).lower()
        except OSError:
            reasons.append(f"SOURCE_MISSING:{cand}")
            continue
        if actual != _norm_sha256_prefixed(expected_sha):
            reasons.append(f"SOURCE_CHANGED:{cand}")
    return reasons


def _owns_path_resolves(
    pat: str,
    *,
    root: Path,
    real_root: Path,
    exclude_private: bool,
    priv_rels: list[str],
    policy: dict[str, Any],
) -> bool:
    norm = cns_board.normalize_owned_path(pat)
    if not norm or norm in (".", "*", "**"):
        return False
    if exclude_private and _rel_matches_private_prefix(norm, priv_rels, policy):
        return False
    has_glob = any(ch in norm for ch in ("*", "?", "["))
    if not has_glob:
        cand = root / norm
        return _is_safe_path_in_root(cand, root=root, real_root=real_root) and cand.exists()
    static_parts: list[str] = []
    for seg in norm.split("/"):
        if any(ch in seg for ch in ("*", "?", "[")):
            break
        if seg:
            static_parts.append(seg)
    if static_parts:
        prefix = "/".join(static_parts)
        if exclude_private and _rel_matches_private_prefix(prefix, priv_rels, policy):
            return False
        base = root / prefix
        if not _is_safe_path_in_root(base, root=root, real_root=real_root):
            return False
    try:
        for hit in root.glob(norm):
            if not _is_safe_path_in_root(hit, root=root, real_root=real_root):
                continue
            try:
                rel_hit = Path(os.path.realpath(str(hit))).relative_to(real_root).as_posix()
            except ValueError:
                continue
            if exclude_private and _rel_matches_private_prefix(rel_hit, priv_rels, policy):
                continue
            return True
    except OSError:
        return False
    return False


def compute_provenance_coverage(
    repo_root: Path | str,
    *,
    epic_filter: str | None = None,
    exclude_private: bool = False,
    limit: int = 20,
) -> dict[str, Any]:
    """Compute output provenance linkage coverage across cards, decisions, and knowledge claims.

    Enforces ``PRIV-06``: when ``exclude_private=True``, all private epics, cards,
    decisions, claims, and targets are stripped BEFORE computing counts, percentages,
    downstream impact, or ``unlinked_tail``.
    """
    started = time.perf_counter()
    root = Path(repo_root).expanduser().resolve()
    real_root = Path(os.path.realpath(str(root)))
    eff_limit = max(0, int(limit))

    policy = cns_privacy.load_privacy_policy(root)
    all_streams = list(cns_privacy._load_all_configured_streams(root))
    try:
        priv_names, priv_rels, priv_dirs_list = cns_mcp._collect_private_epic_scope(root)
    except Exception:  # noqa: BLE001
        priv_names, priv_rels, priv_dirs_list = set(), [], []
    priv_dirs = {Path(os.path.realpath(str(p))) for p in priv_dirs_list}
    priv_rels_list = list(priv_rels)
    priv_names_set = set(priv_names)

    epics = _discover_epics_for_coverage(root, real_root, priv_dirs, priv_rels_list, all_streams)

    # Pass 1: discover non-excluded epics, cards, decisions, claims, and resolution maps (PRIV-06 upfront strip).
    allowed_epics: list[tuple[Any, str, bool]] = []
    allowed_card_uids: set[str] = set()
    allowed_card_ids_global: dict[str, set[str]] = collections.defaultdict(set)
    allowed_decision_uids: set[str] = set()
    allowed_decision_ids_global: dict[str, set[str]] = collections.defaultdict(set)
    allowed_claim_uids: set[str] = set()
    allowed_claim_ids_global: dict[str, set[str]] = collections.defaultdict(set)
    private_spec_paths: set[Path] = set()

    epic_payloads: list[dict[str, Any]] = []
    for ep in epics:
        ep_real = Path(os.path.realpath(str(ep.root)))
        try:
            ep_rel = ep_real.relative_to(real_root).as_posix()
        except ValueError:
            ep_rel = ep.name
        ep_priv = _epic_is_private(
            root,
            ep,
            policy=policy,
            all_streams=all_streams,
            priv_names=priv_names_set,
            priv_dirs=priv_dirs,
            priv_rels=priv_rels_list,
        )
        if exclude_private and ep_priv:
            continue

        allowed_epics.append((ep, ep_rel, ep_priv))
        matches_filter = _epic_matches_filter(ep, ep_rel, epic_filter)

        try:
            raw_cards, _errs = epic_mod.load_cards(ep)
        except Exception:  # noqa: BLE001
            raw_cards = {}
        try:
            raw_decisions, _dec_errs = epic_mod.load_decisions(ep)
        except Exception:  # noqa: BLE001
            raw_decisions = []

        kept_cards: list[tuple[Any, str, bool]] = []
        for _cid, card in sorted(raw_cards.items()):
            if getattr(card, "error", None):
                continue
            if not _is_safe_path_in_root(card.path, root=root, real_root=real_root):
                continue
            try:
                card_rel = Path(os.path.realpath(str(card.path))).relative_to(real_root).as_posix()
            except ValueError:
                card_rel = card.path.name
            vis_raw = str(card.opt("visibility") or ("private" if ep_priv else "public")).strip().lower()
            is_priv = bool(
                ep_priv
                or vis_raw in _PRIVATE_VISIBILITIES
                or _truthy(card.meta.get("private"))
                or _rel_matches_private_prefix(card_rel, priv_rels_list, policy)
                or cns_privacy.card_matches_private_policy(
                    visibility=card.opt("visibility"),
                    stream_id=card.opt("stream"),
                    tags=card.lst("tags"),
                    card_meta=card.meta,
                    policy=policy,
                    repo_root=root,
                )
            )
            if exclude_private and is_priv:
                continue
            if _truthy(card.meta.get("archived")) or _truthy(card.meta.get("trashed")):
                continue
            uid = f"{ep.name}/{card.id}"
            allowed_card_uids.add(uid)
            allowed_card_ids_global[card.id].add(uid)
            kept_cards.append((card, card_rel, is_priv))

        superseded_dec_ids: set[str] = set()
        for dec in raw_decisions:
            for sid in dec.supersedes():
                superseded_dec_ids.add(sid)

        kept_decisions: list[tuple[Any, str, str, bool]] = []
        dec_path = ep.eos / "DECISIONS.md"
        dec_rel = ep.display(dec_path) if dec_path.exists() else f"{ep_rel}/DECISIONS.md"
        for dec in raw_decisions:
            vis_raw = dec.field_norm("visibility").strip().lower() or ("private" if ep_priv else "public")
            dec_tags = [t.strip() for t in re.split(r"[,\s]+", dec.field_norm("tags").strip("[]")) if t.strip()]
            is_priv = bool(
                ep_priv
                or vis_raw in _PRIVATE_VISIBILITIES
                or _rel_matches_private_prefix(dec_rel, priv_rels_list, policy)
                or cns_privacy.card_matches_private_policy(
                    visibility=vis_raw,
                    stream_id=dec.field_norm("stream") or None,
                    tags=dec_tags,
                    card_meta=None,
                    policy=policy,
                    repo_root=root,
                )
            )
            if exclude_private and is_priv:
                continue
            if dec.flag("archived") or dec.flag("trashed"):
                continue
            raw_st = dec.field_norm("status").strip().lower()
            eff_st = "superseded" if (dec.id in superseded_dec_ids and raw_st not in _EXCLUDED_DECISION_STATUSES) else (raw_st or ("standing" if dec.flag("standing") else "active"))
            duid = f"{ep.name}/{dec.id}"
            allowed_decision_uids.add(duid)
            allowed_decision_ids_global[dec.id].add(duid)
            kept_decisions.append((dec, dec_rel, eff_st, is_priv))

        # Audit / knowledge.py claims.yaml
        audit_dir = cs.layout(ep.root)
        claims_file = audit_dir / "claims.yaml"
        auth_file = audit_dir / "AUTHORITY.json"
        kept_claims: list[tuple[dict[str, Any], str, bool]] = []
        if claims_file.is_file() or auth_file.is_file():
            try:
                reg = cs.read_registry(ep.root)
            except Exception:  # noqa: BLE001
                reg = {}
            reg_updated = reg.get("updated") if isinstance(reg, dict) else ""
            raw_claims = reg.get("claims") if isinstance(reg, dict) else None
            if isinstance(raw_claims, list):
                try:
                    aud_rel = Path(os.path.realpath(str(claims_file if claims_file.is_file() else auth_file))).relative_to(real_root).as_posix()
                except ValueError:
                    aud_rel = str(claims_file)
                for raw_c in raw_claims:
                    if not isinstance(raw_c, dict) or not raw_c.get("id"):
                        continue
                    c_vis = str(raw_c.get("visibility") or ("private" if ep_priv else "public")).strip().lower()
                    c_tags = _extract_str_list(raw_c.get("tags"))
                    c_priv = bool(
                        ep_priv
                        or c_vis in _PRIVATE_VISIBILITIES
                        or _truthy(raw_c.get("private"))
                        or _rel_matches_private_prefix(aud_rel, priv_rels_list, policy)
                        or cns_privacy.card_matches_private_policy(
                            visibility=c_vis,
                            stream_id=str(raw_c.get("stream") or "") or None,
                            tags=c_tags,
                            card_meta=raw_c,
                            policy=policy,
                            repo_root=root,
                        )
                    )
                    if exclude_private and c_priv:
                        continue
                    if _truthy(raw_c.get("archived")) or _truthy(raw_c.get("trashed")):
                        continue
                    c_copy = dict(raw_c)
                    if not c_copy.get("updated") and reg_updated:
                        c_copy["_registry_updated"] = reg_updated
                    cuid = f"{ep.name}/claim/{c_copy['id']}"
                    allowed_claim_uids.add(cuid)
                    allowed_claim_ids_global[str(c_copy["id"])].add(cuid)
                    kept_claims.append((c_copy, aud_rel, c_priv))

        epic_payloads.append(
            {
                "ep": ep,
                "ep_rel": ep_rel,
                "ep_priv": ep_priv,
                "matches_filter": matches_filter,
                "cards": kept_cards,
                "decisions": kept_decisions,
                "dec_path": dec_path,
                "claims": kept_claims,
                "audit_dir": audit_dir,
            }
        )

    def _resolve_card_or_claim_uid(raw_ref: str, src_epic: str) -> str | None:
        clean = str(raw_ref or "").strip()
        if not clean:
            return None
        if "/" in clean:
            if clean in allowed_card_uids:
                return clean
            if clean in allowed_claim_uids:
                return clean
            parts = clean.split("/")
            if len(parts) == 2:
                ep_p, id_p = parts[0].strip(), parts[1].strip()
                if f"{ep_p}/{id_p}" in allowed_card_uids:
                    return f"{ep_p}/{id_p}"
                if f"{ep_p}/claim/{id_p}" in allowed_claim_uids:
                    return f"{ep_p}/claim/{id_p}"
        if f"{src_epic}/{clean}" in allowed_card_uids:
            return f"{src_epic}/{clean}"
        if f"{src_epic}/claim/{clean}" in allowed_claim_uids:
            return f"{src_epic}/claim/{clean}"
        cands = sorted(allowed_card_ids_global.get(clean, ()))
        if len(cands) == 1:
            return cands[0]
        cl_cands = sorted(allowed_claim_ids_global.get(clean, ()))
        if len(cl_cands) == 1:
            return cl_cands[0]
        return None

    def _resolve_decision_uid(raw_ref: str, src_epic: str) -> str | None:
        clean = str(raw_ref or "").strip()
        if not clean:
            return None
        if "/" in clean and clean in allowed_decision_uids:
            return clean
        if f"{src_epic}/{clean}" in allowed_decision_uids:
            return f"{src_epic}/{clean}"
        cands = sorted(allowed_decision_ids_global.get(clean, ()))
        return cands[0] if len(cands) == 1 else None

    def _spec_path_is_allowed_public(spec_path: Path) -> bool:
        if not exclude_private:
            return True
        if not _is_safe_path_in_root(spec_path, root=root, real_root=real_root):
            return False
        res = Path(os.path.realpath(str(spec_path)))
        if res in private_spec_paths:
            return False
        try:
            rel = res.relative_to(real_root).as_posix()
        except ValueError:
            return False
        if _rel_matches_private_prefix(rel, priv_rels_list, policy):
            private_spec_paths.add(res)
            return False
        try:
            fm_txt, _b, _n = epic_mod.split_front_matter(spec_path.read_text(encoding="utf-8", errors="replace"))
            if fm_txt:
                loaded = cns_config.yaml_safe_load(fm_txt)
                if isinstance(loaded, dict):
                    svis = str(loaded.get("visibility") or "").strip().lower()
                    if svis in _PRIVATE_VISIBILITIES or _truthy(loaded.get("private")):
                        private_spec_paths.add(res)
                        return False
                    stags = _extract_str_list(loaded.get("tags"))
                    if cns_privacy.card_matches_private_policy(
                        visibility=svis or None,
                        stream_id=str(loaded.get("stream") or "") or None,
                        tags=stags,
                        card_meta=loaded,
                        policy=policy,
                        repo_root=root,
                    ):
                        private_spec_paths.add(res)
                        return False
        except Exception:  # noqa: BLE001
            pass
        return True

    # Pass 2: build reverse dependency graph across ALL allowed records for downstream_impact_count.
    reverse_edges: dict[str, set[str]] = collections.defaultdict(set)
    for ep_data in epic_payloads:
        ep = ep_data["ep"]
        for card, _rel, _priv in ep_data["cards"]:
            src_uid = f"{ep.name}/{card.id}"
            for ref in (*card.lst("depends_on"), *card.lst("derives_from"), *card.lst("supports"), *card.lst("supersedes")):
                target = _resolve_card_or_claim_uid(ref, ep.name)
                if target and target != src_uid:
                    reverse_edges[target].add(src_uid)
            for did in card.lst("decisions"):
                target_d = _resolve_decision_uid(did, ep.name)
                if target_d and target_d != src_uid:
                    reverse_edges[target_d].add(src_uid)
            for gref in card.lst("governs"):
                target_g = _resolve_card_or_claim_uid(gref, ep.name)
                if target_g and target_g != src_uid:
                    reverse_edges[src_uid].add(target_g)
        for dec, _drel, _eff_st, _priv in ep_data["decisions"]:
            d_uid = f"{ep.name}/{dec.id}"
            for sid in (*dec.supersedes(), *dec.amends()):
                target_d = _resolve_decision_uid(sid, ep.name)
                if target_d and target_d != d_uid:
                    reverse_edges[target_d].add(d_uid)
        for claim, _crel, _priv in ep_data["claims"]:
            c_uid = f"{ep.name}/claim/{claim['id']}"
            for dep in _extract_str_list(claim.get("depends_on")):
                target_c = _resolve_card_or_claim_uid(dep, ep.name)
                if target_c and target_c != c_uid:
                    reverse_edges[target_c].add(c_uid)

    def _downstream_impact_count(uid: str) -> int:
        seen = {uid}
        q = collections.deque([uid])
        while q:
            cur = q.popleft()
            for nxt in reverse_edges.get(cur, ()):
                if nxt not in seen:
                    seen.add(nxt)
                    q.append(nxt)
        return max(0, len(seen) - 1)

    # Pass 3: evaluate Outputs O inside epic_filter scope.
    outputs_total = 0
    linked_count = 0
    stale_links = 0
    excluded_drafts = 0
    unlinked_items: list[dict[str, Any]] = []
    by_kind: dict[str, dict[str, int]] = {
        k: {"total": 0, "linked": 0, "unlinked": 0}
        for k in ("card", "ledger", "decision", "claim")
    }
    section_cache: dict[tuple[str, str], str] = {}
    source_cache: dict[str, str] = {}

    for ep_data in epic_payloads:
        if not ep_data["matches_filter"]:
            continue
        ep = ep_data["ep"]

        # (a) Cards & ledger/claim cards
        for card, card_rel, is_priv in ep_data["cards"]:
            status = (card.status or "todo").strip().lower()
            kind = (card.opt("kind") or "").strip().lower()
            if not kind and epic_mod.is_ledger_card(card, repo_root=root):
                kind = "ledger"
            norm_meta = dict(card.meta)
            norm_meta["status"] = status
            rev_status = cns_review.normalize_review_status(norm_meta)

            if rev_status == "draft" or status == "draft" or kind in ("draft", "draft_note"):
                excluded_drafts += 1
                continue
            if status in _EXCLUDED_CARD_STATUSES:
                continue

            is_output = (status in _OUTPUT_DONE_STATUSES) or (kind in _OUTPUT_CARD_KINDS)
            if not is_output:
                continue

            kind_bucket = "ledger" if kind == "ledger" else ("claim" if kind == "claim" else "card")
            outputs_total += 1
            by_kind[kind_bucket]["total"] += 1
            uid = f"{ep.name}/{card.id}"

            stale_reasons = _card_stale_reasons(card, ep, root=root, real_root=real_root)
            has_nonempty_evidence = bool([e for e in card.lst("evidence") if _clean_nonempty(e)]) or bool(card.evidence_hashes)
            has_resolving_edge = False
            if not has_nonempty_evidence:
                for sref in card.lst("spec"):
                    doc_part, _sec = epic_mod.parse_spec_ref(sref)
                    if not doc_part:
                        continue
                    cand_p, err = epic_mod.resolve_doc(ep, doc_part)
                    if err is None and cand_p is not None and _spec_path_is_allowed_public(cand_p):
                        has_resolving_edge = True
                        break
            if not has_nonempty_evidence and not has_resolving_edge:
                for did in card.lst("decisions"):
                    if _resolve_decision_uid(did, ep.name):
                        has_resolving_edge = True
                        break
            if not has_nonempty_evidence and not has_resolving_edge:
                for rel_key in ("derives_from", "supports"):
                    for ref in card.lst(rel_key):
                        if _resolve_card_or_claim_uid(ref, ep.name):
                            has_resolving_edge = True
                            break
                    if has_resolving_edge:
                        break
            if not has_nonempty_evidence and not has_resolving_edge:
                for op in cns_board.normalize_owned_paths(card.lst("owns_paths")):
                    if _owns_path_resolves(
                        op,
                        root=root,
                        real_root=real_root,
                        exclude_private=exclude_private,
                        priv_rels=priv_rels_list,
                        policy=policy,
                    ):
                        has_resolving_edge = True
                        break

            is_linked = bool((has_nonempty_evidence or has_resolving_edge) and not stale_reasons)
            if is_linked:
                linked_count += 1
                by_kind[kind_bucket]["linked"] += 1
                continue

            by_kind[kind_bucket]["unlinked"] += 1
            if stale_reasons:
                stale_links += 1
                tier_rank = _TIER_STALE_BINDING
                reasons = stale_reasons
            elif status in _OUTPUT_DONE_STATUSES:
                tier_rank = _TIER_DONE_DECISION_UNLINKED
                reasons = ["no_provenance_anchor"]
            else:
                tier_rank = _TIER_OPEN_CLAIM
                reasons = ["open_claim_unlinked"]

            try:
                fallback_ep = card.path.stat().st_mtime
            except OSError:
                fallback_ep = 0.0
            updated_epoch = _parse_output_epoch(
                card.opt("updated") or card.opt("completed") or card.opt("claimed_at") or card.opt("started") or card.opt("created"),
                fallback=fallback_ep,
            )
            sev = (epic_mod.bug_severity(card) or "").strip().upper()
            unlinked_items.append(
                {
                    "uid": uid,
                    "kind": kind_bucket,
                    "epic_id": ep.name,
                    "id": card.id,
                    "title": " ".join((card.title or card.id).split()),
                    "status": status,
                    "severity": sev,
                    "severity_rank": _SEVERITY_RANK.get(sev, 4),
                    "tier": _TIER_LABELS[tier_rank],
                    "tier_rank": tier_rank,
                    "reasons": reasons,
                    "downstream_impact_count": _downstream_impact_count(uid),
                    "updated_epoch": float(updated_epoch),
                    "path": card_rel,
                    "private": bool(is_priv),
                }
            )

        # (b) Standing / active decisions
        dec_path = ep_data["dec_path"]
        try:
            dec_fallback_ep = dec_path.stat().st_mtime if dec_path.exists() else 0.0
        except OSError:
            dec_fallback_ep = 0.0

        for dec, dec_rel, eff_st, is_priv in ep_data["decisions"]:
            dec_rev = dec.field_norm("review_status").strip().strip("*_`").lower()
            if dec_rev == "draft" or eff_st == "draft":
                excluded_drafts += 1
                continue
            if eff_st in _EXCLUDED_DECISION_STATUSES:
                continue

            outputs_total += 1
            by_kind["decision"]["total"] += 1
            duid = f"{ep.name}/{dec.id}"

            stale_reasons: list[str] = []
            for fkey in ("binding_status", "index_status", "provenance_status"):
                fval = dec.field_norm(fkey).strip().strip("*_`").upper()
                if fval in _STALE_FLAG_TOKENS:
                    stale_reasons.append(f"{fkey}:{fval}")
            if dec.flag("stale"):
                stale_reasons.append("stale_flag")
            dec_tags = [t.strip().upper() for t in re.split(r"[,\s]+", dec.field_norm("tags").strip("[]")) if t.strip()]
            for dt in dec_tags:
                if dt in _STALE_FLAG_TOKENS:
                    stale_reasons.append(f"tag:{dt}")

            has_ev_or_src = bool(_clean_nonempty(dec.field_norm("evidence")) or _clean_nonempty(dec.field_norm("source")))
            has_edge = any(_resolve_decision_uid(ref, ep.name) for ref in (*dec.supersedes(), *dec.amends()))
            is_linked = bool((has_ev_or_src or has_edge) and not stale_reasons)
            if is_linked:
                linked_count += 1
                by_kind["decision"]["linked"] += 1
                continue

            by_kind["decision"]["unlinked"] += 1
            if stale_reasons:
                stale_links += 1
                tier_rank = _TIER_STALE_BINDING
                reasons = stale_reasons
            else:
                tier_rank = _TIER_DONE_DECISION_UNLINKED
                reasons = ["no_provenance_anchor"]

            updated_epoch = _parse_output_epoch(
                dec.field_norm("date/time (ET)") or dec.field_norm("date/time") or dec.field_norm("date") or dec.field_norm("updated") or dec.field_norm("created"),
                fallback=dec_fallback_ep,
            )
            sev = dec.field_norm("severity").strip().strip("*_`").upper()
            unlinked_items.append(
                {
                    "uid": duid,
                    "kind": "decision",
                    "epic_id": ep.name,
                    "id": dec.id,
                    "title": " ".join((dec.title or dec.id).split()),
                    "status": eff_st,
                    "severity": sev if sev in _SEVERITY_RANK else "",
                    "severity_rank": _SEVERITY_RANK.get(sev, 4),
                    "tier": _TIER_LABELS[tier_rank],
                    "tier_rank": tier_rank,
                    "reasons": reasons,
                    "downstream_impact_count": _downstream_impact_count(duid),
                    "updated_epoch": float(updated_epoch),
                    "path": dec_rel,
                    "private": bool(is_priv),
                }
            )

        # (c) knowledge.py claim records (claims.yaml / AUTHORITY.json)
        claims_file = ep_data["audit_dir"] / "claims.yaml"
        try:
            claim_fallback_ep = claims_file.stat().st_mtime if claims_file.exists() else 0.0
        except OSError:
            claim_fallback_ep = 0.0

        for claim, aud_rel, is_priv in ep_data["claims"]:
            c_status = str(claim.get("status") or "").strip().lower()
            c_verdict = str(claim.get("verdict") or "").strip().lower()
            c_rev = str(claim.get("review_status") or "").strip().lower()
            if c_rev == "draft" or c_status == "draft":
                excluded_drafts += 1
                continue
            if c_status in _EXCLUDED_CARD_STATUSES or c_verdict in ("dropped", "rejected"):
                continue

            outputs_total += 1
            by_kind["claim"]["total"] += 1
            cid = str(claim["id"])
            cuid = f"{ep.name}/claim/{cid}"

            refs = claim.get("refs") if isinstance(claim.get("refs"), list) else []
            binding_problems: list[str] = []
            for ref in refs:
                if not isinstance(ref, dict):
                    binding_problems.append("NEEDS_REVIEW:invalid_ref")
                    continue
                try:
                    rpath = cs.safe(ep.root, ref["path"])
                    key = (str(rpath), ref["heading"])
                    if key not in section_cache:
                        if str(rpath) not in source_cache:
                            source_cache[str(rpath)] = rpath.read_bytes().decode("utf-8")
                        section_cache[key] = cs.sha(cs.section(source_cache[str(rpath)], ref["heading"]).encode("utf-8"))
                    if section_cache[key] != ref["sha256"]:
                        binding_problems.append(f"NEEDS_REVIEW:stale:{ref['path']}/{ref['heading']}")
                except (OSError, ValueError, KeyError) as exc:
                    binding_problems.append(f"NEEDS_REVIEW:{exc}")

            explicit_bs = str(claim.get("binding_status") or "").strip().upper()
            if explicit_bs == "NEEDS_REVIEW" and not binding_problems:
                binding_problems.append("NEEDS_REVIEW:explicit")

            binding_status = "NEEDS_REVIEW" if binding_problems else "CURRENT"
            is_linked = len(refs) > 0 and binding_status == "CURRENT"
            if is_linked:
                linked_count += 1
                by_kind["claim"]["linked"] += 1
                continue

            by_kind["claim"]["unlinked"] += 1
            if binding_problems:
                stale_links += 1
                tier_rank = _TIER_STALE_BINDING
                reasons = binding_problems
            else:
                tier_rank = _TIER_OPEN_CLAIM
                reasons = ["no_claim_refs"]

            updated_epoch = _parse_output_epoch(
                claim.get("updated") or claim.get("_registry_updated"),
                fallback=claim_fallback_ep,
            )
            sev = str(claim.get("severity") or "").strip().upper()
            unlinked_items.append(
                {
                    "uid": cuid,
                    "kind": "claim",
                    "epic_id": ep.name,
                    "id": cid,
                    "title": " ".join(str(claim.get("title") or cid).split()),
                    "status": c_verdict or c_status or "open",
                    "severity": sev if sev in _SEVERITY_RANK else "",
                    "severity_rank": _SEVERITY_RANK.get(sev, 4),
                    "tier": _TIER_LABELS[tier_rank],
                    "tier_rank": tier_rank,
                    "reasons": reasons,
                    "downstream_impact_count": _downstream_impact_count(cuid),
                    "updated_epoch": float(updated_epoch),
                    "path": aud_rel,
                    "private": bool(is_priv),
                }
            )

    unlinked_items.sort(
        key=lambda item: (
            int(item["tier_rank"]),
            int(item["severity_rank"]),
            -int(item["downstream_impact_count"]),
            -float(item["updated_epoch"]),
            str(item["uid"]),
        )
    )
    unlinked_total = len(unlinked_items)
    coverage_pct = 100.0 if outputs_total == 0 else round(100.0 * linked_count / outputs_total, 2)
    unlinked_tail = [
        {k: v for k, v in item.items() if k not in ("severity_rank", "tier_rank")}
        for item in unlinked_items[:eff_limit]
    ]

    return {
        "ok": True,
        "repo": str(root),
        "epic_filter": epic_filter,
        "exclude_private": bool(exclude_private),
        "outputs_total": outputs_total,
        "linked_count": linked_count,
        "unlinked_total": unlinked_total,
        "stale_links": stale_links,
        "excluded_drafts": excluded_drafts,
        "coverage_pct": coverage_pct,
        "limit": eff_limit,
        "truncated": unlinked_total > eff_limit,
        "unlinked_tail": unlinked_tail,
        "by_kind": by_kind,
        "elapsed_ms": round((time.perf_counter() - started) * 1000.0, 2),
    }


def format_provenance_coverage_text(report: dict[str, Any]) -> str:
    """Format a ``compute_provenance_coverage()`` report for clean CLI display."""
    cov = float(report.get("coverage_pct", 100.0))
    linked = int(report.get("linked_count", 0))
    total = int(report.get("outputs_total", 0))
    stale = int(report.get("stale_links", 0))
    drafts = int(report.get("excluded_drafts", 0))
    unlinked_total = int(report.get("unlinked_total", 0))
    scope_parts: list[str] = []
    if report.get("epic_filter"):
        scope_parts.append(f"epic={cns_security.sanitize_untrusted_text(str(report['epic_filter']))}")
    if report.get("exclude_private"):
        scope_parts.append("exclude_private=true")
    scope_suffix = f" ({', '.join(scope_parts)})" if scope_parts else ""
    lines = [
        f"cns knowledge coverage{scope_suffix}: {cov:.2f}% ({linked}/{total} linked · "
        f"unlinked={unlinked_total} · stale_links={stale} · excluded_drafts={drafts})"
    ]
    by_kind = report.get("by_kind") or {}
    kind_parts = [
        f"{k}={int(v.get('linked', 0))}/{int(v.get('total', 0))}"
        for k, v in by_kind.items()
        if isinstance(v, dict) and int(v.get("total", 0)) > 0
    ]
    if kind_parts:
        lines.append("By kind: " + " | ".join(kind_parts))

    tail = report.get("unlinked_tail") or []
    if not tail:
        lines.append("All outputs have valid provenance links.")
        return "\n".join(lines)

    lines.append(f"Top unlinked outputs ({len(tail)} of {unlinked_total}):")
    for item in tail:
        uid = cns_security.sanitize_untrusted_text(str(item.get("uid") or ""))
        kind = cns_security.sanitize_untrusted_text(str(item.get("kind") or ""))
        tier = cns_security.sanitize_untrusted_text(str(item.get("tier") or ""))
        sev = cns_security.sanitize_untrusted_text(str(item.get("severity") or "-"))
        impact_n = int(item.get("downstream_impact_count", 0))
        title = " ".join(cns_security.sanitize_untrusted_text(str(item.get("title") or "")).split())
        if len(title) > 64:
            title = title[:61].rstrip() + "..."
        reasons = ", ".join(
            cns_security.sanitize_untrusted_text(str(r)) for r in (item.get("reasons") or [])
        )
        lines.append(
            f"- {uid} [{kind} | {tier} | sev={sev} | impact={impact_n}] {title}"
            + (f" ({reasons})" if reasons else "")
        )
    if report.get("truncated"):
        lines.append(f"... ({unlinked_total - len(tail)} more unlinked item(s); pass --limit to show more)")
    return "\n".join(lines)


def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['inventory','query','impact','validate']);p.add_argument('--config');p.add_argument('--root');p.add_argument('--out');p.add_argument('--include',nargs='*');p.add_argument('--query',default='');p.add_argument('--offset',type=int,default=0);p.add_argument('--limit',type=int,default=10);a=p.parse_args()
    if a.offset<0 or not 1<=a.limit<=50:raise ValueError('offset >= 0 and limit 1..50 required')
    if a.command=='inventory':r=inventory(a.root,a.out,a.include)
    else:
        g=load(a.config)
        if a.command=='query':r=brief(g,a.query,a.offset,a.limit)
        elif a.command=='impact':r={'affected':impact(g,[a.query]),'caution':g['caution']}
        else:r={'records':len(g['records']),'edges':len(g['edges']),'problems':g['problems'],'notices':g['notices'],'legacy_context_links':g['legacy_unversioned_review_context']}
    print(json.dumps(r,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
