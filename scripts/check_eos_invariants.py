#!/usr/bin/env python3
"""Static AST and repository-hygiene invariant ratchets for EOS.

Runs in <1s using only the Python standard library. Enforces:
1. Zero-dependency import boundary in ``framework/``, ``scripts/``, and ``modules/`` (stdlib + PyYAML + sibling EOS modules),
   zero ``framework/ -> modules/`` imports, and zero cross-module ``modules/A -> modules/B`` imports.
2. Dangerous API bans across ``framework/``, ``scripts/``, and ``modules/`` (no ``eval``, ``exec``, ``pickle``,
   ``marshal``, unsafe ``yaml.load``, ``os.system``, ``subprocess(..., shell=True)``, runtime
   ``os.umask``, unallowlisted ``importlib.import_module`` / ``__import__``, or unallowlisted
   ``importlib.util.spec_from_file_location``).
3. Lock-order discipline: zero nested ``epic_lock`` + ``board_lock`` (in either order) in
   ``framework/``.
4. Dashboard UI asset hygiene in ``framework/site_assets/``: no ``openDialogSafe``, no unsafe
   ``file:`` URI launches, and no external CDN ``<script>``/``<link>`` tags.
5. Invisible Unicode tag character ban (U+E0000..U+E007F) across tracked repository text files.
6. Core instruction template isolation & safety: ``instructions/AGENTS.example.md`` and
   ``instructions/EOS_AGENT_RULES.md`` stay free of optional theory-module terminology, and
   ``instructions/**/*.md`` peer templates forbid unsafe ``file://`` / ``file:`` links.
7. Public repository secret & local-path hygiene (D-20261205-03): ``specs/``, ``docs/``,
   ``framework/``, ``scripts/``, ``README.md``, and ``QUICKSTART.md`` contain zero real API
   tokens, private keys, or local home-directory paths.
8. Formal verification sync (when ``formal/`` exists): every ``formal/tla/*.tla`` has a
   ``Models:`` header pointing to an existing repo file, and ``scripts/export_eos_tables_to_lean.py
   --check`` passes with zero drift.
"""

from __future__ import annotations

import ast
import pathlib
import re
import subprocess
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent

ALLOWED_LOCAL_MODULES = {
    "_atomic",
    "epic_plugins",
    "worktree_cap_check",
    "worktree_common",
    "paper_reconcile",
}

ALLOWED_YAML_LOAD_FUNCS = {
    ("framework/eos_config.py", "yaml_safe_load"),
    ("framework/claim_store.py", "parse"),
}

ALLOWED_UMASK_FUNCS = {
    ("framework/_atomic.py", "_capture_default_file_mode"),
}

ALLOWED_IMPORTLIB_FILES = {
    "framework/eos_board.py",
    "framework/epic.py",
}

ALLOWED_SPEC_FROM_FILE_FILES = {
    "framework/eos_config.py",
    "framework/epic.py",
}

SKIP_DIRS = {
    ".git",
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
    ("OpenAI/Anthropic-style key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("GitHub personal access token", re.compile(r"\bgh[po]_[A-Za-z0-9]{20,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("AWS access key ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Private key PEM header", re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----")),
    ("Local macOS/Linux user home path", re.compile(r"(?:/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/)")),
)


def _rel(path: pathlib.Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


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


def check_zero_dep_imports(errors: list[str]) -> None:
    stdlib = _stdlib_module_names()
    framework_dir = REPO_ROOT / "framework"
    scripts_dir = REPO_ROOT / "scripts"
    modules_dir = REPO_ROOT / "modules"
    framework_stems = {p.stem for p in framework_dir.rglob("*.py")}
    allowed_local = (
        framework_stems
        | ({p.stem for p in scripts_dir.rglob("*.py")} if scripts_dir.is_dir() else set())
        | ALLOWED_LOCAL_MODULES
    )
    module_stems_by_name: dict[str, set[str]] = {}
    if modules_dir.is_dir():
        for mod_sub in sorted(modules_dir.iterdir()):
            if mod_sub.is_dir() and not mod_sub.name.startswith("."):
                module_stems_by_name[mod_sub.name] = {p.stem for p in mod_sub.rglob("*.py")}

    for subdir in (framework_dir, scripts_dir):
        if not subdir.is_dir():
            continue
        for py_file in sorted(subdir.rglob("*.py")):
            rel = _rel(py_file)
            tree = ast.parse(py_file.read_text(encoding="utf-8"), str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        if subdir == framework_dir and top == "modules":
                            errors.append(f"Forbidden framework/ -> modules/ import {alias.name!r} in {rel}:{node.lineno}")
                        elif top not in stdlib and top != "yaml" and top not in allowed_local:
                            errors.append(f"Disallowed import {top!r} in {rel}:{node.lineno}")
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    top = node.module.split(".")[0]
                    if subdir == framework_dir and top == "modules":
                        errors.append(f"Forbidden framework/ -> modules/ from-import {node.module!r} in {rel}:{node.lineno}")
                    elif top not in stdlib and top != "yaml" and top not in allowed_local:
                        errors.append(f"Disallowed from-import {top!r} in {rel}:{node.lineno}")

    if modules_dir.is_dir():
        for mod_name, own_stems in sorted(module_stems_by_name.items()):
            mod_dir = modules_dir / mod_name
            other_module_names = set(module_stems_by_name.keys()) - {mod_name}
            other_stems = set().union(*(stems for other, stems in module_stems_by_name.items() if other != mod_name)) - own_stems - framework_stems - stdlib
            allowed_for_mod = framework_stems | ALLOWED_LOCAL_MODULES | own_stems
            for py_file in sorted(mod_dir.rglob("*.py")):
                if "__pycache__" in py_file.parts:
                    continue
                rel = _rel(py_file)
                tree = ast.parse(py_file.read_text(encoding="utf-8"), str(py_file))
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            parts = alias.name.split(".")
                            top = parts[0]
                            if top == "modules" or top in other_module_names or top in other_stems:
                                errors.append(f"Forbidden cross-module import {alias.name!r} in {rel}:{node.lineno}")
                            elif top not in stdlib and top != "yaml" and top not in allowed_for_mod:
                                errors.append(f"Disallowed import {top!r} in {rel}:{node.lineno}")
                    elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                        parts = node.module.split(".")
                        top = parts[0]
                        if top == "modules" or top in other_module_names or top in other_stems:
                            errors.append(f"Forbidden cross-module from-import {node.module!r} in {rel}:{node.lineno}")
                        elif top not in stdlib and top != "yaml" and top not in allowed_for_mod:
                            errors.append(f"Disallowed from-import {top!r} in {rel}:{node.lineno}")


def _check_dangerous_apis_in_file(py_file: pathlib.Path, errors: list[str]) -> None:
    rel = _rel(py_file)
    src = py_file.read_text(encoding="utf-8")
    tree = ast.parse(src, str(py_file))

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
                    if alias.name == "spec_from_file_location" and rel not in ALLOWED_SPEC_FROM_FILE_FILES:
                        errors.append(f"Unallowlisted importlib.util.spec_from_file_location() in {rel}:{node.lineno}")
            elif node.module == "importlib":
                for alias in node.names:
                    if alias.name == "import_module" and rel not in ALLOWED_IMPORTLIB_FILES:
                        errors.append(f"Unallowlisted importlib.import_module() in {rel}:{node.lineno}")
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
            elif isinstance(func, ast.Attribute):
                owner = func.value.id if isinstance(func.value, ast.Name) else ""
                attr = func.attr
                if attr == "spec_from_file_location":
                    if rel not in ALLOWED_SPEC_FROM_FILE_FILES:
                        errors.append(f"Unallowlisted importlib.util.spec_from_file_location() in {rel}:{node.lineno}")
                elif owner == "os" and attr == "system":
                    errors.append(f"Forbidden os.system() in {rel}:{node.lineno}")
                elif owner == "os" and attr == "umask":
                    if (rel, cur_fn) not in ALLOWED_UMASK_FUNCS:
                        errors.append(f"Forbidden runtime os.umask() in {rel}:{node.lineno} ({cur_fn})")
                elif owner == "yaml" and attr == "load":
                    if (rel, cur_fn) not in ALLOWED_YAML_LOAD_FUNCS:
                        errors.append(f"Forbidden yaml.load() in {rel}:{node.lineno} (use eos_config.yaml_safe_load)")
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


def check_dangerous_apis(errors: list[str]) -> None:
    for subdir in ("framework", "scripts", "modules"):
        root = REPO_ROOT / subdir
        if not root.is_dir():
            continue
        for py_file in sorted(root.rglob("*.py")):
            if "__pycache__" in py_file.parts:
                continue
            _check_dangerous_apis_in_file(py_file, errors)


def check_lock_ordering(errors: list[str]) -> None:
    """Forbid nested epic_lock() and board_lock() context managers in either order across framework/ and modules/."""
    scan_dirs = [REPO_ROOT / "framework", REPO_ROOT / "modules"]

    def _lock_kind(withitem: ast.withitem) -> str | None:
        expr = withitem.context_expr
        if not isinstance(expr, ast.Call):
            return None
        func = expr.func
        name = func.id if isinstance(func, ast.Name) else (func.attr if isinstance(func, ast.Attribute) else "")
        if name in ("epic_lock", "board_lock"):
            return name
        return None

    for base_dir in scan_dirs:
        if not base_dir.is_dir():
            continue
        for py_file in sorted(base_dir.rglob("*.py")):
            if "__pycache__" in py_file.parts:
                continue
            rel = _rel(py_file)
            tree = ast.parse(py_file.read_text(encoding="utf-8"), str(py_file))

            class LockVisitor(ast.NodeVisitor):
                def __init__(self) -> None:
                    self.active_locks: list[str] = []

                def visit_With(self, node: ast.With) -> None:
                    entered: list[str] = []
                    for item in node.items:
                        lk = _lock_kind(item)
                        if lk:
                            if self.active_locks and any(prev != lk for prev in self.active_locks):
                                errors.append(
                                    f"Nested cross-lock ({' -> '.join(self.active_locks)} -> {lk}) in {rel}:{node.lineno}"
                                )
                            entered.append(lk)
                            self.active_locks.append(lk)
                    self.generic_visit(node)
                    for _ in entered:
                        self.active_locks.pop()

            LockVisitor().visit(tree)


def check_site_assets(errors: list[str]) -> None:
    assets_dir = REPO_ROOT / "framework" / "site_assets"
    if not assets_dir.is_dir():
        return
    cdn_re = re.compile(r"<(?:script|link)\b[^>]+(?:src|href)\s*=\s*['\"]https?://", re.IGNORECASE)
    file_open_re = re.compile(r"window\.open\s*\(\s*['\"]file:", re.IGNORECASE)
    for asset in sorted(assets_dir.rglob("*")):
        if not asset.is_file():
            continue
        rel = _rel(asset)
        text = asset.read_text(encoding="utf-8", errors="replace")
        if "openDialogSafe" in text:
            errors.append(f"Deprecated openDialogSafe reference found in {rel}")
        if file_open_re.search(text):
            errors.append(f"Unsafe window.open('file:...') found in {rel}")
        if asset.suffix in (".html", ".htm") and cdn_re.search(text):
            errors.append(f"External CDN <script>/<link> tag found in {rel}")
        if asset.suffix == ".js" and re.search(r"</script\b", text, re.IGNORECASE):
            errors.append(f"Raw </script> closing tag found in inline JS asset {rel} (breaks inline <script> parsing)")
        if asset.suffix == ".css" and re.search(r"</style\b", text, re.IGNORECASE):
            errors.append(f"Raw </style> closing tag found in inline CSS asset {rel} (breaks inline <style> parsing)")


def check_unicode_tags(errors: list[str]) -> None:
    for path in sorted(REPO_ROOT.rglob("*")):
        if not path.is_file() or any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip", ".jar", ".woff2"):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if any(0xE0000 <= ord(ch) <= 0xE007F for ch in text):
            errors.append(f"Invisible Unicode tag characters (U+E0000..U+E007F) in {_rel(path)}")


def check_core_instruction_isolation(errors: list[str]) -> None:
    for rel in ("instructions/AGENTS.example.md", "instructions/EOS_AGENT_RULES.md"):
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


def check_public_secret_hygiene(errors: list[str]) -> None:
    scan_targets = [
        REPO_ROOT / "specs",
        REPO_ROOT / "docs",
        REPO_ROOT / "framework",
        REPO_ROOT / "modules",
        REPO_ROOT / "scripts",
        REPO_ROOT / "README.md",
        REPO_ROOT / "QUICKSTART.md",
    ]
    files: list[pathlib.Path] = []
    for target in scan_targets:
        if target.is_file():
            files.append(target)
        elif target.is_dir():
            for p in sorted(target.rglob("*")):
                if not p.is_file() or any(part in SKIP_DIRS for part in p.parts):
                    continue
                if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".svg"):
                    continue
                files.append(p)
    for path in files:
        rel = _rel(path)
        if rel == "scripts/check_eos_invariants.py":
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for label, pat in SECRET_PATTERNS:
                if pat.search(line):
                    errors.append(f"Public hygiene violation ({label}) in {rel}:{lineno}")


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
    lean_exporter = REPO_ROOT / "scripts" / "export_eos_tables_to_lean.py"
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


def main() -> int:
    errors: list[str] = []
    check_zero_dep_imports(errors)
    check_dangerous_apis(errors)
    check_lock_ordering(errors)
    check_site_assets(errors)
    check_unicode_tags(errors)
    check_core_instruction_isolation(errors)
    check_public_secret_hygiene(errors)
    check_formal_sync(errors)
    if errors:
        print("EOS invariant check FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print("OK: all EOS AST, lock-order, asset, Unicode, isolation, secret-hygiene, and formal sync invariants passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
