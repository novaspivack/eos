"""Offline-first imported library, manifest, lockfile, and version hygiene checker for EOS.

100% pure Python 3.9+ standard library only (zero third-party dependencies, ZERO
``urllib``, ``http``, or ``socket`` imports). Runs completely offline by default;
supports an optional caller-provided ``registry_fetcher(ecosystem, package)`` hook
for opt-in online latest-version checks (e.g. via ``cns_remote_transport``).
"""

from __future__ import annotations

import ast
import importlib.metadata
import json
import os
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

try:  # Python 3.11+
    import tomllib  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - Python 3.9/3.10 fallback
    tomllib = None  # type: ignore[assignment]


DEFAULT_PREFERRED_REPLACEMENTS: dict[str, dict[str, str]] = {
    "google-generativeai": {
        "replacement": "google-genai",
        "reason": "google-generativeai is deprecated; use google-genai (google.genai) instead.",
    },
}

# Common top-level or dotted Python import -> PyPI distribution candidates.
IMPORT_TO_PACKAGE_MAP: dict[str, tuple[str, ...]] = {
    "yaml": ("pyyaml",),
    "PIL": ("pillow",),
    "cv2": (
        "opencv-python",
        "opencv-python-headless",
        "opencv-contrib-python",
        "opencv-contrib-python-headless",
    ),
    "sklearn": ("scikit-learn",),
    "bs4": ("beautifulsoup4",),
    "dotenv": ("python-dotenv",),
    "dateutil": ("python-dateutil",),
    "jwt": ("pyjwt",),
    "Crypto": ("pycryptodome", "pycryptodomex"),
    "Cryptodome": ("pycryptodomex",),
    "OpenSSL": ("pyopenssl",),
    "git": ("gitpython",),
    "github": ("pygithub",),
    "attr": ("attrs",),
    "magic": ("python-magic",),
    "multipart": ("python-multipart",),
    "jose": ("python-jose",),
    "wx": ("wxpython",),
    "fitz": ("pymupdf",),
    "docx": ("python-docx",),
    "pptx": ("python-pptx",),
    "serial": ("pyserial",),
    "usb": ("pyusb",),
    "nacl": ("pynacl",),
    "pkg_resources": ("setuptools",),
    "google.genai": ("google-genai",),
    "google.generativeai": ("google-generativeai",),
    "google.protobuf": ("protobuf",),
    "ruamel.yaml": ("ruamel-yaml",),
    "pydantic_settings": ("pydantic-settings",),
}

LOCKFILES_BY_ECOSYSTEM: dict[str, tuple[str, ...]] = {
    "python": ("uv.lock", "poetry.lock", "Pipfile.lock", "requirements.lock"),
    "node": ("package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lockb", "bun.lock"),
    "go": ("go.sum",),
    "rust": ("Cargo.lock",),
}

_DEFAULT_SKIP_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "env",
        ".env",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".tox",
        ".nox",
        ".eggs",
        "build",
        "dist",
        "target",
        "vendor",
        ".cns-local",
        ".cns-site",
        ".cns-board",
        ".cns-chat",
        ".eos-local",
        ".eos-site",
        ".eos-board",
        ".eos-chat",
        ".lake",
        "site_assets",
        "tests",
        "test",
        "examples",
        "fixtures",
        "docs",
        "formal",
    }
)

# Comprehensive Python 3.9+ stdlib module names for environments lacking sys.stdlib_module_names (<3.10).
_PY39_STDLIB_FALLBACK: frozenset[str] = frozenset(
    {
        "__future__",
        "__main__",
        "_thread",
        "abc",
        "aifc",
        "argparse",
        "array",
        "ast",
        "asynchat",
        "asyncio",
        "asyncore",
        "atexit",
        "audioop",
        "base64",
        "bdb",
        "binascii",
        "binhex",
        "bisect",
        "builtins",
        "bz2",
        "calendar",
        "cgi",
        "cgitb",
        "chunk",
        "cmath",
        "cmd",
        "code",
        "codecs",
        "codeop",
        "collections",
        "colorsys",
        "compileall",
        "concurrent",
        "configparser",
        "contextlib",
        "contextvars",
        "copy",
        "copyreg",
        "cProfile",
        "crypt",
        "csv",
        "ctypes",
        "curses",
        "dataclasses",
        "datetime",
        "dbm",
        "decimal",
        "difflib",
        "dis",
        "distutils",
        "doctest",
        "email",
        "encodings",
        "ensurepip",
        "enum",
        "errno",
        "faulthandler",
        "fcntl",
        "filecmp",
        "fileinput",
        "fnmatch",
        "formatter",
        "fractions",
        "ftplib",
        "functools",
        "gc",
        "getopt",
        "getpass",
        "gettext",
        "glob",
        "graphlib",
        "grp",
        "gzip",
        "hashlib",
        "heapq",
        "hmac",
        "html",
        "http",
        "idlelib",
        "imaplib",
        "imghdr",
        "imp",
        "importlib",
        "inspect",
        "io",
        "ipaddress",
        "itertools",
        "json",
        "keyword",
        "lib2to3",
        "linecache",
        "locale",
        "logging",
        "lzma",
        "mailbox",
        "mailcap",
        "marshal",
        "math",
        "mimetypes",
        "mmap",
        "modulefinder",
        "msilib",
        "msvcrt",
        "multiprocessing",
        "netrc",
        "nis",
        "nntplib",
        "numbers",
        "operator",
        "optparse",
        "os",
        "ossaudiodev",
        "parser",
        "pathlib",
        "pdb",
        "pickle",
        "pickletools",
        "pipes",
        "pkgutil",
        "platform",
        "plistlib",
        "poplib",
        "posix",
        "posixpath",
        "pprint",
        "profile",
        "pstats",
        "pty",
        "pwd",
        "py_compile",
        "pyclbr",
        "pydoc",
        "queue",
        "quopri",
        "random",
        "re",
        "readline",
        "reprlib",
        "resource",
        "rlcompleter",
        "runpy",
        "sched",
        "secrets",
        "select",
        "selectors",
        "shelve",
        "shlex",
        "shutil",
        "signal",
        "site",
        "smtpd",
        "smtplib",
        "sndhdr",
        "socket",
        "socketserver",
        "spwd",
        "sqlite3",
        "ssl",
        "stat",
        "statistics",
        "string",
        "stringprep",
        "struct",
        "subprocess",
        "sunau",
        "symbol",
        "symtable",
        "sys",
        "sysconfig",
        "syslog",
        "tabnanny",
        "tarfile",
        "telnetlib",
        "tempfile",
        "termios",
        "test",
        "textwrap",
        "threading",
        "time",
        "timeit",
        "tkinter",
        "token",
        "tokenize",
        "tomllib",
        "trace",
        "traceback",
        "tracemalloc",
        "tty",
        "turtle",
        "turtledemo",
        "types",
        "typing",
        "unicodedata",
        "unittest",
        "urllib",
        "uu",
        "uuid",
        "venv",
        "warnings",
        "wave",
        "weakref",
        "webbrowser",
        "winreg",
        "winsound",
        "wsgiref",
        "xdrlib",
        "xml",
        "xmlrpc",
        "zipapp",
        "zipfile",
        "zipimport",
        "zlib",
        "zoneinfo",
    }
)

_PEP503_NORM_RE = re.compile(r"[-_.]+")
_PEP508_NAME_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[([^\]]+)\])?\s*(.*)$")
_PEP440_SPEC_PART_RE = re.compile(r"^(===|==|!=|>=|<=|~=|>(?!=)|<(?!=))\s*(.+)$")
_PEP440_VER_RE = re.compile(
    r"^\s*v?(?:(?P<epoch>\d+)!)?"
    r"(?P<release>\d+(?:\.\d+)*)"
    r"(?P<pre>[-_.]?(?P<pre_l>a|alpha|b|beta|c|rc|pre|preview)[-_.]?(?P<pre_n>\d*))?"
    r"(?P<post>(?:[-_.]?(?:post|rev|r)[-_.]?(?P<post_n>\d*))|-(?P<post_n2>\d+))?"
    r"(?P<dev>[-_.]?dev[-_.]?(?P<dev_n>\d*))?"
    r"(?:\+[A-Za-z0-9._-]+)?\s*$",
    re.IGNORECASE,
)
_REQ_OPTION_PREFIXES = (
    "-r ",
    "--requirement ",
    "--requirement=",
    "-c ",
    "--constraint ",
    "--constraint=",
    "-f ",
    "--find-links",
    "-i ",
    "--index-url",
    "--extra-index-url",
    "--trusted-host",
    "--no-index",
    "--only-binary",
    "--no-binary",
    "--prefer-binary",
    "--pre",
    "--hash",
)
_WILDCARD_SPECS: frozenset[str] = frozenset({"*", "latest", "next", "x", "X", "main", "master", "HEAD"})
_COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{7,40}$", re.IGNORECASE)
_SEMVER_EXTRACT_RE = re.compile(r"(\d+(?:\.\d+){0,2})")
_GO_REQUIRE_SINGLE_RE = re.compile(r"^\s*require\s+([^\s]+)\s+([^\s/]+)")
_GO_REQUIRE_ITEM_RE = re.compile(r"^\s*([^\s]+)\s+([^\s/]+)")


def normalize_package_name(name: str) -> str:
    """Normalize a Python/package name per PEP 503 (lowercase, runs of [-_.] -> '-')."""
    return _PEP503_NORM_RE.sub("-", (name or "").strip()).lower()


def _stdlib_modules() -> frozenset[str]:
    base = getattr(sys, "stdlib_module_names", None)
    builtins_set = frozenset(getattr(sys, "builtin_module_names", ()))
    if base is not None:
        return frozenset(base) | builtins_set | {"tomllib", "zoneinfo"}
    return _PY39_STDLIB_FALLBACK | builtins_set


def _is_symlink_free_within(path: Path, root: Path) -> bool:
    """Return True if ``path`` stays inside ``root`` and has no symlinks from ``root`` downwards."""
    try:
        root_res = root.resolve()
        # Check relative components from root -> path without falsely tripping on /var or /tmp
        try:
            rel_parts = path.relative_to(root).parts
            cur = root
            if os.path.islink(str(cur)) or cur.is_symlink():
                return False
            for part in rel_parts:
                cur = cur / part
                if os.path.islink(str(cur)) or cur.is_symlink():
                    return False
        except ValueError:
            cur = path
            while True:
                if os.path.islink(str(cur)) or cur.is_symlink():
                    return False
                if cur == root_res or cur == root or cur == cur.parent:
                    break
                cur = cur.parent
        return path.resolve().is_relative_to(root_res)
    except OSError:
        return False


# ---------------------------------------------------------------------------
# Pure-stdlib TOML parser (used on Python 3.9/3.10 when tomllib is absent)
# ---------------------------------------------------------------------------


def _strip_toml_comment(line: str) -> str:
    in_dq = False
    in_sq = False
    escape = False
    for idx, ch in enumerate(line):
        if escape:
            escape = False
            continue
        if ch == "\\" and in_dq:
            escape = True
            continue
        if ch == '"' and not in_sq:
            in_dq = not in_dq
        elif ch == "'" and not in_dq:
            in_sq = not in_sq
        elif ch == "#" and not in_dq and not in_sq:
            return line[:idx]
    return line


def _split_toml_top_level(raw: str, sep: str = ",") -> list[str]:
    parts: list[str] = []
    cur: list[str] = []
    in_dq = False
    in_sq = False
    escape = False
    depth_brack = 0
    depth_brace = 0
    for ch in raw:
        if escape:
            cur.append(ch)
            escape = False
            continue
        if ch == "\\" and in_dq:
            cur.append(ch)
            escape = True
            continue
        if ch == '"' and not in_sq:
            in_dq = not in_dq
            cur.append(ch)
            continue
        if ch == "'" and not in_dq:
            in_sq = not in_sq
            cur.append(ch)
            continue
        if not in_dq and not in_sq:
            if ch == "[":
                depth_brack += 1
            elif ch == "]":
                depth_brack = max(0, depth_brack - 1)
            elif ch == "{":
                depth_brace += 1
            elif ch == "}":
                depth_brace = max(0, depth_brace - 1)
            elif ch == sep and depth_brack == 0 and depth_brace == 0:
                piece = "".join(cur).strip()
                if piece:
                    parts.append(piece)
                cur = []
                continue
        cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        parts.append(tail)
    return parts


def _split_toml_key_path(header: str) -> list[str]:
    keys: list[str] = []
    cur: list[str] = []
    in_dq = False
    in_sq = False
    escape = False
    for ch in header:
        if escape:
            cur.append(ch)
            escape = False
            continue
        if ch == "\\" and in_dq:
            escape = True
            continue
        if ch == '"' and not in_sq:
            in_dq = not in_dq
            continue
        if ch == "'" and not in_dq:
            in_sq = not in_sq
            continue
        if ch == "." and not in_dq and not in_sq:
            k = "".join(cur).strip()
            if k:
                keys.append(k)
            cur = []
            continue
        cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        keys.append(tail)
    return keys


def _parse_toml_value(raw: str) -> Any:
    val = raw.strip()
    if not val:
        return ""
    if (val.startswith('"""') and val.endswith('"""') and len(val) >= 6) or (
        val.startswith("'''") and val.endswith("'''") and len(val) >= 6
    ):
        inner = val[3:-3]
        if inner.startswith("\n"):
            inner = inner[1:]
        return inner
    if val.startswith('"') and val.endswith('"') and len(val) >= 2:
        try:
            return json.loads(val)
        except json.JSONDecodeError:
            return val[1:-1]
    if val.startswith("'") and val.endswith("'") and len(val) >= 2:
        return val[1:-1]
    low = val.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        return [_parse_toml_value(item) for item in _split_toml_top_level(inner, ",")]
    if val.startswith("{") and val.endswith("}"):
        inner = val[1:-1].strip()
        out: dict[str, Any] = {}
        if not inner:
            return out
        for item in _split_toml_top_level(inner, ","):
            kv = _split_toml_key_value(item)
            if kv is None:
                continue
            k_raw, v_raw = kv
            k_parts = _split_toml_key_path(k_raw)
            parsed_v = _parse_toml_value(v_raw)
            cur_tbl = out
            for part in k_parts[:-1]:
                nxt = cur_tbl.get(part)
                if not isinstance(nxt, dict):
                    nxt = {}
                    cur_tbl[part] = nxt
                cur_tbl = nxt
            if k_parts:
                cur_tbl[k_parts[-1]] = parsed_v
        return out
    try:
        return int(val.replace("_", ""))
    except ValueError:
        pass
    try:
        return float(val.replace("_", ""))
    except ValueError:
        pass
    return val


def _split_toml_key_value(stmt: str) -> tuple[str, str] | None:
    in_dq = False
    in_sq = False
    escape = False
    for idx, ch in enumerate(stmt):
        if escape:
            escape = False
            continue
        if ch == "\\" and in_dq:
            escape = True
            continue
        if ch == '"' and not in_sq:
            in_dq = not in_dq
        elif ch == "'" and not in_dq:
            in_sq = not in_sq
        elif ch == "=" and not in_dq and not in_sq:
            return stmt[:idx].strip(), stmt[idx + 1 :].strip()
    return None


def _toml_bracket_balance(text: str) -> tuple[int, int, bool]:
    """Return ``(square_balance, brace_balance, inside_multiline_quote)``."""
    sq = 0
    br = 0
    in_dq = False
    in_sq = False
    in_mdq = False
    in_msq = False
    i = 0
    n = len(text)
    while i < n:
        if in_mdq:
            if text[i : i + 3] == '"""':
                in_mdq = False
                i += 3
                continue
            if text[i] == "\\":
                i += 2
                continue
            i += 1
            continue
        if in_msq:
            if text[i : i + 3] == "'''":
                in_msq = False
                i += 3
                continue
            i += 1
            continue
        if in_dq:
            if text[i] == "\\":
                i += 2
                continue
            if text[i] == '"':
                in_dq = False
            i += 1
            continue
        if in_sq:
            if text[i] == "'":
                in_sq = False
            i += 1
            continue
        if text[i : i + 3] == '"""':
            in_mdq = True
            i += 3
            continue
        if text[i : i + 3] == "'''":
            in_msq = True
            i += 3
            continue
        ch = text[i]
        if ch == '"':
            in_dq = True
        elif ch == "'":
            in_sq = True
        elif ch == "[":
            sq += 1
        elif ch == "]":
            sq -= 1
        elif ch == "{":
            br += 1
        elif ch == "}":
            br -= 1
        i += 1
    return sq, br, (in_mdq or in_msq)


def _parse_toml_fallback(text: str) -> dict[str, Any]:
    """Pure-stdlib TOML parser covering tables, arrays of tables, multi-line arrays, and inline tables."""
    root: dict[str, Any] = {}
    cur_table: dict[str, Any] = root
    buf: list[str] = []
    raw_lines = text.splitlines()

    def _ensure_table(path_parts: list[str], *, array_item: bool) -> dict[str, Any]:
        node: dict[str, Any] = root
        for idx, key in enumerate(path_parts):
            is_last = idx == len(path_parts) - 1
            if array_item and is_last:
                arr = node.get(key)
                if not isinstance(arr, list):
                    arr = []
                    node[key] = arr
                fresh: dict[str, Any] = {}
                arr.append(fresh)
                return fresh
            nxt = node.get(key)
            if isinstance(nxt, list) and nxt and isinstance(nxt[-1], dict):
                node = nxt[-1]
            elif isinstance(nxt, dict):
                node = nxt
            else:
                fresh_tbl: dict[str, Any] = {}
                node[key] = fresh_tbl
                node = fresh_tbl
        return node

    for raw_line in raw_lines:
        clean = _strip_toml_comment(raw_line).strip() if not buf else _strip_toml_comment(raw_line).strip()
        if not buf and not clean:
            continue
        if not buf and clean.startswith("[[") and clean.endswith("]]"):
            hdr = clean[2:-2].strip()
            cur_table = _ensure_table(_split_toml_key_path(hdr), array_item=True)
            continue
        if not buf and clean.startswith("[") and clean.endswith("]"):
            hdr = clean[1:-1].strip()
            cur_table = _ensure_table(_split_toml_key_path(hdr), array_item=False)
            continue

        if clean:
            buf.append(clean)
        elif buf:
            buf.append("")
        joined = "\n".join(buf)
        sq, br, in_mq = _toml_bracket_balance(joined)
        if sq > 0 or br > 0 or in_mq:
            continue

        buf = []
        kv = _split_toml_key_value(joined)
        if kv is None:
            continue
        k_raw, v_raw = kv
        k_parts = _split_toml_key_path(k_raw)
        if not k_parts:
            continue
        target = cur_table
        for part in k_parts[:-1]:
            nxt = target.get(part)
            if not isinstance(nxt, dict):
                nxt = {}
                target[part] = nxt
            target = nxt
        target[k_parts[-1]] = _parse_toml_value(v_raw)

    return root


def _parse_toml(text: str) -> dict[str, Any]:
    if tomllib is not None:
        loaded = tomllib.loads(text)
        return loaded if isinstance(loaded, dict) else {}
    return _parse_toml_fallback(text)


# ---------------------------------------------------------------------------
# Pure-stdlib YAML subset reader for dependency_policy in cns_repo_config.yaml
# ---------------------------------------------------------------------------


def _parse_yaml_scalar(raw: str) -> Any:
    s = raw.strip()
    if not s or s in ("null", "Null", "NULL", "~"):
        return None
    if s in ("true", "True", "TRUE"):
        return True
    if s in ("false", "False", "FALSE"):
        return False
    if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
        return s[1:-1]
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        if not inner:
            return []
        return [_parse_yaml_scalar(x) for x in _split_toml_top_level(inner, ",")]
    if s.startswith("{") and s.endswith("}"):
        inner = s[1:-1].strip()
        out: dict[str, Any] = {}
        if not inner:
            return out
        for part in _split_toml_top_level(inner, ","):
            if ":" in part:
                k, v = part.split(":", 1)
                out[str(_parse_yaml_scalar(k))] = _parse_yaml_scalar(v)
        return out
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        pass
    return s


def _split_yaml_kv(line: str) -> tuple[str, str] | None:
    """Split a YAML mapping line on ': ' or trailing ':' (preserving colons inside keys like 'npm:chalk')."""
    s = line.strip()
    if ": " in s:
        k, v = s.split(": ", 1)
        return k.strip(), v.strip()
    if s.endswith(":"):
        return s[:-1].strip(), ""
    return None


def _load_dependency_policy_from_repo_config(repo_root: Path) -> dict[str, Any]:
    """Read optional ``dependency_policy:`` section from tracked repo config using pure stdlib."""
    cfg_path: Path | None = None
    for rel in ("eos/cns_repo_config.yaml", "framework/cns_repo_config.yaml"):
        cand = repo_root / rel
        if cand.is_file() and _is_symlink_free_within(cand, repo_root):
            cfg_path = cand
            break
    if cfg_path is None:
        return {}
    try:
        lines = cfg_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}

    sec_lines: list[tuple[int, str]] = []
    in_sec = False
    base_indent: int | None = None
    for raw in lines:
        stripped_comment = _strip_toml_comment(raw).rstrip()
        if not stripped_comment.strip():
            continue
        indent = len(stripped_comment) - len(stripped_comment.lstrip(" "))
        content = stripped_comment.strip()
        if not in_sec:
            if indent == 0 and content.startswith("dependency_policy:"):
                in_sec = True
                rest = content[len("dependency_policy:") :].strip()
                if rest:
                    parsed_inline = _parse_yaml_scalar(rest)
                    return parsed_inline if isinstance(parsed_inline, dict) else {}
            continue
        if indent == 0:
            break
        if base_indent is None:
            base_indent = indent
        if indent < base_indent:
            break
        sec_lines.append((indent - base_indent, content))

    if not sec_lines:
        return {}

    result: dict[str, Any] = {}
    cur_key: str | None = None
    cur_subkey: str | None = None
    for rel_indent, content in sec_lines:
        if rel_indent == 0:
            cur_subkey = None
            if content.startswith("- "):
                continue
            kv = _split_yaml_kv(content)
            if kv is not None:
                k_part, val_s = kv
                key = str(_parse_yaml_scalar(k_part))
                if val_s:
                    result[key] = _parse_yaml_scalar(val_s)
                    cur_key = None
                else:
                    result[key] = None
                    cur_key = key
        elif cur_key is not None:
            if content.startswith("- ") and cur_subkey is not None:
                sub_map = result.get(cur_key)
                if isinstance(sub_map, dict):
                    arr = sub_map.get(cur_subkey)
                    if not isinstance(arr, list):
                        arr = []
                        sub_map[cur_subkey] = arr
                    arr.append(_parse_yaml_scalar(content[2:]))
            elif content.startswith("- "):
                cur_subkey = None
                existing = result.get(cur_key)
                if not isinstance(existing, list):
                    existing = []
                    result[cur_key] = existing
                existing.append(_parse_yaml_scalar(content[2:]))
            else:
                kv = _split_yaml_kv(content)
                if kv is not None:
                    existing = result.get(cur_key)
                    if not isinstance(existing, dict):
                        existing = {}
                        result[cur_key] = existing
                    sk, sv_s = kv
                    subk = str(_parse_yaml_scalar(sk))
                    if sv_s:
                        existing[subk] = _parse_yaml_scalar(sv_s)
                        cur_subkey = None
                    else:
                        existing[subk] = None
                        cur_subkey = subk
    return result


# ---------------------------------------------------------------------------
# PEP 440 Version Parsing & Specifier Evaluation
# ---------------------------------------------------------------------------


def _parse_pep440_version(ver: str) -> tuple[Any, ...] | None:
    """Parse a PEP 440-style version string into a sortable comparison tuple."""
    m = _PEP440_VER_RE.fullmatch((ver or "").strip())
    if m is None:
        return None
    epoch = int(m.group("epoch") or 0)
    release = tuple(int(p) for p in m.group("release").split("."))
    pre_l = (m.group("pre_l") or "").lower()
    pre_n = int(m.group("pre_n") or 0) if m.group("pre") else 0
    post_raw = m.group("post_n") or m.group("post_n2")
    has_post = bool(m.group("post"))
    post_n = int(post_raw or 0) if has_post else 0
    has_dev = bool(m.group("dev"))
    dev_n = int(m.group("dev_n") or 0) if has_dev else 0

    pre_map = {"a": 0, "alpha": 0, "b": 1, "beta": 1, "c": 2, "rc": 2, "pre": 2, "preview": 2}
    if pre_l:
        pre_tag = (pre_map.get(pre_l, 2), pre_n)
    elif has_dev and not has_post:
        pre_tag = (-1, 0)
    else:
        pre_tag = (3, 0)
    post_tag = (1, post_n) if has_post else (0, 0)
    dev_tag = (0, dev_n) if has_dev else (1, 0)
    return (epoch, release, pre_tag, post_tag, dev_tag)


def _compare_pep440(lhs: tuple[Any, ...], rhs: tuple[Any, ...]) -> int:
    if lhs[0] != rhs[0]:
        return -1 if lhs[0] < rhs[0] else 1
    r1: tuple[int, ...] = lhs[1]
    r2: tuple[int, ...] = rhs[1]
    max_len = max(len(r1), len(r2))
    p1 = r1 + (0,) * (max_len - len(r1))
    p2 = r2 + (0,) * (max_len - len(r2))
    if p1 != p2:
        return -1 if p1 < p2 else 1
    if lhs[2:] != rhs[2:]:
        return -1 if lhs[2:] < rhs[2:] else 1
    return 0


def _wildcard_prefix_matches(installed_ver: str, pattern: str) -> bool:
    if not pattern.endswith(".*"):
        inst_t = _parse_pep440_version(installed_ver)
        pat_t = _parse_pep440_version(pattern)
        if inst_t is not None and pat_t is not None:
            return _compare_pep440(inst_t, pat_t) == 0
        return installed_ver.strip() == pattern.strip()
    prefix = pattern[:-2]
    inst_t = _parse_pep440_version(installed_ver)
    pat_t = _parse_pep440_version(prefix)
    if inst_t is None or pat_t is None:
        return installed_ver.strip().startswith(prefix)
    if inst_t[0] != pat_t[0]:
        return False
    pref_rel = pat_t[1]
    inst_rel = inst_t[1] + (0,) * max(0, len(pref_rel) - len(inst_t[1]))
    return inst_rel[: len(pref_rel)] == pref_rel


def version_satisfies_spec(installed_ver: str, spec_str: str) -> bool:
    """Return True if ``installed_ver`` satisfies comma-separated PEP 440 specifier(s)."""
    clean_spec = (spec_str or "").strip()
    if not clean_spec or clean_spec == "*":
        return True
    inst_t = _parse_pep440_version(installed_ver)
    for raw_part in clean_spec.split(","):
        part = raw_part.strip()
        if not part or part == "*":
            continue
        m = _PEP440_SPEC_PART_RE.fullmatch(part)
        if m is None:
            continue
        op, rhs = m.group(1), m.group(2).strip()
        if op == "===":
            if installed_ver.strip() != rhs:
                return False
            continue
        if op == "==":
            if not _wildcard_prefix_matches(installed_ver, rhs):
                return False
            continue
        if op == "!=":
            if _wildcard_prefix_matches(installed_ver, rhs):
                return False
            continue
        if op == "~=":
            rhs_t = _parse_pep440_version(rhs)
            if inst_t is None or rhs_t is None:
                continue
            if _compare_pep440(inst_t, rhs_t) < 0:
                return False
            rel = rhs_t[1]
            prefix_parts = rel[:-1] if len(rel) > 1 else rel
            wild_pat = ".".join(str(x) for x in prefix_parts) + ".*"
            if rhs_t[0] > 0:
                wild_pat = f"{rhs_t[0]}!{wild_pat}"
            if not _wildcard_prefix_matches(installed_ver, wild_pat):
                return False
            continue
        rhs_t = _parse_pep440_version(rhs)
        if inst_t is None or rhs_t is None:
            continue
        cmp = _compare_pep440(inst_t, rhs_t)
        if op == ">=" and cmp < 0:
            return False
        if op == "<=" and cmp > 0:
            return False
        if op == ">" and cmp <= 0:
            return False
        if op == "<" and cmp >= 0:
            return False
    return True


def _extract_semver_tuple(ver_str: str) -> tuple[int, int, int] | None:
    if not ver_str:
        return None
    s = ver_str.strip()
    if s in _WILDCARD_SPECS:
        return None
    m = _SEMVER_EXTRACT_RE.search(s)
    if m is None:
        return None
    parts = [int(p) for p in m.group(1).split(".")]
    while len(parts) < 3:
        parts.append(0)
    return (parts[0], parts[1], parts[2])


def _split_inline_comment(line: str) -> str:
    in_dq = False
    in_sq = False
    for idx, ch in enumerate(line):
        if ch == '"' and not in_sq:
            in_dq = not in_dq
        elif ch == "'" and not in_dq:
            in_sq = not in_sq
        elif ch == "#" and not in_dq and not in_sq:
            return line[:idx]
    return line


def _strip_env_marker(req: str) -> str:
    in_dq = False
    in_sq = False
    depth = 0
    for idx, ch in enumerate(req):
        if ch == '"' and not in_sq:
            in_dq = not in_dq
        elif ch == "'" and not in_dq:
            in_sq = not in_sq
        elif not in_dq and not in_sq:
            if ch == "[":
                depth += 1
            elif ch == "]":
                depth = max(0, depth - 1)
            elif ch == ";" and depth == 0:
                return req[:idx].strip()
    return req.strip()


def _is_pinned_git_url(url_or_spec: str) -> bool:
    s = (url_or_spec or "").strip()
    if "@" not in s:
        return False
    ref_part = s.rsplit("@", 1)[-1].split("#", 1)[0].strip()
    if not ref_part or ref_part.lower() in ("main", "master", "head", "develop", "dev", "latest"):
        return False
    if _COMMIT_SHA_RE.fullmatch(ref_part) or re.match(r"^v?\d+\.\d+", ref_part):
        return True
    return False


def _parse_pep508_requirement(
    raw_req: str,
    *,
    manifest: str,
    section: str,
    is_dev: bool,
) -> dict[str, Any] | None:
    cleaned = _strip_env_marker(raw_req).strip()
    if not cleaned:
        return None
    if " @ " in cleaned:
        left, right = cleaned.split(" @ ", 1)
        m = _PEP508_NAME_RE.fullmatch(left.strip())
        if m is None:
            return None
        name = m.group(1)
        norm = normalize_package_name(name)
        url_spec = right.strip()
        is_git = url_spec.startswith(("git+", "hg+", "svn+", "bzr+"))
        pinned = (not is_git) or _is_pinned_git_url(url_spec)
        return {
            "ecosystem": "python",
            "name": name,
            "normalized_name": norm,
            "spec": f"@ {url_spec}",
            "raw": raw_req.strip(),
            "manifest": manifest,
            "section": section,
            "is_dev": is_dev,
            "is_wildcard": not pinned,
            "is_bare": False,
            "is_direct_url": True,
        }

    m = _PEP508_NAME_RE.fullmatch(cleaned)
    if m is None:
        return None
    name = m.group(1)
    norm = normalize_package_name(name)
    spec = (m.group(3) or "").strip()
    # Strip trailing parenthesized spec parens like `foo (>=1.0,<2.0)`
    if spec.startswith("(") and spec.endswith(")"):
        spec = spec[1:-1].strip()
    is_bare = spec == ""
    is_wildcard = spec in _WILDCARD_SPECS or spec == "==*" or spec == "== *"
    return {
        "ecosystem": "python",
        "name": name,
        "normalized_name": norm,
        "spec": spec,
        "raw": raw_req.strip(),
        "manifest": manifest,
        "section": section,
        "is_dev": is_dev,
        "is_wildcard": is_wildcard,
        "is_bare": is_bare,
        "is_direct_url": False,
    }


def _is_dev_requirements_file(req_path: Path) -> bool:
    return any(tok in req_path.stem.lower() for tok in ("dev", "test", "lint"))


def _parse_requirements_file(
    req_path: Path,
    *,
    repo_root: Path,
    visited: dict[Path, bool] | set[Path],
    warnings: list[str],
    is_dev: bool,
    non_dev_manifests: set[str] | None = None,
) -> list[dict[str, Any]]:
    if not _is_symlink_free_within(req_path, repo_root) or not req_path.is_file():
        return []
    res_path = req_path.resolve()
    rel_manifest = res_path.relative_to(repo_root.resolve()).as_posix()
    if not is_dev and non_dev_manifests is not None:
        non_dev_manifests.add(rel_manifest)

    revisit_promote_only = False
    if isinstance(visited, dict):
        if res_path in visited:
            if is_dev or visited[res_path]:
                return []
            visited[res_path] = True
            revisit_promote_only = True
        else:
            visited[res_path] = not is_dev
    else:
        if res_path in visited:
            return []
        visited.add(res_path)

    deps: list[dict[str, Any]] = []
    try:
        raw_lines = res_path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        warnings.append(f"Unable to read {rel_manifest}: {exc}")
        return deps

    merged_lines: list[str] = []
    cur = ""
    for line in raw_lines:
        stripped = _split_inline_comment(line).strip()
        if not stripped:
            if cur:
                merged_lines.append(cur)
                cur = ""
            continue
        if stripped.endswith("\\"):
            cur = (cur + " " + stripped[:-1]).strip()
        else:
            merged_lines.append((cur + " " + stripped).strip())
            cur = ""
    if cur:
        merged_lines.append(cur)

    for entry in merged_lines:
        if entry.startswith(("-r ", "--requirement ", "--requirement=")):
            if entry.startswith("--requirement="):
                inc = entry.split("=", 1)[1].strip()
            else:
                inc = entry.split(None, 1)[1].strip()
            inc_path = (res_path.parent / inc)
            deps.extend(
                _parse_requirements_file(
                    inc_path,
                    repo_root=repo_root,
                    visited=visited,
                    warnings=warnings,
                    is_dev=is_dev,
                    non_dev_manifests=non_dev_manifests,
                )
            )
            continue
        if revisit_promote_only:
            continue
        if entry.startswith(("-e ", "--editable ")):
            target = entry.split(None, 1)[1].strip()
            egg_m = re.search(r"#egg=([A-Za-z0-9._-]+)", target)
            if egg_m:
                name = egg_m.group(1)
                deps.append(
                    {
                        "ecosystem": "python",
                        "name": name,
                        "normalized_name": normalize_package_name(name),
                        "spec": target,
                        "raw": entry,
                        "manifest": rel_manifest,
                        "section": "requirements",
                        "is_dev": is_dev,
                        "is_wildcard": target.startswith(("git+", "hg+")) and not _is_pinned_git_url(target),
                        "is_bare": False,
                        "is_direct_url": True,
                    }
                )
            continue
        if entry.startswith(_REQ_OPTION_PREFIXES) or entry.startswith("-"):
            continue
        parsed = _parse_pep508_requirement(
            entry,
            manifest=rel_manifest,
            section="requirements",
            is_dev=is_dev,
        )
        if parsed is not None:
            deps.append(parsed)

    return deps


def _parse_poetry_dep_entry(
    name: str,
    val: Any,
    *,
    manifest: str,
    section: str,
    is_dev: bool,
) -> dict[str, Any]:
    norm = normalize_package_name(name)
    spec = ""
    is_wildcard = False
    is_bare = False
    if isinstance(val, str):
        spec = val.strip()
        is_wildcard = spec in _WILDCARD_SPECS
        is_bare = spec == ""
    elif isinstance(val, Mapping):
        if "git" in val:
            has_pin = bool(val.get("rev") or val.get("tag"))
            spec = f"git:{val.get('git')}"
            is_wildcard = not has_pin
        elif "path" in val:
            spec = f"path:{val.get('path')}"
        else:
            spec = str(val.get("version") or "").strip()
            is_wildcard = spec in _WILDCARD_SPECS
            is_bare = spec == ""
    elif isinstance(val, list) and val:
        first = val[0]
        if isinstance(first, Mapping):
            spec = str(first.get("version") or "").strip()
            is_wildcard = spec in _WILDCARD_SPECS
            is_bare = spec == ""
    return {
        "ecosystem": "python",
        "name": name,
        "normalized_name": norm,
        "spec": spec,
        "raw": f"{name} = {val!r}",
        "manifest": manifest,
        "section": section,
        "is_dev": is_dev,
        "is_wildcard": is_wildcard,
        "is_bare": is_bare,
        "is_direct_url": False,
    }


def _parse_pyproject_toml(
    path: Path,
    *,
    repo_root: Path,
    warnings: list[str],
) -> tuple[list[dict[str, Any]], set[str]]:
    deps: list[dict[str, Any]] = []
    local_pkg_names: set[str] = set()
    if not _is_symlink_free_within(path, repo_root) or not path.is_file():
        return deps, local_pkg_names
    rel_manifest = path.resolve().relative_to(repo_root.resolve()).as_posix()
    try:
        data = _parse_toml(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"Failed to parse {rel_manifest}: {exc}")
        return deps, local_pkg_names

    project = data.get("project")
    if isinstance(project, Mapping):
        proj_name = project.get("name")
        if isinstance(proj_name, str) and proj_name.strip():
            local_pkg_names.add(proj_name.strip().replace("-", "_").lower())
            local_pkg_names.add(normalize_package_name(proj_name))
        for raw_req in project.get("dependencies") or []:
            if isinstance(raw_req, str):
                parsed = _parse_pep508_requirement(
                    raw_req,
                    manifest=rel_manifest,
                    section="project.dependencies",
                    is_dev=False,
                )
                if parsed:
                    deps.append(parsed)
        opt_deps = project.get("optional-dependencies")
        if isinstance(opt_deps, Mapping):
            for grp, reqs in opt_deps.items():
                grp_s = str(grp)
                is_dev_grp = grp_s.lower() in {"dev", "test", "tests", "lint", "typing", "docs"}
                if isinstance(reqs, list):
                    for raw_req in reqs:
                        if isinstance(raw_req, str):
                            parsed = _parse_pep508_requirement(
                                raw_req,
                                manifest=rel_manifest,
                                section=f"project.optional-dependencies.{grp_s}",
                                is_dev=is_dev_grp,
                            )
                            if parsed:
                                deps.append(parsed)

    dep_groups = data.get("dependency-groups")
    if isinstance(dep_groups, Mapping):
        for grp, reqs in dep_groups.items():
            if isinstance(reqs, list):
                for raw_req in reqs:
                    if isinstance(raw_req, str):
                        parsed = _parse_pep508_requirement(
                            raw_req,
                            manifest=rel_manifest,
                            section=f"dependency-groups.{grp}",
                            is_dev=True,
                        )
                        if parsed:
                            deps.append(parsed)

    tool = data.get("tool")
    if isinstance(tool, Mapping):
        poetry = tool.get("poetry")
        if isinstance(poetry, Mapping):
            p_name = poetry.get("name")
            if isinstance(p_name, str) and p_name.strip():
                local_pkg_names.add(p_name.strip().replace("-", "_").lower())
            p_deps = poetry.get("dependencies")
            if isinstance(p_deps, Mapping):
                for k, v in p_deps.items():
                    if str(k).lower() == "python":
                        continue
                    deps.append(
                        _parse_poetry_dep_entry(
                            str(k),
                            v,
                            manifest=rel_manifest,
                            section="tool.poetry.dependencies",
                            is_dev=False,
                        )
                    )
            p_dev = poetry.get("dev-dependencies")
            if isinstance(p_dev, Mapping):
                for k, v in p_dev.items():
                    deps.append(
                        _parse_poetry_dep_entry(
                            str(k),
                            v,
                            manifest=rel_manifest,
                            section="tool.poetry.dev-dependencies",
                            is_dev=True,
                        )
                    )
            p_groups = poetry.get("group")
            if isinstance(p_groups, Mapping):
                for grp, grp_tbl in p_groups.items():
                    if isinstance(grp_tbl, Mapping) and isinstance(grp_tbl.get("dependencies"), Mapping):
                        for k, v in grp_tbl["dependencies"].items():
                            deps.append(
                                _parse_poetry_dep_entry(
                                    str(k),
                                    v,
                                    manifest=rel_manifest,
                                    section=f"tool.poetry.group.{grp}.dependencies",
                                    is_dev=True,
                                )
                            )

    return deps, local_pkg_names


def _parse_package_json(
    path: Path,
    *,
    repo_root: Path,
    warnings: list[str],
) -> list[dict[str, Any]]:
    deps: list[dict[str, Any]] = []
    if not _is_symlink_free_within(path, repo_root) or not path.is_file():
        return deps
    rel_manifest = path.resolve().relative_to(repo_root.resolve()).as_posix()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        warnings.append(f"Failed to parse {rel_manifest}: {exc}")
        return deps
    if not isinstance(data, Mapping):
        return deps

    for sec, is_dev in (
        ("dependencies", False),
        ("devDependencies", True),
        ("peerDependencies", False),
        ("optionalDependencies", False),
    ):
        sec_map = data.get(sec)
        if not isinstance(sec_map, Mapping):
            continue
        for pkg_name, raw_ver in sec_map.items():
            name_s = str(pkg_name).strip()
            ver_s = str(raw_ver).strip() if raw_ver is not None else ""
            low = ver_s.lower()
            is_bare = ver_s == ""
            is_wildcard = (
                low in {"*", "latest", "next", "x", "any"}
                or low.endswith(".*")
                or (low.startswith(("git+", "github:", "http://", "https://")) and "#" not in low)
            )
            deps.append(
                {
                    "ecosystem": "node",
                    "name": name_s,
                    "normalized_name": name_s.lower(),
                    "spec": ver_s,
                    "raw": f"{name_s}: {ver_s}",
                    "manifest": rel_manifest,
                    "section": sec,
                    "is_dev": is_dev,
                    "is_wildcard": is_wildcard,
                    "is_bare": is_bare,
                    "is_direct_url": False,
                }
            )
    return deps


def _parse_go_mod(
    path: Path,
    *,
    repo_root: Path,
    warnings: list[str],
) -> list[dict[str, Any]]:
    deps: list[dict[str, Any]] = []
    if not _is_symlink_free_within(path, repo_root) or not path.is_file():
        return deps
    rel_manifest = path.resolve().relative_to(repo_root.resolve()).as_posix()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        warnings.append(f"Failed to parse {rel_manifest}: {exc}")
        return deps

    in_require_block = False
    for raw in lines:
        no_comment = raw.split("//", 1)[0].strip()
        is_indirect = "// indirect" in raw
        if not no_comment:
            continue
        if in_require_block:
            if no_comment == ")":
                in_require_block = False
                continue
            m = _GO_REQUIRE_ITEM_RE.match(no_comment)
            if m:
                mod_name, ver_s = m.group(1), m.group(2)
                deps.append(
                    {
                        "ecosystem": "go",
                        "name": mod_name,
                        "normalized_name": mod_name.lower(),
                        "spec": ver_s,
                        "raw": raw.strip(),
                        "manifest": rel_manifest,
                        "section": "require",
                        "is_dev": False,
                        "is_indirect": is_indirect,
                        "is_wildcard": ver_s in _WILDCARD_SPECS or ver_s.lower() in {"latest", "master", "main"},
                        "is_bare": not bool(ver_s),
                        "is_direct_url": False,
                    }
                )
            continue
        if no_comment.startswith("require (") or no_comment == "require(":
            in_require_block = True
            continue
        m_single = _GO_REQUIRE_SINGLE_RE.match(no_comment)
        if m_single:
            mod_name, ver_s = m_single.group(1), m_single.group(2)
            deps.append(
                {
                    "ecosystem": "go",
                    "name": mod_name,
                    "normalized_name": mod_name.lower(),
                    "spec": ver_s,
                    "raw": raw.strip(),
                    "manifest": rel_manifest,
                    "section": "require",
                    "is_dev": False,
                    "is_indirect": is_indirect,
                    "is_wildcard": ver_s in _WILDCARD_SPECS or ver_s.lower() in {"latest", "master", "main"},
                    "is_bare": not bool(ver_s),
                    "is_direct_url": False,
                }
            )
    return deps


def _parse_cargo_toml(
    path: Path,
    *,
    repo_root: Path,
    warnings: list[str],
) -> list[dict[str, Any]]:
    deps: list[dict[str, Any]] = []
    if not _is_symlink_free_within(path, repo_root) or not path.is_file():
        return deps
    rel_manifest = path.resolve().relative_to(repo_root.resolve()).as_posix()
    try:
        data = _parse_toml(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"Failed to parse {rel_manifest}: {exc}")
        return deps

    sections: list[tuple[str, Mapping[str, Any], bool]] = []
    for sec_name, is_dev in (
        ("dependencies", False),
        ("dev-dependencies", True),
        ("build-dependencies", True),
    ):
        tbl = data.get(sec_name)
        if isinstance(tbl, Mapping):
            sections.append((sec_name, tbl, is_dev))
    ws = data.get("workspace")
    if isinstance(ws, Mapping) and isinstance(ws.get("dependencies"), Mapping):
        sections.append(("workspace.dependencies", ws["dependencies"], False))

    for sec_name, tbl, is_dev in sections:
        for crate_name, raw_val in tbl.items():
            name_s = str(crate_name).strip()
            spec_s = ""
            is_wildcard = False
            is_bare = False
            if isinstance(raw_val, str):
                spec_s = raw_val.strip()
                is_wildcard = spec_s in _WILDCARD_SPECS
                is_bare = spec_s == ""
            elif isinstance(raw_val, Mapping):
                if "git" in raw_val:
                    has_pin = bool(raw_val.get("rev") or raw_val.get("tag"))
                    spec_s = f"git:{raw_val.get('git')}"
                    is_wildcard = not has_pin
                elif "path" in raw_val:
                    spec_s = str(raw_val.get("version") or f"path:{raw_val.get('path')}")
                else:
                    spec_s = str(raw_val.get("version") or "").strip()
                    is_wildcard = spec_s in _WILDCARD_SPECS
                    is_bare = spec_s == ""
            deps.append(
                {
                    "ecosystem": "rust",
                    "name": name_s,
                    "normalized_name": name_s.lower().replace("_", "-"),
                    "spec": spec_s,
                    "raw": f"{name_s} = {raw_val!r}",
                    "manifest": rel_manifest,
                    "section": sec_name,
                    "is_dev": is_dev,
                    "is_wildcard": is_wildcard,
                    "is_bare": is_bare,
                    "is_direct_url": False,
                }
            )
    return deps


# ---------------------------------------------------------------------------
# AST Import Scanner & Installed Distribution Lookup
# ---------------------------------------------------------------------------


def _collect_local_python_modules(
    repo_root: Path,
    scan_roots: Sequence[Path],
    discovered_py_files: Sequence[Path] = (),
) -> set[str]:
    """Identify first-party Python module/package names inside ``repo_root`` to prevent false positives."""
    local_mods: set[str] = set()
    candidates = [repo_root, repo_root / "src", repo_root / "framework", *scan_roots]
    for base in candidates:
        if not base.is_dir() or not _is_symlink_free_within(base, repo_root):
            continue
        try:
            for item in base.iterdir():
                if item.is_symlink():
                    continue
                if item.is_file() and item.suffix == ".py":
                    local_mods.add(item.stem)
                elif item.is_dir() and not item.name.startswith((".", "_")):
                    has_direct_py = (item / "__init__.py").is_file() or any(item.glob("*.py"))
                    has_nested_py = False
                    if not has_direct_py and item.name not in _DEFAULT_SKIP_DIRS:
                        for sub in item.iterdir():
                            if (
                                not sub.is_symlink()
                                and sub.is_dir()
                                and not sub.name.startswith((".", "_"))
                                and any(sub.glob("*.py"))
                            ):
                                has_nested_py = True
                                break
                    if has_direct_py or has_nested_py:
                        local_mods.add(item.name)
        except OSError:
            continue
    for py_file in discovered_py_files:
        if py_file.stem not in {"__init__", "__main__"} and not py_file.stem.startswith((".", "_")):
            local_mods.add(py_file.stem)
    return local_mods


def _handler_catches_import_error(handler: ast.ExceptHandler) -> bool:
    """Return True if an ``except`` handler catches ``ImportError`` or ``ModuleNotFoundError``."""
    htype = handler.type
    if htype is None:
        return False
    names: list[str] = []
    if isinstance(htype, ast.Name):
        names.append(htype.id)
    elif isinstance(htype, ast.Tuple):
        for elt in htype.elts:
            if isinstance(elt, ast.Name):
                names.append(elt.id)
    return any(n in {"ImportError", "ModuleNotFoundError"} for n in names)


def _collect_optional_import_nodes(tree: ast.AST) -> set[int]:
    """Return AST node ids of import statements guarded by ``try: ... except ImportError``."""
    optional_ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Try) and any(_handler_catches_import_error(h) for h in node.handlers):
            for stmt in node.body:
                for sub in ast.walk(stmt):
                    if isinstance(sub, (ast.Import, ast.ImportFrom)):
                        optional_ids.add(id(sub))
    return optional_ids


def _scan_python_imports(
    repo_root: Path,
    *,
    scan_paths: Sequence[str | Path] | None,
    warnings: list[str],
) -> tuple[list[dict[str, Any]], set[str]]:
    """AST-scan Python files for non-relative imports without executing any code."""
    root_res = repo_root.resolve()
    py_files: list[Path] = []
    scan_roots: list[Path] = []

    if scan_paths is not None:
        for raw_sp in scan_paths:
            sp = Path(raw_sp)
            cand = sp if sp.is_absolute() else (root_res / sp)
            if not _is_symlink_free_within(cand, root_res):
                warnings.append(f"Skipping unsafe scan_path outside repo or symlinked: {raw_sp}")
                continue
            if cand.is_file() and cand.suffix == ".py":
                py_files.append(cand)
                scan_roots.append(cand.parent)
            elif cand.is_dir():
                scan_roots.append(cand)
                is_repo_root_scan = cand.resolve() == root_res
                skip_dirs = _DEFAULT_SKIP_DIRS if is_repo_root_scan else {".git", "__pycache__", ".venv", "venv", "node_modules"}
                for dirpath, dirnames, filenames in os.walk(cand, followlinks=False):
                    cur = Path(dirpath)
                    dirnames[:] = [
                        d
                        for d in sorted(dirnames)
                        if d not in skip_dirs
                        and (not is_repo_root_scan or not d.endswith(".egg-info"))
                        and not (cur / d).is_symlink()
                    ]
                    for fn in sorted(filenames):
                        if fn.endswith(".py"):
                            f_p = cur / fn
                            if not f_p.is_symlink():
                                py_files.append(f_p)
    else:
        for dirpath, dirnames, filenames in os.walk(root_res, followlinks=False):
            cur = Path(dirpath)
            dirnames[:] = [
                d
                for d in sorted(dirnames)
                if d not in _DEFAULT_SKIP_DIRS
                and not d.endswith(".egg-info")
                and not (cur / d).is_symlink()
            ]
            for fn in sorted(filenames):
                if fn.endswith(".py"):
                    f_p = cur / fn
                    if not f_p.is_symlink():
                        py_files.append(f_p)

    local_mods = _collect_local_python_modules(root_res, scan_roots, py_files)
    imports_found: list[dict[str, Any]] = []
    seen_files: set[Path] = set()

    for py_file in sorted(py_files):
        if py_file in seen_files or not _is_symlink_free_within(py_file, root_res):
            continue
        seen_files.add(py_file)
        rel_file = py_file.resolve().relative_to(root_res).as_posix()
        sibling_stems = {
            p.stem for p in py_file.parent.glob("*.py") if not p.is_symlink()
        }
        try:
            src = py_file.read_text(encoding="utf-8")
            tree = ast.parse(src, filename=rel_file)
        except (OSError, UnicodeDecodeError, SyntaxError) as exc:
            warnings.append(f"Skipping Python AST scan on {rel_file}: {exc}")
            continue

        optional_import_ids = _collect_optional_import_nodes(tree)
        for node in ast.walk(tree):
            is_optional = id(node) in optional_import_ids
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports_found.append(
                        {
                            "module": alias.name,
                            "top_level": alias.name.split(".", 1)[0],
                            "file": rel_file,
                            "lineno": getattr(node, "lineno", 0),
                            "sibling_stems": sibling_stems,
                            "optional": is_optional,
                        }
                    )
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                dotted_candidates = [
                    f"{node.module}.{alias.name}"
                    for alias in (node.names or [])
                    if alias.name != "*"
                ]
                matched_dotted = [
                    dc
                    for dc in dotted_candidates
                    if any(
                        dc == prefix or dc.startswith(f"{prefix}.")
                        for prefix in IMPORT_TO_PACKAGE_MAP
                    )
                ]
                if matched_dotted:
                    for dc in matched_dotted:
                        imports_found.append(
                            {
                                "module": node.module,
                                "dotted_hint": dc,
                                "top_level": node.module.split(".", 1)[0],
                                "file": rel_file,
                                "lineno": getattr(node, "lineno", 0),
                                "sibling_stems": sibling_stems,
                                "optional": is_optional,
                            }
                        )
                else:
                    imports_found.append(
                        {
                            "module": node.module,
                            "dotted_hint": dotted_candidates[0] if dotted_candidates else node.module,
                            "top_level": node.module.split(".", 1)[0],
                            "file": rel_file,
                            "lineno": getattr(node, "lineno", 0),
                            "sibling_stems": sibling_stems,
                            "optional": is_optional,
                        }
                    )

    return imports_found, local_mods


def _get_installed_python_versions() -> dict[str, str]:
    installed: dict[str, str] = {}
    try:
        for dist in importlib.metadata.distributions():
            meta_name = dist.metadata.get("Name") if dist.metadata else None
            if not meta_name:
                continue
            norm = normalize_package_name(str(meta_name))
            ver = str(dist.version or "").strip()
            if norm and ver and norm not in installed:
                installed[norm] = ver
    except Exception:  # noqa: BLE001
        return installed
    return installed


def _get_runtime_packages_distributions() -> dict[str, list[str]]:
    fn = getattr(importlib.metadata, "packages_distributions", None)
    if not callable(fn):
        return {}
    try:
        raw = fn()
        return {str(k): [normalize_package_name(p) for p in v] for k, v in raw.items()}
    except Exception:  # noqa: BLE001
        return {}


def _resolve_import_candidate_packages(
    imp_record: Mapping[str, Any],
    pkg_dists_map: Mapping[str, list[str]],
) -> tuple[str, ...]:
    mod = str(imp_record.get("module") or "")
    dotted_hint = str(imp_record.get("dotted_hint") or mod)
    top = str(imp_record.get("top_level") or mod.split(".", 1)[0])

    for candidate in (dotted_hint, mod):
        for prefix, pkgs in IMPORT_TO_PACKAGE_MAP.items():
            if candidate == prefix or candidate.startswith(f"{prefix}."):
                return pkgs
    if top in IMPORT_TO_PACKAGE_MAP:
        return IMPORT_TO_PACKAGE_MAP[top]
    if top in pkg_dists_map and pkg_dists_map[top]:
        return tuple(pkg_dists_map[top])
    return (normalize_package_name(top),)


# ---------------------------------------------------------------------------
# Policy Normalization & Main Checker
# ---------------------------------------------------------------------------


MAX_ADVISORY_FILE_BYTES: int = 4 * 1024 * 1024

_ECOSYSTEM_ALIASES: dict[str, str] = {
    "pypi": "python",
    "py": "python",
    "python": "python",
    "npm": "node",
    "node": "node",
    "js": "node",
    "ts": "node",
    "go": "go",
    "golang": "go",
    "crates.io": "rust",
    "cargo": "rust",
    "rust": "rust",
}
_OSV_ECOSYSTEM_MAP: dict[str, str] = {
    "python": "PyPI",
    "node": "npm",
    "go": "Go",
    "rust": "crates.io",
}


def _normalize_ecosystem(raw: str) -> str:
    clean = (raw or "").strip().lower()
    return _ECOSYSTEM_ALIASES.get(clean, clean)


def _normalize_pkg_for_ecosystem(eco: str, pkg: str) -> str:
    if eco == "python":
        return normalize_package_name(pkg)
    if eco == "rust":
        return (pkg or "").strip().lower().replace("_", "-")
    return (pkg or "").strip().lower()


def _to_osv_ecosystem(eco: str) -> str:
    return _OSV_ECOSYSTEM_MAP.get(eco, eco)


def _extract_candidate_version_for_dep(
    dep: Mapping[str, Any],
    installed_py: Mapping[str, str],
) -> list[str]:
    """Return concrete version strings (installed and/or declared lower-bound) for advisory matching."""
    versions: list[str] = []
    eco = dep["ecosystem"]
    norm = dep["normalized_name"]
    if eco == "python" and norm in installed_py:
        iv = str(installed_py[norm]).strip()
        if iv and iv not in versions:
            versions.append(iv)
    spec = str(dep.get("spec") or "").strip()
    if spec and not dep.get("is_wildcard") and not dep.get("is_direct_url"):
        clean_spec = spec.lstrip("vV^~=").strip()
        # Extract first explicit version token (e.g. from "==1.2.3", ">=1.0,<2.0", "^5.3.0")
        m_full = re.search(r"(?:^|[^0-9A-Za-z])v?(\d+(?:\.\d+)+(?:[-_.a-zA-Z0-9]+)?)", spec)
        if m_full:
            tok = m_full.group(1).strip()
            if tok and tok not in versions:
                versions.append(tok)
        else:
            tup = _extract_semver_tuple(clean_spec)
            if tup is not None:
                s_tup = ".".join(str(x) for x in tup)
                if s_tup not in versions:
                    versions.append(s_tup)
    return versions


def _version_matches_constraint_list(version_str: str, specs: Sequence[str]) -> bool:
    """Return True if ``version_str`` matches ANY constraint expression in ``specs``."""
    v_clean = (version_str or "").strip().lstrip("vV")
    if not v_clean:
        return False
    for raw_spec in specs:
        sp = str(raw_spec or "").strip()
        if not sp:
            continue
        if sp in ("*", "all"):
            return True
        # Bare exact version like "5.3.0"
        if not sp.startswith(("==", "===", "!=", ">=", "<=", "~=", ">", "<")):
            sp = f"=={sp.lstrip('vV')}"
        if version_satisfies_spec(v_clean, sp):
            return True
    return False


def _normalize_advisory_severity(raw_sev: Any, adv_id: str) -> str:
    aid = (adv_id or "").strip().upper()
    if aid.startswith(("MAL-", "YANKED-")):
        return "critical"
    if isinstance(raw_sev, str):
        low = raw_sev.strip().lower()
        if low in ("critical", "crit"):
            return "critical"
        if low == "high":
            return "high"
        if low in ("moderate", "medium", "med"):
            return "moderate"
        if low == "low":
            return "low"
        try:
            score = float(low)
            if score >= 9.0:
                return "critical"
            if score >= 7.0:
                return "high"
            if score >= 4.0:
                return "moderate"
            return "low"
        except ValueError:
            pass
    if isinstance(raw_sev, (int, float)):
        score = float(raw_sev)
        if score >= 9.0:
            return "critical"
        if score >= 7.0:
            return "high"
        if score >= 4.0:
            return "moderate"
        return "low"
    if isinstance(raw_sev, list):
        for item in raw_sev:
            if isinstance(item, Mapping):
                s = _normalize_advisory_severity(item.get("score") or item.get("severity"), adv_id)
                if s in ("critical", "high", "moderate", "low"):
                    return s
    return "high"


def _extract_osv_ranges_and_fixed(
    affected_entry: Mapping[str, Any],
) -> tuple[list[str], list[str], str | None]:
    exact_versions = [
        str(v).strip()
        for v in (affected_entry.get("versions") or [])
        if str(v).strip()
    ]
    range_specs: list[str] = []
    fixed_ver: str | None = None

    db_spec = affected_entry.get("database_specific")
    if isinstance(db_spec, Mapping):
        lk = db_spec.get("last_known_affected_version_range")
        if isinstance(lk, str) and lk.strip():
            range_specs.append(lk.strip())

    for rng in affected_entry.get("ranges") or []:
        if not isinstance(rng, Mapping):
            continue
        events = rng.get("events")
        if not isinstance(events, list):
            continue
        introduced: str | None = None
        for ev in events:
            if not isinstance(ev, Mapping):
                continue
            if "introduced" in ev:
                introduced = str(ev["introduced"] or "0").strip()
            elif "fixed" in ev:
                fix_s = str(ev["fixed"] or "").strip()
                if fix_s:
                    if fixed_ver is None:
                        fixed_ver = fix_s
                    if introduced and introduced != "0":
                        range_specs.append(f">={introduced},<{fix_s}")
                    else:
                        range_specs.append(f"<{fix_s}")
                    introduced = None
            elif "last_affected" in ev:
                la_s = str(ev["last_affected"] or "").strip()
                if la_s:
                    if introduced and introduced != "0":
                        range_specs.append(f">={introduced},<={la_s}")
                    else:
                        range_specs.append(f"<={la_s}")
                    introduced = None
        if introduced is not None:
            if introduced == "0":
                range_specs.append("*")
            else:
                range_specs.append(f">={introduced}")

    return exact_versions, range_specs, fixed_ver


def _parse_advisory_records(
    raw_items: Any,
    *,
    source_label: str,
) -> list[dict[str, Any]]:
    """Normalize OSV-format or compact advisory records into flat matchable targets."""
    if isinstance(raw_items, Mapping):
        records = raw_items.get("vulns") or raw_items.get("advisories") or []
    elif isinstance(raw_items, list):
        records = raw_items
    else:
        return []

    parsed_targets: list[dict[str, Any]] = []
    for rec in records:
        if not isinstance(rec, Mapping):
            continue
        adv_id = str(rec.get("id") or "ADVISORY-UNKNOWN").strip()
        summary = str(rec.get("summary") or rec.get("details") or "").strip()
        db_sev = (
            rec.get("database_specific", {}).get("severity")
            if isinstance(rec.get("database_specific"), Mapping)
            else None
        )
        sev = _normalize_advisory_severity(rec.get("severity") or db_sev, adv_id)
        refs: list[str] = []
        for r in rec.get("references") or []:
            if isinstance(r, str) and r.strip():
                refs.append(r.strip())
            elif isinstance(r, Mapping) and isinstance(r.get("url"), str) and r["url"].strip():
                refs.append(r["url"].strip())
        top_fixed = str(rec.get("fixed_version") or "").strip() or None

        affected = rec.get("affected")
        if isinstance(affected, list) and affected:
            for aff in affected:
                if not isinstance(aff, Mapping):
                    continue
                pkg_obj = aff.get("package")
                if isinstance(pkg_obj, Mapping):
                    eco_raw = str(pkg_obj.get("ecosystem") or rec.get("ecosystem") or "")
                    pkg_raw = str(pkg_obj.get("name") or rec.get("package") or "")
                else:
                    eco_raw = str(aff.get("ecosystem") or rec.get("ecosystem") or "")
                    pkg_raw = str(aff.get("package") or rec.get("package") or "")
                eco = _normalize_ecosystem(eco_raw)
                norm_pkg = _normalize_pkg_for_ecosystem(eco, pkg_raw)
                if not eco or not norm_pkg:
                    continue
                exact_vs, range_specs, aff_fixed = _extract_osv_ranges_and_fixed(aff)
                extra_specs = aff.get("affected_versions") or rec.get("affected_versions") or []
                if isinstance(extra_specs, str):
                    extra_specs = [extra_specs]
                all_specs = [f"=={v}" for v in exact_vs] + range_specs + [str(s) for s in extra_specs]
                parsed_targets.append(
                    {
                        "id": adv_id,
                        "ecosystem": eco,
                        "package": pkg_raw,
                        "normalized_name": norm_pkg,
                        "specs": all_specs,
                        "severity": sev,
                        "summary": summary,
                        "fixed_version": top_fixed or aff_fixed,
                        "references": refs,
                        "source": source_label,
                    }
                )
        else:
            eco = _normalize_ecosystem(str(rec.get("ecosystem") or ""))
            pkg_raw = str(rec.get("package") or rec.get("name") or "")
            norm_pkg = _normalize_pkg_for_ecosystem(eco, pkg_raw)
            if not eco or not norm_pkg:
                continue
            exact_vs = [str(v).strip() for v in (rec.get("versions") or []) if str(v).strip()]
            aff_specs = rec.get("affected_versions") or []
            if isinstance(aff_specs, str):
                aff_specs = [aff_specs]
            if not exact_vs and not aff_specs and isinstance(rec.get("version"), str) and rec["version"].strip():
                exact_vs = [rec["version"].strip()]
            all_specs = [f"=={v}" for v in exact_vs] + [str(s) for s in aff_specs]
            parsed_targets.append(
                {
                    "id": adv_id,
                    "ecosystem": eco,
                    "package": pkg_raw,
                    "normalized_name": norm_pkg,
                    "specs": all_specs,
                    "severity": sev,
                    "summary": summary,
                    "fixed_version": top_fixed,
                    "references": refs,
                    "source": source_label,
                }
            )
    return parsed_targets


def _load_local_advisory_targets(
    repo_root: Path,
    warnings: list[str],
) -> list[dict[str, Any]]:
    targets: list[dict[str, Any]] = []
    for rel_path in ("cns/advisories.json", "eos/advisories.json", ".cns-local/advisories.json", ".eos-local/advisories.json"):
        cand = repo_root / rel_path
        if not cand.exists() and not cand.is_symlink():
            continue
        if not _is_symlink_free_within(cand, repo_root) or not cand.is_file():
            warnings.append(f"Refusing unsafe or symlinked advisory file {rel_path}")
            continue
        try:
            st = cand.stat()
            if st.st_size > MAX_ADVISORY_FILE_BYTES:
                warnings.append(
                    f"Skipping {rel_path}: exceeds {MAX_ADVISORY_FILE_BYTES} byte size cap"
                )
                continue
            raw_obj = json.loads(cand.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            warnings.append(f"Failed to read advisory file {rel_path}: {exc}")
            continue
        targets.extend(_parse_advisory_records(raw_obj, source_label=rel_path))
    return targets


def _build_effective_policy(
    repo_root: Path,
    explicit_policy: Mapping[str, Any] | None,
) -> dict[str, Any]:
    repo_cfg_policy = _load_dependency_policy_from_repo_config(repo_root)
    merged: dict[str, Any] = {
        "require_version_pins": False,
        "require_lockfile": False,
        "fail_on_stale": False,
        "fail_on_moderate_advisories": False,
        "fail_on_all_advisories": False,
        "fail_on_advisory_fetch_error": False,
        "include_dev": True,
        "scan_imports": False,
        "banned_packages": {},
        "preferred_replacements": dict(DEFAULT_PREFERRED_REPLACEMENTS),
        "blocked_versions": {},
        "scan_paths": None,
        "ignore_undeclared_imports": [],
    }

    def _merge_layer(layer: Mapping[str, Any]) -> None:
        for k in (
            "require_version_pins",
            "require_lockfile",
            "fail_on_stale",
            "fail_on_moderate_advisories",
            "fail_on_all_advisories",
            "fail_on_advisory_fetch_error",
            "include_dev",
            "scan_imports",
        ):
            if k in layer and layer[k] is not None:
                merged[k] = bool(layer[k])
        if "scan_paths" in layer and layer["scan_paths"] is not None:
            sp = layer["scan_paths"]
            merged["scan_paths"] = [str(x) for x in sp] if isinstance(sp, (list, tuple)) else [str(sp)]
        if "ignore_undeclared_imports" in layer and layer["ignore_undeclared_imports"] is not None:
            ig = layer["ignore_undeclared_imports"]
            merged["ignore_undeclared_imports"] = (
                [str(x) for x in ig] if isinstance(ig, (list, tuple, set)) else [str(ig)]
            )

        raw_banned = layer.get("banned_packages")
        if isinstance(raw_banned, Mapping):
            for pkg, reason in raw_banned.items():
                merged["banned_packages"][normalize_package_name(str(pkg))] = str(
                    reason or "Banned by repository dependency_policy"
                )
        elif isinstance(raw_banned, (list, tuple, set)):
            for pkg in raw_banned:
                merged["banned_packages"][normalize_package_name(str(pkg))] = (
                    "Banned by repository dependency_policy"
                )

        raw_repl = layer.get("preferred_replacements")
        if isinstance(raw_repl, Mapping):
            for old_pkg, repl_val in raw_repl.items():
                old_norm = normalize_package_name(str(old_pkg))
                if isinstance(repl_val, Mapping):
                    merged["preferred_replacements"][old_norm] = {
                        "replacement": str(repl_val.get("replacement") or "").strip(),
                        "reason": str(repl_val.get("reason") or "").strip(),
                    }
                else:
                    rep_s = str(repl_val or "").strip()
                    merged["preferred_replacements"][old_norm] = {
                        "replacement": rep_s,
                        "reason": f"{old_pkg} is deprecated/replaced; prefer {rep_s}.",
                    }

        raw_blocked = layer.get("blocked_versions")
        if isinstance(raw_blocked, Mapping):
            for key_raw, specs_val in raw_blocked.items():
                key_s = str(key_raw).strip()
                if ":" in key_s:
                    eco_part, pkg_part = key_s.split(":", 1)
                    eco_norm = _normalize_ecosystem(eco_part)
                    pkg_norm = _normalize_pkg_for_ecosystem(eco_norm, pkg_part)
                    canon_key = f"{eco_norm}:{pkg_norm}"
                else:
                    pkg_norm = normalize_package_name(key_s)
                    canon_key = pkg_norm
                if isinstance(specs_val, str):
                    spec_list = [specs_val.strip()] if specs_val.strip() else []
                elif isinstance(specs_val, (list, tuple, set)):
                    spec_list = [str(x).strip() for x in specs_val if str(x).strip()]
                else:
                    spec_list = []
                if spec_list:
                    existing_list = merged["blocked_versions"].setdefault(canon_key, [])
                    for sp_item in spec_list:
                        if sp_item not in existing_list:
                            existing_list.append(sp_item)

    if repo_cfg_policy:
        _merge_layer(repo_cfg_policy)
    if explicit_policy:
        _merge_layer(explicit_policy)
    return merged


def check_repo_dependencies(
    repo_root: Path | str,
    *,
    check_installed_python: bool = True,
    policy: Mapping[str, Any] | None = None,
    registry_fetcher: Callable[[str, str], str | None] | None = None,
    advisory_fetcher: Callable[[list[dict[str, str]]], list[dict[str, Any]]] | None = None,
    scan_paths: Sequence[str | Path] | None = None,
    scan_imports: bool | None = None,
    installed_distributions: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Audit repository dependency manifests, lockfiles, pins, policy, advisories, and imports offline-first.

    Args:
        repo_root: Target repository root path.
        check_installed_python: Compare locally installed Python packages against declared
            version constraints via ``importlib.metadata`` (offline).
        policy: Optional ``dependency_policy`` mapping overriding/extending repo config.
        registry_fetcher: Optional ``(ecosystem, package_name) -> latest_version | None``
            callback for opt-in online latest-version checks. ``None`` keeps execution 100% offline.
        advisory_fetcher: Optional ``(packages) -> list[advisory_dict]`` callback for opt-in
            online OSV / security-incident advisory checks. ``None`` keeps execution 100% offline.
        scan_paths: Optional paths to scan for undeclared Python AST imports.
        scan_imports: Explicitly enable or disable Python AST import scanning when ``scan_paths``
            is not given (defaults to policy ``scan_imports``, which is False).
        installed_distributions: Optional mapping of installed Python package versions for
            deterministic offline testing (defaults to ``importlib.metadata.distributions()``).
    """
    root = Path(repo_root).expanduser()
    is_offline = (registry_fetcher is None) and (advisory_fetcher is None)
    if not root.exists() or not root.is_dir():
        return {
            "ok": False,
            "repo_root": str(root),
            "offline": is_offline,
            "manifests": [],
            "lockfiles": [],
            "ecosystems": [],
            "dependencies": [],
            "findings": [
                {
                    "severity": "error",
                    "code": "invalid_repo_root",
                    "kind": "invalid_repo_root",
                    "ecosystem": "eos",
                    "package": None,
                    "message": f"Repository root does not exist or is not a directory: {root}",
                }
            ],
            "summary": {
                "total_dependencies": 0,
                "manifests_count": 0,
                "lockfiles_count": 0,
                "findings_count": 1,
                "errors_count": 1,
                "warnings_count": 0,
                "unpinned_count": 0,
                "banned_count": 0,
                "drift_count": 0,
                "undeclared_imports_count": 0,
                "missing_lockfiles_count": 0,
                "stale_count": 0,
                "advisories_count": 0,
            },
            "policy": {},
            "warnings": [],
        }

    root_res = root.resolve()
    eff_policy = _build_effective_policy(root_res, policy)
    eff_scan_paths = scan_paths if scan_paths is not None else eff_policy.get("scan_paths")
    eff_scan_imports = bool(scan_imports) if scan_imports is not None else bool(eff_policy.get("scan_imports", False))
    include_dev = bool(eff_policy.get("include_dev", True))

    warnings: list[str] = []
    manifests: list[str] = []
    dependencies: list[dict[str, Any]] = []
    local_pkg_names: set[str] = set()
    visited_req_files: dict[Path, bool] = {}
    non_dev_req_manifests: set[str] = set()

    # 1. Discover & parse manifests
    pyproject_path = root_res / "pyproject.toml"
    if pyproject_path.exists() and _is_symlink_free_within(pyproject_path, root_res):
        manifests.append("pyproject.toml")
        pp_deps, pp_local = _parse_pyproject_toml(pyproject_path, repo_root=root_res, warnings=warnings)
        dependencies.extend(pp_deps)
        local_pkg_names.update(pp_local)

    req_candidates: list[Path] = []
    for cand in sorted(root_res.glob("requirements*.txt")):
        if cand.is_file() and _is_symlink_free_within(cand, root_res):
            req_candidates.append(cand)
    req_dir = root_res / "requirements"
    if req_dir.is_dir() and _is_symlink_free_within(req_dir, root_res):
        for cand in sorted(req_dir.glob("*.txt")):
            if cand.is_file() and _is_symlink_free_within(cand, root_res):
                req_candidates.append(cand)

    req_candidates.sort(
        key=lambda p: (
            1 if _is_dev_requirements_file(p) else 0,
            0 if p.name.lower() == "requirements.txt" else 1,
            p.resolve().relative_to(root_res).as_posix(),
        )
    )

    for req_p in req_candidates:
        rel_req = req_p.resolve().relative_to(root_res).as_posix()
        if rel_req not in manifests:
            manifests.append(rel_req)
        is_dev_req = _is_dev_requirements_file(req_p)
        dependencies.extend(
            _parse_requirements_file(
                req_p,
                repo_root=root_res,
                visited=visited_req_files,
                warnings=warnings,
                is_dev=is_dev_req,
                non_dev_manifests=non_dev_req_manifests,
            )
        )

    if non_dev_req_manifests:
        for dep_item in dependencies:
            if dep_item.get("manifest") in non_dev_req_manifests:
                dep_item["is_dev"] = False

    pkg_json_path = root_res / "package.json"
    if pkg_json_path.exists() and _is_symlink_free_within(pkg_json_path, root_res):
        manifests.append("package.json")
        dependencies.extend(_parse_package_json(pkg_json_path, repo_root=root_res, warnings=warnings))

    go_mod_path = root_res / "go.mod"
    if go_mod_path.exists() and _is_symlink_free_within(go_mod_path, root_res):
        manifests.append("go.mod")
        dependencies.extend(_parse_go_mod(go_mod_path, repo_root=root_res, warnings=warnings))

    cargo_path = root_res / "Cargo.toml"
    if cargo_path.exists() and _is_symlink_free_within(cargo_path, root_res):
        manifests.append("Cargo.toml")
        dependencies.extend(_parse_cargo_toml(cargo_path, repo_root=root_res, warnings=warnings))

    if not include_dev:
        dependencies = [d for d in dependencies if not d.get("is_dev")]

    # Detect ecosystems (including manifest presence even if 0 deps listed)
    ecosystems_set: set[str] = {d["ecosystem"] for d in dependencies}
    if "pyproject.toml" in manifests or any(m.endswith(".txt") for m in manifests):
        ecosystems_set.add("python")
    if "package.json" in manifests:
        ecosystems_set.add("node")
    if "go.mod" in manifests:
        ecosystems_set.add("go")
    if "Cargo.toml" in manifests:
        ecosystems_set.add("rust")
    ecosystems = sorted(ecosystems_set)

    # 2. Detect lockfiles
    lockfiles: list[str] = []
    lockfiles_set: set[str] = set()
    for eco_locks in LOCKFILES_BY_ECOSYSTEM.values():
        for lf in eco_locks:
            lf_path = root_res / lf
            if lf_path.is_file() and _is_symlink_free_within(lf_path, root_res):
                if lf not in lockfiles_set:
                    lockfiles.append(lf)
                    lockfiles_set.add(lf)

    findings: list[dict[str, Any]] = []

    if eff_policy["require_lockfile"]:
        for eco in ecosystems:
            expected_locks = LOCKFILES_BY_ECOSYSTEM.get(eco, ())
            if expected_locks and not any(lf in lockfiles_set for lf in expected_locks):
                findings.append(
                    {
                        "severity": "error",
                        "kind": "missing_lockfile",
                        "ecosystem": eco,
                        "package": None,
                        "expected_lockfiles": list(expected_locks),
                        "message": (
                            f"Missing lockfile for {eco} ecosystem "
                            f"(expected one of: {', '.join(expected_locks)})"
                        ),
                    }
                )

    # 3. Pin hygiene + banned / preferred replacements
    banned_map: dict[str, str] = eff_policy["banned_packages"]
    repl_map: dict[str, dict[str, str]] = eff_policy["preferred_replacements"]
    require_pins = bool(eff_policy["require_version_pins"])

    installed_py: dict[str, str] = {}
    if check_installed_python and "python" in ecosystems:
        if installed_distributions is not None:
            installed_py = {
                normalize_package_name(k): str(v).strip()
                for k, v in installed_distributions.items()
                if str(v).strip()
            }
        else:
            installed_py = _get_installed_python_versions()

    declared_python_pkgs: set[str] = set()
    seen_drift: set[tuple[str, str, str]] = set()
    seen_policy_hits: set[tuple[str, str, str]] = set()

    for dep in dependencies:
        eco = dep["ecosystem"]
        pkg = dep["name"]
        norm = dep["normalized_name"]
        spec = dep["spec"]
        manifest = dep["manifest"]
        if eco == "python":
            declared_python_pkgs.add(norm)

        # 3a. Pin hygiene
        if dep.get("is_wildcard"):
            findings.append(
                {
                    "severity": "error",
                    "kind": "unpinned_wildcard",
                    "ecosystem": eco,
                    "package": pkg,
                    "spec": spec,
                    "manifest": manifest,
                    "message": f"{manifest}: {pkg} uses unpinned wildcard/floating version {spec!r}",
                }
            )
        elif require_pins and dep.get("is_bare"):
            findings.append(
                {
                    "severity": "error",
                    "kind": "unpinned_spec",
                    "ecosystem": eco,
                    "package": pkg,
                    "spec": spec,
                    "manifest": manifest,
                    "message": f"{manifest}: {pkg} has bare unversioned spec (require_version_pins=true)",
                }
            )

        # 3b. Banned & preferred replacements
        lookup_keys = [norm, pkg.lower()]
        for lk in lookup_keys:
            if lk in banned_map and (eco, norm, "banned") not in seen_policy_hits:
                seen_policy_hits.add((eco, norm, "banned"))
                repl_info = repl_map.get(lk)
                repl_name = repl_info.get("replacement") if repl_info else None
                findings.append(
                    {
                        "severity": "error",
                        "kind": "banned_package",
                        "ecosystem": eco,
                        "package": pkg,
                        "normalized_name": norm,
                        "replacement": repl_name or None,
                        "manifest": manifest,
                        "message": (
                            f"{manifest}: banned package {pkg!r} — {banned_map[lk]}"
                            + (f" (use {repl_name!r})" if repl_name else "")
                        ),
                    }
                )
            elif lk in repl_map and (eco, norm, "preferred") not in seen_policy_hits:
                seen_policy_hits.add((eco, norm, "preferred"))
                r_info = repl_map[lk]
                repl_name = r_info.get("replacement") or ""
                reason = r_info.get("reason") or f"Prefer {repl_name} over {pkg}"
                findings.append(
                    {
                        "severity": "error",
                        "kind": "banned_package",
                        "ecosystem": eco,
                        "package": pkg,
                        "normalized_name": norm,
                        "replacement": repl_name or None,
                        "manifest": manifest,
                        "message": f"{manifest}: deprecated/disallowed package {pkg!r} — {reason}",
                    }
                )

        # 3c. Installed Python version drift
        if check_installed_python and eco == "python" and spec and not dep.get("is_direct_url"):
            inst_ver = installed_py.get(norm)
            if inst_ver and not version_satisfies_spec(inst_ver, spec):
                drift_key = (norm, spec, inst_ver)
                if drift_key not in seen_drift:
                    seen_drift.add(drift_key)
                    findings.append(
                        {
                            "severity": "error",
                            "kind": "installed_version_drift",
                            "ecosystem": "python",
                            "package": pkg,
                            "normalized_name": norm,
                            "declared_spec": spec,
                            "installed_version": inst_ver,
                            "manifest": manifest,
                            "message": (
                                f"{manifest}: installed {pkg}=={inst_ver} does not satisfy "
                                f"declared constraint {spec!r}"
                            ),
                        }
                    )

    # 4. Undeclared Python import detection (AST scan)
    if eff_scan_imports or eff_scan_paths is not None:
        imports_found, auto_local_mods = _scan_python_imports(
            root_res, scan_paths=eff_scan_paths, warnings=warnings
        )
        stdlib_set = _stdlib_modules()
        ignored_imports = {
            s.strip() for s in (eff_policy.get("ignore_undeclared_imports") or []) if s.strip()
        }
        all_local = auto_local_mods | local_pkg_names
        pkg_dists_map = _get_runtime_packages_distributions() if installed_distributions is None else {}
        seen_undeclared: set[tuple[str, str]] = set()

        for imp in imports_found:
            top = imp["top_level"]
            mod = imp["module"]
            dotted_hint = imp.get("dotted_hint") or mod
            if top in stdlib_set or top in all_local or top in imp["sibling_stems"]:
                continue
            if top in ignored_imports or mod in ignored_imports:
                continue

            candidates = _resolve_import_candidate_packages(imp, pkg_dists_map)
            # Check banned / preferred replacements on imported modules too
            for cand_pkg in candidates:
                if cand_pkg in banned_map and ("python", cand_pkg, "banned") not in seen_policy_hits:
                    seen_policy_hits.add(("python", cand_pkg, "banned"))
                    repl_info = repl_map.get(cand_pkg)
                    repl_name = repl_info.get("replacement") if repl_info else None
                    findings.append(
                        {
                            "severity": "error",
                            "kind": "banned_package",
                            "ecosystem": "python",
                            "package": cand_pkg,
                            "normalized_name": cand_pkg,
                            "replacement": repl_name or None,
                            "file": imp["file"],
                            "lineno": imp["lineno"],
                            "message": (
                                f"{imp['file']}:{imp['lineno']}: imports banned package {cand_pkg!r}"
                                + (f" (use {repl_name!r})" if repl_name else "")
                            ),
                        }
                    )
                elif cand_pkg in repl_map and ("python", cand_pkg, "preferred") not in seen_policy_hits:
                    seen_policy_hits.add(("python", cand_pkg, "preferred"))
                    r_info = repl_map[cand_pkg]
                    repl_name = r_info.get("replacement") or ""
                    findings.append(
                        {
                            "severity": "error",
                            "kind": "banned_package",
                            "ecosystem": "python",
                            "package": cand_pkg,
                            "normalized_name": cand_pkg,
                            "replacement": repl_name or None,
                            "file": imp["file"],
                            "lineno": imp["lineno"],
                            "message": (
                                f"{imp['file']}:{imp['lineno']}: imports deprecated package {cand_pkg!r} "
                                f"— prefer {repl_name!r}"
                            ),
                        }
                    )

            if imp.get("optional"):
                continue

            if any(c in declared_python_pkgs for c in candidates):
                continue

            primary_pkg = candidates[0]
            ukey = (imp["file"], primary_pkg)
            if ukey in seen_undeclared:
                continue
            seen_undeclared.add(ukey)
            findings.append(
                {
                    "severity": "error",
                    "kind": "undeclared_import",
                    "ecosystem": "python",
                    "import_name": dotted_hint if dotted_hint in IMPORT_TO_PACKAGE_MAP else top,
                    "package": primary_pkg,
                    "candidate_packages": list(candidates),
                    "file": imp["file"],
                    "lineno": imp["lineno"],
                    "message": (
                        f"{imp['file']}:{imp['lineno']}: imports {mod!r} "
                        f"(expected package {primary_pkg!r}), not declared in Python manifest"
                    ),
                }
            )

    # 5. Offline blocked_versions + local OSV advisories + opt-in online advisory_fetcher
    blocked_versions_map: dict[str, list[str]] = eff_policy.get("blocked_versions") or {}
    advisory_targets = _load_local_advisory_targets(root_res, warnings)

    if advisory_fetcher is not None:
        query_pkgs: list[dict[str, str]] = []
        seen_query_keys: set[tuple[str, str, str]] = set()
        for dep in dependencies:
            eco = dep["ecosystem"]
            pkg = dep["name"]
            c_vers = _extract_candidate_version_for_dep(dep, installed_py)
            if not c_vers:
                c_vers = [""]
            for cv in c_vers:
                qk = (eco, _normalize_pkg_for_ecosystem(eco, pkg), cv)
                if qk in seen_query_keys:
                    continue
                seen_query_keys.add(qk)
                query_pkgs.append(
                    {
                        "ecosystem": eco,
                        "osv_ecosystem": _to_osv_ecosystem(eco),
                        "name": pkg,
                        "package": pkg,
                        "version": cv,
                    }
                )
        if query_pkgs:
            try:
                fetched_advs = advisory_fetcher(query_pkgs)
                advisory_targets.extend(
                    _parse_advisory_records(fetched_advs, source_label="online_advisory_fetcher")
                )
            except Exception as exc:  # noqa: BLE001
                msg = f"advisory_fetcher failed: {exc}"
                if eff_policy.get("fail_on_advisory_fetch_error"):
                    findings.append(
                        {
                            "severity": "error",
                            "code": "advisory_fetch_error",
                            "kind": "advisory_fetch_error",
                            "ecosystem": "eos",
                            "package": None,
                            "message": msg,
                        }
                    )
                else:
                    warnings.append(msg)

    seen_advisory_hits: set[tuple[str, str, str, str]] = set()
    for dep in dependencies:
        eco = dep["ecosystem"]
        pkg = dep["name"]
        pkg_eco_norm = _normalize_pkg_for_ecosystem(eco, pkg)
        cand_versions = _extract_candidate_version_for_dep(dep, installed_py)

        # 5a. dependency_policy.blocked_versions
        blocked_specs: list[str] = []
        for bkey in (f"{eco}:{pkg_eco_norm}", pkg_eco_norm):
            if bkey in blocked_versions_map:
                blocked_specs.extend(blocked_versions_map[bkey])
        if blocked_specs:
            matched_ver: str | None = None
            for cv in cand_versions:
                if _version_matches_constraint_list(cv, blocked_specs):
                    matched_ver = cv
                    break
            if matched_ver is not None:
                hit_key = (eco, pkg_eco_norm, "BLOCKED-POLICY", matched_ver)
                if hit_key not in seen_advisory_hits:
                    seen_advisory_hits.add(hit_key)
                    repl_info = repl_map.get(pkg_eco_norm)
                    repl_hint = (
                        f" Switch to {repl_info['replacement']!r}."
                        if repl_info and repl_info.get("replacement")
                        else ""
                    )
                    findings.append(
                        {
                            "severity": "error",
                            "code": "vulnerable_or_compromised_dependency",
                            "kind": "vulnerable_or_compromised_dependency",
                            "ecosystem": eco,
                            "package": pkg,
                            "normalized_name": pkg_eco_norm,
                            "version": matched_ver,
                            "blocked_specs": list(blocked_specs),
                            "advisory_id": "BLOCKED-POLICY",
                            "advisory_severity": "critical",
                            "fixed_version": None,
                            "references": [],
                            "source": "dependency_policy.blocked_versions",
                            "manifest": dep["manifest"],
                            "message": (
                                f"{dep['manifest']}: {pkg} ({eco}) version {matched_ver} matches blocked "
                                f"policy {blocked_specs!r}; upgrade outside the blocked range.{repl_hint}"
                            ),
                        }
                    )

        # 5b. Local & online OSV advisory matching
        for adv in advisory_targets:
            if adv["ecosystem"] != eco or adv["normalized_name"] != pkg_eco_norm:
                continue
            matched_ver = None
            for cv in cand_versions:
                if _version_matches_constraint_list(cv, adv["specs"]):
                    matched_ver = cv
                    break
            if matched_ver is None:
                continue
            hit_key = (eco, pkg_eco_norm, adv["id"], matched_ver)
            if hit_key in seen_advisory_hits:
                continue
            seen_advisory_hits.add(hit_key)

            adv_sev = adv["severity"]
            is_blocking = (
                adv_sev in ("critical", "high")
                or adv["id"].upper().startswith(("MAL-", "YANKED-"))
                or bool(eff_policy.get("fail_on_all_advisories"))
                or (adv_sev == "moderate" and bool(eff_policy.get("fail_on_moderate_advisories")))
            )
            fixed_ver = adv.get("fixed_version")
            guidance = (
                f"Upgrade to >= {fixed_ver}."
                if fixed_ver
                else "Remove or replace this compromised/vulnerable dependency immediately."
            )
            summary_txt = adv.get("summary") or "Known security or compromised-package advisory"
            findings.append(
                {
                    "severity": "error" if is_blocking else "warning",
                    "code": "vulnerable_or_compromised_dependency",
                    "kind": "vulnerable_or_compromised_dependency",
                    "ecosystem": eco,
                    "package": pkg,
                    "normalized_name": pkg_eco_norm,
                    "version": matched_ver,
                    "advisory_id": adv["id"],
                    "advisory_severity": adv_sev,
                    "summary": summary_txt,
                    "fixed_version": fixed_ver,
                    "references": list(adv.get("references") or []),
                    "source": adv["source"],
                    "manifest": dep["manifest"],
                    "message": (
                        f"{dep['manifest']}: {pkg}=={matched_ver} ({eco}) affected by "
                        f"{adv['id']} [{adv_sev.upper()}]: {summary_txt} {guidance}"
                    ),
                }
            )

    # 6. Opt-in online latest-version staleness check
    if registry_fetcher is not None:
        checked_remote: set[tuple[str, str]] = set()
        for dep in dependencies:
            eco = dep["ecosystem"]
            pkg = dep["name"]
            norm = dep["normalized_name"]
            rkey = (eco, norm)
            if rkey in checked_remote:
                continue
            checked_remote.add(rkey)
            try:
                latest_raw = registry_fetcher(eco, pkg)
            except Exception as exc:  # noqa: BLE001
                warnings.append(f"registry_fetcher({eco!r}, {pkg!r}) failed: {exc}")
                continue
            if not isinstance(latest_raw, str) or not latest_raw.strip():
                continue
            latest_ver = latest_raw.strip()
            current_ver = ""
            if eco == "python" and norm in installed_py:
                current_ver = installed_py[norm]
            else:
                cur_tup_from_spec = _extract_semver_tuple(dep["spec"])
                if cur_tup_from_spec is not None:
                    current_ver = ".".join(str(x) for x in cur_tup_from_spec)
            if not current_ver:
                continue

            cur_tup = _extract_semver_tuple(current_ver)
            lat_tup = _extract_semver_tuple(latest_ver)
            if cur_tup is None or lat_tup is None:
                continue
            if lat_tup <= cur_tup:
                continue
            if lat_tup[0] > cur_tup[0]:
                staleness = "major"
            elif lat_tup[1] > cur_tup[1]:
                staleness = "minor"
            else:
                staleness = "patch"
            if staleness in ("major", "minor"):
                findings.append(
                    {
                        "severity": "error" if eff_policy["fail_on_stale"] else "warning",
                        "kind": "stale_dependency",
                        "ecosystem": eco,
                        "package": pkg,
                        "normalized_name": norm,
                        "current_version": current_ver,
                        "latest_version": latest_ver,
                        "staleness": staleness,
                        "manifest": dep["manifest"],
                        "message": (
                            f"{dep['manifest']}: {pkg} ({eco}) {staleness} version behind "
                            f"(current {current_ver}, latest {latest_ver})"
                        ),
                    }
                )

    errors_count = sum(1 for f in findings if f.get("severity") == "error")
    warnings_count = sum(1 for f in findings if f.get("severity") == "warning")
    summary = {
        "total_dependencies": len(dependencies),
        "manifests_count": len(manifests),
        "lockfiles_count": len(lockfiles),
        "findings_count": len(findings),
        "errors_count": errors_count,
        "warnings_count": warnings_count,
        "unpinned_count": sum(1 for f in findings if f.get("kind") in ("unpinned_wildcard", "unpinned_spec")),
        "banned_count": sum(1 for f in findings if f.get("kind") == "banned_package"),
        "drift_count": sum(1 for f in findings if f.get("kind") == "installed_version_drift"),
        "undeclared_imports_count": sum(1 for f in findings if f.get("kind") == "undeclared_import"),
        "missing_lockfiles_count": sum(1 for f in findings if f.get("kind") == "missing_lockfile"),
        "stale_count": sum(1 for f in findings if f.get("kind") == "stale_dependency"),
        "advisories_count": sum(
            1 for f in findings if f.get("kind") == "vulnerable_or_compromised_dependency"
        ),
    }

    return {
        "ok": errors_count == 0,
        "repo_root": str(root_res),
        "offline": is_offline,
        "manifests": manifests,
        "lockfiles": lockfiles,
        "ecosystems": ecosystems,
        "dependencies": dependencies,
        "findings": findings,
        "summary": summary,
        "policy": eff_policy,
        "warnings": warnings,
    }


def format_dependency_check_report(report: Mapping[str, Any]) -> str:
    """Render a compact Markdown summary suitable for CLI output and QA/Plan receipts."""
    ok = bool(report.get("ok", False))
    offline = bool(report.get("offline", True))
    summary = report.get("summary") or {}
    manifests = report.get("manifests") or []
    lockfiles = report.get("lockfiles") or []
    findings = report.get("findings") or []
    warnings = report.get("warnings") or []

    status_label = "PASS" if ok else "FAIL"
    mode_label = "offline" if offline else "online-checks"
    lines: list[str] = [
        f"## Dependency Hygiene Check — **{status_label}** ({mode_label})",
        "",
        (
            f"- **Manifests ({len(manifests)}):** "
            + (", ".join(f"`{m}`" for m in manifests) if manifests else "none")
        ),
        (
            f"- **Lockfiles ({len(lockfiles)}):** "
            + (", ".join(f"`{lf}`" for lf in lockfiles) if lockfiles else "none")
        ),
        (
            f"- **Dependencies:** {summary.get('total_dependencies', 0)} · "
            f"**Errors:** {summary.get('errors_count', 0)} · "
            f"**Warnings:** {summary.get('warnings_count', 0)} · "
            f"**Advisories:** {summary.get('advisories_count', 0)}"
        ),
    ]

    if findings:
        lines.append("")
        lines.append("### Findings")
        for f in findings:
            sev = str(f.get("severity") or "error").upper()
            kind = str(f.get("kind") or "issue")
            eco = str(f.get("ecosystem") or "unknown")
            msg = str(f.get("message") or "")
            hints: list[str] = []
            if f.get("replacement"):
                hints.append(f"replacement: `{f['replacement']}`")
            if f.get("fixed_version"):
                hints.append(f"fixed: `{f['fixed_version']}`")
            hint_str = f" ({'; '.join(hints)})" if hints else ""
            lines.append(f"- **[{sev}]** `{eco}` `{kind}`: {msg}{hint_str}")

    if warnings:
        lines.append("")
        lines.append("### Parser / Fetcher Warnings")
        for w in warnings:
            lines.append(f"- {w}")

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "DEFAULT_PREFERRED_REPLACEMENTS",
    "IMPORT_TO_PACKAGE_MAP",
    "LOCKFILES_BY_ECOSYSTEM",
    "MAX_ADVISORY_FILE_BYTES",
    "check_repo_dependencies",
    "format_dependency_check_report",
    "normalize_package_name",
    "version_satisfies_spec",
]
