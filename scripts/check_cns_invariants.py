#!/usr/bin/env python3
"""Static AST and repository-hygiene invariant ratchets for EOS.

Runs in <1s using only the Python standard library. Enforces:
1. Zero-dependency import boundary in ``framework/``, ``scripts/``, and ``modules/`` (stdlib + PyYAML + sibling EOS modules),
   zero ``framework/ -> modules/`` imports, zero cross-module ``modules/A -> modules/B`` imports,
   tight relative/nested import containment, and targeted ``scripts/export_cns_tables_to_lean.py -> lean_audit`` allowlist.
2. Dangerous API bans across ``framework/``, ``scripts/``, and ``modules/`` (no ``eval``, ``exec``, ``pickle``,
   ``marshal``, unsafe ``yaml.load``, ``os.system``, ``os.popen``, ``subprocess(..., shell=True)``, runtime
   ``os.umask``, unallowlisted ``importlib.import_module`` / ``__import__``, or unallowlisted
   ``importlib.util.spec_from_file_location``).
3. Lock-order discipline: zero nested ``epic_lock`` + ``board_lock`` (in either order) in
   ``framework/`` and ``modules/``.
4. Dashboard & embed UI asset hygiene in ``framework/site_assets/``: no ``openDialogSafe``, no unsafe
   ``file:`` URI launches, zero external CDN ``<script>``/``<link>``/URL tags, and zero ``innerHTML`` /
   ``outerHTML`` / ``insertAdjacentHTML`` / ``document.write`` in ``cns-widget.js`` and ``embed.html``.
5. HTTP POST security gate enforcement in ``framework/cns_site.py``: mandatory ``_check_host``,
   ``_check_csrf``, and ``ctx.writable`` (including ``forced_readonly`` trust lock) across every
   mutating POST route.
6. ``ops`` PII/secret tracked-file gate: rejects Git-tracked private/CRM/ops export files or raw
   PII/secret leaks in tracked repo paths.
7. Invisible Unicode tag character ban (U+E0000..U+E007F) across tracked repository text files.
8. Core instruction template isolation & safety: ``instructions/AGENTS.example.md`` and
   ``instructions/CNS_AGENT_RULES.md`` stay free of optional theory-module terminology, and
   ``instructions/**/*.md`` peer templates forbid unsafe ``file://`` / ``file:`` links.
9. Public repository secret & local-path hygiene (D-20261205-03): ``specs/``, ``docs/``,
   ``framework/``, ``modules/``, ``plugins/``, ``scripts/``, ``README.md``, and ``QUICKSTART.md`` contain zero real API
   tokens, private keys, or local home-directory paths.
10. Formal verification sync (when ``formal/`` exists): every ``formal/tla/*.tla`` has a
   ``Models:`` header pointing to an existing repo file, and ``scripts/export_cns_tables_to_lean.py
   --check`` passes with zero drift.
"""

from __future__ import annotations

import ast
import os
import pathlib
import re
import subprocess
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
_FRAMEWORK_DIR = REPO_ROOT / "framework"
if str(_FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(_FRAMEWORK_DIR))

from cns_secret_patterns import (  # noqa: E402
    LOCAL_HOME_PATH_PATTERN,
    SECRET_PATTERNS as _CANONICAL_SECRET_PATTERNS,
)

ALLOWED_LOCAL_MODULES = {
    "_atomic",
    "epic_plugins",
    "paper_reconcile",
}

ALLOWED_SCRIPT_MODULE_IMPORTS: dict[str, set[str]] = {
    "scripts/export_cns_tables_to_lean.py": {
        "lean_audit",
        "modules.lean",
        "modules.lean.lean_audit",
        "modules.releases",
        "modules.releases.releases",
        "modules.trackers",
        "modules.trackers.bridge",
        "modules.github_bridge",
        "modules.github_bridge.bridge",
    },
}

ALLOWED_YAML_LOAD_FUNCS = {
    ("framework/cns_config.py", "yaml_safe_load"),
    ("framework/claim_store.py", "parse"),
}

ALLOWED_UMASK_FUNCS = {
    ("framework/_atomic.py", "_capture_default_file_mode"),
}

ALLOWED_IMPORTLIB_FILES = {
    "framework/cns_board.py",
    "framework/epic.py",
}

ALLOWED_SPEC_FROM_FILE_FILES = {
    "framework/cns_config.py",
    "framework/epic.py",
}

SKIP_DIRS = {
    ".git",
    ".cns-site",
    ".cns-board",
    ".cns-chat",
    ".cns-local",
    ".eos-site",
    ".eos-board",
    ".eos-chat",
    ".eos-local",
    ".pytest_cache",
    "__pycache__",
    ".private-provenance",
    "internal",
    ".lake",
    "node_modules",
}

THEORY_KEYWORDS = ("hypothes", "refut", "supersession", "derives_from", "contradicts")

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    *_CANONICAL_SECRET_PATTERNS,
    ("Local macOS/Linux user home path", LOCAL_HOME_PATH_PATTERN),
)

_BENIGN_DOC_DB_URL_RE = re.compile(
    r"^[a-z0-9+.-]+://(?:user|username|example):(?:pass|password|example)@(?:host|localhost|example\.com)\b",
    re.IGNORECASE,
)
_BENIGN_DOC_BEARER_RE = re.compile(
    r"^bearer\s+(?:token|example|placeholder)[/:]",
    re.IGNORECASE,
)

ALWAYS_ON_CONTEXT_BYTE_CEILINGS: tuple[tuple[str, int], ...] = (
    ("AGENTS.md", 16_000),
    ("instructions/CNS_AGENT_RULES.md", 75_000),
    ("instructions/AGENTS.example.md", 28_000),
    ("plugins/antigravity-swarmcns/rules/AGENTS.md", 4_000),
)
MAX_SKILL_FRONTMATTER_CHARS: int = 450
MAX_TOTAL_SKILL_FRONTMATTER_CHARS: int = 5_000

READONLY_POST_ROUTES: frozenset[str] = frozenset({"/api/rules-check"})

_READONLY_MUTATION_CALL_PREFIXES = (
    "_read_json_body",
    "invalidate_cache",
    "execute_action",
    "_invoke_control_endpoint",
    "save_",
    "post_message",
    "accept_",
    "decline_",
    "revoke_",
    "reclaim_",
    "create_",
    "apply_",
    "set_",
    "clear_",
    "start_new_phase",
)


def _rel(path: pathlib.Path, repo_root: pathlib.Path = REPO_ROOT) -> str:
    return path.relative_to(repo_root).as_posix()


def _stdlib_module_names() -> set[str]:
    # Include tomllib (Python 3.11+ stdlib) when running on Python 3.10 where
    # framework code guards `import tomllib` with a try/except ImportError fallback.
    names = getattr(sys, "stdlib_module_names", None)
    if names is not None:
        return set(names) | {"tomllib"}
    import pkgutil
    import sysconfig

    found = set(sys.builtin_module_names) | {"__future__", "msvcrt", "tomllib"}
    for key in ("stdlib", "platstdlib"):
        d = sysconfig.get_paths().get(key)
        if d:
            dirs = [d]
            dyn = pathlib.Path(d) / "lib-dynload"
            if dyn.is_dir():
                dirs.append(str(dyn))
            for mod in pkgutil.iter_modules(dirs):
                found.add(mod.name)
    return found


def _parsed_ast(
    py_file: pathlib.Path,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> ast.Module:
    if ast_cache is not None and py_file in ast_cache:
        return ast_cache[py_file]
    tree = ast.parse(py_file.read_text(encoding="utf-8"), str(py_file))
    if ast_cache is not None:
        ast_cache[py_file] = tree
    return tree


def _is_allowed_script_module_import(rel: str, module_name: str, imported_names: list[str] | None = None) -> bool:
    allowed = ALLOWED_SCRIPT_MODULE_IMPORTS.get(rel)
    if not allowed:
        return False
    if module_name in (
        "lean_audit",
        "modules.lean.lean_audit",
        "modules.releases.releases",
        "modules.trackers.bridge",
        "modules.github_bridge.bridge",
    ):
        return True
    if module_name == "modules.lean" and imported_names:
        return all(name == "lean_audit" for name in imported_names)
    if module_name == "modules.releases" and imported_names:
        return all(name == "releases" for name in imported_names)
    if module_name == "modules.trackers" and imported_names:
        return all(name == "bridge" for name in imported_names)
    if module_name == "modules.github_bridge" and imported_names:
        return all(name == "bridge" for name in imported_names)
    return False


def check_zero_dep_imports(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    stdlib = _stdlib_module_names()
    framework_dir = repo_root / "framework"
    scripts_dir = repo_root / "scripts"
    modules_dir = repo_root / "modules"
    framework_stems = {p.stem for p in framework_dir.rglob("*.py")} if framework_dir.is_dir() else set()
    allowed_local = (
        framework_stems
        | ({p.stem for p in scripts_dir.rglob("*.py")} if scripts_dir.is_dir() else set())
        | ALLOWED_LOCAL_MODULES
    )
    module_stems_by_name: dict[str, set[str]] = {}
    if modules_dir.is_dir():
        for mod_sub in sorted(modules_dir.iterdir()):
            if mod_sub.is_dir() and not mod_sub.name.startswith("."):
                module_stems_by_name[mod_sub.name] = {
                    p.stem for p in mod_sub.rglob("*.py") if "__pycache__" not in p.parts
                }
    all_module_stems = set().union(*module_stems_by_name.values()) if module_stems_by_name else set()
    exclusive_module_stems = all_module_stems - framework_stems - stdlib - ALLOWED_LOCAL_MODULES

    for subdir in (framework_dir, scripts_dir):
        if not subdir.is_dir():
            continue
        for py_file in sorted(subdir.rglob("*.py")):
            if "__pycache__" in py_file.parts:
                continue
            rel = _rel(py_file, repo_root)
            depth = len(py_file.relative_to(subdir).parts)
            tree = _parsed_ast(py_file, ast_cache)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        if subdir == scripts_dir and _is_allowed_script_module_import(rel, alias.name):
                            continue
                        if subdir == framework_dir and (
                            top == "modules" or top in module_stems_by_name or top in exclusive_module_stems
                        ):
                            errors.append(f"Forbidden framework/ -> modules/ import {alias.name!r} in {rel}:{node.lineno}")
                        elif top not in stdlib and top != "yaml" and top not in allowed_local:
                            errors.append(f"Disallowed import {top!r} in {rel}:{node.lineno}")
                elif isinstance(node, ast.ImportFrom):
                    if node.level > 0:
                        if node.level > depth:
                            errors.append(
                                f"Forbidden escaping relative import (level={node.level}) in {rel}:{node.lineno}"
                            )
                            continue
                        mod_parts = node.module.split(".") if node.module else []
                        if subdir == framework_dir and (
                            "modules" in mod_parts
                            or (mod_parts and (mod_parts[0] in module_stems_by_name or mod_parts[0] in exclusive_module_stems))
                        ):
                            errors.append(
                                f"Forbidden framework/ -> modules/ relative import {node.module!r} in {rel}:{node.lineno}"
                            )
                            continue
                        if node.level == depth:
                            targets = [mod_parts[0]] if mod_parts else [a.name.split(".")[0] for a in node.names]
                            for t in targets:
                                if subdir == framework_dir and (
                                    t == "modules" or t in module_stems_by_name or t in exclusive_module_stems
                                ):
                                    errors.append(
                                        f"Forbidden framework/ -> modules/ relative import {t!r} in {rel}:{node.lineno}"
                                    )
                                elif t not in stdlib and t != "yaml" and t not in allowed_local:
                                    errors.append(f"Disallowed relative import {t!r} in {rel}:{node.lineno}")
                    elif node.module:
                        top = node.module.split(".")[0]
                        imported_names = [a.name for a in node.names]
                        if subdir == scripts_dir and _is_allowed_script_module_import(rel, node.module, imported_names):
                            continue
                        if subdir == framework_dir and (
                            top == "modules" or top in module_stems_by_name or top in exclusive_module_stems
                        ):
                            errors.append(f"Forbidden framework/ -> modules/ from-import {node.module!r} in {rel}:{node.lineno}")
                        elif top not in stdlib and top != "yaml" and top not in allowed_local:
                            errors.append(f"Disallowed from-import {top!r} in {rel}:{node.lineno}")

    if modules_dir.is_dir():
        for mod_name, own_stems in sorted(module_stems_by_name.items()):
            mod_dir = modules_dir / mod_name
            other_module_names = set(module_stems_by_name.keys()) - {mod_name}
            other_stems = (
                set().union(*(stems for other, stems in module_stems_by_name.items() if other != mod_name))
                - own_stems
                - framework_stems
                - stdlib
            )
            allowed_for_mod = framework_stems | ALLOWED_LOCAL_MODULES | own_stems
            for py_file in sorted(mod_dir.rglob("*.py")):
                if "__pycache__" in py_file.parts:
                    continue
                rel = _rel(py_file, repo_root)
                depth = len(py_file.relative_to(mod_dir).parts)
                tree = _parsed_ast(py_file, ast_cache)
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            parts = alias.name.split(".")
                            top = parts[0]
                            if top == "modules" or top in other_module_names or top in other_stems:
                                errors.append(f"Forbidden cross-module import {alias.name!r} in {rel}:{node.lineno}")
                            elif top not in stdlib and top != "yaml" and top not in allowed_for_mod:
                                errors.append(f"Disallowed import {top!r} in {rel}:{node.lineno}")
                    elif isinstance(node, ast.ImportFrom):
                        if node.level > 0:
                            if node.level > depth:
                                errors.append(
                                    f"Forbidden escaping relative import (level={node.level}) in {rel}:{node.lineno}"
                                )
                                continue
                            mod_parts = node.module.split(".") if node.module else []
                            if "modules" in mod_parts or (
                                mod_parts and (mod_parts[0] in other_module_names or mod_parts[0] in other_stems)
                            ):
                                errors.append(
                                    f"Forbidden cross-module relative import {node.module!r} in {rel}:{node.lineno}"
                                )
                                continue
                            if node.level == depth:
                                targets = [mod_parts[0]] if mod_parts else [a.name.split(".")[0] for a in node.names]
                                for t in targets:
                                    if t == "modules" or t in other_module_names or t in other_stems:
                                        errors.append(
                                            f"Forbidden cross-module relative import {t!r} in {rel}:{node.lineno}"
                                        )
                                    elif t not in stdlib and t != "yaml" and t not in allowed_for_mod:
                                        errors.append(f"Disallowed relative import {t!r} in {rel}:{node.lineno}")
                        elif node.module:
                            parts = node.module.split(".")
                            top = parts[0]
                            if top == "modules" or top in other_module_names or top in other_stems:
                                errors.append(f"Forbidden cross-module from-import {node.module!r} in {rel}:{node.lineno}")
                            elif top not in stdlib and top != "yaml" and top not in allowed_for_mod:
                                errors.append(f"Disallowed from-import {top!r} in {rel}:{node.lineno}")


def _check_dangerous_apis_in_file(
    py_file: pathlib.Path,
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    rel = _rel(py_file, repo_root)
    tree = _parsed_ast(py_file, ast_cache)

    class Visitor(ast.NodeVisitor):
        def __init__(self) -> None:
            self.fn_stack: list[str] = []

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            self.fn_stack.append(node.name)
            self.generic_visit(node)
            self.fn_stack.pop()

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
            self.fn_stack.append(node.name)
            self.generic_visit(node)
            self.fn_stack.pop()

        def visit_Import(self, node: ast.Import) -> None:
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top in ("pickle", "marshal"):
                    errors.append(f"Forbidden serialization module {top!r} in {rel}:{node.lineno}")
            self.generic_visit(node)

        def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
            if node.module and node.module.split(".")[0] in ("pickle", "marshal"):
                errors.append(f"Forbidden serialization import {node.module!r} in {rel}:{node.lineno}")
            if node.module == "importlib.util":
                for alias in node.names:
                    if alias.name in ("spec_from_file_location", "*") and rel not in ALLOWED_SPEC_FROM_FILE_FILES:
                        errors.append(f"Unallowlisted importlib.util.spec_from_file_location() in {rel}:{node.lineno}")
            elif node.module == "importlib":
                for alias in node.names:
                    if alias.name in ("import_module", "*") and rel not in ALLOWED_IMPORTLIB_FILES:
                        errors.append(f"Unallowlisted importlib.import_module() in {rel}:{node.lineno}")
            self.generic_visit(node)

        def visit_Attribute(self, node: ast.Attribute) -> None:
            if node.attr == "spec_from_file_location" and rel not in ALLOWED_SPEC_FROM_FILE_FILES:
                errors.append(f"Unallowlisted importlib.util.spec_from_file_location() in {rel}:{node.lineno}")
            self.generic_visit(node)

        def visit_Call(self, node: ast.Call) -> None:
            cur_fn = self.fn_stack[-1] if self.fn_stack else "<module>"
            func = node.func
            if isinstance(func, ast.Name):
                if func.id in ("eval", "exec", "__import__"):
                    errors.append(f"Forbidden builtin {func.id}() in {rel}:{node.lineno}")
                elif func.id == "spec_from_file_location" and rel not in ALLOWED_SPEC_FROM_FILE_FILES:
                    errors.append(f"Unallowlisted importlib.util.spec_from_file_location() in {rel}:{node.lineno}")
                elif func.id == "import_module" and rel not in ALLOWED_IMPORTLIB_FILES:
                    errors.append(f"Unallowlisted importlib.import_module() in {rel}:{node.lineno}")
                elif func.id == "getattr" and len(node.args) >= 2:
                    attr_arg = node.args[1]
                    if isinstance(attr_arg, ast.Constant) and isinstance(attr_arg.value, str):
                        target_attr = attr_arg.value
                        if target_attr in ("eval", "exec", "__import__", "system", "popen"):
                            errors.append(f"Forbidden dynamic getattr({target_attr!r}) in {rel}:{node.lineno}")
                        elif target_attr == "spec_from_file_location" and rel not in ALLOWED_SPEC_FROM_FILE_FILES:
                            errors.append(f"Unallowlisted dynamic spec_from_file_location in {rel}:{node.lineno}")
                        elif target_attr == "import_module" and rel not in ALLOWED_IMPORTLIB_FILES:
                            errors.append(f"Unallowlisted dynamic import_module in {rel}:{node.lineno}")
            elif isinstance(func, ast.Attribute):
                owner = func.value.id if isinstance(func.value, ast.Name) else ""
                attr = func.attr
                if owner == "builtins" and attr in ("eval", "exec", "__import__"):
                    errors.append(f"Forbidden builtins.{attr}() in {rel}:{node.lineno}")
                elif owner == "os" and attr in ("system", "popen"):
                    errors.append(f"Forbidden os.{attr}() in {rel}:{node.lineno}")
                elif owner == "os" and attr == "umask":
                    if (rel, cur_fn) not in ALLOWED_UMASK_FUNCS:
                        errors.append(f"Forbidden runtime os.umask() in {rel}:{node.lineno} ({cur_fn})")
                elif owner == "yaml" and attr == "load":
                    if (rel, cur_fn) not in ALLOWED_YAML_LOAD_FUNCS:
                        errors.append(f"Forbidden yaml.load() in {rel}:{node.lineno} (use cns_config.yaml_safe_load)")
                elif owner == "importlib" and attr == "import_module":
                    if rel not in ALLOWED_IMPORTLIB_FILES:
                        errors.append(f"Unallowlisted importlib.import_module() in {rel}:{node.lineno}")
                elif owner in ("pickle", "marshal"):
                    errors.append(f"Forbidden {owner}.{attr}() in {rel}:{node.lineno}")
                elif attr in ("run", "Popen", "call", "check_call", "check_output"):
                    for kw in node.keywords:
                        if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                            errors.append(f"Forbidden subprocess shell=True in {rel}:{node.lineno}")
            self.generic_visit(node)

    Visitor().visit(tree)


def check_dangerous_apis(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    for subdir in ("framework", "scripts", "modules"):
        root = repo_root / subdir
        if not root.is_dir():
            continue
        for py_file in sorted(root.rglob("*.py")):
            if "__pycache__" in py_file.parts:
                continue
            _check_dangerous_apis_in_file(py_file, errors, repo_root=repo_root, ast_cache=ast_cache)


def check_lock_ordering(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Forbid nested cross-lock acquisition across epic_lock, board_lock, recall_index_lock, ingest_state_lock, and otlp_lock."""
    scan_dirs = [repo_root / "framework", repo_root / "modules"]
    lock_aliases = {
        "epic_lock": "epic_lock",
        "board_lock": "board_lock",
        "recall_index_lock": "recall_index_lock",
        "ingest_state_lock": "ingest_state_lock",
        "_ingest_state_lock": "ingest_state_lock",
        "otlp_lock": "otlp_lock",
        "results_ledger_lock": "results_ledger_lock",
        "_reflex_state_lock": "reflex_state_lock",
        "skills_lock": "skills_lock",
        "autopilot_status_lock": "autopilot_status_lock",
        "mandate_lock": "mandate_lock",
        "decision_ledger_lock": "decision_ledger_lock",
        "cross_repo_lock": "cross_repo_lock",
        "autopilot_dispatch_lock": "autopilot_dispatch_lock",
        "autopilot_quarantine_lock": "autopilot_quarantine_lock",
        "autopilot_fuse_lock": "autopilot_fuse_lock",
        "worktree_lineage_lock": "worktree_lineage_lock",
        "_schedule_state_lock": "schedule_state_lock",
        "schedule_state_lock": "schedule_state_lock",
        "autopilot_journal_lock": "autopilot_journal_lock",
        "wave_history_lock": "wave_history_lock",
        "autopilot_prs_lock": "autopilot_prs_lock",
        "_flight_recorder_lock": "flight_recorder_lock",
        "_remote_transport_lock": "remote_transport_lock",
        "_repo_claim_lock": "repo_claim_lock",
        "_guard_lock": "guard_lock",
        "_skill_waivers_lock": "skill_waivers_lock",
        "_local_file_lock": "local_file_lock",
        "housekeep_lock": "housekeep_lock",
        "chain_lock": "chain_lock",
        "followon_lock": "followon_lock",
    }

    def _lock_kind(withitem: ast.withitem) -> str | None:
        expr = withitem.context_expr
        if not isinstance(expr, ast.Call):
            return None
        func = expr.func
        name = func.id if isinstance(func, ast.Name) else (func.attr if isinstance(func, ast.Attribute) else "")
        return lock_aliases.get(name)

    for base_dir in scan_dirs:
        if not base_dir.is_dir():
            continue
        for py_file in sorted(base_dir.rglob("*.py")):
            if "__pycache__" in py_file.parts:
                continue
            rel = _rel(py_file, repo_root)
            tree = _parsed_ast(py_file, ast_cache)

            class LockVisitor(ast.NodeVisitor):
                def __init__(self) -> None:
                    self.active_locks: list[str] = []

                def visit_With(self, node: ast.With) -> None:
                    entered: list[str] = []
                    for item in node.items:
                        lk = _lock_kind(item)
                        if lk:
                            if self.active_locks and any(prev != lk for prev in self.active_locks):
                                # repo_claim_lock is strictly ordered as an outer lock wrapping epic_lock only (CTL-01).
                                allowed_outer = lk == "epic_lock" and self.active_locks == ["repo_claim_lock"]
                                if not allowed_outer:
                                    errors.append(
                                        f"Nested cross-lock ({' -> '.join(self.active_locks)} -> {lk}) in {rel}:{node.lineno}"
                                    )
                            entered.append(lk)
                            self.active_locks.append(lk)
                    self.generic_visit(node)
                    for _ in entered:
                        self.active_locks.pop()

            LockVisitor().visit(tree)


_ALLOWED_XML_NS_PREFIXES = (
    "http://www.w3.org/2000/svg",
    "http://www.w3.org/1999/xhtml",
    "http://www.w3.org/1999/xlink",
)


def check_site_assets(
    errors: list[str],
    *,
    assets_dir: pathlib.Path | None = None,
    repo_root: pathlib.Path = REPO_ROOT,
) -> None:
    target_dir = assets_dir if assets_dir is not None else (repo_root / "framework" / "site_assets")
    if not target_dir.is_dir():
        return
    cdn_tag_re = re.compile(r"<(?:script|link|img|iframe)\b[^>]+(?:src|href)\s*=\s*['\"](?:https?:)?//", re.IGNORECASE)
    external_url_re = re.compile(
        r"(?:https?://[A-Za-z0-9.-]+(?:/[^\s'\"`)]*)?|['\"]//[A-Za-z0-9.-]+\.[A-Za-z]{2,}/|@import\s+(?:url\s*\(\s*)?['\"]?(?:https?:)?//|\bimportScripts\s*\()",
        re.IGNORECASE,
    )
    dom_html_sink_re = re.compile(r"\b(?:innerHTML|outerHTML|insertAdjacentHTML|document\.write(?:ln)?)\b")
    file_open_re = re.compile(r"window\.open\s*\(\s*['\"]file:", re.IGNORECASE)
    for asset in sorted(target_dir.rglob("*")):
        if not asset.is_file():
            continue
        rel = _rel(asset, repo_root) if asset.is_relative_to(repo_root) else str(asset)
        text = asset.read_text(encoding="utf-8", errors="replace")
        if "openDialogSafe" in text:
            errors.append(f"Deprecated openDialogSafe reference found in {rel}")
        if file_open_re.search(text):
            errors.append(f"Unsafe window.open('file:...') found in {rel}")
        if asset.suffix in (".html", ".htm") and cdn_tag_re.search(text):
            errors.append(f"External CDN <script>/<link> tag found in {rel}")
        if asset.suffix == ".js" and re.search(r"</script\b", text, re.IGNORECASE):
            errors.append(f"Raw </script> closing tag found in inline JS asset {rel} (breaks inline <script> parsing)")
        if asset.suffix == ".css" and re.search(r"</style\b", text, re.IGNORECASE):
            errors.append(f"Raw </style> closing tag found in inline CSS asset {rel} (breaks inline <style> parsing)")
        if asset.name in ("cns-widget.js", "embed.html"):
            sink_m = dom_html_sink_re.search(text)
            if sink_m:
                errors.append(f"Forbidden DOM HTML sink {sink_m.group(0)!r} in embed asset {rel}")
            cdn_m = cdn_tag_re.search(text)
            if cdn_m:
                errors.append(f"Forbidden external CDN/URL reference {cdn_m.group(0)!r} in embed asset {rel}")
            else:
                for url_m in external_url_re.finditer(text):
                    matched_url = url_m.group(0)
                    if matched_url.startswith(_ALLOWED_XML_NS_PREFIXES):
                        continue
                    errors.append(f"Forbidden external CDN/URL reference {matched_url!r} in embed asset {rel}")
                    break


def _is_early_self_check_guard(stmt: ast.stmt, method_name: str) -> bool:
    """Return True if ``stmt`` is ``if not self.<method_name>(...): ... return``."""
    if not isinstance(stmt, ast.If):
        return False
    test = stmt.test
    if not (isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not) and isinstance(test.operand, ast.Call)):
        return False
    func = test.operand.func
    if not (isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id == "self" and func.attr == method_name):
        return False
    return any(isinstance(s, ast.Return) for s in stmt.body)


def _is_early_writable_guard(stmt: ast.stmt) -> bool:
    """Return True if ``stmt`` is ``if not ctx.writable: ... return``."""
    if not isinstance(stmt, ast.If):
        return False
    test = stmt.test
    if not (
        isinstance(test, ast.UnaryOp)
        and isinstance(test.op, ast.Not)
        and isinstance(test.operand, ast.Attribute)
        and isinstance(test.operand.value, ast.Name)
        and test.operand.value.id == "ctx"
        and test.operand.attr == "writable"
    ):
        return False
    return any(isinstance(s, ast.Return) for s in stmt.body)


def _stmt_call_names(stmt: ast.AST) -> list[str]:
    names: list[str] = []
    for node in ast.walk(stmt):
        if isinstance(node, ast.Call):
            fn = node.func
            if isinstance(fn, ast.Name):
                names.append(fn.id)
            elif isinstance(fn, ast.Attribute):
                names.append(fn.attr)
    return names


def _extract_route_literals(test: ast.expr) -> list[str] | None:
    """Return matched route path literal(s) if ``test`` inspects ``route_path`` or ``parsed.path``."""
    def _is_route_var(expr: ast.expr) -> bool:
        if isinstance(expr, ast.Name) and expr.id == "route_path":
            return True
        return (
            isinstance(expr, ast.Attribute)
            and isinstance(expr.value, ast.Name)
            and expr.value.id == "parsed"
            and expr.attr == "path"
        )

    if isinstance(test, ast.Compare) and len(test.ops) == 1 and len(test.comparators) == 1:
        op = test.ops[0]
        left, right = test.left, test.comparators[0]
        if isinstance(op, ast.Eq) and _is_route_var(left) and isinstance(right, ast.Constant) and isinstance(right.value, str):
            return [right.value]
        if isinstance(op, ast.In) and _is_route_var(left) and isinstance(right, (ast.Tuple, ast.List, ast.Set)):
            vals = [e.value for e in right.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            if len(vals) == len(right.elts) and vals:
                return vals
    return None


def _is_repo_prefix_dispatch_if(test: ast.expr) -> bool:
    return (
        isinstance(test, ast.Call)
        and isinstance(test.func, ast.Attribute)
        and test.func.attr == "startswith"
        and isinstance(test.func.value, ast.Attribute)
        and isinstance(test.func.value.value, ast.Name)
        and test.func.value.value.id == "parsed"
        and test.func.value.attr == "path"
    )


def check_eos_site_post_gates(
    errors: list[str],
    *,
    site_path: pathlib.Path | None = None,
    repo_root: pathlib.Path = REPO_ROOT,
) -> None:
    """Verify every POST route in ``framework/cns_site.py`` enforces ``_check_host``, ``_check_csrf``, and ``writable``."""
    target = site_path if site_path is not None else (repo_root / "framework" / "cns_site.py")
    if not target.is_file():
        return
    rel = _rel(target, repo_root) if target.is_relative_to(repo_root) else str(target)
    tree = ast.parse(target.read_text(encoding="utf-8"), str(target))

    repo_ctx_init: ast.FunctionDef | None = None
    do_post_fn: ast.FunctionDef | None = None
    handle_post_fn: ast.FunctionDef | None = None
    other_write_handlers: dict[str, ast.FunctionDef] = {}

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "_RepoContext":
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == "__init__":
                    repo_ctx_init = item
        elif isinstance(node, ast.FunctionDef):
            if node.name == "do_POST":
                do_post_fn = node
            elif node.name == "_handle_post":
                handle_post_fn = node
            elif node.name in ("do_PUT", "do_DELETE", "do_PATCH"):
                other_write_handlers[node.name] = node

    if repo_ctx_init is None:
        errors.append(f"Missing _RepoContext.__init__ in {rel}")
    else:
        writable_ok = False
        for node in ast.walk(repo_ctx_init):
            if isinstance(node, ast.Assign):
                for tgt in node.targets:
                    if (
                        isinstance(tgt, ast.Attribute)
                        and isinstance(tgt.value, ast.Name)
                        and tgt.value.id == "self"
                        and tgt.attr == "writable"
                    ):
                        val_names = {n.id for n in ast.walk(node.value) if isinstance(n, ast.Name)}
                        if "forced_readonly" in val_names:
                            writable_ok = True
        if not writable_ok:
            errors.append(f"_RepoContext.__init__ must gate self.writable with forced_readonly in {rel}")

    if do_post_fn is None:
        errors.append(f"Missing do_POST handler in {rel}")
    else:
        calls_handle_post = any(
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Name)
            and n.func.value.id == "self"
            and n.func.attr == "_handle_post"
            for n in ast.walk(do_post_fn)
        )
        has_host = any(_is_early_self_check_guard(s, "_check_host") for s in do_post_fn.body)
        if not calls_handle_post and not has_host:
            errors.append(f"do_POST must delegate to self._handle_post() or guard with self._check_host() in {rel}")

    for mname, fn in sorted(other_write_handlers.items()):
        if not any(_is_early_self_check_guard(s, "_check_host") for s in fn.body):
            errors.append(f"{mname} must guard with self._check_host() in {rel}:{fn.lineno}")

    if handle_post_fn is None:
        errors.append(f"Missing _handle_post handler in {rel}")
        return

    body = handle_post_fn.body
    host_guard_idx = next((idx for idx, s in enumerate(body) if _is_early_self_check_guard(s, "_check_host")), None)
    if host_guard_idx is None:
        errors.append(f"_handle_post missing mandatory top-level `if not self._check_host(): return` in {rel}:{handle_post_fn.lineno}")
        return

    route_count = 0

    def _validate_post_stmts(stmts: list[ast.stmt], *, top_level: bool) -> None:
        nonlocal route_count
        for idx, stmt in enumerate(stmts):
            if not isinstance(stmt, ast.If):
                if not top_level:
                    for cname in _stmt_call_names(stmt):
                        if any(cname.startswith(pfx) for pfx in _READONLY_MUTATION_CALL_PREFIXES):
                            errors.append(
                                f"POST fallback else-branch calls {cname}() outside route gate in {rel}:{stmt.lineno}"
                            )
                continue
            if top_level and _is_early_self_check_guard(stmt, "_check_host"):
                continue
            if _is_repo_prefix_dispatch_if(stmt.test):
                if top_level and idx < host_guard_idx:
                    errors.append(f"Portfolio path dispatch precedes _check_host() in {rel}:{stmt.lineno}")
                # Still inspect any elif chain attached to repo prefix dispatch (plain `else:` is allowed)
                if stmt.orelse and all(isinstance(s, ast.If) for s in stmt.orelse):
                    _validate_post_stmts(stmt.orelse, top_level=False)
                continue
            routes = _extract_route_literals(stmt.test)
            if routes is None:
                # Reject any hidden route_path / parsed.path dispatch that bypasses literal routing
                test_text_names = {n.id for n in ast.walk(stmt.test) if isinstance(n, ast.Name)}
                if "route_path" in test_text_names or (
                    isinstance(stmt.test, ast.Call)
                    and any(isinstance(n, ast.Name) and n.id in ("route_path", "parsed") for n in ast.walk(stmt.test))
                ):
                    errors.append(f"Unrecognized POST route dispatch condition in {rel}:{stmt.lineno}")
                if stmt.body:
                    _validate_post_stmts([s for s in stmt.body if isinstance(s, ast.If)], top_level=False)
                if stmt.orelse:
                    _validate_post_stmts(stmt.orelse, top_level=False)
                continue

            if top_level and idx < host_guard_idx:
                errors.append(f"POST route {routes} precedes _check_host() in {rel}:{stmt.lineno}")
            route_count += 1

            csrf_idx = next((i for i, s in enumerate(stmt.body) if _is_early_self_check_guard(s, "_check_csrf")), None)
            writable_idx = next((i for i, s in enumerate(stmt.body) if _is_early_writable_guard(s)), None)

            if csrf_idx is None:
                errors.append(f"POST route {routes} missing mandatory `if not self._check_csrf(ctx): return` in {rel}:{stmt.lineno}")

            all_readonly = all(r in READONLY_POST_ROUTES for r in routes)
            if all_readonly:
                for sub in stmt.body:
                    for cname in _stmt_call_names(sub):
                        if any(cname.startswith(pfx) for pfx in _READONLY_MUTATION_CALL_PREFIXES):
                            errors.append(
                                f"Read-only POST route {routes} calls mutating helper {cname}() without ctx.writable in {rel}:{sub.lineno}"
                            )
            else:
                if writable_idx is None:
                    errors.append(f"Mutating POST route {routes} missing mandatory `if not ctx.writable: ... return` in {rel}:{stmt.lineno}")

            gate_limit = max(i for i in (csrf_idx, writable_idx) if i is not None) if (csrf_idx is not None or writable_idx is not None) else 0
            for i, sub in enumerate(stmt.body):
                if i >= gate_limit:
                    break
                if i in (csrf_idx, writable_idx):
                    continue
                for cname in _stmt_call_names(sub):
                    if any(cname.startswith(pfx) for pfx in _READONLY_MUTATION_CALL_PREFIXES):
                        errors.append(
                            f"POST route {routes} calls {cname}() BEFORE _check_csrf/writable gate in {rel}:{sub.lineno}"
                        )

            if stmt.orelse:
                _validate_post_stmts(stmt.orelse, top_level=False)

    _validate_post_stmts(body, top_level=True)

    if route_count == 0:
        errors.append(f"No POST routes discovered in _handle_post in {rel}")


_OPS_TRACKED_FORBIDDEN_DIRS = frozenset({
    ".cns-local",
    ".cns-board",
    ".cns-chat",
    ".cns-site",
    ".eos-local",
    "internal",
    ".private-provenance",
    ".eos-board",
    ".eos-chat",
    ".eos-site",
    "founder-private",
})
_OPS_TRACKED_ENV_ALLOWLIST = frozenset({".env.example", ".env.sample", ".env.template"})
_OPS_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
_OPS_SYNTHETIC_DOMAIN_SUFFIXES = (".example", ".example.com", ".example.org", ".example.net", ".invalid", ".test", ".localhost")
_OPS_SYNTHETIC_EMAILS = frozenset({"noreply@anthropic.com", "noreply@openai.com"})
_OPS_PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("US phone number", re.compile(r"(?<![\d-])(?:\+?1[-.\s])?(?:\(\d{3}\)[-.\s]?|\d{3}[-.\s])\d{3}[-.\s]\d{4}(?![\d-])")),
    ("International phone number", re.compile(r"(?<![\w-])\+[1-9]\d{0,2}[-.\s]\d{2,4}[-.\s]\d{3,4}[-.\s]\d{3,4}(?![\w-])")),
    ("Postal street address", re.compile(r"(?i)\b\d{1,5}\s+(?:[A-Z][a-zA-Z0-9]+\s+){1,3}(?:Street|St\.?|Avenue|Ave\.?|Boulevard|Blvd\.?|Road|Rd\.?|Drive|Dr\.?|Lane|Ln\.?|Way|Court|Ct\.?)\b")),
)


def _git_tracked_files(repo_root: pathlib.Path) -> list[str]:
    res = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files"],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        return []
    return [line.strip() for line in res.stdout.splitlines() if line.strip()]


def check_ops_pii_tracked_gate(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    tracked_files: list[str] | None = None,
) -> None:
    """Reject Git-tracked private/CRM/ops files and unredacted PII or secret leaks in tracked ops/CRM paths."""
    files = tracked_files if tracked_files is not None else _git_tracked_files(repo_root)
    export_name_re = re.compile(r"^(?:ops[-_]export|crm[-_]export|pii[-_]dump).*\.(?:json|csv|ya?ml|md|txt)$", re.IGNORECASE)
    crm_or_ops_data_re = re.compile(r"^(?:CRM-[^/]+\.md|(?:ops|crm)[-_][^/]*\.(?:json|csv|ya?ml))$", re.IGNORECASE)

    for rel in files:
        norm = rel.replace("\\", "/")
        parts = pathlib.PurePosixPath(norm).parts
        lowered_parts = [p.lower() for p in parts]
        fname = parts[-1] if parts else ""
        fname_low = fname.lower()

        if any(part in _OPS_TRACKED_FORBIDDEN_DIRS for part in lowered_parts):
            errors.append(f"Forbidden Git-tracked private/ops path: {norm}")
            continue
        if fname_low.endswith((".pem", ".key", ".p12")):
            errors.append(f"Forbidden Git-tracked private key file: {norm}")
            continue
        if (fname_low == ".env" or fname_low.startswith(".env.")) and fname_low not in _OPS_TRACKED_ENV_ALLOWLIST:
            errors.append(f"Forbidden Git-tracked .env file: {norm}")
            continue
        if export_name_re.match(fname):
            errors.append(f"Forbidden Git-tracked ops/CRM PII export file: {norm}")
            continue

        # Scan non-example, non-test, non-doc tracked CRM-* cards or ops/crm data files for raw PII/secrets
        top_dir = lowered_parts[0] if lowered_parts else ""
        if top_dir in ("examples", "tests", "docs", "formal"):
            continue
        if not crm_or_ops_data_re.match(fname):
            continue
        full_path = repo_root / norm
        if not full_path.is_file():
            continue
        try:
            text = full_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for em in _OPS_EMAIL_RE.finditer(line):
                full_email = em.group(0).lower()
                domain = em.group(1).lower()
                if (
                    full_email not in _OPS_SYNTHETIC_EMAILS
                    and not domain.endswith(_OPS_SYNTHETIC_DOMAIN_SUFFIXES)
                    and not full_email.endswith("users.noreply.github.com")
                ):
                    errors.append(f"Unredacted email PII in tracked {norm}:{lineno}")
            for label, pat in (*_OPS_PII_PATTERNS, *SECRET_PATTERNS):
                if pat.search(line):
                    errors.append(f"Unredacted {label} in tracked {norm}:{lineno}")


_UNICODE_TAG_RE = re.compile(r"[\U000E0000-\U000E007F]")


def check_unicode_tags(errors: list[str]) -> None:
    skip_exts = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip", ".jar", ".woff2"}
    for dirpath, dirnames, filenames in os.walk(REPO_ROOT, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        cur_dir = pathlib.Path(dirpath)
        for fname in sorted(filenames):
            path = cur_dir / fname
            if path.suffix.lower() in skip_exts:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if _UNICODE_TAG_RE.search(text):
                errors.append(f"Invisible Unicode tag characters (U+E0000..U+E007F) in {_rel(path)}")


def check_core_instruction_isolation(errors: list[str]) -> None:
    for rel in ("instructions/AGENTS.example.md", "instructions/CNS_AGENT_RULES.md"):
        p = REPO_ROOT / rel
        if not p.is_file():
            continue
        lowered = p.read_text(encoding="utf-8").lower()
        hits = [kw for kw in THEORY_KEYWORDS if kw in lowered]
        if hits:
            errors.append(f"Optional theory keywords {hits} leaked into {rel}")

    instructions_dir = REPO_ROOT / "instructions"
    if instructions_dir.is_dir():
        unsafe_file_link_re = re.compile(r"(?:file://|\]\(\s*file:|href\s*=\s*['\"]?file:)", re.IGNORECASE)
        for md_file in sorted(instructions_dir.rglob("*.md")):
            text = md_file.read_text(encoding="utf-8")
            for lineno, line in enumerate(text.splitlines(), 1):
                if unsafe_file_link_re.search(line):
                    errors.append(f"Unsafe file:// link in peer Markdown template {_rel(md_file)}:{lineno}")


def _is_benign_doc_secret_match(label: str, matched_text: str) -> bool:
    if label == "Database credential URL" and _BENIGN_DOC_DB_URL_RE.match(matched_text):
        return True
    if label == "Bearer token" and _BENIGN_DOC_BEARER_RE.match(matched_text):
        return True
    return False


def check_public_secret_hygiene(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
) -> None:
    scan_targets = [
        repo_root / "specs",
        repo_root / "docs",
        repo_root / "framework",
        repo_root / "modules",
        repo_root / "plugins",
        repo_root / "scripts",
        repo_root / "README.md",
        repo_root / "QUICKSTART.md",
        repo_root / "AGENTS.md",
        repo_root / "CLA.md",
        repo_root / "CONTRIBUTING.md",
        repo_root / "SECURITY.md",
    ]
    skip_exts = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".svg"}
    files: list[pathlib.Path] = []
    for target in scan_targets:
        if target.is_file():
            files.append(target)
        elif target.is_dir():
            for dirpath, dirnames, filenames in os.walk(target, followlinks=False):
                dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
                cur_dir = pathlib.Path(dirpath)
                for fname in sorted(filenames):
                    p = cur_dir / fname
                    if p.suffix.lower() not in skip_exts:
                        files.append(p)
    for path in files:
        rel = _rel(path, repo_root)
        if rel == "scripts/check_cns_invariants.py":
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if not any(pat.search(text) for _label, pat in SECRET_PATTERNS):
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for label, pat in SECRET_PATTERNS:
                for match in pat.finditer(line):
                    if _is_benign_doc_secret_match(label, match.group(0)):
                        continue
                    errors.append(f"Public hygiene violation ({label}) in {rel}:{lineno}")
                    break


def check_always_on_context_budget(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
) -> None:
    """IDE-30 Part A: Enforce deterministic upper ceilings on always-on instruction & plugin pointer surfaces."""
    for rel, limit_bytes in ALWAYS_ON_CONTEXT_BYTE_CEILINGS:
        path = repo_root / rel
        if not path.is_file():
            continue
        size_bytes = path.stat().st_size
        if size_bytes > limit_bytes:
            errors.append(
                f"Always-on context budget violation: {rel} is {size_bytes:,} bytes (> {limit_bytes:,} byte ceiling)"
            )

    skills_dir = repo_root / "plugins" / "antigravity-swarmcns" / "skills"
    if skills_dir.is_dir():
        total_fm_chars = 0
        fm_re = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.DOTALL)
        for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
            rel_skill = _rel(skill_md, repo_root)
            text = skill_md.read_text(encoding="utf-8")
            match = fm_re.match(text)
            if not match:
                errors.append(
                    f"Always-on context budget violation: {rel_skill} missing valid YAML frontmatter block"
                )
                continue
            fm_chars = len(match.group(0))
            total_fm_chars += fm_chars
            if fm_chars > MAX_SKILL_FRONTMATTER_CHARS:
                errors.append(
                    f"Always-on context budget violation: {rel_skill} frontmatter is {fm_chars:,} chars (> {MAX_SKILL_FRONTMATTER_CHARS:,} char ceiling)"
                )
        if total_fm_chars > MAX_TOTAL_SKILL_FRONTMATTER_CHARS:
            errors.append(
                f"Always-on context budget violation: total plugin skill YAML frontmatter is {total_fm_chars:,} chars (> {MAX_TOTAL_SKILL_FRONTMATTER_CHARS:,} char ceiling)"
            )


def check_formal_sync(errors: list[str]) -> None:
    tla_dir = REPO_ROOT / "formal" / "tla"
    if tla_dir.is_dir():
        for tla_file in sorted(tla_dir.glob("*.tla")):
            text = tla_file.read_text(encoding="utf-8")
            m = re.search(r"Models:\s*([^\s*]+)", text)
            if not m:
                errors.append(f"Missing 'Models: <path>' header in {_rel(tla_file)}")
            else:
                target_rel = m.group(1).split("#")[0].rstrip(".,;:")
                if not (REPO_ROOT / target_rel).exists():
                    errors.append(f"Broken Models reference {target_rel!r} in {_rel(tla_file)}")
    lean_exporter = REPO_ROOT / "scripts" / "export_cns_tables_to_lean.py"
    if lean_exporter.is_file():
        res = subprocess.run(
            [sys.executable, str(lean_exporter), "--check"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode != 0:
            errors.append(f"Lean table export drift check failed: {(res.stderr or res.stdout).strip()}")


def check_v120_bridge_invariants(
    errors: list[str],
    *,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """AST & security ratchets for v1.2.0 ecosystem bridges (webhooks SSRF opener & offline github_bridge)."""
    def _call_name(fn: ast.AST) -> str:
        parts: list[str] = []
        cur: ast.AST | None = fn
        while isinstance(cur, ast.Attribute):
            parts.append(cur.attr)
            cur = cur.value
        if isinstance(cur, ast.Name):
            parts.append(cur.id)
        return ".".join(reversed(parts))

    # 1. framework/cns_webhooks.py must NEVER call bare urllib.request.urlopen() directly
    wh_path = REPO_ROOT / "framework" / "cns_webhooks.py"
    if wh_path.is_file():
        tree = _parsed_ast(wh_path, ast_cache)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                dotted = _call_name(node.func)
                if dotted in ("urllib.request.urlopen", "urlopen"):
                    errors.append(
                        f"SSRF ratchet violation: {_rel(wh_path)}:{node.lineno} calls bare "
                        f"{dotted}() instead of _build_ssrf_safe_opener().open()"
                    )

    # 2. modules/github_bridge/*.py must stay 100% offline-deterministic (zero network module imports; urllib.parse is string-only)
    gh_dir = REPO_ROOT / "modules" / "github_bridge"
    banned_net_roots = frozenset({"http", "socket", "ssl", "requests", "httpx", "aiohttp"})
    banned_net_full = frozenset({"urllib", "urllib.request", "urllib.error"})
    if gh_dir.is_dir():
        for py_file in sorted(gh_dir.rglob("*.py")):
            tree = _parsed_ast(py_file, ast_cache)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        root_mod = alias.name.split(".", 1)[0]
                        if root_mod in banned_net_roots or alias.name in banned_net_full:
                            errors.append(
                                f"Offline ratchet violation: {_rel(py_file)}:{node.lineno} imports "
                                f"network module {alias.name!r} inside modules/github_bridge/"
                            )
                elif isinstance(node, ast.ImportFrom) and node.module:
                    root_mod = node.module.split(".", 1)[0]
                    if root_mod in banned_net_roots or node.module in banned_net_full:
                        errors.append(
                            f"Offline ratchet violation: {_rel(py_file)}:{node.lineno} imports "
                            f"network module {node.module!r} inside modules/github_bridge/"
                        )

    # 3. Never allow any Git-tracked webhooks.yaml (must live strictly in gitignored .eos-local/ or ~/.eos/)
    ls_proc = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    if ls_proc.returncode == 0:
        for rel_tracked in ls_proc.stdout.splitlines():
            p_tracked = pathlib.PurePosixPath(rel_tracked.strip())
            if p_tracked.name == "webhooks.yaml":
                errors.append(
                    f"Secret-hygiene ratchet violation: Git-tracked webhook config {rel_tracked!r} "
                    f"(webhook URLs/secrets must live only in gitignored .cns-local/webhooks.yaml or ~/.cns/webhooks.yaml)"
                )


I18N_FRONTDOOR_LANGS: tuple[str, ...] = ("zh-CN", "ja", "ko", "es", "pt-BR", "de", "fr")
I18N_FRONTDOOR_SOURCES: tuple[str, ...] = ("README.md", "QUICKSTART.md")
_I18N_SOURCE_RE = re.compile(r"^<!--\s*(?:cns|eos)-i18n-source:\s*([A-Za-z0-9._-]+)\s*-->$")
_I18N_SHA_RE = re.compile(r"^<!--\s*cns-i18n-source-sha256:\s*([0-9a-f]{64})\s*-->$")
_I18N_BIDI_TROJAN_RE = re.compile(r"[\u202a-\u202e\u2066-\u2069\u200e\u200f\u061c]")
_I18N_PUBLIC_EXAMPLE_EPICS: frozenset[str] = frozenset({"EPIC_000_CNS", "EPIC_000_EOS", "EPIC_001_APP", "EPIC_001_DEM"})
_I18N_INTERNAL_ID_RE = re.compile(r"\b(EPIC_\d{3}_[A-Z0-9]{3}|IDE-\d{2,})\b")


def check_i18n_frontdoor_sync(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
) -> None:
    """Enforce zero-drift SHA-256 sync, zero BiDi Trojan Source chars, and public hygiene across all 7 front-door doc locales."""
    import hashlib

    i18n_dir = repo_root / "docs" / "i18n"
    if not i18n_dir.is_dir():
        errors.append("Missing docs/i18n/ directory for front-door multi-language README & QUICKSTART")
        return

    canonical_shas: dict[str, str] = {}
    for src_name in I18N_FRONTDOOR_SOURCES:
        src_path = repo_root / src_name
        if not src_path.is_file():
            errors.append(f"Missing canonical source doc {src_name!r}")
            continue
        canonical_shas[src_name] = hashlib.sha256(src_path.read_bytes()).hexdigest()

    for src_name in I18N_FRONTDOOR_SOURCES:
        stem = src_name[:-3]  # README or QUICKSTART
        expected_sha = canonical_shas.get(src_name)
        for lang in I18N_FRONTDOOR_LANGS:
            loc_path = i18n_dir / f"{stem}.{lang}.md"
            rel = _rel(loc_path, repo_root)
            if not loc_path.is_file():
                errors.append(f"Missing front-door translation {rel} (required for {src_name})")
                continue
            text = loc_path.read_text(encoding="utf-8")
            lines = text.splitlines()
            if len(lines) < 20:
                errors.append(f"Front-door translation {rel} is unexpectedly short ({len(lines)} lines)")
                continue
            m_src = _I18N_SOURCE_RE.match(lines[0].strip())
            m_sha = _I18N_SHA_RE.match(lines[1].strip())
            if not m_src or m_src.group(1) != src_name:
                errors.append(
                    f"Missing or mismatched source header on line 1 of {rel} "
                    f"(expected '<!-- eos-i18n-source: {src_name} -->')"
                )
            if not m_sha:
                errors.append(
                    f"Missing SHA-256 sync header on line 2 of {rel} "
                    f"(expected '<!-- cns-i18n-source-sha256: <64-hex> -->')"
                )
            elif expected_sha and m_sha.group(1) != expected_sha:
                errors.append(
                    f"Front-door translation drift in {rel}: source SHA-256 is {m_sha.group(1)[:12]}..., "
                    f"but canonical {src_name} is {expected_sha[:12]}... — refresh all 7 locales before release"
                )
            # Check zero BiDi Trojan Source chars (everywhere) and zero internal epic/idea IDs (prose)
            in_fence = False
            for lineno, line in enumerate(lines, 1):
                bidi_m = _I18N_BIDI_TROJAN_RE.search(line)
                if bidi_m:
                    errors.append(
                        f"BiDi Trojan Source character U+{ord(bidi_m.group(0)):04X} found in {rel}:{lineno}"
                    )
                if line.lstrip().startswith(("```", "~~~")):
                    in_fence = not in_fence
                    continue
                if in_fence:
                    continue
                scrubbed = re.sub(r"`[^`]*`", "", line)
                for m_id in _I18N_INTERNAL_ID_RE.finditer(scrubbed):
                    token = m_id.group(1)
                    if token in _I18N_PUBLIC_EXAMPLE_EPICS:
                        continue
                    errors.append(f"Internal epic/idea ID {token!r} leaked into public translation {rel}:{lineno}")


_DASHBOARD_I18N_PLACEHOLDER_RE = re.compile(r"\{[a-zA-Z0-9_]+\}")
_DASHBOARD_BIDI_TROJAN_RE = re.compile(r"[\u202a-\u202e\u2066-\u2069]")
_TRACKERS_BANNED_NET_ROOTS = frozenset({"urllib", "http", "socket", "ssl", "requests", "httpx", "aiohttp"})


def check_v130_trackers_invariants(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Enforce strict zero-network AST import ban (including urllib) across modules/trackers/*.py."""
    trackers_dir = repo_root / "modules" / "trackers"
    if not trackers_dir.is_dir():
        return
    for py_file in sorted(trackers_dir.rglob("*.py")):
        if "__pycache__" in py_file.parts:
            continue
        rel = _rel(py_file, repo_root) if py_file.is_relative_to(repo_root) else str(py_file)
        tree = _parsed_ast(py_file, ast_cache)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".", 1)[0]
                    if root_mod in _TRACKERS_BANNED_NET_ROOTS:
                        errors.append(
                            f"Offline ratchet violation: {rel}:{node.lineno} imports "
                            f"network module {alias.name!r} inside modules/trackers/"
                        )
            elif isinstance(node, ast.ImportFrom) and node.module:
                root_mod = node.module.split(".", 1)[0]
                if root_mod in _TRACKERS_BANNED_NET_ROOTS:
                    errors.append(
                        f"Offline ratchet violation: {rel}:{node.lineno} imports "
                        f"network module {node.module!r} inside modules/trackers/"
                    )


def _load_known_modules(repo_root: pathlib.Path) -> tuple[str, ...]:
    cfg_path = repo_root / "framework" / "cns_config.py"
    if not cfg_path.is_file():
        cfg_path = REPO_ROOT / "framework" / "cns_config.py"
    if not cfg_path.is_file():
        return ()
    tree = ast.parse(cfg_path.read_text(encoding="utf-8"), str(cfg_path))
    for node in tree.body:
        target_name = None
        value_node = None
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            target_name = node.targets[0].id
            value_node = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            target_name = node.target.id
            value_node = node.value
        if target_name == "KNOWN_MODULES" and value_node is not None:
            val = ast.literal_eval(value_node)
            if isinstance(val, (tuple, list)):
                return tuple(str(x) for x in val)
    return ()


def check_dashboard_i18n_parity(
    errors: list[str],
    repo_root: pathlib.Path = REPO_ROOT,
) -> None:
    """Dynamically verify Dashboard UI i18n parity across every locale in locales.json and every KNOWN_MODULES entry."""
    import json

    i18n_dir = repo_root / "framework" / "site_assets" / "i18n"
    locales_path = i18n_dir / "locales.json"
    if not locales_path.is_file():
        errors.append(f"Missing Dashboard i18n registry: {_rel(locales_path, repo_root)}")
        return

    locales_raw = locales_path.read_text(encoding="utf-8")
    bidi_m = _DASHBOARD_BIDI_TROJAN_RE.search(locales_raw)
    if bidi_m:
        errors.append(
            f"BiDi Trojan Source character U+{ord(bidi_m.group(0)):04X} found in {_rel(locales_path, repo_root)}"
        )
    try:
        locales_meta = json.loads(locales_raw)
    except json.JSONDecodeError as exc:
        errors.append(f"Invalid JSON in {_rel(locales_path, repo_root)}: {exc}")
        return
    if not isinstance(locales_meta, list) or not locales_meta:
        errors.append(f"{_rel(locales_path, repo_root)} must be a non-empty JSON array")
        return

    codes: list[str] = []
    seen_codes: set[str] = set()
    for idx, entry in enumerate(locales_meta):
        if not isinstance(entry, dict):
            errors.append(f"{_rel(locales_path, repo_root)}[{idx}] must be a JSON object")
            continue
        code = entry.get("code")
        if not isinstance(code, str) or not code.strip() or "/" in code or "\\" in code or ".." in code:
            errors.append(f"{_rel(locales_path, repo_root)}[{idx}] has invalid locale code {code!r}")
            continue
        if code in seen_codes:
            errors.append(f"Duplicate locale code {code!r} in {_rel(locales_path, repo_root)}")
            continue
        seen_codes.add(code)
        codes.append(code)

    if "en" not in seen_codes:
        errors.append(f"Base locale 'en' must be registered in {_rel(locales_path, repo_root)}")
        return

    en_path = i18n_dir / "en.json"
    if not en_path.is_file():
        errors.append(f"Missing base Dashboard i18n catalog: {_rel(en_path, repo_root)}")
        return
    en_raw = en_path.read_text(encoding="utf-8")
    en_bidi = _DASHBOARD_BIDI_TROJAN_RE.search(en_raw)
    if en_bidi:
        errors.append(f"BiDi Trojan Source character U+{ord(en_bidi.group(0)):04X} found in {_rel(en_path, repo_root)}")
    try:
        en_cat = json.loads(en_raw)
    except json.JSONDecodeError as exc:
        errors.append(f"Invalid JSON in {_rel(en_path, repo_root)}: {exc}")
        return
    if not isinstance(en_cat, dict) or not en_cat:
        errors.append(f"{_rel(en_path, repo_root)} must be a non-empty JSON object")
        return

    en_keys = set(en_cat.keys())
    for mod_name in _load_known_modules(repo_root):
        mod_key = f"modules.{mod_name}"
        val = en_cat.get(mod_key)
        if not isinstance(val, str) or not val.strip():
            errors.append(
                f"Missing or empty Dashboard i18n label {mod_key!r} in {_rel(en_path, repo_root)} "
                f"for KNOWN_MODULES entry {mod_name!r}"
            )

    expected_files = {f"{code}.json" for code in codes} | {"locales.json"}
    for extra_json in sorted(i18n_dir.glob("*.json")):
        if extra_json.name not in expected_files:
            errors.append(
                f"Unregistered Dashboard i18n catalog {_rel(extra_json, repo_root)} not listed in locales.json"
            )

    for code in codes:
        cat_path = i18n_dir / f"{code}.json"
        rel = _rel(cat_path, repo_root)
        if not cat_path.is_file():
            errors.append(f"Missing Dashboard i18n catalog {rel} registered in locales.json")
            continue
        raw_text = cat_path.read_text(encoding="utf-8")
        cat_bidi = _DASHBOARD_BIDI_TROJAN_RE.search(raw_text)
        if cat_bidi:
            errors.append(f"BiDi Trojan Source character U+{ord(cat_bidi.group(0)):04X} found in {rel}")
        try:
            cat = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {rel}: {exc}")
            continue
        if not isinstance(cat, dict):
            errors.append(f"{rel} must be a JSON object")
            continue

        cat_keys = set(cat.keys())
        missing = sorted(en_keys - cat_keys)
        extra = sorted(cat_keys - en_keys)
        if missing:
            preview = ", ".join(missing[:5]) + ("..." if len(missing) > 5 else "")
            errors.append(f"Dashboard i18n missing {len(missing)} key(s) in {rel}: {preview}")
        if extra:
            preview = ", ".join(extra[:5]) + ("..." if len(extra) > 5 else "")
            errors.append(f"Dashboard i18n extra {len(extra)} key(s) in {rel}: {preview}")

        for key in sorted(en_keys & cat_keys):
            val = cat[key]
            if not isinstance(val, str) or not val.strip():
                errors.append(f"Dashboard i18n empty or non-string value in {rel}[{key!r}]")
                continue
            en_val = en_cat[key]
            if isinstance(en_val, str):
                en_ph = sorted(_DASHBOARD_I18N_PLACEHOLDER_RE.findall(en_val))
                loc_ph = sorted(_DASHBOARD_I18N_PLACEHOLDER_RE.findall(val))
                if loc_ph != en_ph:
                    errors.append(
                        f"Dashboard i18n placeholder mismatch in {rel}[{key!r}]: expected {en_ph}, got {loc_ph}"
                    )


_V140_OFFLINE_MODULES: tuple[str, ...] = (
    "framework/cns_privacy.py",
    "framework/cns_diff.py",
    "framework/cns_backlog.py",
    "framework/cns_proof.py",
    "framework/cns_init.py",
    "framework/cns_replay.py",
    "framework/cns_clients.py",
    "framework/cns_worktree.py",
    "framework/cns_rewind.py",
    "framework/cns_finops.py",
    "framework/cns_top.py",
    "framework/cns_triggers.py",
    "framework/cns_bakeoff.py",
    "framework/cns_sim.py",
    "framework/cns_autopilot_kernel.py",
    "framework/cns_reflex.py",
    "framework/cns_acp.py",
    "framework/cns_skills.py",
    "framework/cns_intake.py",
    "framework/cns_factory.py",
)
_V140_BANNED_NET_ROOTS: frozenset[str] = frozenset({
    "urllib",
    "http",
    "socket",
    "ssl",
    "ftplib",
    "smtplib",
    "xmlrpc",
    "requests",
    "httpx",
    "aiohttp",
})
_V140_DIFF_HELPER_CALLS: frozenset[str] = frozenset({
    "collect_card_dirty_diff",
    "load_reclaim_diff_snapshot",
    "save_reclaim_diff_snapshot",
    "format_dirty_diff_text",
})
_CLOUD_FORBIDDEN_MARKERS: tuple[str, ...] = (
    "devin-cloud",
    "openhands-cloud",
    "DEVIN_SESSION_ID",
    "DEVIN_WORKSPACE",
    "DEVIN_ENV",
    "COGNITION_DEVIN",
    "CODESPACES",
    "CURSOR_AGENT",
    "GROK_BUILD",
    "CODEX_SANDBOX",
    "OPENAI_CODEX",
    "RAILWAY_ENVIRONMENT",
    "KUBERNETES_SERVICE_HOST",
    "REMOTE_CONTAINERS",
)
_CLOUD_FORBIDDEN_PREFIX_RE = re.compile(
    r"\b(?:DEVIN|OPENHANDS|ALLHANDS|FACTORY|JULES|GOOGLE_JULES)_[A-Z0-9_]*\b"
)
_V140_DEVIN_FORBIDDEN_MARKERS = _CLOUD_FORBIDDEN_MARKERS


def _ast_call_target_name(fn: ast.AST) -> str:
    if isinstance(fn, ast.Name):
        return fn.id
    if isinstance(fn, ast.Attribute):
        return fn.attr
    return ""


def check_v140_zero_network_modules(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Enforce zero network imports in cns_privacy.py, cns_diff.py, and cns_backlog.py."""
    for rel in _V140_OFFLINE_MODULES:
        py_file = repo_root / rel
        if not py_file.is_file():
            continue
        tree = _parsed_ast(py_file, ast_cache)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".", 1)[0]
                    if root_mod in _V140_BANNED_NET_ROOTS:
                        errors.append(
                            f"Offline ratchet violation: {rel}:{node.lineno} imports network module {alias.name!r}"
                        )
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                root_mod = node.module.split(".", 1)[0]
                if root_mod in _V140_BANNED_NET_ROOTS:
                    errors.append(
                        f"Offline ratchet violation: {rel}:{node.lineno} imports network module {node.module!r}"
                    )


def check_v140_diff_leakage_ratchets(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Enforce that reclaim_card() and static/public exporters never serialize raw diff hunks."""
    # 1. framework/epic.py::reclaim_card must never embed diff_text/diff_lines or write card files directly.
    epic_path = repo_root / "framework" / "epic.py"
    if epic_path.is_file():
        epic_tree = _parsed_ast(epic_path, ast_cache)
        for node in epic_tree.body:
            if isinstance(node, ast.FunctionDef) and node.name == "reclaim_card":
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                        if sub.value in ("diff_text", "diff_lines"):
                            errors.append(
                                f"Diff leakage ratchet violation: framework/epic.py:{sub.lineno} "
                                f"references {sub.value!r} inside reclaim_card()"
                            )
                    elif isinstance(sub, ast.Call):
                        cname = _ast_call_target_name(sub.func)
                        if cname in ("atomic_write_text", "write_text"):
                            errors.append(
                                f"Diff leakage ratchet violation: framework/epic.py:{sub.lineno} "
                                f"calls {cname}() directly inside reclaim_card()"
                            )
                        if cname in ("_set_status_unlocked", "atomic_write_text", "write_text", "post_message"):
                            for arg_node in [*sub.args, *(kw.value for kw in sub.keywords)]:
                                for n in ast.walk(arg_node):
                                    if isinstance(n, ast.Name) and "diff_payload" in n.id:
                                        errors.append(
                                            f"Diff leakage ratchet violation: framework/epic.py:{sub.lineno} "
                                            f"passes {n.id} into {cname}() inside reclaim_card()"
                                        )

    # 2. framework/cns_community.py must never import cns_diff or touch dirty_diff / diff_text / diff_lines.
    comm_path = repo_root / "framework" / "cns_community.py"
    if comm_path.is_file():
        comm_tree = _parsed_ast(comm_path, ast_cache)
        for sub in ast.walk(comm_tree):
            if isinstance(sub, ast.Import):
                for alias in sub.names:
                    if alias.name == "cns_diff" or alias.name.endswith(".cns_diff"):
                        errors.append(
                            f"Diff leakage ratchet violation: framework/cns_community.py:{sub.lineno} imports {alias.name!r}"
                        )
            elif isinstance(sub, ast.ImportFrom) and sub.module and (
                sub.module == "cns_diff" or sub.module.endswith(".cns_diff")
            ):
                errors.append(
                    f"Diff leakage ratchet violation: framework/cns_community.py:{sub.lineno} imports {sub.module!r}"
                )
            elif isinstance(sub, ast.Call):
                cname = _ast_call_target_name(sub.func)
                if cname in _V140_DIFF_HELPER_CALLS:
                    errors.append(
                        f"Diff leakage ratchet violation: framework/cns_community.py:{sub.lineno} calls {cname}()"
                    )
            elif isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                if sub.value in ("dirty_diff", "diff_text", "diff_lines"):
                    errors.append(
                        f"Diff leakage ratchet violation: framework/cns_community.py:{sub.lineno} "
                        f"embeds {sub.value!r}"
                    )

    # 3. framework/cns_site.py static build/export/render functions (excluding live HTTP server handlers)
    #    must never invoke collect_card_dirty_diff or embed dirty_diff / diff_text / diff_lines payloads.
    site_path = repo_root / "framework" / "cns_site.py"
    if site_path.is_file():
        site_tree = _parsed_ast(site_path, ast_cache)
        for fn in site_tree.body:
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            is_static_export_fn = (
                fn.name in ("render_site_html", "build_site", "export_public_progress")
                or fn.name.startswith(("build_", "export_", "render_site"))
                or "_public_" in fn.name
            )
            if not is_static_export_fn:
                continue
            for sub in ast.walk(fn):
                if isinstance(sub, ast.Import):
                    for alias in sub.names:
                        if alias.name == "cns_diff" or alias.name.endswith(".cns_diff"):
                            errors.append(
                                f"Diff leakage ratchet violation: framework/cns_site.py:{sub.lineno} "
                                f"imports {alias.name!r} inside static export function {fn.name}()"
                            )
                elif isinstance(sub, ast.ImportFrom) and sub.module and (
                    sub.module == "cns_diff" or sub.module.endswith(".cns_diff")
                ):
                    errors.append(
                        f"Diff leakage ratchet violation: framework/cns_site.py:{sub.lineno} "
                        f"imports {sub.module!r} inside static export function {fn.name}()"
                    )
                elif isinstance(sub, ast.Call):
                    cname = _ast_call_target_name(sub.func)
                    if cname in _V140_DIFF_HELPER_CALLS:
                        errors.append(
                            f"Diff leakage ratchet violation: framework/cns_site.py:{sub.lineno} "
                            f"calls {cname}() inside static export function {fn.name}()"
                        )
                elif isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    if sub.value in ("dirty_diff", "diff_text", "diff_lines"):
                        errors.append(
                            f"Diff leakage ratchet violation: framework/cns_site.py:{sub.lineno} "
                            f"embeds {sub.value!r} inside static export function {fn.name}()"
                        )


def check_cloud_anti_spoof_ratchet(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Enforce that cloud/agent env hints never appear inside cns_trust.detect_sandbox_environment()."""
    trust_path = repo_root / "framework" / "cns_trust.py"
    if not trust_path.is_file():
        return
    raw_text = trust_path.read_text(encoding="utf-8")
    tree = _parsed_ast(trust_path, ast_cache)
    detect_fn: ast.FunctionDef | None = None
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "detect_sandbox_environment":
            detect_fn = node
            break
    if detect_fn is None:
        errors.append("Sandbox anti-spoofing ratchet violation: missing detect_sandbox_environment() in framework/cns_trust.py")
        return

    lines = raw_text.splitlines()
    start = max(0, detect_fn.lineno - 1)
    end = detect_fn.end_lineno or len(lines)
    fn_src = "\n".join(lines[start:end])

    for marker in _CLOUD_FORBIDDEN_MARKERS:
        if marker in ("devin-cloud", "openhands-cloud"):
            if marker in fn_src.lower():
                errors.append(
                    f"Sandbox anti-spoofing ratchet violation: {marker!r} found inside "
                    f"framework/cns_trust.py::detect_sandbox_environment()"
                )
        elif marker in fn_src:
            errors.append(
                f"Sandbox anti-spoofing ratchet violation: {marker!r} found inside "
                f"framework/cns_trust.py::detect_sandbox_environment()"
            )

    for m_pref in _CLOUD_FORBIDDEN_PREFIX_RE.finditer(fn_src):
        errors.append(
            f"Sandbox anti-spoofing ratchet violation: {m_pref.group(0)!r} found inside "
            f"framework/cns_trust.py::detect_sandbox_environment()"
        )

    for sub in ast.walk(detect_fn):
        if isinstance(sub, ast.Attribute) and isinstance(sub.value, ast.Name):
            if sub.value.id == "os" and sub.attr in ("environ", "getenv"):
                errors.append(
                    f"Sandbox anti-spoofing ratchet violation: framework/cns_trust.py:{sub.lineno} "
                    f"reads os.{sub.attr} inside detect_sandbox_environment()"
                )
        elif isinstance(sub, ast.Name) and sub.id in ("environ", "getenv"):
            errors.append(
                f"Sandbox anti-spoofing ratchet violation: framework/cns_trust.py:{sub.lineno} "
                f"references {sub.id!r} inside detect_sandbox_environment()"
            )


check_v140_devin_anti_spoof_ratchet = check_cloud_anti_spoof_ratchet


_WORKFLOW_EVENT_INTERP_RE = re.compile(r"\$\{\{[^}]*\bgithub\.event\.[^}]*\}\}")
_WORKFLOW_HEAD_REF_RE = re.compile(r"(?:github\.event\.pull_request\.head|github\.head_ref)")


def _iter_shipped_workflow_files(repo_root: pathlib.Path) -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    for action_name in ("cns-proof-check", "eos-proof-check"):
        action_dir = repo_root / "actions" / action_name
        if action_dir.is_dir():
            for ext in ("*.yml", "*.yaml"):
                files.extend(sorted(action_dir.rglob(ext)))
    for wf_name in ("cns-pr-proof-reusable.yml", "eos-pr-proof-reusable.yml"):
        reusable = repo_root / ".github" / "workflows" / wf_name
        if reusable.is_file():
            files.append(reusable)
    ex_ci = repo_root / "examples" / "ci"
    if ex_ci.is_dir():
        for ext in ("*.yml", "*.yaml"):
            files.extend(sorted(ex_ci.glob(ext)))
    return files


def check_shipped_workflow_security_ratchet(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
) -> None:
    """Enforce PwnRequest & script-injection safety across shipped GitHub Actions & workflow templates."""
    import yaml

    for wf_path in _iter_shipped_workflow_files(repo_root):
        rel = _rel(wf_path, repo_root) if wf_path.is_relative_to(repo_root) else str(wf_path)
        raw_text = wf_path.read_text(encoding="utf-8")
        try:
            doc = yaml.safe_load(raw_text)
        except Exception as exc:
            errors.append(f"Shipped workflow YAML parse error in {rel}: {exc}")
            continue
        if not isinstance(doc, dict):
            continue

        on_block = doc.get("on") if "on" in doc else doc.get(True)
        has_prt = False
        if isinstance(on_block, str):
            has_prt = on_block.strip() == "pull_request_target"
        elif isinstance(on_block, list):
            has_prt = any(str(x).strip() == "pull_request_target" for x in on_block)
        elif isinstance(on_block, dict):
            has_prt = "pull_request_target" in on_block

        steps: list[tuple[str, dict[str, object]]] = []
        runs = doc.get("runs")
        if isinstance(runs, dict) and isinstance(runs.get("steps"), list):
            for idx, st in enumerate(runs["steps"]):
                if isinstance(st, dict):
                    steps.append((f"runs.steps[{idx}]", st))
        jobs = doc.get("jobs")
        if isinstance(jobs, dict):
            for job_id, job_obj in jobs.items():
                if isinstance(job_obj, dict) and isinstance(job_obj.get("steps"), list):
                    for idx, st in enumerate(job_obj["steps"]):
                        if isinstance(st, dict):
                            steps.append((f"jobs.{job_id}.steps[{idx}]", st))

        for loc, st in steps:
            uses = str(st.get("uses") or "")
            with_obj = st.get("with") if isinstance(st.get("with"), dict) else {}
            if has_prt and uses.startswith("actions/checkout"):
                ref_val = str(with_obj.get("ref") or "")
                if ref_val and _WORKFLOW_HEAD_REF_RE.search(ref_val):
                    errors.append(
                        f"Workflow security ratchet violation: {rel} ({loc}) combines "
                        f"pull_request_target with untrusted PR head checkout (ref={ref_val!r})"
                    )
                elif not ref_val or "head" in ref_val.lower():
                    errors.append(
                        f"Workflow security ratchet violation: {rel} ({loc}) uses pull_request_target "
                        f"with actions/checkout"
                    )
            run_script = st.get("run")
            if isinstance(run_script, str):
                m = _WORKFLOW_EVENT_INTERP_RE.search(run_script)
                if m:
                    errors.append(
                        f"Workflow script-injection ratchet violation: {rel} ({loc}) interpolates "
                        f"{m.group(0)!r} directly inside run: script (use env: instead)"
                    )


def check_replay_asset_security_ratchet(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Enforce zero-CDN, strict CSP, and zero DOM HTML/eval sinks in replay.html and cns_replay.py."""
    dom_or_eval_re = re.compile(
        r"(?:\b(?:innerHTML|outerHTML|insertAdjacentHTML|document\.write(?:ln)?)\b|\beval\s*\()"
    )
    cdn_tag_re = re.compile(r"<(?:script|link|img|iframe)\b[^>]+(?:src|href)\s*=\s*['\"](?:https?:)?//", re.IGNORECASE)
    external_url_re = re.compile(
        r"(?:https?://[A-Za-z0-9.-]+(?:/[^\s'\"`)]*)?|['\"]//[A-Za-z0-9.-]+\.[A-Za-z]{2,}/|@import\s+(?:url\s*\(\s*)?['\"]?(?:https?:)?//|\bimportScripts\s*\()",
        re.IGNORECASE,
    )
    csp_meta_re = re.compile(
        r"<meta\b[^>]*http-equiv\s*=\s*['\"]Content-Security-Policy['\"][^>]*\bcontent\s*=\s*(?:\"([^\"]+)\"|'([^']+)')",
        re.IGNORECASE,
    )

    replay_html = repo_root / "framework" / "site_assets" / "replay.html"
    if replay_html.is_file():
        rel = _rel(replay_html, repo_root) if replay_html.is_relative_to(repo_root) else str(replay_html)
        text = replay_html.read_text(encoding="utf-8", errors="replace")
        csp_m = csp_meta_re.search(text)
        if not csp_m:
            errors.append(f"Replay CSP ratchet violation: missing Content-Security-Policy <meta> tag in {rel}")
        else:
            csp_val = (csp_m.group(1) or csp_m.group(2) or "").lower()
            if "default-src 'none'" not in csp_val:
                errors.append(f"Replay CSP ratchet violation: {rel} CSP must enforce `default-src 'none'`")
            if "unsafe-eval" in csp_val or "http:" in csp_val or "https:" in csp_val:
                errors.append(f"Replay CSP ratchet violation: {rel} CSP allows unsafe-eval or remote HTTP(S) origins")

        sink_m = dom_or_eval_re.search(text)
        if sink_m:
            errors.append(f"Replay XSS ratchet violation: forbidden sink {sink_m.group(0)!r} in {rel}")
        cdn_m = cdn_tag_re.search(text)
        if cdn_m:
            errors.append(f"Replay zero-CDN ratchet violation: external tag {cdn_m.group(0)!r} in {rel}")
        for url_m in external_url_re.finditer(text):
            matched_url = url_m.group(0)
            if matched_url.startswith(_ALLOWED_XML_NS_PREFIXES):
                continue
            errors.append(f"Replay zero-CDN ratchet violation: external URL {matched_url!r} in {rel}")
            break

    replay_py = repo_root / "framework" / "cns_replay.py"
    if replay_py.is_file():
        rel_py = _rel(replay_py, repo_root) if replay_py.is_relative_to(repo_root) else str(replay_py)
        tree = _parsed_ast(replay_py, ast_cache)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                sval = node.value
                sink_m = dom_or_eval_re.search(sval)
                if sink_m:
                    errors.append(
                        f"Replay XSS ratchet violation: {rel_py}:{node.lineno} embeds forbidden sink {sink_m.group(0)!r}"
                    )
                cdn_m = cdn_tag_re.search(sval)
                if cdn_m:
                    errors.append(
                        f"Replay zero-CDN ratchet violation: {rel_py}:{node.lineno} embeds external tag {cdn_m.group(0)!r}"
                    )
                for url_m in external_url_re.finditer(sval):
                    matched_url = url_m.group(0)
                    if matched_url.startswith(_ALLOWED_XML_NS_PREFIXES):
                        continue
                    errors.append(
                        f"Replay zero-CDN ratchet violation: {rel_py}:{node.lineno} embeds external URL {matched_url!r}"
                    )
                    break


_MCP_PRIVATE_SENSITIVE_RESOURCES: tuple[str, ...] = (
    "cns://overview",
    "cns://decisions",
    "cns://proof-packets",
    "cns://active-scope",
    "cns://finops",
)
_MCP_RESOURCE_READER_FNS: tuple[str, ...] = (
    "_tool_overview",
    "_read_resource_decisions",
    "_read_resource_proof_packets",
    "_read_resource_active_scope",
    "_read_resource_finops",
)


def check_mcp_resource_privacy_ratchet(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Enforce that MCP resource reads route through evaluate_mcp_resource_gate() and never hardcode exclude_private=False."""
    mcp_path = repo_root / "framework" / "cns_mcp.py"
    if not mcp_path.is_file():
        return
    rel = _rel(mcp_path, repo_root) if mcp_path.is_relative_to(repo_root) else str(mcp_path)
    tree = _parsed_ast(mcp_path, ast_cache)

    fns_by_name: dict[str, ast.FunctionDef] = {}
    handle_res_read: ast.FunctionDef | None = None
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            fns_by_name[node.name] = node
            if node.name == "_handle_resources_read":
                handle_res_read = node

    if handle_res_read is None:
        errors.append(f"MCP resource privacy ratchet violation: missing _handle_resources_read() in {rel}")
        return

    found_uris = {
        sub.value
        for sub in ast.walk(handle_res_read)
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str)
    }
    for req_uri in _MCP_PRIVATE_SENSITIVE_RESOURCES:
        if req_uri not in found_uris:
            errors.append(
                f"MCP resource privacy ratchet violation: {req_uri!r} missing from _handle_resources_read() in {rel}"
            )

    for sub in ast.walk(handle_res_read):
        if isinstance(sub, ast.Call):
            for kw in sub.keywords:
                if (
                    kw.arg in ("exclude_private", "exclude_private_requested")
                    and isinstance(kw.value, ast.Constant)
                    and kw.value.value is False
                ):
                    errors.append(
                        f"MCP resource privacy ratchet violation: {rel}:{sub.lineno} hardcodes "
                        f"{kw.arg}=False inside _handle_resources_read()"
                    )
        elif isinstance(sub, ast.Dict):
            for k_node, v_node in zip(sub.keys, sub.values):
                if (
                    isinstance(k_node, ast.Constant)
                    and k_node.value in ("exclude_private", "exclude_private_requested")
                    and isinstance(v_node, ast.Constant)
                    and v_node.value is False
                ):
                    errors.append(
                        f"MCP resource privacy ratchet violation: {rel}:{sub.lineno} hardcodes "
                        f"{k_node.value!r}: False inside _handle_resources_read()"
                    )

    for fn_name in _MCP_RESOURCE_READER_FNS:
        fn_node = fns_by_name.get(fn_name)
        if fn_node is None:
            errors.append(f"MCP resource privacy ratchet violation: missing {fn_name}() in {rel}")
            continue
        calls_gate = any(
            isinstance(sub, ast.Call) and _ast_call_target_name(sub.func) == "evaluate_mcp_resource_gate"
            for sub in ast.walk(fn_node)
        )
        if not calls_gate:
            errors.append(
                f"MCP resource privacy ratchet violation: {fn_name}() in {rel} does not route through evaluate_mcp_resource_gate()"
            )


def check_v140_core_proof_trust_ratchets(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Enforce v1.4.0+ ratchets: no `-m eos.epic`, single-source model normalization in cns_proof.py, full core trust check."""
    # (a) Shipped GitHub Action / workflows must NEVER invoke `-m eos.epic`
    bad_mod_re = re.compile(r"""(?:-m\s+eos\.epic\b|['"]-m['"]\s*,\s*['"]eos\.epic['"])""")
    for wf_path in _iter_shipped_workflow_files(repo_root):
        rel = _rel(wf_path, repo_root) if wf_path.is_relative_to(repo_root) else str(wf_path)
        raw_text = wf_path.read_text(encoding="utf-8", errors="replace")
        if bad_mod_re.search(raw_text):
            errors.append(
                f"Action entrypoint ratchet violation: {rel} invokes nonexistent `-m eos.epic` (use `-m swarmcns_pkg` or `eos`)"
            )

    # (b) framework/cns_proof.py must delegate _normalize_model_family() to cns_orchestrator.normalize_model_family
    proof_path = repo_root / "framework" / "cns_proof.py"
    if proof_path.is_file():
        proof_tree = _parsed_ast(proof_path, ast_cache)
        norm_fn: ast.FunctionDef | None = None
        for node in proof_tree.body:
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for tgt in targets:
                    if isinstance(tgt, ast.Name) and tgt.id == "_MODEL_FAMILY_PREFIXES":
                        errors.append(
                            "Single-source model family ratchet violation: framework/cns_proof.py defines duplicate _MODEL_FAMILY_PREFIXES"
                        )
            elif isinstance(node, ast.FunctionDef) and node.name == "_normalize_model_family":
                norm_fn = node
        if norm_fn is None:
            errors.append("Single-source model family ratchet violation: missing _normalize_model_family() in framework/cns_proof.py")
        else:
            calls_orch_norm = any(
                isinstance(sub, ast.Call) and _ast_call_target_name(sub.func) == "normalize_model_family"
                for sub in ast.walk(norm_fn)
            )
            if not calls_orch_norm:
                errors.append(
                    "Single-source model family ratchet violation: framework/cns_proof.py::_normalize_model_family() "
                    "does not delegate to cns_orchestrator.normalize_model_family()"
                )

    # (c) framework/cns_trust.py must check all v1.4.0+ core security/runtime modules
    trust_path = repo_root / "framework" / "cns_trust.py"
    if trust_path.is_file():
        trust_tree = _parsed_ast(trust_path, ast_cache)
        core_req_set: set[str] | None = None
        verify_fn: ast.FunctionDef | None = None
        for node in trust_tree.body:
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for tgt in targets:
                    if isinstance(tgt, ast.Name) and tgt.id == "CORE_REQUIRED_EOS_FILES" and node.value is not None:
                        try:
                            val = ast.literal_eval(node.value)
                            if isinstance(val, (tuple, list)):
                                core_req_set = {str(x) for x in val}
                        except Exception:
                            pass
            elif isinstance(node, ast.FunctionDef) and node.name == "_verify_eos_manifest_and_files":
                verify_fn = node
        expected_core = {
            "epic.py",
            "cns_security.py",
            "cns_trust.py",
            "cns_board.py",
            "cns_config.py",
            "cns_device.py",
            "cns_sandbox.py",
            "cns_privacy.py",
            "cns_diff.py",
            "cns_backlog.py",
            "cns_proof.py",
            "cns_clients.py",
            "cns_init.py",
            "cns_replay.py",
            "cns_autopilot_kernel.py",
            "cns_reflex.py",
            "cns_acp.py",
            "cns_skills.py",
            "cns_intake.py",
            "cns_factory.py",
            "cns_remote_transport.py",
            "cns_v19_gates.py",
            "cns_cross_repo.py",
            "cns_mandates.py",
            "cns_upstream.py",
            "_atomic.py",
        }
        if core_req_set is None:
            errors.append("Core trust ratchet violation: missing CORE_REQUIRED_EOS_FILES in framework/cns_trust.py")
        else:
            missing_core = sorted(expected_core - core_req_set)
            if missing_core:
                errors.append(
                    f"Core trust ratchet violation: framework/cns_trust.py::CORE_REQUIRED_EOS_FILES omits {missing_core}"
                )
        if verify_fn is not None:
            uses_core_req = any(
                isinstance(sub, ast.Name) and sub.id == "CORE_REQUIRED_EOS_FILES"
                for sub in ast.walk(verify_fn)
            )
            checks_py_suffix = any(
                isinstance(sub, ast.Constant) and sub.value == ".py"
                for sub in ast.walk(verify_fn)
            )
            if not uses_core_req or not checks_py_suffix:
                errors.append(
                    "Core trust ratchet violation: framework/cns_trust.py::verify_repo_security() "
                    "must check CORE_REQUIRED_EOS_FILES and all '.py' entries in ref_hashes"
                )


_V150_STDLIB_ONLY_MODULES: tuple[str, ...] = (
    "framework/cns_worktree.py",
    "framework/cns_rewind.py",
    "framework/cns_finops.py",
    "framework/cns_finops_parsers.py",
    "framework/cns_top.py",
    "framework/cns_recall.py",
    "framework/cns_triggers.py",
    "framework/cns_bakeoff.py",
    "framework/cns_sim.py",
    "framework/cns_autopilot_kernel.py",
    "framework/cns_reflex.py",
    "framework/cns_acp.py",
    "framework/cns_skills.py",
    "framework/cns_intake.py",
    "framework/cns_factory.py",
)
_V150_BANNED_TUI_ROOTS: frozenset[str] = frozenset({
    "textual",
    "rich",
    "urwid",
    "blessed",
    "windows_curses",
})
_V160_BANNED_THIRD_PARTY_ROOTS: frozenset[str] = frozenset({
    "numpy",
    "chromadb",
    "faiss",
    "requests",
    "httpx",
    "opentelemetry",
    "aiohttp",
    "urllib3",
})
_V160_LOOPBACK_ONLY_NET_ALLOWLIST: dict[str, tuple[frozenset[str], dict[str, frozenset[str]]]] = {
    "framework/cns_finops_parsers.py": (
        frozenset({"http.server", "socket", "socketserver", "urllib.parse"}),
        {"http": frozenset({"server"}), "urllib": frozenset({"parse"})},
    ),
    "framework/cns_recall.py": (
        frozenset({"http.client", "socket", "urllib.parse"}),
        {"http": frozenset({"client"}), "urllib": frozenset({"parse"})},
    ),
}
_V150_NEVER_TRACKED_FINOPS_FILES: frozenset[str] = frozenset({
    "usage_ledger.json",
    "finops_rollup.json",
    "pricing.json",
    "ingest_state.json",
    "recall_index.sqlite",
    "recall_index.sqlite-wal",
    "recall_index.sqlite-shm",
    "recall_index.sqlite-journal",
    "otlp_ingest.jsonl",
    "otlp_receiver.token",
    "verify_receipts.jsonl",
    "kill_switch.json",
    "results_ledger.json",
    "reflex_state.json",
    "skill_observations.json",
    "admitted_skills.json",
    "flight_recorder.jsonl",
    "decision_ledger.json",
    "budget_reservations.json",
    "remote_fuse.json",
    "external_effects_ledger.json",
    "schedule_state.json",
})
_V150_STATIC_EXPORT_FORBIDDEN_STRINGS: tuple[str, ...] = (
    "usage_ledger.json",
    "finops_rollup.json",
    "ingest_state.json",
    "recall_index.sqlite",
    "otlp_ingest.jsonl",
    "otlp_receiver.token",
    "verify_receipts.jsonl",
    ".eos-local/attempts",
    ".eos-local/kill_switch.json",
    "results_ledger.json",
    "reflex_state.json",
    "skill_observations.json",
    "admitted_skills.json",
    "flight_recorder.jsonl",
    "decision_ledger.json",
    "budget_reservations.json",
    "remote_fuse.json",
    "external_effects_ledger.json",
    "schedule_state.json",
    ".eos-local/private/policies/",
    "policy_snapshots/",
    "rollback_sagas/",
    "/api/finops/",
    "/api/autopilot/",
    "/api/governance/",
    "/api/decisions/",
    "/api/streams/stall-remediate",
    "/api/worktrees",
    "/api/card/attempts",
    "/api/card/rewind",
)
_V160_RECALL_FORBIDDEN_HELPERS: frozenset[str] = frozenset({
    "query_recall",
    "build_or_refresh_recall_index",
    "recall_index_path",
    "open_recall_db",
})


def _is_allowed_loopback_import(rel: str, mod_name: str, imported_names: list[str] | None = None) -> bool:
    rule = _V160_LOOPBACK_ONLY_NET_ALLOWLIST.get(rel)
    if rule is None:
        return False
    allowed_exact, allowed_parent_children = rule
    if mod_name in allowed_exact:
        return True
    if imported_names is not None and mod_name in allowed_parent_children:
        allowed_children = allowed_parent_children[mod_name]
        return bool(imported_names) and all(name in allowed_children for name in imported_names)
    return False


def _check_v160_loopback_gate_guards(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Verify loopback-only stdlib network modules enforce their formal loopback/SSRF gates."""
    parsers_path = repo_root / "framework" / "cns_finops_parsers.py"
    if parsers_path.is_file():
        tree = _parsed_ast(parsers_path, ast_cache)
        has_gate_def = any(
            isinstance(n, ast.FunctionDef) and n.name == "evaluate_otlp_receiver_gate"
            for n in tree.body
        )
        srv_cls = next(
            (n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "OtlpLoopbackServer"),
            None,
        )
        init_calls_gate = False
        init_checks_loopback = False
        if srv_cls is not None:
            init_fn = next(
                (m for m in srv_cls.body if isinstance(m, ast.FunctionDef) and m.name == "__init__"),
                None,
            )
            if init_fn is not None:
                init_calls_gate = any(
                    isinstance(sub, ast.Call) and _ast_call_target_name(sub.func) == "evaluate_otlp_receiver_gate"
                    for sub in ast.walk(init_fn)
                )
                init_checks_loopback = any(
                    (isinstance(sub, ast.Name) and sub.id == "bind_is_loopback")
                    or (isinstance(sub, ast.Attribute) and sub.attr == "LOOPBACK_HOSTS")
                    for sub in ast.walk(init_fn)
                )
        if not (has_gate_def and init_calls_gate and init_checks_loopback):
            errors.append(
                "v1.6.0 loopback-gate ratchet violation: framework/cns_finops_parsers.py "
                "must define and enforce evaluate_otlp_receiver_gate() + LOOPBACK_HOSTS in OtlpLoopbackServer.__init__()"
            )

    recall_path = repo_root / "framework" / "cns_recall.py"
    if recall_path.is_file():
        tree = _parsed_ast(recall_path, ast_cache)
        fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        has_gate_def = "evaluate_recall_embedding_endpoint_gate" in fn_map
        val_fn = fn_map.get("_validate_embedding_endpoint")
        req_fn = fn_map.get("_request_loopback_embeddings")
        val_calls_gate = False
        val_checks_loopback = False
        if val_fn is not None:
            val_calls_gate = any(
                isinstance(sub, ast.Call)
                and _ast_call_target_name(sub.func) == "evaluate_recall_embedding_endpoint_gate"
                for sub in ast.walk(val_fn)
            )
            val_checks_loopback = any(
                isinstance(sub, ast.Name) and sub.id == "resolves_loopback_only"
                for sub in ast.walk(val_fn)
            )
        req_blocks_redirects = False
        if req_fn is not None:
            req_blocks_redirects = any(
                isinstance(sub, ast.Attribute) and sub.attr == "status"
                for sub in ast.walk(req_fn)
            )
        if not (has_gate_def and val_calls_gate and val_checks_loopback and req_blocks_redirects):
            errors.append(
                "v1.6.0 loopback-gate ratchet violation: framework/cns_recall.py "
                "must enforce evaluate_recall_embedding_endpoint_gate(), resolves_loopback_only, and redirect blocking"
            )


def check_v150_worktree_rewind_top_finops_ratchets(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
    tracked_files: list[str] | None = None,
) -> None:
    """Enforce v1.5.0+ stdlib/offline/loopback-gate/safety/ANSI/FinOps/Recall ratchets."""
    # 1. Zero banned TUI/third-party frameworks, zero unallowlisted network imports, and zero shell=True
    for rel in _V150_STDLIB_ONLY_MODULES:
        py_file = repo_root / rel
        if not py_file.is_file():
            continue
        tree = _parsed_ast(py_file, ast_cache)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".", 1)[0]
                    if top in _V150_BANNED_TUI_ROOTS:
                        errors.append(f"v1.5.0 TUI ratchet violation: {rel}:{node.lineno} imports {alias.name!r}")
                    if top in _V160_BANNED_THIRD_PARTY_ROOTS:
                        errors.append(f"v1.6.0 stdlib-only ratchet violation: {rel}:{node.lineno} imports {alias.name!r}")
                    if top in _V140_BANNED_NET_ROOTS and not _is_allowed_loopback_import(rel, alias.name):
                        errors.append(f"v1.5.0 offline ratchet violation: {rel}:{node.lineno} imports {alias.name!r}")
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                top = node.module.split(".", 1)[0]
                imported_names = [a.name for a in node.names]
                if top in _V150_BANNED_TUI_ROOTS:
                    errors.append(f"v1.5.0 TUI ratchet violation: {rel}:{node.lineno} imports {node.module!r}")
                if top in _V160_BANNED_THIRD_PARTY_ROOTS:
                    errors.append(f"v1.6.0 stdlib-only ratchet violation: {rel}:{node.lineno} imports {node.module!r}")
                if top in _V140_BANNED_NET_ROOTS and not _is_allowed_loopback_import(rel, node.module, imported_names):
                    errors.append(f"v1.5.0 offline ratchet violation: {rel}:{node.lineno} imports {node.module!r}")
            elif isinstance(node, ast.Call):
                for kw in node.keywords:
                    if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                        errors.append(f"v1.5.0 subprocess shell=True violation in {rel}:{node.lineno}")

    _check_v160_loopback_gate_guards(errors, repo_root=repo_root, ast_cache=ast_cache)

    # 2. framework/cns_rewind.py: never `git clean`, never `git reset --hard` outside gated `reset_worktree_to_pre_claim()`,
    #    and negative-memory formatters never serialize raw `diff_text` / `diff_lines`.
    rewind_path = repo_root / "framework" / "cns_rewind.py"
    if rewind_path.is_file():
        rewind_tree = _parsed_ast(rewind_path, ast_cache)
        fn_map = {n.name: n for n in rewind_tree.body if isinstance(n, ast.FunctionDef)}
        for node in rewind_tree.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            for sub in ast.walk(node):
                if isinstance(sub, (ast.List, ast.Tuple)):
                    str_elts = [
                        e.value for e in sub.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)
                    ]
                    if "clean" in str_elts:
                        errors.append(
                            f"Rewind safety ratchet violation: framework/cns_rewind.py:{sub.lineno} "
                            f"uses forbidden `git clean` argument list in {node.name}()"
                        )
                    if "reset" in str_elts and "--hard" in str_elts and node.name != "reset_worktree_to_pre_claim":
                        errors.append(
                            f"Rewind safety ratchet violation: framework/cns_rewind.py:{sub.lineno} "
                            f"invokes `git reset --hard` outside reset_worktree_to_pre_claim() (in {node.name}())"
                        )
        reset_fn = fn_map.get("reset_worktree_to_pre_claim")
        if reset_fn is None:
            errors.append("Rewind safety ratchet violation: missing reset_worktree_to_pre_claim() in framework/cns_rewind.py")
        else:
            reset_strs = {
                s.value for s in ast.walk(reset_fn) if isinstance(s, ast.Constant) and isinstance(s.value, str)
            }
            reset_calls = {_ast_call_target_name(s.func) for s in ast.walk(reset_fn) if isinstance(s, ast.Call)}
            if (
                "allow_rewind_clean" not in reset_strs
                or "allow_rewind_archived" not in reset_strs
                or "_archive_files_exist" not in reset_calls
            ):
                errors.append(
                    "Rewind safety ratchet violation: reset_worktree_to_pre_claim() must enforce gate decision and _archive_files_exist()"
                )
        rewind_fn = fn_map.get("rewind_worktree")
        if rewind_fn is None or not any(
            isinstance(s, ast.Call) and _ast_call_target_name(s.func) == "evaluate_rewind_gate"
            for s in ast.walk(rewind_fn)
        ):
            errors.append("Rewind safety ratchet violation: rewind_worktree() must route through evaluate_rewind_gate()")

        for neg_fn_name in (
            "format_negative_memory_entry",
            "upsert_negative_memory_section",
            "apply_negative_memory_to_card_text",
        ):
            neg_fn = fn_map.get(neg_fn_name)
            if neg_fn is not None:
                for sub in ast.walk(neg_fn):
                    if isinstance(sub, ast.Constant) and sub.value in ("diff_text", "diff_lines"):
                        errors.append(
                            f"Rewind diff-leakage ratchet violation: framework/cns_rewind.py:{sub.lineno} "
                            f"references {sub.value!r} inside {neg_fn_name}()"
                        )

    # 3. framework/cns_worktree.py: never invoke `git worktree remove --force` (or `-f`)
    wkt_path = repo_root / "framework" / "cns_worktree.py"
    if wkt_path.is_file():
        wkt_tree = _parsed_ast(wkt_path, ast_cache)
        for sub in ast.walk(wkt_tree):
            if isinstance(sub, (ast.List, ast.Tuple)):
                str_elts = [
                    e.value for e in sub.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)
                ]
                if "worktree" in str_elts and "remove" in str_elts and ("--force" in str_elts or "-f" in str_elts):
                    errors.append(
                        f"Worktree safety ratchet violation: framework/cns_worktree.py:{sub.lineno} "
                        f"invokes forbidden `git worktree remove --force`"
                    )

    # 4. framework/cns_top.py: must define and invoke sanitize_terminal_text() across rendering paths
    top_path = repo_root / "framework" / "cns_top.py"
    if top_path.is_file():
        top_tree = _parsed_ast(top_path, ast_cache)
        top_fns = {n.name: n for n in top_tree.body if isinstance(n, ast.FunctionDef)}
        if "sanitize_terminal_text" not in top_fns:
            errors.append("Terminal ANSI ratchet violation: missing sanitize_terminal_text() in framework/cns_top.py")
        for req_render_fn in (
            "render_status_line",
            "render_dirty_diff_overlay",
            "_render_leaderboard_lines",
            "render_plain_snapshot",
            "_safe_addstr",
        ):
            rnode = top_fns.get(req_render_fn)
            if rnode is None:
                errors.append(f"Terminal ANSI ratchet violation: missing {req_render_fn}() in framework/cns_top.py")
            else:
                calls_san = any(
                    isinstance(sub, ast.Call) and _ast_call_target_name(sub.func) == "sanitize_terminal_text"
                    for sub in ast.walk(rnode)
                )
                if not calls_san:
                    errors.append(
                        f"Terminal ANSI ratchet violation: framework/cns_top.py::{req_render_fn}() "
                        f"does not invoke sanitize_terminal_text()"
                    )

    # 5. Sensitive local FinOps state files must NEVER be Git-tracked
    files = tracked_files if tracked_files is not None else _git_tracked_files(repo_root)
    for rel_tracked in files:
        norm = rel_tracked.replace("\\", "/")
        p_obj = pathlib.PurePosixPath(norm)
        if p_obj.name in _V150_NEVER_TRACKED_FINOPS_FILES or (
            (".cns-local" in p_obj.parts or ".eos-local" in p_obj.parts)
            and p_obj.name in _V150_NEVER_TRACKED_FINOPS_FILES
        ):
            errors.append(f"FinOps privacy ratchet violation: Git-tracked local FinOps file {norm!r}")

    # 6. framework/cns_site.py static export functions and framework/cns_replay.py must never read recall_index.sqlite
    #    or embed local FinOps/worktree/rewind/recall paths
    site_path = repo_root / "framework" / "cns_site.py"
    if site_path.is_file():
        site_tree = _parsed_ast(site_path, ast_cache)
        for fn in site_tree.body:
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            is_static_export_fn = (
                fn.name in ("render_site_html", "build_site", "export_public_progress")
                or fn.name.startswith(("build_", "export_", "render_site"))
                or "_public_" in fn.name
            )
            if not is_static_export_fn:
                continue
            for sub in ast.walk(fn):
                if isinstance(sub, ast.Import):
                    for alias in sub.names:
                        if alias.name == "cns_recall" or alias.name.endswith(".cns_recall"):
                            errors.append(
                                f"v1.6.0 static export privacy ratchet violation: framework/cns_site.py:{sub.lineno} "
                                f"imports {alias.name!r} inside static export function {fn.name}()"
                            )
                elif isinstance(sub, ast.ImportFrom) and sub.module and (
                    sub.module == "cns_recall" or sub.module.endswith(".cns_recall")
                ):
                    errors.append(
                        f"v1.6.0 static export privacy ratchet violation: framework/cns_site.py:{sub.lineno} "
                        f"imports {sub.module!r} inside static export function {fn.name}()"
                    )
                elif isinstance(sub, ast.Call):
                    cname = _ast_call_target_name(sub.func)
                    if cname in _V160_RECALL_FORBIDDEN_HELPERS:
                        errors.append(
                            f"v1.6.0 static export privacy ratchet violation: framework/cns_site.py:{sub.lineno} "
                            f"calls {cname}() inside static export function {fn.name}()"
                        )
                elif isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    for bad_tok in _V150_STATIC_EXPORT_FORBIDDEN_STRINGS:
                        if bad_tok in sub.value:
                            errors.append(
                                f"v1.5.0 static export privacy ratchet violation: framework/cns_site.py:{sub.lineno} "
                                f"embeds {bad_tok!r} inside static export function {fn.name}()"
                            )

    replay_path = repo_root / "framework" / "cns_replay.py"
    if replay_path.is_file():
        replay_tree = _parsed_ast(replay_path, ast_cache)
        for sub in ast.walk(replay_tree):
            if isinstance(sub, ast.Import):
                for alias in sub.names:
                    if alias.name == "cns_recall" or alias.name.endswith(".cns_recall"):
                        errors.append(
                            f"v1.6.0 replay privacy ratchet violation: framework/cns_replay.py:{sub.lineno} "
                            f"imports {alias.name!r}"
                        )
            elif isinstance(sub, ast.ImportFrom) and sub.module and (
                sub.module == "cns_recall" or sub.module.endswith(".cns_recall")
            ):
                errors.append(
                    f"v1.6.0 replay privacy ratchet violation: framework/cns_replay.py:{sub.lineno} "
                    f"imports {sub.module!r}"
                )
            elif isinstance(sub, ast.Call):
                cname = _ast_call_target_name(sub.func)
                if cname in _V160_RECALL_FORBIDDEN_HELPERS:
                    errors.append(
                        f"v1.6.0 replay privacy ratchet violation: framework/cns_replay.py:{sub.lineno} "
                        f"calls {cname}()"
                    )
            elif isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                if "recall_index.sqlite" in sub.value:
                    errors.append(
                        f"v1.6.0 replay privacy ratchet violation: framework/cns_replay.py:{sub.lineno} "
                        f"references 'recall_index.sqlite'"
                    )


_SELF_ACTION_USES_RE = re.compile(r"^swarmcns/swarmcns(?:/[^\s@]+)?@([^\s#]+)$")
_MAJOR_FLOATING_REF_RE = re.compile(r"^v([0-9]+)$")
_PINNED_SHA_REF_RE = re.compile(r"^[0-9a-fA-F]{40}$")
_SEMVER_TAG_REF_RE = re.compile(r"^v[0-9]+\.[0-9]+\.[0-9]+$")


def _iter_self_action_scan_files(repo_root: pathlib.Path) -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    gh_wf = repo_root / ".github" / "workflows"
    if gh_wf.is_dir():
        for ext in ("*.yml", "*.yaml"):
            files.extend(sorted(gh_wf.glob(ext)))
    ex_ci = repo_root / "examples" / "ci"
    if ex_ci.is_dir():
        for ext in ("*.yml", "*.yaml"):
            files.extend(sorted(ex_ci.glob(ext)))
    actions_dir = repo_root / "actions"
    if actions_dir.is_dir():
        for action_sub in sorted(actions_dir.iterdir()):
            if not action_sub.is_dir():
                continue
            for name in ("action.yml", "action.yaml"):
                cand = action_sub / name
                if cand.is_file():
                    files.append(cand)
    return files


def check_self_referenced_action_tags(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
) -> None:
    """Verify every self-referenced `swarmcns/swarmcns...@<ref>` tag is maintained by release.yml."""
    import yaml

    release_yml = repo_root / ".github" / "workflows" / "release.yml"
    release_maintains_major = False
    if release_yml.is_file():
        release_text = release_yml.read_text(encoding="utf-8", errors="replace")
        has_sync = "sync_floating_major_tag" in release_text and (
            "git/refs/tags/" in release_text or "refs/tags/" in release_text
        )
        has_raw_api = "git/refs/tags/" in release_text and (
            "PATCH" in release_text or "force" in release_text
        )
        release_maintains_major = has_sync or has_raw_api

    current_major: int | None = None
    ver_file = repo_root / "framework" / "cns_version.py"
    if ver_file.is_file():
        ver_m = re.search(
            r'CNS_VERSION\s*=\s*["\']([0-9]+)\.[0-9]+\.[0-9]+["\']',
            ver_file.read_text(encoding="utf-8", errors="replace"),
        )
        if ver_m:
            current_major = int(ver_m.group(1))

    for wf_path in _iter_self_action_scan_files(repo_root):
        rel = _rel(wf_path, repo_root) if wf_path.is_relative_to(repo_root) else str(wf_path)
        raw_text = wf_path.read_text(encoding="utf-8", errors="replace")
        try:
            doc = yaml.safe_load(raw_text)
        except Exception as exc:
            errors.append(f"Self-referenced action tag YAML parse error in {rel}: {exc}")
            continue
        if not isinstance(doc, dict):
            continue

        uses_entries: list[tuple[str, str]] = []
        jobs = doc.get("jobs")
        if isinstance(jobs, dict):
            for job_id, job_obj in jobs.items():
                if not isinstance(job_obj, dict):
                    continue
                job_uses = job_obj.get("uses")
                if isinstance(job_uses, str) and job_uses.strip():
                    uses_entries.append((f"jobs.{job_id}.uses", job_uses.strip()))
                steps = job_obj.get("steps")
                if isinstance(steps, list):
                    for idx, st in enumerate(steps):
                        if isinstance(st, dict) and isinstance(st.get("uses"), str) and st["uses"].strip():
                            uses_entries.append((f"jobs.{job_id}.steps[{idx}].uses", st["uses"].strip()))
        runs = doc.get("runs")
        if isinstance(runs, dict) and isinstance(runs.get("steps"), list):
            for idx, st in enumerate(runs["steps"]):
                if isinstance(st, dict) and isinstance(st.get("uses"), str) and st["uses"].strip():
                    uses_entries.append((f"runs.steps[{idx}].uses", st["uses"].strip()))

        for loc, uses_val in uses_entries:
            m = _SELF_ACTION_USES_RE.match(uses_val)
            if not m:
                continue
            ref = m.group(1).strip()
            if _PINNED_SHA_REF_RE.fullmatch(ref) or _SEMVER_TAG_REF_RE.fullmatch(ref):
                continue
            maj_m = _MAJOR_FLOATING_REF_RE.fullmatch(ref)
            if maj_m:
                if not release_maintains_major:
                    errors.append(
                        f"Self-referenced floating action tag violation: {rel} ({loc}) uses {uses_val!r}, "
                        "but .github/workflows/release.yml lacks floating major tag maintenance"
                    )
                    continue
                maj_num = int(maj_m.group(1))
                if current_major is not None and (maj_num == 0 or maj_num > current_major):
                    errors.append(
                        f"Self-referenced floating action tag violation: {rel} ({loc}) uses {uses_val!r}, "
                        f"which exceeds active major version v{current_major}"
                    )
                continue
            errors.append(
                f"Unmaintained self-referenced floating action tag violation: {rel} ({loc}) uses {uses_val!r} "
                "(must use maintained @vN, strict @vX.Y.Z, or 40-char SHA)"
            )


_THIRD_PARTY_SHA_USES_RE = re.compile(r"^[^@\s]+@[0-9a-fA-F]{40}$")
_PIPE_TO_SHELL_RE = re.compile(
    r"\b(?:curl|wget)\b[^\n|]*(?:\|\s*(?:sudo|env\b[^\n|]*)*\s*(?:ba|da|z|k)?sh\b|\|\s*python[0-9.]*\b)"
)
_DOWNLOAD_CMD_RE = re.compile(r"\b(?:curl|wget)\b")
_SHA256_VERIFY_RE = re.compile(r"\b(?:sha256sum\s+-c|shasum\s+-a\s+256\s+-c)\b")
_REMOTE_EXEC_OR_EXTRACT_RE = re.compile(r"\b(?:tar\s+-[A-Za-z]*x|unzip\b|(?:ba|da|z|k)?sh\s+|java\s+-jar\b)")


def _iter_ci_supply_chain_uses_files(repo_root: pathlib.Path) -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    gh_wf = repo_root / ".github" / "workflows"
    if gh_wf.is_dir():
        for ext in ("*.yml", "*.yaml"):
            files.extend(sorted(gh_wf.glob(ext)))
    actions_dir = repo_root / "actions"
    if actions_dir.is_dir():
        for name in ("action.yml", "action.yaml"):
            files.extend(sorted(actions_dir.rglob(name)))
    ex_ci = repo_root / "examples" / "ci"
    if ex_ci.is_dir():
        for ext in ("*.yml", "*.yaml"):
            files.extend(sorted(ex_ci.glob(ext)))
    return files


def _iter_ci_supply_chain_run_files(repo_root: pathlib.Path) -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    gh_wf = repo_root / ".github" / "workflows"
    if gh_wf.is_dir():
        for ext in ("*.yml", "*.yaml"):
            files.extend(sorted(gh_wf.glob(ext)))
    actions_dir = repo_root / "actions"
    if actions_dir.is_dir():
        for ext in ("*.yml", "*.yaml"):
            files.extend(sorted(actions_dir.rglob(ext)))
    return files


def check_ci_supply_chain_ratchet(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
) -> None:
    """Enforce 40-char SHA pinning on third-party uses: and sha256sum -c verification on remote downloads."""
    import yaml

    def _collect_uses(node: object, loc: str, out: list[tuple[str, str]]) -> None:
        if isinstance(node, dict):
            uses = node.get("uses")
            if isinstance(uses, str) and uses.strip():
                out.append((f"{loc}.uses" if loc else "uses", uses.strip()))
            for k, v in node.items():
                if k == "uses":
                    continue
                _collect_uses(v, f"{loc}.{k}" if loc else str(k), out)
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                _collect_uses(item, f"{loc}[{idx}]", out)

    def _collect_runs(node: object, loc: str, out: list[tuple[str, str]]) -> None:
        if isinstance(node, dict):
            run_val = node.get("run")
            if isinstance(run_val, str) and run_val.strip():
                out.append((f"{loc}.run" if loc else "run", run_val))
            for k, v in node.items():
                if k == "run":
                    continue
                _collect_runs(v, f"{loc}.{k}" if loc else str(k), out)
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                _collect_runs(item, f"{loc}[{idx}]", out)

    for wf_path in _iter_ci_supply_chain_uses_files(repo_root):
        rel = _rel(wf_path, repo_root) if wf_path.is_relative_to(repo_root) else str(wf_path)
        raw_text = wf_path.read_text(encoding="utf-8", errors="replace")
        try:
            doc = yaml.safe_load(raw_text)
        except Exception as exc:
            errors.append(f"CI supply-chain YAML parse error in {rel}: {exc}")
            continue
        if not isinstance(doc, dict):
            continue
        uses_list: list[tuple[str, str]] = []
        _collect_uses(doc, "", uses_list)
        for loc, uses_val in uses_list:
            if uses_val.startswith("swarmcns/swarmcns/") or uses_val.startswith("./"):
                continue
            if not _THIRD_PARTY_SHA_USES_RE.fullmatch(uses_val):
                errors.append(
                    f"CI supply-chain ratchet violation: {rel} ({loc}) uses unpinned third-party action "
                    f"{uses_val!r} (must pin to a 40-char hex commit SHA)"
                )

    for wf_path in _iter_ci_supply_chain_run_files(repo_root):
        rel = _rel(wf_path, repo_root) if wf_path.is_relative_to(repo_root) else str(wf_path)
        raw_text = wf_path.read_text(encoding="utf-8", errors="replace")
        try:
            doc = yaml.safe_load(raw_text)
        except Exception:
            continue
        if not isinstance(doc, dict):
            continue
        runs_list: list[tuple[str, str]] = []
        _collect_runs(doc, "", runs_list)
        for loc, script in runs_list:
            if _PIPE_TO_SHELL_RE.search(script):
                errors.append(
                    f"CI supply-chain ratchet violation: {rel} ({loc}) pipes remote download directly to shell/interpreter"
                )
                continue
            dl_m = _DOWNLOAD_CMD_RE.search(script)
            if not dl_m:
                continue
            chk_m = _SHA256_VERIFY_RE.search(script, dl_m.end())
            if not chk_m:
                errors.append(
                    f"CI supply-chain ratchet violation: {rel} ({loc}) downloads remote artifact via curl/wget "
                    "without `sha256sum -c` verification"
                )
                continue
            exec_m = _REMOTE_EXEC_OR_EXTRACT_RE.search(script, dl_m.end())
            if exec_m and exec_m.start() < chk_m.start():
                errors.append(
                    f"CI supply-chain ratchet violation: {rel} ({loc}) executes/extracts downloaded artifact "
                    "before `sha256sum -c` verification"
                )


_V170_BANNED_LLM_SDK_ROOTS: frozenset[str] = frozenset({
    "anthropic",
    "openai",
    "litellm",
    "langchain",
})
_V170_CLOSED_IMPORTLIB_FORBIDDEN: tuple[str, ...] = (
    "framework/cns_autopilot_kernel.py",
    "framework/cns_reflex.py",
    "framework/cns_acp.py",
    "framework/cns_skills.py",
    "framework/cns_intake.py",
    "framework/cns_factory.py",
)
_V170_AUTOPILOT_CORE_MODULES: tuple[str, ...] = (
    "framework/cns_autopilot_kernel.py",
    "framework/cns_reflex.py",
    "framework/cns_acp.py",
    "framework/cns_skills.py",
    "framework/cns_intake.py",
    "framework/cns_factory.py",
)
_V170_REQUIRED_STATIC_FORBIDDEN: tuple[str, ...] = (
    ".eos-local/kill_switch.json",
    "results_ledger.json",
    "reflex_state.json",
    "skill_observations.json",
    "admitted_skills.json",
    "/api/autopilot/",
)


def _is_banned_llm_sdk_import(mod_name: str, imported_names: list[str] | None = None) -> bool:
    top = mod_name.split(".", 1)[0]
    if top in _V170_BANNED_LLM_SDK_ROOTS:
        return True
    if mod_name in ("google.genai", "google.generativeai") or mod_name.startswith(("google.genai.", "google.generativeai.")):
        return True
    if mod_name == "google" and imported_names:
        return any(n in ("genai", "generativeai") for n in imported_names)
    return False


def check_v170_autopilot_safety_ratchets(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Enforce v1.7.0 Autopilot safety boundaries across framework/ and modules/autopilot/."""
    # 1. ALLOWED_IMPORTLIB_FILES and ALLOWED_SPEC_FROM_FILE_FILES must stay closed for v1.7.0/autopilot
    for allow_name, allow_set in (
        ("ALLOWED_IMPORTLIB_FILES", ALLOWED_IMPORTLIB_FILES),
        ("ALLOWED_SPEC_FROM_FILE_FILES", ALLOWED_SPEC_FROM_FILE_FILES),
    ):
        for entry in sorted(allow_set):
            if entry in _V170_CLOSED_IMPORTLIB_FORBIDDEN or entry.startswith("modules/autopilot"):
                errors.append(
                    f"v1.7.0 dynamic-import ratchet violation: {allow_name} must remain closed (found {entry!r})"
                )

    for req_tok in _V170_REQUIRED_STATIC_FORBIDDEN:
        if req_tok not in _V150_STATIC_EXPORT_FORBIDDEN_STRINGS:
            errors.append(
                f"v1.7.0 static-export ratchet violation: _V150_STATIC_EXPORT_FORBIDDEN_STRINGS missing {req_tok!r}"
            )

    framework_dir = repo_root / "framework"
    autopilot_dir = repo_root / "modules" / "autopilot"
    framework_stems = {
        p.stem for p in framework_dir.rglob("*.py") if "__pycache__" not in p.parts
    } if framework_dir.is_dir() else set()
    autopilot_stems = (
        {
            p.stem
            for p in autopilot_dir.rglob("*.py")
            if "__pycache__" not in p.parts and p.stem != "__init__"
        }
        - framework_stems
        if autopilot_dir.is_dir()
        else {"autopilot", "hooks", "runners", "watchdog"}
    )

    # 2. Zero framework/ -> modules/autopilot/ imports and zero LLM SDK imports in framework/
    if framework_dir.is_dir():
        for py_file in sorted(framework_dir.rglob("*.py")):
            if "__pycache__" in py_file.parts:
                continue
            rel = _rel(py_file, repo_root)
            tree = _parsed_ast(py_file, ast_cache)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".", 1)[0]
                        if alias.name == "modules.autopilot" or alias.name.startswith("modules.autopilot.") or top in autopilot_stems:
                            errors.append(
                                f"v1.7.0 boundary ratchet violation: {rel}:{node.lineno} imports {alias.name!r} from modules/autopilot/"
                            )
                        if _is_banned_llm_sdk_import(alias.name):
                            errors.append(
                                f"v1.7.0 zero-LLM-SDK ratchet violation: {rel}:{node.lineno} imports {alias.name!r}"
                            )
                elif isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    imported_names = [a.name for a in node.names]
                    mod_parts = mod.split(".") if mod else []
                    if (
                        "autopilot" in mod_parts
                        or (mod_parts and mod_parts[0] in autopilot_stems)
                        or ("modules" in mod_parts and any(n == "autopilot" for n in imported_names))
                    ):
                        errors.append(
                            f"v1.7.0 boundary ratchet violation: {rel}:{node.lineno} imports {mod or imported_names!r} from modules/autopilot/"
                        )
                    if mod and _is_banned_llm_sdk_import(mod, imported_names):
                        errors.append(
                            f"v1.7.0 zero-LLM-SDK ratchet violation: {rel}:{node.lineno} imports {mod!r}"
                        )

    # 3. modules/autopilot/*.py and v1.7.0 core framework modules: zero LLM SDKs, zero dynamic importlib,
    #    zero shell=True, zero git push commands; and zero nested locks across all framework/ and modules/autopilot/.
    target_files: list[pathlib.Path] = []
    for rel in _V170_AUTOPILOT_CORE_MODULES:
        cand = repo_root / rel
        if cand.is_file():
            target_files.append(cand)
    if autopilot_dir.is_dir():
        for py_file in sorted(autopilot_dir.rglob("*.py")):
            if "__pycache__" not in py_file.parts:
                target_files.append(py_file)

    lock_aliases = {
        "epic_lock": "epic_lock",
        "board_lock": "board_lock",
        "results_ledger_lock": "results_ledger_lock",
        "_reflex_state_lock": "reflex_state_lock",
        "skills_lock": "skills_lock",
        "autopilot_status_lock": "autopilot_status_lock",
        "autopilot_quarantine_lock": "autopilot_quarantine_lock",
        "autopilot_fuse_lock": "autopilot_fuse_lock",
        "housekeep_lock": "housekeep_lock",
    }

    lock_scan_files: list[pathlib.Path] = []
    if framework_dir.is_dir():
        lock_scan_files.extend(
            p for p in sorted(framework_dir.rglob("*.py")) if "__pycache__" not in p.parts
        )
    if autopilot_dir.is_dir():
        lock_scan_files.extend(
            p for p in sorted(autopilot_dir.rglob("*.py")) if "__pycache__" not in p.parts
        )

    for py_file in lock_scan_files:
        rel = _rel(py_file, repo_root)
        tree = _parsed_ast(py_file, ast_cache)

        class _V170LockVisitor(ast.NodeVisitor):
            def __init__(self) -> None:
                self.active_locks: list[str] = []

            def visit_With(self, node: ast.With) -> None:
                entered: list[str] = []
                for item in node.items:
                    expr = item.context_expr
                    if isinstance(expr, ast.Call):
                        cname = _ast_call_target_name(expr.func)
                        lk = lock_aliases.get(cname)
                        if lk:
                            if self.active_locks and any(prev != lk for prev in self.active_locks):
                                errors.append(
                                    f"v1.7.0 lock-order ratchet violation: nested locks "
                                    f"({' -> '.join(self.active_locks)} -> {lk}) in {rel}:{node.lineno}"
                                )
                            entered.append(lk)
                            self.active_locks.append(lk)
                self.generic_visit(node)
                for _ in entered:
                    self.active_locks.pop()

        _V170LockVisitor().visit(tree)

    for py_file in target_files:
        rel = _rel(py_file, repo_root)
        tree = _parsed_ast(py_file, ast_cache)

        class _AutopilotSafetyVisitor(ast.NodeVisitor):
            def visit_Import(self, node: ast.Import) -> None:
                for alias in node.names:
                    if _is_banned_llm_sdk_import(alias.name):
                        errors.append(
                            f"v1.7.0 zero-LLM-SDK ratchet violation: {rel}:{node.lineno} imports {alias.name!r}"
                        )
                self.generic_visit(node)

            def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
                mod = node.module or ""
                imported_names = [a.name for a in node.names]
                if mod and _is_banned_llm_sdk_import(mod, imported_names):
                    errors.append(
                        f"v1.7.0 zero-LLM-SDK ratchet violation: {rel}:{node.lineno} imports {mod!r}"
                    )
                if mod in ("importlib", "importlib.util"):
                    for alias in node.names:
                        if alias.name in ("import_module", "spec_from_file_location", "*"):
                            errors.append(
                                f"v1.7.0 dynamic-import ratchet violation: {rel}:{node.lineno} imports {mod}.{alias.name}"
                            )
                self.generic_visit(node)

            def visit_Call(self, node: ast.Call) -> None:
                cname = _ast_call_target_name(node.func)
                if cname in ("eval", "exec", "__import__", "import_module", "spec_from_file_location"):
                    errors.append(
                        f"v1.7.0 dangerous-API ratchet violation: {rel}:{node.lineno} calls {cname}()"
                    )
                if cname in ("run", "Popen", "call", "check_call", "check_output", "launch_runner"):
                    for kw in node.keywords:
                        if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                            errors.append(
                                f"v1.7.0 subprocess shell=True violation in {rel}:{node.lineno}"
                            )
                    if node.args and isinstance(node.args[0], (ast.List, ast.Tuple)):
                        elts = [
                            e.value
                            for e in node.args[0].elts
                            if isinstance(e, ast.Constant) and isinstance(e.value, str)
                        ]
                        if elts and elts[0] == "git" and "push" in elts:
                            errors.append(
                                f"v1.7.0 git-push prohibition violation: {rel}:{node.lineno} invokes `git push`"
                            )
                self.generic_visit(node)

        _AutopilotSafetyVisitor().visit(tree)


def _has_call_name(node: ast.AST, target: str) -> bool:
    return any(
        isinstance(sub, ast.Call) and _ast_call_target_name(sub.func) == target
        for sub in ast.walk(node)
    )


def _has_attr_name(node: ast.AST, attr: str) -> bool:
    return any(
        isinstance(sub, ast.Attribute) and sub.attr == attr
        for sub in ast.walk(node)
    )


def _has_str_const(node: ast.AST, value: str) -> bool:
    return any(
        isinstance(sub, ast.Constant) and isinstance(sub.value, str) and value in sub.value
        for sub in ast.walk(node)
    )


def check_v180_inbox_quarantine_ratchet(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Enforce v1.8.0 inbox quarantine gate across epic.py, cns_reflex.py, kernel, and autopilot."""
    epic_path = repo_root / "framework" / "epic.py"
    if epic_path.is_file():
        tree = _parsed_ast(epic_path, ast_cache)
        fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        q_fn = fn_map.get("_evaluate_card_quarantine_for_worker")
        if q_fn is None or not _has_call_name(q_fn, "evaluate_inbox_quarantine_gate"):
            errors.append(
                "v1.8.0 inbox-quarantine ratchet violation: framework/epic.py::_evaluate_card_quarantine_for_worker() "
                "must invoke evaluate_inbox_quarantine_gate()"
            )
        for fn_name in ("ready_cards", "claim_card"):
            fn = fn_map.get(fn_name)
            if fn is None or not _has_call_name(fn, "_evaluate_card_quarantine_for_worker"):
                errors.append(
                    f"v1.8.0 inbox-quarantine ratchet violation: framework/epic.py::{fn_name}() "
                    "must enforce _evaluate_card_quarantine_for_worker()"
                )

    reflex_path = repo_root / "framework" / "cns_reflex.py"
    if reflex_path.is_file():
        tree = _parsed_ast(reflex_path, ast_cache)
        fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        tier_fn = fn_map.get("_resolve_card_trust_tier")
        if tier_fn is None or not _has_str_const(tier_fn, "untrusted_external") or not _has_call_name(tier_fn, "_is_triage_or_intake_meta"):
            errors.append(
                "v1.8.0 inbox-quarantine ratchet violation: framework/cns_reflex.py::_resolve_card_trust_tier() "
                "must fail closed to 'untrusted_external' for INB-*/triage_inbox/source_channel/<untrusted_*> cards"
            )
        q_worker_fn = fn_map.get("_evaluate_card_quarantine_for_coding_worker")
        if q_worker_fn is None or not _has_call_name(q_worker_fn, "evaluate_inbox_quarantine_gate"):
            errors.append(
                "v1.8.0 inbox-quarantine ratchet violation: framework/cns_reflex.py::_evaluate_card_quarantine_for_coding_worker() "
                "must invoke evaluate_inbox_quarantine_gate()"
            )
        eval_fn = fn_map.get("_evaluate_events_against_state")
        collect_fn = fn_map.get("_collect_repo_events")
        top_eval_fn = fn_map.get("evaluate_reflexes")
        if (
            eval_fn is None
            or not _has_call_name(eval_fn, "_evaluate_card_quarantine_for_coding_worker")
            or collect_fn is None
            or not _has_call_name(collect_fn, "_evaluate_card_quarantine_for_coding_worker")
            or top_eval_fn is None
            or not _has_call_name(top_eval_fn, "_evaluate_events_against_state")
        ):
            errors.append(
                "v1.8.0 inbox-quarantine ratchet violation: framework/cns_reflex.py::evaluate_reflexes() "
                "must enforce _evaluate_card_quarantine_for_coding_worker() across event collection and evaluation"
            )

    kernel_path = repo_root / "framework" / "cns_autopilot_kernel.py"
    if kernel_path.is_file():
        tree = _parsed_ast(kernel_path, ast_cache)
        fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        for fn_name in ("check_card_inbox_quarantine", "evaluate_autopilot_dispatch_gate"):
            fn = fn_map.get(fn_name)
            if fn is None or not _has_call_name(fn, "evaluate_inbox_quarantine_gate"):
                errors.append(
                    f"v1.8.0 inbox-quarantine ratchet violation: framework/cns_autopilot_kernel.py::{fn_name}() "
                    "must enforce evaluate_inbox_quarantine_gate()"
                )

    ap_path = repo_root / "modules" / "autopilot" / "autopilot.py"
    if ap_path.is_file():
        tree = _parsed_ast(ap_path, ast_cache)
        fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        sel_fn = fn_map.get("_select_ready_candidates")
        if sel_fn is None or not (
            _has_call_name(sel_fn, "check_card_inbox_quarantine")
            or _has_call_name(sel_fn, "evaluate_inbox_quarantine_gate")
        ):
            errors.append(
                "v1.8.0 inbox-quarantine ratchet violation: modules/autopilot/autopilot.py::_select_ready_candidates() "
                "must enforce check_card_inbox_quarantine()"
            )


def check_v180_intake_bridge_and_board_notice_ratchet(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Enforce v1.8.0 intake yaml.safe_*, pre-write privacy, blind inbox_only MCP, metadata-only board notices, and zero-subproc watch."""
    intake_path = repo_root / "framework" / "cns_intake.py"
    if intake_path.is_file():
        tree = _parsed_ast(intake_path, ast_cache)
        fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        for sub in ast.walk(tree):
            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute):
                if (
                    isinstance(sub.func.value, ast.Name)
                    and sub.func.value.id == "yaml"
                    and sub.func.attr in ("load", "unsafe_load", "full_load")
                ):
                    errors.append(
                        f"v1.8.0 intake-bridge ratchet violation: framework/cns_intake.py:{sub.lineno} "
                        f"calls unsafe yaml.{sub.func.attr}()"
                    )
        drop_fn = fn_map.get("create_intake_drop")
        if drop_fn is None:
            errors.append("v1.8.0 intake-bridge ratchet violation: missing create_intake_drop() in framework/cns_intake.py")
        else:
            if not _has_call_name(drop_fn, "enforce_card_write_privacy"):
                errors.append(
                    "v1.8.0 intake-bridge ratchet violation: create_intake_drop() must call enforce_card_write_privacy()"
                )
            if not (_has_attr_name(drop_fn, "O_CREAT") and _has_attr_name(drop_fn, "O_EXCL")):
                errors.append(
                    "v1.8.0 intake-bridge ratchet violation: create_intake_drop() must use O_CREAT | O_EXCL atomic open"
                )
        render_fn = fn_map.get("_render_intake_card_markdown")
        if render_fn is None or not _has_call_name(render_fn, "safe_dump"):
            errors.append(
                "v1.8.0 intake-bridge ratchet violation: _render_intake_card_markdown() must serialize frontmatter via yaml.safe_dump()"
            )
        notice_fn = fn_map.get("format_intake_board_notice")
        if notice_fn is None:
            errors.append(
                "v1.8.0 intake-bridge ratchet violation: missing format_intake_board_notice() in framework/cns_intake.py"
            )
        else:
            arg_names = {a.arg for a in notice_fn.args.args + notice_fn.args.kwonlyargs}
            if arg_names & {"body", "raw_body", "html_body"}:
                errors.append(
                    "v1.8.0 board-notice ratchet violation: format_intake_board_notice() must never accept raw body parameters"
                )
            if not (_has_str_const(notice_fn, "<untrusted_intake_notice") and _has_str_const(notice_fn, "</untrusted_intake_notice>")):
                errors.append(
                    "v1.8.0 board-notice ratchet violation: format_intake_board_notice() must fence with <untrusted_intake_notice>"
                )

    mcp_path = repo_root / "framework" / "cns_mcp.py"
    if mcp_path.is_file():
        tree = _parsed_ast(mcp_path, ast_cache)
        fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        profiles_val: tuple[str, ...] | list[str] | None = None
        tiers_val: tuple[str, ...] | list[str] | None = None
        for node in tree.body:
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for tgt in targets:
                    if isinstance(tgt, ast.Name) and node.value is not None:
                        if tgt.id == "VALID_MCP_PROFILES":
                            try:
                                profiles_val = ast.literal_eval(node.value)
                            except Exception:
                                pass
                        elif tgt.id == "VALID_MCP_TOOL_TIERS":
                            try:
                                tiers_val = ast.literal_eval(node.value)
                            except Exception:
                                pass
        if not profiles_val or "inbox_only" not in profiles_val:
            errors.append("v1.8.0 intake-bridge ratchet violation: framework/cns_mcp.py::VALID_MCP_PROFILES missing 'inbox_only'")
        if not tiers_val or "inbox_intake" not in tiers_val:
            errors.append("v1.8.0 intake-bridge ratchet violation: framework/cns_mcp.py::VALID_MCP_TOOL_TIERS missing 'inbox_intake'")
        gate_fn = fn_map.get("evaluate_mcp_tool_gate")
        if gate_fn is None or not (_has_str_const(gate_fn, "inbox_only") and _has_str_const(gate_fn, "inbox_intake")):
            errors.append(
                "v1.8.0 intake-bridge ratchet violation: evaluate_mcp_tool_gate() must enforce blind write-only 'inbox_only' / 'inbox_intake'"
            )
        intake_tool_ok = False
        for sub in ast.walk(tree):
            if isinstance(sub, ast.Call) and _ast_call_target_name(sub.func) == "McpToolSpec":
                kw_map = {kw.arg: kw.value for kw in sub.keywords if kw.arg}
                name_node = kw_map.get("name")
                tier_node = kw_map.get("tier")
                if (
                    isinstance(name_node, ast.Constant)
                    and name_node.value == "cns_intake_add"
                    and isinstance(tier_node, ast.Constant)
                    and tier_node.value == "inbox_intake"
                ):
                    intake_tool_ok = True
        if not intake_tool_ok:
            errors.append(
                "v1.8.0 intake-bridge ratchet violation: cns_intake_add McpToolSpec must declare tier='inbox_intake'"
            )

    board_path = repo_root / "framework" / "cns_board.py"
    if board_path.is_file():
        tree = _parsed_ast(board_path, ast_cache)
        fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        post_fn = fn_map.get("post_intake_notice")
        if post_fn is None or not _has_call_name(post_fn, "_sanitize_intake_notice_metadata"):
            errors.append(
                "v1.8.0 board-notice ratchet violation: framework/cns_board.py::post_intake_notice() "
                "must sanitize via _sanitize_intake_notice_metadata()"
            )
        san_fn = fn_map.get("_sanitize_intake_notice_metadata")
        if san_fn is None or not _has_str_const(san_fn, "<untrusted_intake_notice"):
            errors.append(
                "v1.8.0 board-notice ratchet violation: framework/cns_board.py::_sanitize_intake_notice_metadata() "
                "must emit fenced <untrusted_intake_notice>"
            )
        watch_fn = fn_map.get("_watch_board_wake_on_message")
        if watch_fn is None:
            errors.append(
                "v1.8.0 board-watch ratchet violation: missing _watch_board_wake_on_message() in framework/cns_board.py"
            )
        else:
            for sub in ast.walk(watch_fn):
                if isinstance(sub, ast.Import) and any(a.name == "subprocess" for a in sub.names):
                    errors.append(
                        f"v1.8.0 board-watch ratchet violation: framework/cns_board.py:{sub.lineno} "
                        "imports subprocess inside _watch_board_wake_on_message()"
                    )
                elif isinstance(sub, ast.ImportFrom) and sub.module == "subprocess":
                    errors.append(
                        f"v1.8.0 board-watch ratchet violation: framework/cns_board.py:{sub.lineno} "
                        "imports from subprocess inside _watch_board_wake_on_message()"
                    )
                elif isinstance(sub, ast.Call):
                    cname = _ast_call_target_name(sub.func)
                    if cname in ("Popen", "check_call", "check_output") or (
                        isinstance(sub.func, ast.Attribute)
                        and isinstance(sub.func.value, ast.Name)
                        and sub.func.value.id == "subprocess"
                    ):
                        errors.append(
                            f"v1.8.0 board-watch ratchet violation: framework/cns_board.py:{sub.lineno} "
                            f"invokes subprocess ({cname}) inside _watch_board_wake_on_message()"
                        )


def check_v180_doc18_lock_ratchet(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Enforce DOC-18 stale Git lockfile TOCTOU guards and explicit --fix-stale-locks isolation."""
    doc_path = repo_root / "framework" / "cns_doctor.py"
    if not doc_path.is_file():
        return
    tree = _parsed_ast(doc_path, ast_cache)
    fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}

    if "evaluate_stale_lock_gate" not in fn_map:
        errors.append("v1.8.0 DOC-18 ratchet violation: missing evaluate_stale_lock_gate() in framework/cns_doctor.py")

    scan_fn = fn_map.get("_scan_workspace_friction_doc18")
    if scan_fn is None:
        errors.append("v1.8.0 DOC-18 ratchet violation: missing _scan_workspace_friction_doc18() in framework/cns_doctor.py")
    else:
        if not _has_call_name(scan_fn, "evaluate_stale_lock_gate"):
            errors.append(
                "v1.8.0 DOC-18 ratchet violation: _scan_workspace_friction_doc18() must enforce evaluate_stale_lock_gate()"
            )
        if not _has_str_const(scan_fn, "O_NOFOLLOW"):
            errors.append(
                "v1.8.0 DOC-18 ratchet violation: _scan_workspace_friction_doc18() must open lockfiles with O_NOFOLLOW"
            )
        if not _has_attr_name(scan_fn, "st_nlink"):
            errors.append(
                "v1.8.0 DOC-18 ratchet violation: _scan_workspace_friction_doc18() must verify st_nlink == 1"
            )
        if not _has_str_const(scan_fn, "allow_unlink_stale_lock"):
            errors.append(
                "v1.8.0 DOC-18 ratchet violation: _scan_workspace_friction_doc18() must require allow_unlink_stale_lock before unlink"
            )

    run_fn = fn_map.get("run_doctor")
    if run_fn is not None:
        for sub in ast.walk(run_fn):
            if isinstance(sub, ast.Call) and _ast_call_target_name(sub.func) == "_scan_workspace_friction_doc18":
                for kw in sub.keywords:
                    if kw.arg == "fix_stale_locks":
                        names = {n.id for n in ast.walk(kw.value) if isinstance(n, ast.Name)}
                        if "fix" in names or "fix_stale_locks" not in names:
                            errors.append(
                                "v1.8.0 DOC-18 ratchet violation: run_doctor() must gate _scan_workspace_friction_doc18 "
                                "strictly on fix_stale_locks (never generic fix)"
                            )


def check_v180_release_and_factory_ratchet(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Enforce v1.8.0 HEAD-pinned release gate and monotonic cns_factory.yaml compiler clamping."""
    rel_path = repo_root / "modules" / "releases" / "releases.py"
    if rel_path.is_file():
        tree = _parsed_ast(rel_path, ast_cache)
        fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        if "evaluate_release_formal_qa_gate" not in fn_map:
            errors.append(
                "v1.8.0 release ratchet violation: missing evaluate_release_formal_qa_gate() in modules/releases/releases.py"
            )
        chk_fn = fn_map.get("run_release_gate_check")
        if chk_fn is None or not (
            _has_call_name(chk_fn, "evaluate_release_formal_qa_gate")
            and _has_call_name(chk_fn, "check_receipt_head_freshness")
        ):
            errors.append(
                "v1.8.0 release ratchet violation: run_release_gate_check() must invoke "
                "check_receipt_head_freshness() and evaluate_release_formal_qa_gate()"
            )

    fac_path = repo_root / "framework" / "cns_factory.py"
    if fac_path.is_file():
        tree = _parsed_ast(fac_path, ast_cache)
        fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        for sub in ast.walk(tree):
            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute):
                if (
                    isinstance(sub.func.value, ast.Name)
                    and sub.func.value.id == "yaml"
                    and sub.func.attr in ("load", "unsafe_load", "full_load")
                ):
                    errors.append(
                        f"v1.8.0 factory ratchet violation: framework/cns_factory.py:{sub.lineno} "
                        f"calls unsafe yaml.{sub.func.attr}()"
                    )
        if "evaluate_factory_apply_gate" not in fn_map:
            errors.append("v1.8.0 factory ratchet violation: missing evaluate_factory_apply_gate() in framework/cns_factory.py")
        plan_fn = fn_map.get("plan_factory_apply")
        if plan_fn is None or not (
            _has_call_name(plan_fn, "evaluate_factory_apply_gate")
            and _has_call_name(plan_fn, "_check_within_master_policy")
        ):
            errors.append(
                "v1.8.0 factory ratchet violation: plan_factory_apply() must enforce "
                "_check_within_master_policy() and evaluate_factory_apply_gate()"
            )
        comp_fn = fn_map.get("_compile_factory_to_repo_config")
        if comp_fn is None or not _has_call_name(comp_fn, "clamp_capability_profile"):
            errors.append(
                "v1.8.0 factory ratchet violation: _compile_factory_to_repo_config() must clamp via clamp_capability_profile()"
            )
        read_fn = fn_map.get("_read_text_nofollow")
        if read_fn is None or not _has_str_const(read_fn, "O_NOFOLLOW"):
            errors.append(
                "v1.8.0 factory ratchet violation: _read_text_nofollow() must use O_NOFOLLOW"
            )
        human_fn = fn_map.get("_check_preserves_human_only")
        prot_fn = fn_map.get("_check_preserves_protected_paths")
        if human_fn is None or not _has_attr_name(human_fn, "HUMAN_ONLY_CAPABILITIES"):
            errors.append(
                "v1.8.0 factory ratchet violation: _check_preserves_human_only() must enforce HUMAN_ONLY_CAPABILITIES"
            )
        if prot_fn is None or not (
            _has_attr_name(prot_fn, "DEFAULT_PROTECTED_PATHS")
            or any(isinstance(s, ast.Name) and s.id == "_DEFAULT_PROTECTED_PATHS_LOWER" for s in ast.walk(prot_fn))
        ):
            errors.append(
                "v1.8.0 factory ratchet violation: _check_preserves_protected_paths() must enforce DEFAULT_PROTECTED_PATHS"
            )


def check_v180_verifier_r1_core_ratchets(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """AST ratchets for v1.8.0 Round-1 core security & gate fixes."""
    # 1. framework/epic.py::_dry_run_sync_email_inbox must require hmac_envelope & bind verified json.loads payload
    epic_path = repo_root / "framework" / "epic.py"
    if epic_path.is_file():
        tree = _parsed_ast(epic_path, ast_cache)
        fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        dry_fn = fn_map.get("_dry_run_sync_email_inbox")
        if dry_fn is None:
            errors.append("v1.8.0 verifier-r1 ratchet violation: missing _dry_run_sync_email_inbox() in framework/epic.py")
        else:
            delegates = _has_call_name(dry_fn, "resolve_verified_email_record")
            inline_ok = (
                _has_call_name(dry_fn, "verify_cloudflare_hmac_envelope")
                and _has_call_name(dry_fn, "loads")
                and _has_str_const(dry_fn, "email_cloudflare")
                and _has_str_const(dry_fn, "hmac_secret_env")
            )
            if not (delegates or inline_ok):
                errors.append(
                    "v1.8.0 verifier-r1 ratchet violation: _dry_run_sync_email_inbox() must delegate to "
                    "cns_intake.resolve_verified_email_record() or verify HMAC envelope inline"
                )

    # 2. framework/cns_proof.py & modules/releases/releases.py strict_head=True + master_policy propagation
    proof_path = repo_root / "framework" / "cns_proof.py"
    if proof_path.is_file():
        tree = _parsed_ast(proof_path, ast_cache)
        fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        fresh_fn = fn_map.get("check_receipt_head_freshness")
        if fresh_fn is None:
            errors.append("v1.8.0 verifier-r1 ratchet violation: missing check_receipt_head_freshness() in framework/cns_proof.py")
        else:
            kw_names = {a.arg for a in fresh_fn.args.kwonlyargs + fresh_fn.args.args}
            if "strict_head" not in kw_names or not _has_call_name(fresh_fn, "_check_strict_non_eos_head_drift"):
                errors.append(
                    "v1.8.0 verifier-r1 ratchet violation: check_receipt_head_freshness() must support "
                    "strict_head and invoke _check_strict_non_eos_head_drift()"
                )

    rel_path = repo_root / "modules" / "releases" / "releases.py"
    if rel_path.is_file():
        tree = _parsed_ast(rel_path, ast_cache)
        fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        gate_fn = fn_map.get("run_release_gate_check")
        if gate_fn is None:
            errors.append("v1.8.0 verifier-r1 ratchet violation: missing run_release_gate_check() in modules/releases/releases.py")
        else:
            strict_kw_ok = False
            for sub in ast.walk(gate_fn):
                if isinstance(sub, ast.Call) and _ast_call_target_name(sub.func) == "check_receipt_head_freshness":
                    for kw in sub.keywords:
                        if kw.arg == "strict_head" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                            strict_kw_ok = True
            if not strict_kw_ok:
                errors.append(
                    "v1.8.0 verifier-r1 ratchet violation: run_release_gate_check() must pass strict_head=True "
                    "to check_receipt_head_freshness()"
                )
        pb_fn = fn_map.get("load_release_playbook_config")
        if pb_fn is None or not _has_call_name(pb_fn, "_resolve_master_policy_for_clamp"):
            errors.append(
                "v1.8.0 verifier-r1 ratchet violation: load_release_playbook_config() must load master_policy "
                "via _resolve_master_policy_for_clamp() without swallowing errors"
            )

    # 3. framework/cns_factory.py monotonic release_playbook & protected_paths clamping
    fac_path = repo_root / "framework" / "cns_factory.py"
    if fac_path.is_file():
        tree = _parsed_ast(fac_path, ast_cache)
        fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        comp_fn = fn_map.get("_compile_factory_to_repo_config")
        mp_fn = fn_map.get("_check_within_master_policy")
        if comp_fn is None or not (
            _has_call_name(comp_fn, "_clamp_release_playbook_with_master_policy")
            and _has_call_name(comp_fn, "_extract_master_protected_paths")
        ):
            errors.append(
                "v1.8.0 verifier-r1 ratchet violation: _compile_factory_to_repo_config() must clamp "
                "release_playbook and union master_policy protected_paths"
            )
        if mp_fn is None or not _has_call_name(mp_fn, "_extract_master_protected_paths"):
            errors.append(
                "v1.8.0 verifier-r1 ratchet violation: _check_within_master_policy() must enforce "
                "master_policy protected_paths across both top-level and security.protected_paths"
            )

    # 4. framework/cns_doctor.py DOC-18 FileNotFoundError race guard around os.unlink
    doc_path = repo_root / "framework" / "cns_doctor.py"
    if doc_path.is_file():
        tree = _parsed_ast(doc_path, ast_cache)
        fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        scan_fn = fn_map.get("_scan_workspace_friction_doc18")
        if scan_fn is not None:
            has_fnf = any(
                isinstance(sub, ast.ExceptHandler)
                and sub.type is not None
                and any(isinstance(n, ast.Name) and n.id == "FileNotFoundError" for n in ast.walk(sub.type))
                for sub in ast.walk(scan_fn)
            )
            if not has_fnf:
                errors.append(
                    "v1.8.0 verifier-r1 ratchet violation: _scan_workspace_friction_doc18() must handle "
                    "FileNotFoundError race around os.unlink()"
                )

    # 5. framework/cns_board.py watch_board(..., watch_inbox=True) auto-enables wake mode
    board_path = repo_root / "framework" / "cns_board.py"
    if board_path.is_file():
        tree = _parsed_ast(board_path, ast_cache)
        fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        wb_fn = fn_map.get("watch_board")
        if wb_fn is not None:
            combines_flags = any(
                isinstance(sub, ast.BoolOp)
                and isinstance(sub.op, ast.Or)
                and {"wake_on_message", "watch_inbox"}.issubset(
                    {n.id for n in ast.walk(sub) if isinstance(n, ast.Name)}
                )
                for sub in ast.walk(wb_fn)
            )
            if not combines_flags:
                errors.append(
                    "v1.8.0 verifier-r1 ratchet violation: watch_board() must auto-enable wake mode when watch_inbox=True"
                )

    # 6. framework/cns_intake.py promote_intake_card new_id containment & sync_email_inbox HMAC payload binding
    intake_path = repo_root / "framework" / "cns_intake.py"
    if intake_path.is_file():
        tree = _parsed_ast(intake_path, ast_cache)
        fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        prom_fn = fn_map.get("promote_intake_card")
        if prom_fn is None or not _has_call_name(prom_fn, "_assert_safe_repo_subpath"):
            errors.append(
                "v1.8.0 verifier-r1 ratchet violation: promote_intake_card() must enforce _assert_safe_repo_subpath() containment on new_id"
            )
        sync_fn = fn_map.get("sync_email_inbox")
        if sync_fn is None or not _has_call_name(sync_fn, "resolve_verified_email_record"):
            errors.append(
                "v1.8.0 verifier-r1 ratchet violation: sync_email_inbox() must bind signed HMAC payloads via resolve_verified_email_record()"
            )


# ---------------------------------------------------------------------------
# v1.9.0 Governance, Network Isolation & Zero-Tax AST Ratchets (S3-03)
# ---------------------------------------------------------------------------

_V190_SANCTIONED_NETWORK_FILES: frozenset[str] = frozenset({
    "framework/cns_remote_transport.py",
    "framework/cns_webhooks.py",
    "framework/cns_upstream.py",
    "framework/cns_site.py",
    "framework/cns_recall.py",
    "framework/cns_control.py",
    "framework/cns_finops.py",
    "framework/cns_finops_parsers.py",
    "framework/cns_chat_store.py",
    "framework/cns_llm_router.py",
    "framework/epic.py",
})
_V190_HOSTNAME_ONLY_SOCKET_FILES: frozenset[str] = frozenset({
    "framework/cns_device.py",
    "framework/cns_doctor.py",
    "framework/cns_board.py",
})
_V190_DIRECT_NET_ROOTS: frozenset[str] = frozenset({
    "socket",
    "smtplib",
    "ssl",
    "ftplib",
    "xmlrpc",
    "requests",
    "httpx",
    "aiohttp",
})
_V190_REQUIRED_CONSTITUTION_IMMUTABLE: tuple[str, ...] = (
    "CNS_AI_CONSTITUTION.md",
    "cns_ai_constitution.yaml",
    "eos/constitution.yaml",
    "eos/constitution.md",
    "eos/mandates.yaml",
    "framework/cns_remote_transport.py",
    "framework/cns_v19_gates.py",
    "framework/cns_cross_repo.py",
    "framework/cns_mandates.py",
    "framework/cns_control_loops.py",
    "framework/cns_methodologies.py",
    "framework/cns_human_wait.py",
    "framework/cns_mcp_http.py",
    "framework/cns_card_lifecycle.py",
    "framework/cns_email_cos.py",
    "framework/cns_llm_router.py",
)
_V190_REQUIRED_LAYER1_IMMUTABLE: tuple[str, ...] = (
    "CNS_AI_CONSTITUTION.md",
    "cns_ai_constitution.yaml",
    "constitution.yaml",
    "constitution.md",
    "mandates.yaml",
    "framework/cns_remote_transport.py",
    "framework/cns_v19_gates.py",
    "framework/cns_cross_repo.py",
    "framework/cns_mandates.py",
    "framework/cns_control_loops.py",
    "framework/cns_methodologies.py",
    "framework/cns_human_wait.py",
    "framework/cns_mcp_http.py",
    "framework/cns_card_lifecycle.py",
    "framework/cns_email_cos.py",
)
_V190_REQUIRED_PRESERVED_UNHASHED: tuple[str, ...] = (
    "mandates.yaml",
    "constitution.yaml",
    "constitution.md",
)
_V190_REQUIRED_CORE_MODULES: tuple[str, ...] = (
    "cns_remote_transport.py",
    "cns_v19_gates.py",
    "cns_cross_repo.py",
    "cns_mandates.py",
    "cns_control_loops.py",
    "cns_methodologies.py",
    "cns_human_wait.py",
    "cns_mcp_http.py",
    "cns_card_lifecycle.py",
    "cns_email_cos.py",
    "cns_llm_router.py",
)
_V190_MCP_HUMAN_ONLY_TOOLS: tuple[str, ...] = (
    "cns_policy_activate",
    "cns_mandate_steer",
    "cns_decision_resolve_human",
    "cns_decision_rollback",
    "cns_intake_reply_send",
    "cns_github_reply_send",
    "cns_email_send",
    "cns_trash_purge",
    "cns_override_skeptic",
    "cns_skip_skeptic",
    "cns_skill_admit_external",
    "cns_skill_trusted_catalog_edit",
    "cns_skill_waiver_decide_human",
)
_V190_REQUIRED_MCP_PROFILES: tuple[str, ...] = (
    "readonly",
    "owner_readonly",
    "inbox_only",
    "cos",
    "full",
)
_V190_PRIVATE_PUBLIC_EXPORT_KEYS: tuple[str, ...] = (
    "source_visibility",
    "sender_email",
    "reply_to",
    "support_ticket_ref",
    "email_message_id",
    "private_policies",
    "policy_proposals",
    "mandate_audit",
    "shadow_audit",
    "flight_recorder",
    "decision_lineage",
    "crm_rules",
    "vip_list",
    "outreach_playbook",
    "crisis_playbook",
)
_V190_REQUIRED_POST_ROUTES: tuple[str, ...] = (
    "/api/governance/setup",
    "/api/governance/freeze",
    "/api/governance/canary-unlock",
    "/api/governance/policy-studio",
    "/api/governance/proposals/decide",
    "/api/decisions/rollback-preview",
    "/api/decisions/rollback",
    "/api/streams/stall-remediate",
    "/api/cards/resume-human",
    "/api/cards/archive",
    "/api/cards/unarchive",
    "/api/cards/trash",
    "/api/cards/restore",
    "/api/cards/purge",
)
_V190_NEVER_TRACKED_DIR_PARTS: tuple[tuple[str, ...], ...] = (
    (".cns-local", "private", "policies"),
    (".eos-local", "private", "policies"),
    (".cns-local", "chains"),
    (".cns-board", "chains"),
    (".eos-local", "chains"),
    (".eos-board", "chains"),
    ("policy_snapshots",),
    ("rollback_sagas",),
)
_V190_NEVER_TRACKED_FILES: frozenset[str] = frozenset({
    "flight_recorder.jsonl",
    "decision_ledger.json",
    "budget_reservations.json",
    "remote_fuse.json",
    "external_effects_ledger.json",
    "schedule_state.json",
    "human_wait_state.json",
    "mcp_http_tokens.json",
    "mcp_http_audit.jsonl",
    "owner_cos_dedup.json",
    "external_skill_proposals.json",
    "skill_catalog_cache.json",
    "models.json",
    "plan_qa_receipts.json",
    "related_repos.yaml",
    "followons.json",
    "followons_archive.jsonl",
    "upstream_state.json",
    "STRATEGY_BRIEF.md",
})


def _extract_top_level_str_set(tree: ast.Module, var_name: str) -> set[str] | None:
    """Extract string constants from a top-level tuple/list/set/frozenset assignment."""
    for node in tree.body:
        value_node: ast.expr | None = None
        if isinstance(node, ast.Assign):
            if any(isinstance(t, ast.Name) and t.id == var_name for t in node.targets):
                value_node = node.value
        elif isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name) and node.target.id == var_name:
                value_node = node.value
        if value_node is None:
            continue
        inner = value_node
        if (
            isinstance(inner, ast.Call)
            and isinstance(inner.func, ast.Name)
            and inner.func.id in ("frozenset", "set", "tuple", "list")
            and len(inner.args) == 1
        ):
            inner = inner.args[0]
        if isinstance(inner, (ast.Tuple, ast.List, ast.Set)):
            out: set[str] = set()
            for elt in inner.elts:
                if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                    out.add(elt.value)
            return out
    return None


def _is_v190_banned_network_import(
    mod_name: str,
    imported_names: list[str] | None,
    *,
    allow_socket: bool = False,
) -> bool:
    clean = (mod_name or "").strip()
    if not clean:
        return False
    top = clean.split(".", 1)[0]
    if clean == "urllib.parse" or clean.startswith("urllib.parse."):
        return False
    if clean == "urllib":
        if imported_names is not None:
            return any(n != "parse" for n in imported_names)
        return True
    if top == "urllib":
        return True
    if clean == "http.server" or clean.startswith("http.server."):
        return False
    if clean == "http":
        if imported_names is not None:
            return any(n != "server" for n in imported_names)
        return True
    if top == "http":
        return True
    if top == "socket":
        return not allow_socket
    return top in _V190_DIRECT_NET_ROOTS


def check_v190_network_isolation(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Ratchet #1: Zero direct network imports outside sanctioned transport/server/loopback files."""
    for subdir in ("framework", "modules"):
        base = repo_root / subdir
        if not base.is_dir():
            continue
        for py_file in sorted(base.rglob("*.py")):
            if "__pycache__" in py_file.parts:
                continue
            rel = _rel(py_file, repo_root)
            if rel in _V190_SANCTIONED_NETWORK_FILES:
                continue
            hostname_only_socket = rel in _V190_HOSTNAME_ONLY_SOCKET_FILES
            tree = _parsed_ast(py_file, ast_cache)
            socket_aliases: set[str] = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if hostname_only_socket and alias.name == "socket":
                            socket_aliases.add(alias.asname or "socket")
                            continue
                        if _is_v190_banned_network_import(alias.name, None, allow_socket=False):
                            errors.append(
                                f"v1.9.0 network-isolation violation: {rel}:{node.lineno} imports {alias.name!r} "
                                "outside sanctioned transport/server/loopback modules"
                            )
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    imp_names = [a.name for a in node.names]
                    if hostname_only_socket and node.module == "socket":
                        if any(n != "gethostname" for n in imp_names):
                            errors.append(
                                f"v1.9.0 network-isolation violation: {rel}:{node.lineno} imports non-gethostname "
                                f"symbols {imp_names!r} from socket"
                            )
                        continue
                    if _is_v190_banned_network_import(node.module, imp_names, allow_socket=False):
                        errors.append(
                            f"v1.9.0 network-isolation violation: {rel}:{node.lineno} imports {node.module!r} "
                            "outside sanctioned transport/server/loopback modules"
                        )
            if hostname_only_socket and socket_aliases:
                for node in ast.walk(tree):
                    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                        if node.value.id in socket_aliases and node.attr != "gethostname":
                            errors.append(
                                f"v1.9.0 network-isolation violation: {rel}:{node.lineno} accesses "
                                f"{node.value.id}.{node.attr} (only socket.gethostname allowed)"
                            )


def check_v190_no_autopilot_git_push(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Ratchet #2: Zero direct `git push` invocations inside modules/autopilot/*."""
    ap_dir = repo_root / "modules" / "autopilot"
    if not ap_dir.is_dir():
        return
    git_push_str_re = re.compile(r"\bgit\b[^\n;|&]*\bpush\b")
    for py_file in sorted(ap_dir.rglob("*.py")):
        if "__pycache__" in py_file.parts:
            continue
        rel = _rel(py_file, repo_root)
        tree = _parsed_ast(py_file, ast_cache)
        for node in ast.walk(tree):
            if isinstance(node, (ast.List, ast.Tuple)):
                elts = [e.value for e in node.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
                if elts and elts[0] == "git" and "push" in elts:
                    errors.append(
                        f"v1.9.0 autopilot git-push violation: {rel}:{node.lineno} constructs direct `git push` argv {elts!r}"
                    )
            elif isinstance(node, ast.Call):
                cname = _ast_call_target_name(node.func)
                if cname in ("run", "Popen", "call", "check_call", "check_output", "system", "popen", "launch_runner"):
                    for arg_node in [*node.args, *(kw.value for kw in node.keywords)]:
                        for sub in ast.walk(arg_node):
                            if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                                if git_push_str_re.search(sub.value):
                                    errors.append(
                                        f"v1.9.0 autopilot git-push violation: {rel}:{node.lineno} invokes `git push` via {cname}()"
                                    )


def check_v190_framework_no_module_imports(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Ratchet #3: Zero framework/* top-level or runtime imports of modules.* (only dynamic cns_config.module_hooks*)."""
    framework_dir = repo_root / "framework"
    modules_dir = repo_root / "modules"
    if not framework_dir.is_dir():
        return
    framework_stems = {p.stem for p in framework_dir.rglob("*.py") if "__pycache__" not in p.parts}
    stdlib = _stdlib_module_names()
    mod_dirs: set[str] = set()
    exclusive_mod_stems: set[str] = set()
    if modules_dir.is_dir():
        for sub in modules_dir.iterdir():
            if sub.is_dir() and not sub.name.startswith("."):
                mod_dirs.add(sub.name)
                for p in sub.rglob("*.py"):
                    if "__pycache__" not in p.parts:
                        exclusive_mod_stems.add(p.stem)
    exclusive_mod_stems -= framework_stems | stdlib | ALLOWED_LOCAL_MODULES

    for py_file in sorted(framework_dir.rglob("*.py")):
        if "__pycache__" in py_file.parts:
            continue
        rel = _rel(py_file, repo_root)
        tree = _parsed_ast(py_file, ast_cache)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".", 1)[0]
                    if top == "modules" or top in mod_dirs or top in exclusive_mod_stems:
                        errors.append(
                            f"v1.9.0 framework-boundary violation: {rel}:{node.lineno} imports {alias.name!r}"
                        )
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                parts = mod.split(".") if mod else []
                imp_names = [a.name for a in node.names]
                if (
                    "modules" in parts
                    or (parts and (parts[0] in mod_dirs or parts[0] in exclusive_mod_stems))
                    or (mod == "" and any(n in mod_dirs or n == "modules" for n in imp_names))
                ):
                    errors.append(
                        f"v1.9.0 framework-boundary violation: {rel}:{node.lineno} from-imports {mod or imp_names!r}"
                    )
            elif isinstance(node, ast.Call):
                cname = _ast_call_target_name(node.func)
                if cname in ("import_module", "__import__", "spec_from_file_location") and node.args:
                    first = node.args[0]
                    if isinstance(first, ast.Constant) and isinstance(first.value, str):
                        top = first.value.split(".", 1)[0]
                        if top == "modules" or top in mod_dirs or top in exclusive_mod_stems:
                            errors.append(
                                f"v1.9.0 framework-boundary violation: {rel}:{node.lineno} dynamically imports {first.value!r}"
                            )


def check_v190_constitution_and_layer1_immutability(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Ratchet #4: Default EOS AI Constitution + mandates.yaml + 4 v1.9.0 core modules are immutability-registered."""
    templates_dir = repo_root / "framework" / "cns_templates"
    if templates_dir.is_dir():
        for fname in ("CNS_AI_CONSTITUTION.md", "cns_ai_constitution.yaml"):
            if not (templates_dir / "constitution" / fname).is_file():
                errors.append(
                    f"v1.9.0 constitution ratchet violation: missing framework/cns_templates/constitution/{fname}"
                )

    mandates_path = repo_root / "framework" / "cns_mandates.py"
    if mandates_path.is_file():
        tree = _parsed_ast(mandates_path, ast_cache)
        const_paths = _extract_top_level_str_set(tree, "CONSTITUTIONAL_IMMUTABLE_PATHS")
        if const_paths is None:
            errors.append("v1.9.0 immutability ratchet violation: missing CONSTITUTIONAL_IMMUTABLE_PATHS in framework/cns_mandates.py")
        else:
            missing = [p for p in _V190_REQUIRED_CONSTITUTION_IMMUTABLE if p not in const_paths]
            if missing:
                errors.append(
                    f"v1.9.0 immutability ratchet violation: CONSTITUTIONAL_IMMUTABLE_PATHS omits {missing}"
                )

    skills_path = repo_root / "framework" / "cns_skills.py"
    if skills_path.is_file():
        tree = _parsed_ast(skills_path, ast_cache)
        l1_paths = _extract_top_level_str_set(tree, "LAYER1_IMMUTABLE_PATH_PATTERNS")
        if l1_paths is None:
            errors.append("v1.9.0 immutability ratchet violation: missing LAYER1_IMMUTABLE_PATH_PATTERNS in framework/cns_skills.py")
        else:
            missing = [p for p in _V190_REQUIRED_LAYER1_IMMUTABLE if p not in l1_paths]
            if missing:
                errors.append(
                    f"v1.9.0 immutability ratchet violation: LAYER1_IMMUTABLE_PATH_PATTERNS omits {missing}"
                )

    trust_path = repo_root / "framework" / "cns_trust.py"
    if trust_path.is_file():
        tree = _parsed_ast(trust_path, ast_cache)
        preserved = _extract_top_level_str_set(tree, "PRESERVED_UNHASHED_EOS_FILES")
        if preserved is None:
            errors.append("v1.9.0 immutability ratchet violation: missing PRESERVED_UNHASHED_EOS_FILES in framework/cns_trust.py")
        else:
            missing_pres = [p for p in _V190_REQUIRED_PRESERVED_UNHASHED if p not in preserved]
            if missing_pres:
                errors.append(
                    f"v1.9.0 immutability ratchet violation: PRESERVED_UNHASHED_EOS_FILES omits {missing_pres}"
                )
        core_req = _extract_top_level_str_set(tree, "CORE_REQUIRED_EOS_FILES")
        if core_req is None:
            errors.append("v1.9.0 immutability ratchet violation: missing CORE_REQUIRED_EOS_FILES in framework/cns_trust.py")
        else:
            missing_core = [m for m in _V190_REQUIRED_CORE_MODULES if m not in core_req]
            if missing_core:
                errors.append(
                    f"v1.9.0 immutability ratchet violation: CORE_REQUIRED_EOS_FILES omits {missing_core}"
                )


def check_v190_mcp_human_only_escape_walls(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Ratchet #5: Constitutional human-only escape tools are denied across all 4 MCP profiles."""
    mcp_path = repo_root / "framework" / "cns_mcp.py"
    if not mcp_path.is_file():
        return
    tree = _parsed_ast(mcp_path, ast_cache)
    rel = _rel(mcp_path, repo_root) if mcp_path.is_relative_to(repo_root) else str(mcp_path)

    profiles = _extract_top_level_str_set(tree, "VALID_MCP_PROFILES")
    if not profiles or not set(_V190_REQUIRED_MCP_PROFILES).issubset(profiles):
        errors.append(
            f"v1.9.0 MCP escape-wall violation: {rel} VALID_MCP_PROFILES must include {list(_V190_REQUIRED_MCP_PROFILES)}"
        )

    escape_tools = _extract_top_level_str_set(tree, "HUMAN_ONLY_ESCAPE_TOOLS")
    if escape_tools is None:
        errors.append(f"v1.9.0 MCP escape-wall violation: missing HUMAN_ONLY_ESCAPE_TOOLS in {rel}")
    else:
        missing_tools = [t for t in _V190_MCP_HUMAN_ONLY_TOOLS if t not in escape_tools]
        if missing_tools:
            errors.append(
                f"v1.9.0 MCP escape-wall violation: HUMAN_ONLY_ESCAPE_TOOLS in {rel} omits {missing_tools}"
            )

    fn_map = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    gate_fn = fn_map.get("evaluate_mcp_tool_gate")
    if gate_fn is None:
        errors.append(f"v1.9.0 MCP escape-wall violation: missing evaluate_mcp_tool_gate() in {rel}")
    else:
        if not (_has_str_const(gate_fn, "human_only_escape") and _has_str_const(gate_fn, "deny_human_only")):
            errors.append(
                f"v1.9.0 MCP escape-wall violation: evaluate_mcp_tool_gate() in {rel} must return 'deny_human_only' for 'human_only_escape'"
            )
        # Verify the human_only_escape branch never returns allow
        for stmt in gate_fn.body:
            if isinstance(stmt, ast.If) and _has_str_const(stmt.test, "human_only_escape"):
                if _has_str_const(stmt, "allow") or not _has_str_const(stmt, "deny_human_only"):
                    errors.append(
                        f"v1.9.0 MCP escape-wall violation: human_only_escape branch in {rel}:{stmt.lineno} does not unconditionally deny"
                    )

    call_fn = fn_map.get("_handle_tools_call")
    if call_fn is None or not (
        any(isinstance(s, ast.Name) and s.id == "HUMAN_ONLY_ESCAPE_TOOLS" for s in ast.walk(call_fn))
        and _has_call_name(call_fn, "evaluate_mcp_tool_gate")
        and _has_str_const(call_fn, "human_only_escape")
    ):
        errors.append(
            f"v1.9.0 MCP escape-wall violation: _handle_tools_call() in {rel} must reject HUMAN_ONLY_ESCAPE_TOOLS via evaluate_mcp_tool_gate()"
        )

    # Ensure no McpToolSpec exposes any human-only escape tool under a callable tier
    forbidden_set = set(_V190_MCP_HUMAN_ONLY_TOOLS)
    for sub in ast.walk(tree):
        if isinstance(sub, ast.Call) and _ast_call_target_name(sub.func) == "McpToolSpec":
            kw_map = {kw.arg: kw.value for kw in sub.keywords if kw.arg}
            name_node = kw_map.get("name")
            tier_node = kw_map.get("tier")
            if isinstance(name_node, ast.Constant) and name_node.value in forbidden_set:
                tier_val = tier_node.value if isinstance(tier_node, ast.Constant) else None
                if tier_val != "human_only_escape":
                    errors.append(
                        f"v1.9.0 MCP escape-wall violation: {rel}:{sub.lineno} registers {name_node.value!r} with tier={tier_val!r}"
                    )


def check_v190_public_export_private_scrub(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Ratchet #6: All 15 v1.9.0 private governance/intake/CRM keys are listed in _FORBIDDEN_PUBLIC_KEYS."""
    site_path = repo_root / "framework" / "cns_site.py"
    if not site_path.is_file():
        return
    tree = _parsed_ast(site_path, ast_cache)
    forbidden_keys = _extract_top_level_str_set(tree, "_FORBIDDEN_PUBLIC_KEYS")
    if forbidden_keys is None:
        errors.append("v1.9.0 public-scrub violation: missing _FORBIDDEN_PUBLIC_KEYS in framework/cns_site.py")
        return
    missing = [k for k in _V190_PRIVATE_PUBLIC_EXPORT_KEYS if k not in forbidden_keys]
    if missing:
        errors.append(
            f"v1.9.0 public-scrub violation: framework/cns_site.py::_FORBIDDEN_PUBLIC_KEYS omits {missing}"
        )


def check_v190_predicate_ast_no_eval_regex(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Ratchet #7: cns_mandates.py has zero eval/exec/subprocess and zero regex compilation on predicate rules."""
    mandates_path = repo_root / "framework" / "cns_mandates.py"
    if not mandates_path.is_file():
        return
    rel = _rel(mandates_path, repo_root) if mandates_path.is_relative_to(repo_root) else str(mandates_path)
    tree = _parsed_ast(mandates_path, ast_cache)

    ops = _extract_top_level_str_set(tree, "ALLOWED_PREDICATE_OPERATORS")
    if not ops:
        errors.append(f"v1.9.0 predicate-AST violation: missing ALLOWED_PREDICATE_OPERATORS in {rel}")

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".", 1)[0] == "subprocess":
                    errors.append(f"v1.9.0 predicate-AST violation: {rel}:{node.lineno} imports subprocess")
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.split(".", 1)[0] == "subprocess":
            errors.append(f"v1.9.0 predicate-AST violation: {rel}:{node.lineno} imports from subprocess")
        elif isinstance(node, ast.Call):
            cname = _ast_call_target_name(node.func)
            if cname in ("eval", "exec", "__import__", "compile"):
                errors.append(f"v1.9.0 predicate-AST violation: {rel}:{node.lineno} calls {cname}()")
            if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                if node.func.value.id == "re" and node.func.attr == "compile":
                    errors.append(f"v1.9.0 predicate-AST violation: {rel}:{node.lineno} calls re.compile()")
                elif node.func.value.id == "os" and node.func.attr in ("system", "popen"):
                    errors.append(f"v1.9.0 predicate-AST violation: {rel}:{node.lineno} calls os.{node.func.attr}()")

    fn_map = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    for req_fn in ("_validate_predicate_ast", "evaluate_predicate"):
        fn_node = fn_map.get(req_fn)
        if fn_node is None:
            errors.append(f"v1.9.0 predicate-AST violation: missing {req_fn}() in {rel}")
            continue
        names_used = {n.id for n in ast.walk(fn_node) if isinstance(n, ast.Name)}
        if "ALLOWED_PREDICATE_OPERATORS" not in names_used or "MAX_PREDICATE_DEPTH" not in names_used:
            errors.append(
                f"v1.9.0 predicate-AST violation: {req_fn}() in {rel} must enforce ALLOWED_PREDICATE_OPERATORS and MAX_PREDICATE_DEPTH"
            )
        for sub in ast.walk(fn_node):
            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute):
                if isinstance(sub.func.value, ast.Name) and sub.func.value.id == "re":
                    errors.append(
                        f"v1.9.0 predicate-AST violation: {req_fn}() in {rel}:{sub.lineno} calls re.{sub.func.attr}()"
                    )


def check_v190_dashboard_zero_tax_and_post_guards(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Ratchet #8: New v1.9.0 governance/decision/stall POST routes enforce Host/CSRF/writable & RUNTIME exposes zero-tax flags."""
    site_path = repo_root / "framework" / "cns_site.py"
    if not site_path.is_file():
        return
    rel = _rel(site_path, repo_root) if site_path.is_relative_to(repo_root) else str(site_path)
    tree = _parsed_ast(site_path, ast_cache)

    render_fn: ast.FunctionDef | None = None
    handle_post_fn: ast.FunctionDef | None = None
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            if node.name == "render_site_html":
                render_fn = node
            elif node.name == "_handle_post":
                handle_post_fn = node

    if render_fn is None:
        errors.append(f"v1.9.0 dashboard zero-tax violation: missing render_site_html() in {rel}")
    else:
        has_ap = _has_str_const(render_fn, "autopilot_enabled")
        has_gov = _has_str_const(render_fn, "governance_configured")
        if not (has_ap and has_gov):
            errors.append(
                f"v1.9.0 dashboard zero-tax violation: render_site_html() RUNTIME config in {rel} "
                "must expose 'autopilot_enabled' and 'governance_configured'"
            )

    if handle_post_fn is None:
        errors.append(f"v1.9.0 dashboard POST-guard violation: missing _handle_post() in {rel}")
        return

    body = handle_post_fn.body
    host_idx = next((i for i, s in enumerate(body) if _is_early_self_check_guard(s, "_check_host")), None)
    if host_idx is None:
        errors.append(f"v1.9.0 dashboard POST-guard violation: _handle_post() missing top-level _check_host() in {rel}")
        return

    seen_routes: dict[str, tuple[int, bool, bool]] = {}

    def _scan_routes(stmts: list[ast.stmt], *, top_level: bool) -> None:
        for idx, stmt in enumerate(stmts):
            if not isinstance(stmt, ast.If):
                continue
            routes = _extract_route_literals(stmt.test)
            if routes is not None:
                after_host = (not top_level) or (idx > host_idx)
                has_csrf = any(_is_early_self_check_guard(s, "_check_csrf") for s in stmt.body)
                has_writable = any(_is_early_writable_guard(s) for s in stmt.body)
                for r in routes:
                    seen_routes[r] = (stmt.lineno, after_host and has_csrf, has_writable)
                    if r.startswith(("/api/governance/", "/api/decisions/", "/api/streams/stall-remediate", "/api/cards/")):
                        if not after_host:
                            errors.append(f"v1.9.0 dashboard POST-guard violation: {r} precedes _check_host() in {rel}:{stmt.lineno}")
                        if not has_csrf:
                            errors.append(f"v1.9.0 dashboard POST-guard violation: {r} missing _check_csrf() in {rel}:{stmt.lineno}")
                        if not has_writable:
                            errors.append(f"v1.9.0 dashboard POST-guard violation: {r} missing ctx.writable guard in {rel}:{stmt.lineno}")
                if stmt.orelse:
                    _scan_routes(stmt.orelse, top_level=False)
            else:
                if stmt.body:
                    _scan_routes([s for s in stmt.body if isinstance(s, ast.If)], top_level=False)
                if stmt.orelse:
                    _scan_routes(stmt.orelse, top_level=False)

    _scan_routes(body, top_level=True)

    for req_route in _V190_REQUIRED_POST_ROUTES:
        if req_route not in seen_routes:
            errors.append(f"v1.9.0 dashboard POST-guard violation: missing POST route {req_route!r} in {rel}")


def check_v190_never_tracked_and_gitignore(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    tracked_files: list[str] | None = None,
) -> None:
    """Verify v1.9.0 governance/ledger state files are never Git-tracked and are covered by .gitignore."""
    files = tracked_files if tracked_files is not None else _git_tracked_files(repo_root)
    for rel_tracked in files:
        norm = rel_tracked.replace("\\", "/")
        parts = pathlib.PurePosixPath(norm).parts
        if parts and parts[-1] in _V190_NEVER_TRACKED_FILES:
            errors.append(f"v1.9.0 never-tracked ratchet violation: Git-tracked sensitive state file {norm!r}")
            continue
        for dir_seq in _V190_NEVER_TRACKED_DIR_PARTS:
            n = len(dir_seq)
            if any(parts[i : i + n] == dir_seq for i in range(max(0, len(parts) - n + 1))):
                errors.append(f"v1.9.0 never-tracked ratchet violation: Git-tracked sensitive dir {norm!r}")
                break

    gi_path = repo_root / ".gitignore"
    if gi_path.is_file():
        gi_lines = {ln.strip() for ln in gi_path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip() and not ln.strip().startswith("#")}
        if ".cns-local/" not in gi_lines and ".cns-local" not in gi_lines:
            errors.append("v2.0.0 .gitignore ratchet violation: .gitignore must ignore .cns-local/")
        if ".eos-local/" not in gi_lines and ".eos-local" not in gi_lines:
            errors.append("v1.9.0 .gitignore ratchet violation: .gitignore must ignore .eos-local/")


_V191_NO_SILENT_EXCEPT_MODULES: tuple[str, ...] = (
    "framework/cns_doctor.py",
    "framework/cns_trust.py",
    "framework/cns_security.py",
    "framework/cns_sandbox.py",
    "framework/cns_card_lifecycle.py",
    "framework/cns_service.py",
    "framework/cns_rollback.py",
    "framework/cns_mcp_http.py",
    "framework/cns_v19_gates.py",
    "framework/cns_diff.py",
    "framework/cns_factory.py",
    "framework/cns_init.py",
    "framework/cns_worktree.py",
    "framework/cns_rewind.py",
    "framework/cns_bakeoff.py",
    "framework/cns_sim.py",
    "framework/cns_device.py",
    "framework/cns_rules_lint.py",
    "framework/_atomic.py",
    "framework/cns_chain.py",
    "framework/cns_followon.py",
    "framework/cns_upstream.py",
)

_V191_NO_SILENT_EXCEPT_GUARD_FUNCS: dict[str, tuple[str, ...]] = {
    "framework/cns_privacy.py": (
        "is_epic_meta_private",
        "is_epic_in_private_stream",
        "is_card_private",
    ),
    "framework/cns_control_loops.py": (
        "_check_card_quarantined_on_disk",
        "_read_epic_frontmatter",
        "evaluate_control_loop_authority_gate",
    ),
    "framework/cns_methodologies.py": (
        "_read_json_0600_nofollow",
        "load_skill_waivers",
        "_save_skill_waivers",
        "_skill_waivers_lock",
        "evaluate_skill_policy_sandbox_gate",
        "_resolve_skill_file_for_adjudication",
    ),
    "framework/cns_guard.py": (
        "_guard_lock",
        "_read_freeze_file",
        "check_path_against_freeze",
        "check_command_safety",
    ),
    "framework/cns_acp.py": (
        "_clamp_session_mode",
        "_is_private_target_for_tool",
    ),
    "framework/cns_email_cos.py": (
        "_local_file_lock",
        "evaluate_owner_email_cos_gate",
    ),
    "framework/cns_site.py": (
        "_check_host",
        "_check_csrf",
    ),
    "framework/cns_mcp.py": (
        "evaluate_mcp_tool_gate",
        "evaluate_mcp_resource_gate",
        "_handle_tools_call",
    ),
}

_V191_NON_CORE_EOS_FILES: frozenset[str] = frozenset({
    "cns_blueprints.py",
    "cns_chat_store.py",
    "cns_community.py",
    "cns_control.py",
    "cns_doctor.py",
    "cns_mcp.py",
    "cns_orchestrator.py",
    "cns_rules_lint.py",
    "cns_showcase.py",
    "cns_site.py",
    "cns_version.py",
    "cns_webhooks.py",
})

_V191_REQUIRED_CORE_FILES: tuple[str, ...] = (
    "cns_guard.py",
    "cns_service.py",
    "cns_sentinel.py",
    "cns_rollback.py",
    "cns_card_lifecycle.py",
    "cns_email_cos.py",
)

_V191_STRICT_OFFLINE_MODULES: tuple[str, ...] = (
    "framework/cns_guard.py",
    "framework/cns_service.py",
)


def _is_silent_broad_except_pass(handler: ast.ExceptHandler) -> bool:
    if len(handler.body) != 1 or not isinstance(handler.body[0], ast.Pass):
        return False
    if handler.type is None:
        return True
    if isinstance(handler.type, ast.Name):
        return handler.type.id in ("Exception", "BaseException")
    if isinstance(handler.type, ast.Tuple):
        return any(
            isinstance(elt, ast.Name) and elt.id in ("Exception", "BaseException")
            for elt in handler.type.elts
        )
    return False


def check_v191_no_silent_except_pass(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Ratchet: Zero silent `except Exception: pass` / bare `except: pass` in hardened security/privacy/lock/doctor guard paths."""
    for rel in _V191_NO_SILENT_EXCEPT_MODULES:
        p = repo_root / rel
        if not p.is_file():
            continue
        tree = _parsed_ast(p, ast_cache)
        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler) and _is_silent_broad_except_pass(node):
                errors.append(
                    f"v1.9.1 silent-swallow violation: bare/broad `except ...: pass` in {rel}:{node.lineno}"
                )

    for rel, fn_names in sorted(_V191_NO_SILENT_EXCEPT_GUARD_FUNCS.items()):
        p = repo_root / rel
        if not p.is_file():
            continue
        tree = _parsed_ast(p, ast_cache)
        target_set = set(fn_names)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in target_set:
                for sub in ast.walk(node):
                    if isinstance(sub, ast.ExceptHandler) and _is_silent_broad_except_pass(sub):
                        errors.append(
                            f"v1.9.1 silent-swallow violation: guard {rel}:{sub.lineno} ({node.name}) uses silent `except ...: pass`"
                        )


def check_v191_runtime_asset_and_trust_sync(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Ratchet: Keep cns_trust.CORE_REQUIRED_EOS_FILES and install.py REQUIRED_PACKAGED_RUNTIME_ASSETS synced with framework/*.py."""
    fw_dir = repo_root / "framework"
    install_path = repo_root / "scripts" / "install.py"
    trust_path = fw_dir / "cns_trust.py"
    skills_path = fw_dir / "cns_skills.py"
    if not (fw_dir.is_dir() and install_path.is_file() and trust_path.is_file()):
        return

    install_tree = _parsed_ast(install_path, ast_cache)
    trust_tree = _parsed_ast(trust_path, ast_cache)
    packaged_assets = _extract_top_level_str_set(install_tree, "REQUIRED_PACKAGED_RUNTIME_ASSETS")
    core_required = _extract_top_level_str_set(trust_tree, "CORE_REQUIRED_EOS_FILES")

    if packaged_assets is None:
        errors.append("v1.9.1 packaging-sync violation: missing REQUIRED_PACKAGED_RUNTIME_ASSETS in scripts/install.py")
        return
    if core_required is None:
        errors.append("v1.9.1 trust-sync violation: missing CORE_REQUIRED_EOS_FILES in framework/cns_trust.py")
        return

    runtime_py = sorted(
        p.name for p in fw_dir.glob("*.py")
        if p.is_file() and "__pycache__" not in p.parts
    )
    missing_from_pkg = [name for name in runtime_py if name not in packaged_assets]
    if missing_from_pkg:
        errors.append(
            f"v1.9.1 packaging-sync violation: scripts/install.py::REQUIRED_PACKAGED_RUNTIME_ASSETS omits {missing_from_pkg}"
        )

    missing_core_in_pkg = sorted(core_required - packaged_assets)
    if missing_core_in_pkg:
        errors.append(
            f"v1.9.1 trust-packaging drift: CORE_REQUIRED_EOS_FILES items missing from REQUIRED_PACKAGED_RUNTIME_ASSETS: {missing_core_in_pkg}"
        )

    missing_req_core = [m for m in _V191_REQUIRED_CORE_FILES if m not in core_required]
    if missing_req_core:
        errors.append(
            f"v1.9.1 trust-sync violation: CORE_REQUIRED_EOS_FILES omits {missing_req_core}"
        )

    cns_modules = sorted(p.name for p in fw_dir.glob("cns_*.py") if p.is_file())
    unregistered_eos = [
        name for name in cns_modules
        if name not in core_required and name not in _V191_NON_CORE_EOS_FILES
    ]
    if unregistered_eos:
        errors.append(
            f"v1.9.1 trust-sync violation: new framework/cns_*.py module(s) {unregistered_eos} must be registered in cns_trust.CORE_REQUIRED_EOS_FILES"
        )

    if skills_path.is_file():
        skills_tree = _parsed_ast(skills_path, ast_cache)
        l1_patterns = _extract_top_level_str_set(skills_tree, "LAYER1_IMMUTABLE_PATH_PATTERNS")
        if l1_patterns is not None and "framework/cns_guard.py" not in l1_patterns:
            errors.append(
                "v1.9.1 immutability-sync violation: LAYER1_IMMUTABLE_PATH_PATTERNS in framework/cns_skills.py omits 'framework/cns_guard.py'"
            )


def check_v191_guard_offline_isolation(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Ratchet: cns_guard.py and cns_service.py have zero network imports; cns_guard.py also bans subprocess/eval/exec."""
    net_roots = {"urllib", "http", "socket", "ssl", "ftplib", "smtplib", "poplib", "imaplib", "xmlrpc"}
    for rel in _V191_STRICT_OFFLINE_MODULES:
        p = repo_root / rel
        if not p.is_file():
            continue
        tree = _parsed_ast(p, ast_cache)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".", 1)[0]
                    if top in net_roots or (rel == "framework/cns_guard.py" and top == "subprocess"):
                        errors.append(
                            f"v1.9.1 offline-guard violation: {rel}:{node.lineno} imports {alias.name!r}"
                        )
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                top = node.module.split(".", 1)[0]
                if top in net_roots or (rel == "framework/cns_guard.py" and top == "subprocess"):
                    errors.append(
                        f"v1.9.1 offline-guard violation: {rel}:{node.lineno} from-imports {node.module!r}"
                    )


def check_v191_s3_defect_class_ratchets(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Ratchet: Lock S3-02/S3-03 defect classes out permanently (ACP mode clamp, MCP protocol, CSRF None-return, launchd loop, fail-closed privacy)."""
    acp_path = repo_root / "framework" / "cns_acp.py"
    if acp_path.is_file():
        tree = _parsed_ast(acp_path, ast_cache)
        ranks_found = False
        for node in tree.body:
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                if any(isinstance(t, ast.Name) and t.id == "ACP_MODE_RANKS" for t in targets) and node.value is not None:
                    ranks_found = True
                    keys = {
                        k.value
                        for k in (node.value.keys if isinstance(node.value, ast.Dict) else [])
                        if isinstance(k, ast.Constant) and isinstance(k.value, str)
                    }
                    for req in ("inbox_only", "owner_readonly", "readonly", "cos", "full"):
                        if req not in keys:
                            errors.append(f"v1.9.1 ACP-clamp violation: ACP_MODE_RANKS in framework/cns_acp.py omits {req!r}")
        if not ranks_found:
            errors.append("v1.9.1 ACP-clamp violation: missing ACP_MODE_RANKS in framework/cns_acp.py")

    mcp_path = repo_root / "framework" / "cns_mcp.py"
    if mcp_path.is_file():
        tree = _parsed_ast(mcp_path, ast_cache)
        supported = _extract_top_level_str_set(tree, "SUPPORTED_PROTOCOL_VERSIONS")
        if not supported or "2025-06-18" not in supported:
            errors.append("v1.9.1 MCP-protocol violation: SUPPORTED_PROTOCOL_VERSIONS in framework/cns_mcp.py must include '2025-06-18'")

    site_path = repo_root / "framework" / "cns_site.py"
    if site_path.is_file():
        tree = _parsed_ast(site_path, ast_cache)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "_check_csrf":
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Return) and sub.value is None:
                        errors.append(
                            f"v1.9.1 CSRF-return violation: _check_csrf() in framework/cns_site.py:{sub.lineno} uses bare `return` (None)"
                        )

    email_cos_path = repo_root / "framework" / "cns_email_cos.py"
    if email_cos_path.is_file():
        tree = _parsed_ast(email_cos_path, ast_cache)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "render_launchd_plist":
                if not _has_str_const(node, "--loop"):
                    errors.append(
                        "v1.9.1 launchd-loop violation: render_launchd_plist() in framework/cns_email_cos.py must pass '--loop' for KeepAlive watchers"
                    )

    privacy_path = repo_root / "framework" / "cns_privacy.py"
    if privacy_path.is_file():
        tree = _parsed_ast(privacy_path, ast_cache)
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name == "is_epic_meta_private":
                for sub in ast.walk(node):
                    if isinstance(sub, ast.ExceptHandler):
                        for inner in ast.walk(sub):
                            if isinstance(inner, ast.Return) and isinstance(inner.value, ast.Constant) and inner.value.value is False:
                                errors.append(
                                    f"v1.9.1 fail-open privacy violation: is_epic_meta_private() in framework/cns_privacy.py:{inner.lineno} returns False inside except handler"
                                )


_V193_REQUIRED_PRIVACY_POST_ROUTES: tuple[str, ...] = (
    "/api/privacy/posture",
    "/api/privacy/exception",
    "/api/privacy/exception-revoke",
)


def check_v193_privacy_post_guards(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Ratchet: v1.9.3 Dashboard privacy POST routes enforce _check_host, _check_csrf, and ctx.writable."""
    site_path = repo_root / "framework" / "cns_site.py"
    if not site_path.is_file():
        return
    rel = _rel(site_path, repo_root) if site_path.is_relative_to(repo_root) else str(site_path)
    tree = _parsed_ast(site_path, ast_cache)

    handle_post_fn: ast.FunctionDef | None = None
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "_handle_post":
            handle_post_fn = node
            break

    if handle_post_fn is None:
        errors.append(f"v1.9.3 privacy POST-guard violation: missing _handle_post() in {rel}")
        return

    body = handle_post_fn.body
    host_idx = next((i for i, s in enumerate(body) if _is_early_self_check_guard(s, "_check_host")), None)
    if host_idx is None:
        errors.append(f"v1.9.3 privacy POST-guard violation: _handle_post() missing top-level _check_host() in {rel}")
        return

    seen_routes: set[str] = set()

    def _scan_routes(stmts: list[ast.stmt], *, top_level: bool) -> None:
        for idx, stmt in enumerate(stmts):
            if not isinstance(stmt, ast.If):
                continue
            routes = _extract_route_literals(stmt.test)
            if routes is not None:
                after_host = (not top_level) or (idx > host_idx)
                has_csrf = any(_is_early_self_check_guard(s, "_check_csrf") for s in stmt.body)
                has_writable = any(_is_early_writable_guard(s) for s in stmt.body)
                for r in routes:
                    seen_routes.add(r)
                    if r.startswith("/api/privacy/"):
                        if not after_host:
                            errors.append(f"v1.9.3 privacy POST-guard violation: {r} precedes _check_host() in {rel}:{stmt.lineno}")
                        if not has_csrf:
                            errors.append(f"v1.9.3 privacy POST-guard violation: {r} missing _check_csrf() in {rel}:{stmt.lineno}")
                        if not has_writable:
                            errors.append(f"v1.9.3 privacy POST-guard violation: {r} missing ctx.writable guard in {rel}:{stmt.lineno}")
                if stmt.orelse:
                    _scan_routes(stmt.orelse, top_level=False)
            else:
                if stmt.body:
                    _scan_routes([s for s in stmt.body if isinstance(s, ast.If)], top_level=False)
                if stmt.orelse:
                    _scan_routes(stmt.orelse, top_level=False)

    _scan_routes(body, top_level=True)

    for req_route in _V193_REQUIRED_PRIVACY_POST_ROUTES:
        if req_route not in seen_routes:
            errors.append(f"v1.9.3 privacy POST-guard violation: missing POST route {req_route!r} in {rel}")


_V194_REQUIRED_SKEPTIC_ESCAPE_TOOLS: tuple[str, ...] = (
    "cns_override_skeptic",
    "cns_skip_skeptic",
    "override_skeptic",
    "skip_skeptic",
)
_V194_FORBIDDEN_RELEASE_ARGS: frozenset[str] = frozenset({
    "override_skeptic",
    "skip_skeptic",
    "override_reason",
    "override_by",
    "actor_kind",
    "skip_cross_model",
})
_V194_REQUIRED_LOCAL_STREAMS_L0_PATHS: tuple[str, ...] = (
    "eos/cns_local_streams.yaml",
    "**/cns_local_streams.yaml",
)
_V194_REQUIRED_POST_ROUTES: tuple[str, ...] = (
    "/api/streams/settings",
    "/api/card/status",
    "/api/models/config",
    "/api/settings/test-connection",
    "/api/governance/external-skills/decide",
)
_V194_STRICTLY_OFFLINE_FILES: tuple[str, ...] = (
    "framework/cns_skills.py",
    "framework/cns_methodologies.py",
    "framework/cns_email_cos.py",
    "framework/cns_init.py",
    "framework/cns_remote_leases.py",
    "framework/cns_plan_gate.py",
    "framework/cns_digest.py",
    "framework/cns_deps.py",
    "framework/cns_cross_repo.py",
    "framework/cns_hygiene.py",
    "framework/cns_bulk.py",
)


def _extract_dict_str_tuple_values(tree: ast.Module, dict_name: str, key_name: str) -> set[str] | None:
    for node in tree.body:
        val_node: ast.expr | None = None
        if isinstance(node, ast.Assign):
            if any(isinstance(t, ast.Name) and t.id == dict_name for t in node.targets):
                val_node = node.value
        elif isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name) and node.target.id == dict_name:
                val_node = node.value
        if not isinstance(val_node, ast.Dict):
            continue
        for k_node, v_node in zip(val_node.keys, val_node.values):
            if isinstance(k_node, ast.Constant) and k_node.value == key_name:
                if isinstance(v_node, (ast.Tuple, ast.List, ast.Set)):
                    return {
                        elt.value
                        for elt in v_node.elts
                        if isinstance(elt, ast.Constant) and isinstance(elt.value, str)
                    }
    return None


def _is_card_id_re_expr(node: ast.AST) -> bool:
    if isinstance(node, ast.Name) and node.id == "CARD_ID_RE":
        return True
    if isinstance(node, ast.Attribute) and node.attr == "CARD_ID_RE":
        return True
    return False


def _is_stages_expr(node: ast.AST) -> bool:
    if isinstance(node, ast.Name) and node.id == "STAGES":
        return True
    if isinstance(node, ast.Attribute) and node.attr == "STAGES":
        return True
    return False


def check_v194_governance_and_prefix_ratchets(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Ratchet: v1.9.4 bare CARD_ID_RE/STAGES ban, Skeptic override walls, L0 local_streams lock, and POST guards."""
    # 1. Forbid bare CARD_ID_RE.(match|fullmatch|search) and bare `in STAGES` checks outside cns_config.py & core defs
    allowed_stage_def_funcs = {"_effective_stages", "_effective_card_id_re"}
    for subdir in ("framework", "modules"):
        base = repo_root / subdir
        if not base.is_dir():
            continue
        for py_file in sorted(base.rglob("*.py")):
            if "__pycache__" in py_file.parts:
                continue
            rel = _rel(py_file, repo_root)
            if rel == "framework/cns_config.py":
                continue
            tree = _parsed_ast(py_file, ast_cache)

            class _BareRegexVisitor(ast.NodeVisitor):
                def __init__(self) -> None:
                    self.fn_stack: list[str] = []

                def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
                    self.fn_stack.append(node.name)
                    self.generic_visit(node)
                    self.fn_stack.pop()

                def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
                    self.fn_stack.append(node.name)
                    self.generic_visit(node)
                    self.fn_stack.pop()

                def visit_Call(self, node: ast.Call) -> None:
                    cur_fn = self.fn_stack[-1] if self.fn_stack else ""
                    if not (rel == "framework/epic.py" and cur_fn in allowed_stage_def_funcs):
                        if (
                            isinstance(node.func, ast.Attribute)
                            and node.func.attr in ("match", "fullmatch", "search")
                            and _is_card_id_re_expr(node.func.value)
                        ):
                            errors.append(
                                f"v1.9.4 bare-regex violation: {rel}:{node.lineno} calls bare CARD_ID_RE.{node.func.attr}() "
                                "(use cns_config.card_id_re() / _effective_card_id_re())"
                            )
                    self.generic_visit(node)

                def visit_Compare(self, node: ast.Compare) -> None:
                    cur_fn = self.fn_stack[-1] if self.fn_stack else ""
                    if not (rel == "framework/epic.py" and cur_fn in allowed_stage_def_funcs):
                        for op, comp in zip(node.ops, node.comparators):
                            if isinstance(op, (ast.In, ast.NotIn)) and _is_stages_expr(comp):
                                errors.append(
                                    f"v1.9.4 bare-stages violation: {rel}:{node.lineno} checks membership in bare STAGES "
                                    "(use cns_config.all_stages() / _effective_stages() / _is_valid_stage())"
                                )
                    self.generic_visit(node)

            _BareRegexVisitor().visit(tree)

    # 2. Skeptic override/skip stay in HUMAN_ONLY_ESCAPE_TOOLS and cns_release never accepts override args
    mcp_path = repo_root / "framework" / "cns_mcp.py"
    if mcp_path.is_file():
        mcp_tree = _parsed_ast(mcp_path, ast_cache)
        mcp_rel = _rel(mcp_path, repo_root)
        escape_tools = _extract_top_level_str_set(mcp_tree, "HUMAN_ONLY_ESCAPE_TOOLS") or set()
        missing_sk = [t for t in _V194_REQUIRED_SKEPTIC_ESCAPE_TOOLS if t not in escape_tools]
        if missing_sk:
            errors.append(
                f"v1.9.4 Skeptic escape-wall violation: HUMAN_ONLY_ESCAPE_TOOLS in {mcp_rel} omits {missing_sk}"
            )
        found_eos_release = False
        for node in ast.walk(mcp_tree):
            if isinstance(node, ast.Call) and _ast_call_target_name(node.func) == "McpToolSpec":
                kw_map = {kw.arg: kw.value for kw in node.keywords if kw.arg}
                name_node = kw_map.get("name")
                if isinstance(name_node, ast.Constant) and name_node.value == "cns_release":
                    found_eos_release = True
                    schema_node = kw_map.get("input_schema")
                    if schema_node is not None:
                        for sub in ast.walk(schema_node):
                            if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                                if sub.value in _V194_FORBIDDEN_RELEASE_ARGS:
                                    errors.append(
                                        f"v1.9.4 Skeptic escape-wall violation: cns_release schema in {mcp_rel}:{sub.lineno} "
                                        f"exposes forbidden override arg {sub.value!r}"
                                    )
            elif isinstance(node, ast.FunctionDef) and node.name == "_tool_release":
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                        if sub.value in _V194_FORBIDDEN_RELEASE_ARGS:
                            errors.append(
                                f"v1.9.4 Skeptic escape-wall violation: _tool_release() in {mcp_rel}:{sub.lineno} "
                                f"references forbidden override arg {sub.value!r}"
                            )
                    elif isinstance(sub, ast.keyword) and sub.arg in _V194_FORBIDDEN_RELEASE_ARGS:
                        errors.append(
                            f"v1.9.4 Skeptic escape-wall violation: _tool_release() in {mcp_rel}:{sub.lineno} "
                            f"passes forbidden keyword {sub.arg!r}"
                        )
        if not found_eos_release:
            errors.append(f"v1.9.4 Skeptic escape-wall violation: missing cns_release McpToolSpec in {mcp_rel}")

    # 3. cns_local_streams.yaml stays L0-protected across mandates & offline guard
    mandates_path = repo_root / "framework" / "cns_mandates.py"
    if mandates_path.is_file():
        m_tree = _parsed_ast(mandates_path, ast_cache)
        m_rel = _rel(mandates_path, repo_root)
        for const_name in ("CONSTITUTIONAL_IMMUTABLE_PATHS", "UNIVERSAL_CONSTITUTIONAL_IMMUTABLE_PATHS"):
            vals = _extract_top_level_str_set(m_tree, const_name) or set()
            missing = [p for p in _V194_REQUIRED_LOCAL_STREAMS_L0_PATHS if p not in vals]
            if missing:
                errors.append(
                    f"v1.9.4 L0-protection violation: {const_name} in {m_rel} omits {missing}"
                )
        l0_vals = _extract_dict_str_tuple_values(m_tree, "TIER_LOCKED_PATHS", "L0") or set()
        missing_l0 = [p for p in _V194_REQUIRED_LOCAL_STREAMS_L0_PATHS if p not in l0_vals]
        if missing_l0:
            errors.append(
                f"v1.9.4 L0-protection violation: TIER_LOCKED_PATHS['L0'] in {m_rel} omits {missing_l0}"
            )

    guard_path = repo_root / "framework" / "cns_guard.py"
    if guard_path.is_file():
        g_tree = _parsed_ast(guard_path, ast_cache)
        g_rel = _rel(guard_path, repo_root)
        frags = _extract_top_level_str_set(g_tree, "_PROTECTED_IMMUTABLE_FRAGMENTS") or set()
        if "cns_local_streams.yaml" not in frags:
            errors.append(
                f"v1.9.4 L0-protection violation: _PROTECTED_IMMUTABLE_FRAGMENTS in {g_rel} omits 'cns_local_streams.yaml'"
            )

    # 4. POST /api/streams/settings and POST /api/card/status enforce _check_host, _check_csrf, and ctx.writable
    site_path = repo_root / "framework" / "cns_site.py"
    if site_path.is_file():
        s_rel = _rel(site_path, repo_root)
        s_tree = _parsed_ast(site_path, ast_cache)
        handle_post_fn = next(
            (n for n in ast.walk(s_tree) if isinstance(n, ast.FunctionDef) and n.name == "_handle_post"),
            None,
        )
        if handle_post_fn is None:
            errors.append(f"v1.9.4 POST-guard violation: missing _handle_post() in {s_rel}")
            return
        body = handle_post_fn.body
        host_idx = next((i for i, s in enumerate(body) if _is_early_self_check_guard(s, "_check_host")), None)
        if host_idx is None:
            errors.append(f"v1.9.4 POST-guard violation: _handle_post() missing top-level _check_host() in {s_rel}")
            return

        seen_v194_routes: set[str] = set()

        def _scan_v194_routes(stmts: list[ast.stmt], *, top_level: bool) -> None:
            for idx, stmt in enumerate(stmts):
                if not isinstance(stmt, ast.If):
                    continue
                routes = _extract_route_literals(stmt.test)
                if routes is not None:
                    after_host = (not top_level) or (idx > host_idx)
                    csrf_idx = next((i for i, s in enumerate(stmt.body) if _is_early_self_check_guard(s, "_check_csrf")), None)
                    writable_idx = next((i for i, s in enumerate(stmt.body) if _is_early_writable_guard(s)), None)
                    for r in routes:
                        if r in _V194_REQUIRED_POST_ROUTES:
                            seen_v194_routes.add(r)
                            if not after_host:
                                errors.append(f"v1.9.4 POST-guard violation: {r} precedes _check_host() in {s_rel}:{stmt.lineno}")
                            if csrf_idx is None:
                                errors.append(f"v1.9.4 POST-guard violation: {r} missing _check_csrf() in {s_rel}:{stmt.lineno}")
                            if writable_idx is None:
                                errors.append(f"v1.9.4 POST-guard violation: {r} missing ctx.writable guard in {s_rel}:{stmt.lineno}")
                            if csrf_idx is not None and writable_idx is not None:
                                gate_lim = max(csrf_idx, writable_idx)
                                for j, sub in enumerate(stmt.body[:gate_lim]):
                                    if j in (csrf_idx, writable_idx):
                                        continue
                                    for cname in _stmt_call_names(sub):
                                        if any(cname.startswith(pfx) for pfx in _READONLY_MUTATION_CALL_PREFIXES):
                                            errors.append(
                                                f"v1.9.4 POST-guard violation: {r} calls {cname}() before CSRF/writable gate in {s_rel}:{sub.lineno}"
                                            )
                    if stmt.orelse:
                        _scan_v194_routes(stmt.orelse, top_level=False)
                else:
                    if stmt.body:
                        _scan_v194_routes([s for s in stmt.body if isinstance(s, ast.If)], top_level=False)
                    if stmt.orelse:
                        _scan_v194_routes(stmt.orelse, top_level=False)

        _scan_v194_routes(body, top_level=True)
        for req_route in _V194_REQUIRED_POST_ROUTES:
            if req_route not in seen_v194_routes:
                errors.append(f"v1.9.4 POST-guard violation: missing POST route {req_route!r} in {s_rel}")

    # 5. Strictly offline core modules stay excluded from network allowlists and network imports
    for offline_rel in _V194_STRICTLY_OFFLINE_FILES:
        if offline_rel in _V190_SANCTIONED_NETWORK_FILES or offline_rel in _V190_HOSTNAME_ONLY_SOCKET_FILES:
            errors.append(
                f"v1.9.4 offline-isolation violation: {offline_rel} must NEVER appear in network allowlists"
            )
        offline_path = repo_root / offline_rel
        if offline_path.is_file():
            o_tree = _parsed_ast(offline_path, ast_cache)
            for node in ast.walk(o_tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if _is_v190_banned_network_import(alias.name, None, allow_socket=False):
                            errors.append(
                                f"v1.9.4 offline-isolation violation: {offline_rel}:{node.lineno} imports {alias.name!r}"
                            )
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    imp_names = [a.name for a in node.names]
                    if _is_v190_banned_network_import(node.module, imp_names, allow_socket=False):
                        errors.append(
                            f"v1.9.4 offline-isolation violation: {offline_rel}:{node.lineno} imports {node.module!r}"
                        )


def check_v210_routing_gc_extension_ratchets(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """v2.1 AST ratchets: offline routing/GC/extension core, zero GC deletions, and non-bypassable extension security walls."""
    strictly_offline = (
        "framework/cns_routing.py",
        "framework/cns_gc.py",
        "framework/cns_housekeep.py",
        "framework/cns_extensions.py",
        "framework/cns_ambient.py",
    )
    for offline_rel in strictly_offline:
        if offline_rel in _V190_SANCTIONED_NETWORK_FILES or offline_rel in _V190_HOSTNAME_ONLY_SOCKET_FILES:
            errors.append(
                f"v2.1 offline-isolation violation: {offline_rel} must NEVER appear in network allowlists"
            )
        p = repo_root / offline_rel
        if not p.is_file():
            continue
        tree = _parsed_ast(p, ast_cache)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if _is_v190_banned_network_import(alias.name, None, allow_socket=False):
                        errors.append(
                            f"v2.1 offline-isolation violation: {offline_rel}:{node.lineno} imports {alias.name!r}"
                        )
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                imp_names = [a.name for a in node.names]
                if _is_v190_banned_network_import(node.module, imp_names, allow_socket=False):
                    errors.append(
                        f"v2.1 offline-isolation violation: {offline_rel}:{node.lineno} imports {node.module!r}"
                    )

    # 2. framework/cns_gc.py, framework/cns_housekeep.py, and framework/cns_ambient.py must NEVER import shutil or call file-deletion primitives
    banned_delete_names = {"unlink", "rmdir", "remove", "rmtree"}
    git_rm_re = re.compile(r"\bgit\s+rm\b", re.IGNORECASE)
    for non_del_rel in ("framework/cns_gc.py", "framework/cns_housekeep.py", "framework/cns_ambient.py"):
        gc_path = repo_root / non_del_rel
        if not gc_path.is_file():
            continue
        gc_rel = _rel(gc_path, repo_root)
        gc_tree = _parsed_ast(gc_path, ast_cache)
        for node in ast.walk(gc_tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".", 1)[0] == "shutil":
                        errors.append(f"v2.1 GC/Housekeep non-deletion violation: {gc_rel}:{node.lineno} imports shutil")
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                if node.module.split(".", 1)[0] == "shutil":
                    errors.append(f"v2.1 GC/Housekeep non-deletion violation: {gc_rel}:{node.lineno} from-imports shutil")
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute) and node.func.attr in banned_delete_names:
                    errors.append(
                        f"v2.1 GC/Housekeep non-deletion violation: {gc_rel}:{node.lineno} calls .{node.func.attr}()"
                    )
                elif isinstance(node.func, ast.Name) and node.func.id in banned_delete_names:
                    errors.append(
                        f"v2.1 GC/Housekeep non-deletion violation: {gc_rel}:{node.lineno} calls {node.func.id}()"
                    )
            elif isinstance(node, (ast.List, ast.Tuple)):
                str_elts = [
                    e.value.strip()
                    for e in node.elts
                    if isinstance(e, ast.Constant) and isinstance(e.value, str)
                ]
                if "git" in str_elts and "rm" in str_elts:
                    errors.append(
                        f"v2.1 GC/Housekeep non-deletion violation: {gc_rel}:{node.lineno} references git rm argv"
                    )
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                if git_rm_re.search(node.value):
                    errors.append(
                        f"v2.1 GC/Housekeep non-deletion violation: {gc_rel}:{node.lineno} references 'git rm'"
                    )

    # 3. framework/cns_extensions.py must enforce HUMAN_ONLY_ESCAPE_TOOLS and non-bypassable Layer-1 gates
    ext_path = repo_root / "framework" / "cns_extensions.py"
    mcp_path = repo_root / "framework" / "cns_mcp.py"
    if ext_path.is_file():
        ext_rel = _rel(ext_path, repo_root)
        ext_tree = _parsed_ast(ext_path, ast_cache)

        ext_tiers = _extract_top_level_str_set(ext_tree, "VALID_EXTENSION_MCP_TIERS") or set()
        if "human_only_escape" in ext_tiers:
            errors.append(
                f"v2.1 extension security violation: VALID_EXTENSION_MCP_TIERS in {ext_rel} must NEVER include 'human_only_escape'"
            )

        ext_escape_fallback = _extract_top_level_str_set(ext_tree, "_FALLBACK_HUMAN_ONLY_ESCAPE_TOOLS") or set()
        if not ext_escape_fallback:
            errors.append(
                f"v2.1 extension security violation: missing _FALLBACK_HUMAN_ONLY_ESCAPE_TOOLS in {ext_rel}"
            )
        elif mcp_path.is_file():
            mcp_tree = _parsed_ast(mcp_path, ast_cache)
            mcp_escape = _extract_top_level_str_set(mcp_tree, "HUMAN_ONLY_ESCAPE_TOOLS") or set()
            norm_fallback = {re.sub(r"[\s-]+", "_", s.strip().lower()) for s in ext_escape_fallback}
            norm_mcp = {re.sub(r"[\s-]+", "_", s.strip().lower()) for s in mcp_escape}
            missing_esc = sorted(norm_mcp - norm_fallback)
            if missing_esc:
                errors.append(
                    f"v2.1 extension security violation: _FALLBACK_HUMAN_ONLY_ESCAPE_TOOLS in {ext_rel} omits {missing_esc}"
                )

        fn_defs = {
            n.name: n
            for n in ext_tree.body
            if isinstance(n, ast.FunctionDef)
        }
        for req_fn in (
            "_human_only_escape_set",
            "_is_human_only_escape_name",
            "evaluate_extension_trust",
            "_normalize_mcp_tool_candidate",
            "run_intake_route_hooks",
            "run_governance_check_hooks",
        ):
            if req_fn not in fn_defs:
                errors.append(f"v2.1 extension security violation: missing {req_fn}() in {ext_rel}")

        if "_human_only_escape_set" in fn_defs:
            src_names = {
                s.value
                for s in ast.walk(fn_defs["_human_only_escape_set"])
                if isinstance(s, ast.Constant) and isinstance(s.value, str)
            }
            if "HUMAN_ONLY_ESCAPE_TOOLS" not in src_names:
                errors.append(
                    f"v2.1 extension security violation: _human_only_escape_set() in {ext_rel} must query HUMAN_ONLY_ESCAPE_TOOLS"
                )

        if "_normalize_mcp_tool_candidate" in fn_defs:
            norm_fn = fn_defs["_normalize_mcp_tool_candidate"]
            calls = {_ast_call_target_name(n.func) for n in ast.walk(norm_fn) if isinstance(n, ast.Call)}
            strs = {s.value for s in ast.walk(norm_fn) if isinstance(s, ast.Constant) and isinstance(s.value, str)}
            if "_is_human_only_escape_name" not in calls or "rejected_human_only_escape" not in strs:
                errors.append(
                    f"v2.1 extension security violation: _normalize_mcp_tool_candidate() in {ext_rel} must reject HUMAN_ONLY_ESCAPE_TOOLS"
                )

        if "evaluate_extension_trust" in fn_defs:
            trust_fn = fn_defs["evaluate_extension_trust"]
            attrs_and_calls = {
                n.attr for n in ast.walk(trust_fn) if isinstance(n, ast.Attribute)
            }
            if "verify_repo_security" not in attrs_and_calls or "is_sandbox_required_for_actor" not in attrs_and_calls:
                errors.append(
                    f"v2.1 extension security violation: evaluate_extension_trust() in {ext_rel} must enforce verify_repo_security & sandbox gates"
                )

        for hook_fn_name in ("run_intake_route_hooks", "run_governance_check_hooks"):
            if hook_fn_name in fn_defs:
                strs = {
                    s.value
                    for s in ast.walk(fn_defs[hook_fn_name])
                    if isinstance(s, ast.Constant) and isinstance(s.value, str)
                }
                if "rejected_security_override" not in strs:
                    errors.append(
                        f"v2.1 extension security violation: {hook_fn_name}() in {ext_rel} must enforce rejected_security_override"
                    )


_V223_REQUIRED_AMBIENT_POST_ROUTES: tuple[str, ...] = (
    "/api/ambient/resolve",
)


def check_v223_ambient_post_guards(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Ratchet: v2.2.3 Dashboard ambient POST route (/api/ambient/resolve) enforces _check_host, _check_csrf, and ctx.writable."""
    site_path = repo_root / "framework" / "cns_site.py"
    if not site_path.is_file():
        return
    rel = _rel(site_path, repo_root) if site_path.is_relative_to(repo_root) else str(site_path)
    tree = _parsed_ast(site_path, ast_cache)

    handle_post_fn: ast.FunctionDef | None = None
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "_handle_post":
            handle_post_fn = node
            break

    if handle_post_fn is None:
        errors.append(f"v2.2.3 ambient POST-guard violation: missing _handle_post() in {rel}")
        return

    body = handle_post_fn.body
    host_idx = next((i for i, s in enumerate(body) if _is_early_self_check_guard(s, "_check_host")), None)
    if host_idx is None:
        errors.append(f"v2.2.3 ambient POST-guard violation: _handle_post() missing top-level _check_host() in {rel}")
        return

    seen_routes: set[str] = set()

    def _scan_routes(stmts: list[ast.stmt], *, top_level: bool) -> None:
        for idx, stmt in enumerate(stmts):
            if not isinstance(stmt, ast.If):
                continue
            routes = _extract_route_literals(stmt.test)
            if routes is not None:
                after_host = (not top_level) or (idx > host_idx)
                has_csrf = any(_is_early_self_check_guard(s, "_check_csrf") for s in stmt.body)
                has_writable = any(_is_early_writable_guard(s) for s in stmt.body)
                for r in routes:
                    seen_routes.add(r)
                    if r.startswith("/api/ambient/"):
                        if not after_host:
                            errors.append(f"v2.2.3 ambient POST-guard violation: {r} precedes _check_host() in {rel}:{stmt.lineno}")
                        if not has_csrf:
                            errors.append(f"v2.2.3 ambient POST-guard violation: {r} missing _check_csrf() in {rel}:{stmt.lineno}")
                        if not has_writable:
                            errors.append(f"v2.2.3 ambient POST-guard violation: {r} missing ctx.writable guard in {rel}:{stmt.lineno}")
                if stmt.orelse:
                    _scan_routes(stmt.orelse, top_level=False)
            else:
                if stmt.body:
                    _scan_routes([s for s in stmt.body if isinstance(s, ast.If)], top_level=False)
                if stmt.orelse:
                    _scan_routes(stmt.orelse, top_level=False)

    _scan_routes(body, top_level=True)

    for req_route in _V223_REQUIRED_AMBIENT_POST_ROUTES:
        if req_route not in seen_routes:
            errors.append(f"v2.2.3 ambient POST-guard violation: missing POST route {req_route!r} in {rel}")


_V230_REQUIRED_POST_ROUTES: tuple[str, ...] = (
    "/api/chains/control",
    "/api/followons/add",
    "/api/followons/resolve",
    "/api/followons/promote",
)
_V230_REQUIRED_HUMAN_ONLY_TOOLS: tuple[str, ...] = (
    "cns_chain_approve",
    "cns_chain_start",
    "cns_followon_resolve_decision_human",
)
_V230_BANNED_NET_ROOTS: frozenset[str] = frozenset({
    "urllib",
    "http",
    "socket",
    "requests",
    "httpx",
    "aiohttp",
    "ssl",
})


def check_v230_chain_followon_ratchets(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
    tracked_files: list[str] | None = None,
) -> None:
    """Ratchet: v2.3.0 chains, follow-on ledger, MCP human-only walls, service PGID, persona slugs, and STRATEGY_BRIEF privacy."""
    modules_dir = repo_root / "modules"
    mod_dirs: set[str] = set()
    if modules_dir.is_dir():
        mod_dirs = {sub.name for sub in modules_dir.iterdir() if sub.is_dir() and not sub.name.startswith(".")}

    # 1. Zero network imports, zero shell=True / os.system / osascript, zero framework->modules in cns_chain.py & cns_followon.py
    for rel in ("framework/cns_chain.py", "framework/cns_followon.py"):
        mod_path = repo_root / rel
        if not mod_path.is_file():
            continue
        tree = _parsed_ast(mod_path, ast_cache)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".", 1)[0]
                    if top in _V230_BANNED_NET_ROOTS:
                        errors.append(f"v2.3.0 offline violation: {rel}:{node.lineno} imports {alias.name!r}")
                    if top == "modules" or top in mod_dirs:
                        errors.append(f"v2.3.0 framework-boundary violation: {rel}:{node.lineno} imports {alias.name!r}")
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                top = node.module.split(".", 1)[0]
                if top in _V230_BANNED_NET_ROOTS:
                    errors.append(f"v2.3.0 offline violation: {rel}:{node.lineno} from-imports {node.module!r}")
                if top == "modules" or top in mod_dirs:
                    errors.append(f"v2.3.0 framework-boundary violation: {rel}:{node.lineno} from-imports {node.module!r}")
            elif isinstance(node, ast.Call):
                cname = _ast_call_target_name(node.func)
                if cname == "system" and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == "os":
                    errors.append(f"v2.3.0 dangerous API violation: {rel}:{node.lineno} calls os.system()")
                elif isinstance(node.func, ast.Attribute) and node.func.attr in ("run", "Popen", "call", "check_call", "check_output"):
                    for kw in node.keywords:
                        if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                            errors.append(f"v2.3.0 dangerous API violation: {rel}:{node.lineno} sets shell=True")
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                if "osascript" in node.value.lower():
                    errors.append(f"v2.3.0 AppleScript ban violation: {rel}:{node.lineno} references osascript")

    # 2. HTTP POST guards (_check_host, _check_csrf, ctx.writable) on /api/chains/control & /api/followons/*
    site_path = repo_root / "framework" / "cns_site.py"
    if site_path.is_file():
        site_rel = _rel(site_path, repo_root) if site_path.is_relative_to(repo_root) else str(site_path)
        site_tree = _parsed_ast(site_path, ast_cache)
        handle_post_fn: ast.FunctionDef | None = None
        for node in ast.walk(site_tree):
            if isinstance(node, ast.FunctionDef) and node.name == "_handle_post":
                handle_post_fn = node
                break
        if handle_post_fn is None:
            errors.append(f"v2.3.0 POST-guard violation: missing _handle_post() in {site_rel}")
        else:
            body = handle_post_fn.body
            host_idx = next((i for i, s in enumerate(body) if _is_early_self_check_guard(s, "_check_host")), None)
            if host_idx is None:
                errors.append(f"v2.3.0 POST-guard violation: _handle_post() missing top-level _check_host() in {site_rel}")
            else:
                seen_v230_routes: set[str] = set()
                req_set = set(_V230_REQUIRED_POST_ROUTES)

                def _scan_v230_routes(stmts: list[ast.stmt], *, top_level: bool) -> None:
                    for idx, stmt in enumerate(stmts):
                        if not isinstance(stmt, ast.If):
                            continue
                        routes = _extract_route_literals(stmt.test)
                        if routes is not None:
                            after_host = (not top_level) or (idx > host_idx)
                            has_csrf = any(_is_early_self_check_guard(s, "_check_csrf") for s in stmt.body)
                            has_writable = any(_is_early_writable_guard(s) for s in stmt.body)
                            for r in routes:
                                seen_v230_routes.add(r)
                                if r in req_set:
                                    if not after_host:
                                        errors.append(f"v2.3.0 POST-guard violation: {r} precedes _check_host() in {site_rel}:{stmt.lineno}")
                                    if not has_csrf:
                                        errors.append(f"v2.3.0 POST-guard violation: {r} missing _check_csrf() in {site_rel}:{stmt.lineno}")
                                    if not has_writable:
                                        errors.append(f"v2.3.0 POST-guard violation: {r} missing ctx.writable guard in {site_rel}:{stmt.lineno}")
                            if stmt.orelse:
                                _scan_v230_routes(stmt.orelse, top_level=False)
                        else:
                            if stmt.body:
                                _scan_v230_routes([s for s in stmt.body if isinstance(s, ast.If)], top_level=False)
                            if stmt.orelse:
                                _scan_v230_routes(stmt.orelse, top_level=False)

                _scan_v230_routes(body, top_level=True)
                for req_route in _V230_REQUIRED_POST_ROUTES:
                    if req_route not in seen_v230_routes:
                        errors.append(f"v2.3.0 POST-guard violation: missing POST route {req_route!r} in {site_rel}")

    # 3. MCP CORE_PROFILE_TOOLS == 20 and required human-only escape tools in both cns_mcp & cns_extensions
    mcp_path = repo_root / "framework" / "cns_mcp.py"
    ext_path = repo_root / "framework" / "cns_extensions.py"
    if mcp_path.is_file():
        mcp_tree = _parsed_ast(mcp_path, ast_cache)
        core_tools = _extract_top_level_str_set(mcp_tree, "CORE_PROFILE_TOOLS")
        if core_tools is None:
            errors.append("v2.3.0 MCP core-profile violation: missing CORE_PROFILE_TOOLS in framework/cns_mcp.py")
        elif len(core_tools) != 20:
            errors.append(
                f"v2.3.0 MCP core-profile violation: CORE_PROFILE_TOOLS count must stay 20 (got {len(core_tools)})"
            )
        mcp_escape = _extract_top_level_str_set(mcp_tree, "HUMAN_ONLY_ESCAPE_TOOLS") or set()
        missing_mcp = [t for t in _V230_REQUIRED_HUMAN_ONLY_TOOLS if t not in mcp_escape]
        if missing_mcp:
            errors.append(
                f"v2.3.0 MCP escape-wall violation: HUMAN_ONLY_ESCAPE_TOOLS in framework/cns_mcp.py omits {missing_mcp}"
            )
    if ext_path.is_file():
        ext_tree = _parsed_ast(ext_path, ast_cache)
        ext_escape = _extract_top_level_str_set(ext_tree, "_FALLBACK_HUMAN_ONLY_ESCAPE_TOOLS") or set()
        missing_ext = [t for t in _V230_REQUIRED_HUMAN_ONLY_TOOLS if t not in ext_escape]
        if missing_ext:
            errors.append(
                f"v2.3.0 MCP escape-wall violation: _FALLBACK_HUMAN_ONLY_ESCAPE_TOOLS in framework/cns_extensions.py omits {missing_ext}"
            )

    # 4. cns_service.py emits AbandonProcessGroup (macOS) and KillMode=process (Linux) for 'chain'
    svc_path = repo_root / "framework" / "cns_service.py"
    if svc_path.is_file():
        svc_tree = _parsed_ast(svc_path, ast_cache)
        fn_map = {n.name: n for n in svc_tree.body if isinstance(n, ast.FunctionDef)}
        mac_fn = fn_map.get("_render_macos_plist")
        lin_fn = fn_map.get("_render_linux_systemd")
        if mac_fn is None:
            errors.append("v2.3.0 service PGID violation: missing _render_macos_plist() in framework/cns_service.py")
        else:
            mac_strs = {s.value for s in ast.walk(mac_fn) if isinstance(s, ast.Constant) and isinstance(s.value, str)}
            if "chain" not in mac_strs or "AbandonProcessGroup" not in mac_strs:
                errors.append(
                    "v2.3.0 service PGID violation: _render_macos_plist() must set AbandonProcessGroup for 'chain'"
                )
        if lin_fn is None:
            errors.append("v2.3.0 service PGID violation: missing _render_linux_systemd() in framework/cns_service.py")
        else:
            lin_strs = {s.value for s in ast.walk(lin_fn) if isinstance(s, ast.Constant) and isinstance(s.value, str)}
            if "chain" not in lin_strs or "KillMode=process" not in lin_strs:
                errors.append(
                    "v2.3.0 service PGID violation: _render_linux_systemd() must emit KillMode=process for 'chain'"
                )

    # 5. Every recommended_personas slug across built-in blueprints resolves in framework/cns_templates/personas/
    bp_dir = repo_root / "framework" / "cns_templates" / "blueprints"
    pers_dir = repo_root / "framework" / "cns_templates" / "personas"
    if bp_dir.is_dir():
        available_personas = {p.stem for p in pers_dir.glob("*.yaml")} if pers_dir.is_dir() else set()
        for bp_file in sorted(bp_dir.glob("*.yaml")):
            bp_rel = _rel(bp_file, repo_root) if bp_file.is_relative_to(repo_root) else str(bp_file)
            try:
                import cns_config as _cfg_mod

                bp_data = _cfg_mod.yaml_safe_load(bp_file.read_text(encoding="utf-8"))
            except Exception as exc:
                errors.append(f"v2.3.0 blueprint YAML parse error in {bp_rel}: {exc}")
                continue
            if isinstance(bp_data, dict):
                rec_personas = bp_data.get("recommended_personas") or []
                if isinstance(rec_personas, list):
                    for slug in rec_personas:
                        slug_str = str(slug or "").strip()
                        if slug_str and slug_str not in available_personas:
                            errors.append(
                                f"v2.3.0 blueprint-persona violation: {bp_rel} references unknown persona slug {slug_str!r}"
                            )

    # 6. STRATEGY_BRIEF.md must never be tracked in Git and must be ignored in .gitignore
    files = tracked_files if tracked_files is not None else _git_tracked_files(repo_root)
    for rel_tracked in files:
        norm = rel_tracked.replace("\\", "/")
        parts = pathlib.PurePosixPath(norm).parts
        if parts and parts[-1] == "STRATEGY_BRIEF.md":
            errors.append(f"v2.3.0 public-privacy violation: STRATEGY_BRIEF.md must never be tracked in Git ({norm!r})")
    gi_path = repo_root / ".gitignore"
    if gi_path.is_file():
        gi_lines = {
            ln.strip()
            for ln in gi_path.read_text(encoding="utf-8", errors="replace").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        }
        if "STRATEGY_BRIEF.md" not in gi_lines:
            errors.append("v2.3.0 .gitignore ratchet violation: .gitignore must ignore STRATEGY_BRIEF.md")


def check_v250_upstream_invariants(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Ratchet: v2.5.0 Upstream Drift Radar SSRF opener, Expat-only XML parsing, and manifest/L0 immutability."""
    up_path = repo_root / "framework" / "cns_upstream.py"
    if not up_path.is_file():
        errors.append("v2.5.0 upstream ratchet violation: missing framework/cns_upstream.py")
        return

    rel = _rel(up_path, repo_root) if up_path.is_relative_to(repo_root) else str(up_path)
    tree = _parsed_ast(up_path, ast_cache)
    banned_xml_roots = ("xml.etree", "xml.dom", "xml.sax")

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if any(alias.name == r or alias.name.startswith(r + ".") for r in banned_xml_roots):
                    errors.append(
                        f"v2.5.0 XML-hardening violation: {rel}:{node.lineno} imports {alias.name!r} "
                        "(must use xml.parsers.expat with DOCTYPE/ENTITY rejection)"
                    )
        elif isinstance(node, ast.ImportFrom) and node.module:
            if any(node.module == r or node.module.startswith(r + ".") for r in banned_xml_roots):
                errors.append(
                    f"v2.5.0 XML-hardening violation: {rel}:{node.lineno} from-imports {node.module!r} "
                    "(must use xml.parsers.expat with DOCTYPE/ENTITY rejection)"
                )
        elif isinstance(node, ast.Call):
            dotted = _ast_call_target_name(node.func)
            full_parts: list[str] = []
            cur: ast.AST | None = node.func
            while isinstance(cur, ast.Attribute):
                full_parts.append(cur.attr)
                cur = cur.value
            if isinstance(cur, ast.Name):
                full_parts.append(cur.id)
            full_dotted = ".".join(reversed(full_parts))
            if full_dotted in ("urllib.request.urlopen", "urlopen") or dotted == "urlopen":
                errors.append(
                    f"v2.5.0 SSRF ratchet violation: {rel}:{node.lineno} calls bare "
                    f"{full_dotted or dotted}() instead of build_upstream_opener().open()"
                )
            if full_dotted in ("ET.fromstring", "ET.parse", "ElementTree.fromstring", "ElementTree.parse") or dotted in (
                "fromstring",
                "fromstringlist",
            ):
                errors.append(
                    f"v2.5.0 XML-hardening violation: {rel}:{node.lineno} calls {full_dotted or dotted}() "
                    "(must use Expat parser with DOCTYPE/ENTITY rejection)"
                )

    trust_path = repo_root / "framework" / "cns_trust.py"
    if trust_path.is_file():
        t_tree = _parsed_ast(trust_path, ast_cache)
        core_req = _extract_top_level_str_set(t_tree, "CORE_REQUIRED_EOS_FILES") or set()
        if "cns_upstream.py" not in core_req:
            errors.append("v2.5.0 trust-sync violation: CORE_REQUIRED_EOS_FILES omits 'cns_upstream.py'")
        pres = _extract_top_level_str_set(t_tree, "PRESERVED_UNHASHED_EOS_FILES") or set()
        if "upstream_watch.yaml" not in pres:
            errors.append("v2.5.0 trust-sync violation: PRESERVED_UNHASHED_EOS_FILES omits 'upstream_watch.yaml'")

    install_path = repo_root / "scripts" / "install.py"
    if install_path.is_file():
        i_tree = _parsed_ast(install_path, ast_cache)
        pkg_assets = _extract_top_level_str_set(i_tree, "REQUIRED_PACKAGED_RUNTIME_ASSETS") or set()
        if "cns_upstream.py" not in pkg_assets:
            errors.append("v2.5.0 packaging-sync violation: REQUIRED_PACKAGED_RUNTIME_ASSETS omits 'cns_upstream.py'")

    mandates_path = repo_root / "framework" / "cns_mandates.py"
    if mandates_path.is_file():
        m_tree = _parsed_ast(mandates_path, ast_cache)
        for const_name in ("CONSTITUTIONAL_IMMUTABLE_PATHS", "UNIVERSAL_CONSTITUTIONAL_IMMUTABLE_PATHS"):
            cset = _extract_top_level_str_set(m_tree, const_name) or set()
            for req in ("cns/upstream_watch.yaml", "eos/upstream_watch.yaml"):
                if req not in cset:
                    errors.append(f"v2.5.0 L0-immutability violation: {const_name} omits {req!r}")

    guard_path = repo_root / "framework" / "cns_guard.py"
    if guard_path.is_file():
        g_tree = _parsed_ast(guard_path, ast_cache)
        frags = _extract_top_level_str_set(g_tree, "_PROTECTED_IMMUTABLE_FRAGMENTS") or set()
        for req in ("cns/upstream_watch.yaml", "eos/upstream_watch.yaml"):
            if req not in frags:
                errors.append(f"v2.5.0 guard-immutability violation: _PROTECTED_IMMUTABLE_FRAGMENTS omits {req!r}")


def check_v1100_release_doc_and_formal_guards(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
) -> None:
    """Enforce release runbook doc parity (Architecture, Platform Map, Handbooks) and Lean formal.yml grep parity."""
    ver_file = repo_root / "framework" / "cns_version.py"
    cns_ver = ""
    if ver_file.is_file():
        m = re.search(r'CNS_VERSION\s*=\s*["\']([0-9]+\.[0-9]+\.[0-9]+)["\']', ver_file.read_text(encoding="utf-8"))
        if m:
            cns_ver = m.group(1)

    # 1. Architecture & Platform Map must cite current CNS_VERSION
    if cns_ver:
        for doc_rel in ("docs/ARCHITECTURE.md", "docs/PLATFORM_ARCHITECTURE_MAP.md"):
            p = repo_root / doc_rel
            if p.is_file():
                txt = p.read_text(encoding="utf-8", errors="replace")
                if cns_ver not in txt:
                    errors.append(
                        f"Release doc parity violation: {doc_rel} does not cite current CNS_VERSION {cns_ver!r} "
                        f"(update Architecture & Platform Map before release)."
                    )

    # 2. Every tracked framework/cns_*.py module must be documented across Architecture, Platform Map, or Assistant Knowledge
    doc_corpus_parts: list[str] = []
    for doc_rel in ("docs/ARCHITECTURE.md", "docs/PLATFORM_ARCHITECTURE_MAP.md", "framework/CNS_ASSISTANT_KNOWLEDGE.md"):
        p = repo_root / doc_rel
        if p.is_file():
            doc_corpus_parts.append(p.read_text(encoding="utf-8", errors="replace"))
    doc_corpus = "\n".join(doc_corpus_parts)
    fw_dir = repo_root / "framework"
    if fw_dir.is_dir() and doc_corpus:
        for py_mod in sorted(fw_dir.glob("cns_*.py")):
            if py_mod.name not in doc_corpus:
                errors.append(
                    f"Release doc parity violation: framework/{py_mod.name} is not documented in "
                    f"docs/ARCHITECTURE.md, docs/PLATFORM_ARCHITECTURE_MAP.md, or framework/CNS_ASSISTANT_KNOWLEDGE.md."
                )

    # 3. Every handbook/runbook under docs/handbooks/ must be linked in docs/handbooks/README.md and count-synced
    hb_dir = repo_root / "docs" / "handbooks"
    if hb_dir.is_dir():
        hb_files = sorted(list(hb_dir.glob("*_HANDBOOK.md")) + list(hb_dir.glob("*_RUNBOOK.md")))
        hb_count = len(hb_files)
        hb_readme = hb_dir / "README.md"
        if hb_readme.is_file():
            hb_readme_txt = hb_readme.read_text(encoding="utf-8", errors="replace")
            for hbf in hb_files:
                if hbf.name not in hb_readme_txt:
                    errors.append(
                        f"Handbook catalog parity violation: docs/handbooks/{hbf.name} is missing from docs/handbooks/README.md."
                    )
            if str(hb_count) not in hb_readme_txt:
                errors.append(
                    f"Handbook count parity violation: docs/handbooks/README.md does not mention actual handbook count {hb_count}."
                )
        for ref_rel in ("README.md", "framework/CNS_ASSISTANT_KNOWLEDGE.md"):
            rp = repo_root / ref_rel
            if rp.is_file():
                rtxt = rp.read_text(encoding="utf-8", errors="replace")
                if not re.search(rf"\b{hb_count}\b[^\n]*handbook|handbook[^\n]*\b{hb_count}\b|\({hb_count}\s+Guides\)", rtxt, re.I):
                    errors.append(
                        f"Handbook count parity violation: {ref_rel} does not reflect actual on-disk handbook count ({hb_count})."
                    )

    # 4. Exact local parity with .github/workflows/formal.yml: zero sorry/admit/axiom word matches in formal/lean/CnsFormal/
    lean_dir = repo_root / "formal" / "lean" / "CnsFormal"
    if lean_dir.is_dir():
        bad_lean_re = re.compile(r"\b(sorry|admit|axiom)\b")
        for lf in sorted(lean_dir.glob("*.lean")):
            for lineno, line in enumerate(lf.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if bad_lean_re.search(line):
                    errors.append(
                        f"Lean formal.yml grep parity violation: formal/lean/CnsFormal/{lf.name}:{lineno} "
                        f"matches forbidden word 'sorry'/'admit'/'axiom' (avoid even in doc-comments)."
                    )


_LEGACY_BRAND_TOKENS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Epic Operating System", re.compile(r"\bEpic\s+Operating\s+System\b", re.IGNORECASE)),
    ("epicos.dev", re.compile(r"\bepicos\.dev\b", re.IGNORECASE)),
    ("novaspivack/eos", re.compile(r"\bnovaspivack/eos\b", re.IGNORECASE)),
    ("epic-operating-system", re.compile(r"\bepic-operating-system\b", re.IGNORECASE)),
    ("AGPL-3.0", re.compile(r"\bAGPL(?:-3\.0(?:-only|-or-later)?|v3)\b")),
    ("MindGear", re.compile(r"\bmindgear(?:\.ai|-ai)?\b", re.IGNORECASE)),
    ("uvx cns (use uvx swarmcns)", re.compile(r"\buvx\s+cns\b")),
    ("pypi.org/p/cns (use swarmcns)", re.compile(r"pypi\.org/(?:p|project)/cns\b", re.IGNORECASE)),
    ("cns== (PyPI package is swarmcns)", re.compile(r"\bcns==")),
)
_BRAND_RATCHET_EXEMPT_PREFIXES: tuple[str, ...] = (
    "actions/eos-proof-check/",
    "tests/",
    "provenance/",
    ".private-provenance/",
    "specs/COMPLETE/",
    "specs/DEFERRED/",
    "specs/INCOMPLETE/DEFERRED/",
)
_BRAND_RATCHET_EXEMPT_EXACT: frozenset[str] = frozenset({
    ".github/workflows/eos-pr-proof-reusable.yml",
    "scripts/check_cns_invariants.py",
})
_BRAND_RATCHET_HISTORICAL_EPIC_RE = re.compile(
    r"^specs/(?:INCOMPLETE/IN-PROCESS/)?EPIC_0(?:[0-2][0-9]|3[0-7])_"
)
_BRAND_RATCHET_DECISIONS_RE = re.compile(r"(?:^|/)(?:_eos|_cns)/DECISIONS\.md$")
_BRAND_RATCHET_HISTORICAL_CHANGELOG_H2_RE = re.compile(r"^##\s+v?(?:0|1)\.[0-9]+\.[0-9]+\b")
_BRAND_RATCHET_V2_PLUS_CHANGELOG_H2_RE = re.compile(r"^##\s+v?(?:[2-9]|[1-9][0-9]+)\.[0-9]+\.[0-9]+\b")
_BRAND_RATCHET_HISTORICAL_NOTICE_RE = re.compile(
    r"(?:<=\s*v?1\.10(?:\.[x0-9]+)?|through\s+`?v?1\.10|formerly\s+named|legacy\s+name|prior\s+to\s+v?2\.0|historical\s+releases?)",
    re.IGNORECASE,
)


def _is_brand_ratchet_exempt_path(norm_rel: str) -> bool:
    if norm_rel in _BRAND_RATCHET_EXEMPT_EXACT:
        return True
    if any(norm_rel.startswith(prefix) for prefix in _BRAND_RATCHET_EXEMPT_PREFIXES):
        return True
    if _BRAND_RATCHET_HISTORICAL_EPIC_RE.match(norm_rel):
        return True
    if _BRAND_RATCHET_DECISIONS_RE.search(norm_rel):
        return True
    return False


def check_cns_brand_token_ratchet(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    tracked_files: list[str] | None = None,
) -> None:
    """Permanent Brand-Token Ratchet: forbid legacy EOS brand tokens on current public SwarmCNS surfaces."""
    if tracked_files is not None:
        files = tracked_files
    else:
        files = _git_tracked_files(repo_root)
        if not files:
            files = [
                _rel(p, repo_root)
                for p in sorted(repo_root.rglob("*"))
                if p.is_file() and not any(part in SKIP_DIRS for part in p.parts)
            ]

    for rel_tracked in files:
        norm = rel_tracked.replace("\\", "/")
        while norm.startswith("./"):
            norm = norm[2:]
        if not norm or _is_brand_ratchet_exempt_path(norm):
            continue
        p = repo_root / norm
        if not p.is_file() or p.is_symlink():
            continue
        try:
            raw = p.read_bytes()
        except OSError:
            continue
        if b"\x00" in raw[:8192]:
            continue
        text = raw.decode("utf-8", errors="replace")

        if norm == "LICENSE" and "FSL-1.1-ALv2" in text:
            # Root Fair Source LICENSE intentionally notes historical legacy-name AGPL-3.0-only releases.
            continue

        in_historical_changelog = False
        for lineno, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if norm == "CHANGELOG.md":
                if _BRAND_RATCHET_HISTORICAL_CHANGELOG_H2_RE.match(stripped):
                    in_historical_changelog = True
                    continue
                if _BRAND_RATCHET_V2_PLUS_CHANGELOG_H2_RE.match(stripped):
                    in_historical_changelog = False
                if in_historical_changelog:
                    continue

            hits = [label for label, pat in _LEGACY_BRAND_TOKENS if pat.search(line)]
            if not hits:
                continue

            # Explicit historical attribution clauses for <= v1.10.x (without resurrecting epicos.dev / Epic Operating System)
            if (
                "epicos.dev" not in hits
                and "Epic Operating System" not in hits
                and "epic-operating-system" not in hits
                and _BRAND_RATCHET_HISTORICAL_NOTICE_RE.search(line)
            ):
                continue

            # Repo-local / rule-template Brand Continuity anti-regression rule explicitly forbidding legacy tokens
            if norm in {"AGENTS.md", "instructions/CNS_AGENT_RULES.md"} and (
                "Brand Continuity & Historical Records" in line or "NEVER copy legacy" in line
            ):
                continue

            errors.append(
                f"Brand-token ratchet violation in {norm}:{lineno}: legacy token(s) {', '.join(hits)}"
            )


_LEGACY_EOS_DOC_STRAGGLER_RE = re.compile(
    r"(?:eos/epic\.py|\.cursor/rules/eos\.mdc|\.roo/rules/eos\.md|AGENTS\.eos\.example\.md|\bEPIC_000_EOS\b)"
)
_LEGACY_EOS_DOC_EXEMPT_RE = re.compile(
    r"(?:legacy|migrat|dual-read|deprecat|historic|<= ?v1\.10|formerly|backward|compat|shim|fallback|alias|rebrand|rename|never copy|upgrad)",
    re.IGNORECASE,
)


def check_legacy_eos_doc_stragglers(errors: list[str], *, repo_root: pathlib.Path = REPO_ROOT) -> None:
    """Prevent non-legacy EOS path stragglers from sneaking back into front-door docs, onboarding prompts, and plugins."""
    targets: list[pathlib.Path] = [
        repo_root / "README.md",
        repo_root / "QUICKSTART.md",
        repo_root / "instructions" / "GET_STARTED_PROMPT.md",
        repo_root / "instructions" / "DRY_RUN_PROMPT.md",
    ]
    plugins_dir = repo_root / "plugins"
    if plugins_dir.is_dir():
        for p in sorted(plugins_dir.rglob("*")):
            if p.is_file() and p.suffix.lower() in {".md", ".json", ".py", ".mdc"}:
                targets.append(p)
    for path in targets:
        if not path.is_file():
            continue
        rel = _rel(path, repo_root)
        for lineno, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if not _LEGACY_EOS_DOC_STRAGGLER_RE.search(line):
                continue
            if _LEGACY_EOS_DOC_EXEMPT_RE.search(line):
                continue
            errors.append(
                f"Legacy EOS path straggler in {rel}:{lineno}: use canonical cns/ path (or mark line explicitly as legacy/migration)"
            )


_CNS_VERSION_BINDING_NAMES = frozenset({"CNS_VERSION", "EOS_VERSION"})
_HARDCODED_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+")
_VERSION_UNKNOWN_SENTINEL = "0.0.0-unknown"


def _version_binding_name(target: ast.AST) -> str | None:
    if isinstance(target, ast.Name):
        raw = target.id
    elif isinstance(target, ast.Attribute):
        raw = target.attr
    elif (
        isinstance(target, ast.Subscript)
        and isinstance(target.slice, ast.Constant)
        and isinstance(target.slice.value, str)
    ):
        # ``globals()["CNS_VERSION"] = ...`` / ``os.environ["CNS_VERSION"] = ...``
        raw = target.slice.value
    else:
        return None
    return raw if raw.lstrip("_") in _CNS_VERSION_BINDING_NAMES else None


def _is_version_name_constant(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and node.value.lstrip("_") in _CNS_VERSION_BINDING_NAMES
    )


def _version_assignment_pairs(target: ast.AST, value: ast.AST) -> list[tuple[str, ast.AST]]:
    """Pair each CNS_VERSION-style target with the value it receives, including tuple unpacking."""
    if isinstance(target, (ast.Tuple, ast.List)):
        pairs: list[tuple[str, ast.AST]] = []
        if isinstance(value, (ast.Tuple, ast.List)) and len(value.elts) == len(target.elts):
            for sub_t, sub_v in zip(target.elts, value.elts):
                pairs.extend(_version_assignment_pairs(sub_t, sub_v))
            return pairs
        for sub_t in target.elts:
            inner = sub_t.value if isinstance(sub_t, ast.Starred) else sub_t
            name = _version_binding_name(inner)
            if name is not None:
                # Unpacking from an opaque value (call, name, nested starred): scan it whole.
                pairs.append((name, value))
        return pairs
    name = _version_binding_name(target)
    return [(name, value)] if name is not None else []


_VERSION_DEFAULT_GETTERS = frozenset({"get", "getenv", "setdefault", "pop"})


def _version_call_default(node: ast.Call) -> tuple[str, ast.AST] | None:
    """Return ``(name, default)`` for ``getattr(x, "CNS_VERSION", d)`` / ``os.environ.get("CNS_VERSION", d)``."""
    func_name = (
        node.func.id
        if isinstance(node.func, ast.Name)
        else node.func.attr
        if isinstance(node.func, ast.Attribute)
        else ""
    )
    if func_name == "getattr" and len(node.args) >= 3 and _is_version_name_constant(node.args[1]):
        return str(node.args[1].value), node.args[2]  # type: ignore[attr-defined]
    if func_name in _VERSION_DEFAULT_GETTERS and node.args and _is_version_name_constant(node.args[0]):
        default: ast.AST | None = node.args[1] if len(node.args) >= 2 else None
        if default is None:
            for kw in node.keywords:
                if kw.arg in ("default", "value"):
                    default = kw.value
        if default is not None:
            return str(node.args[0].value), default  # type: ignore[attr-defined]
    return None


def _version_function_defaults(args: ast.arguments) -> list[tuple[str, ast.AST]]:
    """Pair ``def f(CNS_VERSION="x.y.z")``-style parameters with their default values."""
    pairs: list[tuple[str, ast.AST]] = []
    positional = [*args.posonlyargs, *args.args]
    for arg, default in zip(positional[len(positional) - len(args.defaults) :], args.defaults):
        if arg.arg.lstrip("_") in _CNS_VERSION_BINDING_NAMES:
            pairs.append((arg.arg, default))
    for arg, default in zip(args.kwonlyargs, args.kw_defaults):
        if default is not None and arg.arg.lstrip("_") in _CNS_VERSION_BINDING_NAMES:
            pairs.append((arg.arg, default))
    return pairs


def _hardcoded_semver_literals(value: ast.AST) -> list[str]:
    found: list[str] = []
    for sub in ast.walk(value):
        if (
            isinstance(sub, ast.Constant)
            and isinstance(sub.value, str)
            and sub.value != _VERSION_UNKNOWN_SENTINEL
            and _HARDCODED_SEMVER_RE.match(sub.value)
        ):
            found.append(sub.value)
    return found


def _version_ratchet_files(repo_root: pathlib.Path) -> list[pathlib.Path]:
    """Python sources the CNS_VERSION fallback ratchet covers (framework, its plugins, shipped modules)."""
    files: list[pathlib.Path] = []
    fw_dir = repo_root / "framework"
    if fw_dir.is_dir():
        files.extend(p for p in sorted(fw_dir.glob("*.py")) if p.name != "cns_version.py")
    for sub in (fw_dir / "epic_plugins", repo_root / "epic_plugins", repo_root / "modules"):
        if sub.is_dir():
            files.extend(p for p in sorted(sub.rglob("*.py")) if "__pycache__" not in p.parts)
    return files


def check_no_hardcoded_cns_version_fallbacks(
    errors: list[str],
    *,
    repo_root: pathlib.Path = REPO_ROOT,
    ast_cache: dict[pathlib.Path, ast.Module] | None = None,
) -> None:
    """Ratchet: only ``framework/cns_version.py`` may bind a SemVer literal to a ``CNS_VERSION``-style name.

    Import-failure fallbacks elsewhere (``framework/*.py``, ``framework/epic_plugins/``, ``modules/``)
    must use ``"0.0.0-unknown"`` so a stale literal can never masquerade as the running release.
    Covered binding forms: plain/annotated/augmented/walrus assignment, tuple unpacking,
    ``globals()["CNS_VERSION"] = ...``, ``getattr(m, "CNS_VERSION", d)``,
    ``os.environ.get("CNS_VERSION", d)`` / ``os.getenv`` / ``setdefault`` / ``pop``, and
    ``CNS_VERSION="x.y.z"`` function-parameter defaults.
    """
    for py_file in _version_ratchet_files(repo_root):
        try:
            tree = _parsed_ast(py_file, ast_cache)
        except SyntaxError as exc:
            errors.append(f"Hardcoded version fallback ratchet could not parse {_rel(py_file, repo_root)}: {exc}")
            continue
        rel = _rel(py_file, repo_root)
        for node in ast.walk(tree):
            pairs: list[tuple[str, ast.AST]] = []
            if isinstance(node, ast.Assign):
                for tgt in node.targets:
                    pairs.extend(_version_assignment_pairs(tgt, node.value))
            elif isinstance(node, (ast.AnnAssign, ast.AugAssign)) and node.value is not None:
                pairs.extend(_version_assignment_pairs(node.target, node.value))
            elif isinstance(node, ast.NamedExpr):
                pairs.extend(_version_assignment_pairs(node.target, node.value))
            elif isinstance(node, ast.Call):
                hit = _version_call_default(node)
                if hit is not None:
                    pairs.append(hit)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                pairs.extend(_version_function_defaults(node.args))
            for bound_name, value in pairs:
                for literal in _hardcoded_semver_literals(value):
                    errors.append(
                        f"Hardcoded version fallback violation: {rel}:{node.lineno} binds {bound_name} to {literal!r} "
                        f"(use {_VERSION_UNKNOWN_SENTINEL!r} or import from cns_version)"
                    )


def main() -> int:
    errors: list[str] = []
    ast_cache: dict[pathlib.Path, ast.Module] = {}
    check_zero_dep_imports(errors, ast_cache=ast_cache)
    check_dangerous_apis(errors, ast_cache=ast_cache)
    check_lock_ordering(errors, ast_cache=ast_cache)
    check_site_assets(errors)
    check_eos_site_post_gates(errors)
    check_ops_pii_tracked_gate(errors)
    check_unicode_tags(errors)
    check_core_instruction_isolation(errors)
    check_public_secret_hygiene(errors)
    check_always_on_context_budget(errors)
    check_v120_bridge_invariants(errors, ast_cache=ast_cache)
    check_v130_trackers_invariants(errors, ast_cache=ast_cache)
    check_v140_zero_network_modules(errors, ast_cache=ast_cache)
    check_v140_diff_leakage_ratchets(errors, ast_cache=ast_cache)
    check_cloud_anti_spoof_ratchet(errors, ast_cache=ast_cache)
    check_shipped_workflow_security_ratchet(errors)
    check_self_referenced_action_tags(errors)
    check_ci_supply_chain_ratchet(errors)
    check_replay_asset_security_ratchet(errors, ast_cache=ast_cache)
    check_mcp_resource_privacy_ratchet(errors, ast_cache=ast_cache)
    check_v140_core_proof_trust_ratchets(errors, ast_cache=ast_cache)
    check_v150_worktree_rewind_top_finops_ratchets(errors, ast_cache=ast_cache)
    check_v170_autopilot_safety_ratchets(errors, ast_cache=ast_cache)
    check_v180_inbox_quarantine_ratchet(errors, ast_cache=ast_cache)
    check_v180_intake_bridge_and_board_notice_ratchet(errors, ast_cache=ast_cache)
    check_v180_doc18_lock_ratchet(errors, ast_cache=ast_cache)
    check_v180_release_and_factory_ratchet(errors, ast_cache=ast_cache)
    check_v180_verifier_r1_core_ratchets(errors, ast_cache=ast_cache)
    check_v190_network_isolation(errors, ast_cache=ast_cache)
    check_v190_no_autopilot_git_push(errors, ast_cache=ast_cache)
    check_v190_framework_no_module_imports(errors, ast_cache=ast_cache)
    check_v190_constitution_and_layer1_immutability(errors, ast_cache=ast_cache)
    check_v190_mcp_human_only_escape_walls(errors, ast_cache=ast_cache)
    check_v190_public_export_private_scrub(errors, ast_cache=ast_cache)
    check_v190_predicate_ast_no_eval_regex(errors, ast_cache=ast_cache)
    check_v190_dashboard_zero_tax_and_post_guards(errors, ast_cache=ast_cache)
    check_v190_never_tracked_and_gitignore(errors)
    check_v191_no_silent_except_pass(errors, ast_cache=ast_cache)
    check_v191_runtime_asset_and_trust_sync(errors, ast_cache=ast_cache)
    check_v191_guard_offline_isolation(errors, ast_cache=ast_cache)
    check_v191_s3_defect_class_ratchets(errors, ast_cache=ast_cache)
    check_v193_privacy_post_guards(errors, ast_cache=ast_cache)
    check_v194_governance_and_prefix_ratchets(errors, ast_cache=ast_cache)
    check_v210_routing_gc_extension_ratchets(errors, ast_cache=ast_cache)
    check_v223_ambient_post_guards(errors, ast_cache=ast_cache)
    check_v230_chain_followon_ratchets(errors, ast_cache=ast_cache)
    check_v250_upstream_invariants(errors, ast_cache=ast_cache)
    check_no_hardcoded_cns_version_fallbacks(errors, ast_cache=ast_cache)
    check_v1100_release_doc_and_formal_guards(errors)
    check_cns_brand_token_ratchet(errors)
    check_legacy_eos_doc_stragglers(errors)
    check_dashboard_i18n_parity(errors)
    check_i18n_frontdoor_sync(errors)
    check_formal_sync(errors)
    if errors:
        print("SwarmCNS invariant check FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print("OK: all SwarmCNS AST, lock-order, HTTP-gate, asset, ops-PII, Unicode, isolation, secret-hygiene, context-budget, v1.9.3-privacy, brand-token, dashboard-i18n, front-door i18n, and formal sync invariants passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
