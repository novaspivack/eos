"""Pure-stdlib YAML safe loader and dumper fallback for EOS.

Used automatically by ``epic.py`` (and installed into ``sys.modules['yaml']`` only
when ``import yaml`` raises ``ModuleNotFoundError``) so core EOS workflows run
cleanly even in sandboxed or minimal Python interpreters without PyYAML.

Supports all EOS YAML constructs: nested mappings, block sequences (including
unindented lists under keys and lists of dicts), inline flow lists/dicts,
single- and double-quoted strings with escapes, unquoted scalars, booleans
(``true``/``false``), ``null``/``~``/empty values, integers, floats, ``#``
comments outside quotes, and block scalars (``|``, ``>`` with chomping).
"""

from __future__ import annotations

import math
import re
from datetime import date, datetime
from typing import Any


class YAMLError(Exception):
    """YAML parse or serialization error compatible with ``yaml.YAMLError``."""


class _ConstructorNamespace:
    ConstructorError = YAMLError


class _BaseResolver:
    DEFAULT_MAPPING_TAG = "tag:yaml.org,2002:map"


class _ResolverNamespace:
    BaseResolver = _BaseResolver


constructor = _ConstructorNamespace()
resolver = _ResolverNamespace()


class SafeLoader:
    """Minimal ``yaml.SafeLoader`` compatibility shim."""

    @classmethod
    def add_constructor(cls, tag: str, func: Any) -> None:  # pragma: no cover - compat shim
        return None


class CSafeLoader(SafeLoader):
    """Minimal ``yaml.CSafeLoader`` compatibility shim."""


class SafeDumper:
    """Minimal ``yaml.SafeDumper`` compatibility shim."""


_INT_RE = re.compile(r"^[+-]?(?:0|[1-9][0-9]*|0[0-9]+)$")
_HEX_RE = re.compile(r"^0x[0-9a-fA-F]+$")
_FLOAT_RE = re.compile(r"^[+-]?(?:\d+\.\d*|\.\d+)(?:[eE][+-]?\d+)?$|^[+-]?\d+[eE][+-]?\d+$")
_BLOCK_SCALAR_RE = re.compile(r"^([|>])(?:([+-])(\d*)|(\d*)([+-]?))$")
_SIMPLE_SAFE_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*$")


def _to_text(stream: Any) -> str:
    if stream is None:
        return ""
    if isinstance(stream, (bytes, bytearray)):
        return bytes(stream).decode("utf-8", errors="replace")
    if isinstance(stream, str):
        return stream
    read_fn = getattr(stream, "read", None)
    if callable(read_fn):
        data = read_fn()
        if isinstance(data, (bytes, bytearray)):
            return bytes(data).decode("utf-8", errors="replace")
        return str(data or "")
    raise YAMLError(f"Unsupported YAML input type: {type(stream).__name__}")


def _strip_comment(line: str) -> str:
    """Remove trailing ``# comment`` outside single/double quotes."""
    in_single = False
    in_double = False
    escaped = False
    n = len(line)
    for i, ch in enumerate(line):
        if in_double:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_double = False
            continue
        if in_single:
            if ch == "'":
                if i + 1 < n and line[i + 1] == "'":
                    # Escaped single quote handled by skipping ahead on next char?
                    # Toggle twice via simple lookahead flag is avoided by checking pairs.
                    pass
                in_single = False
            continue
        if ch == '"':
            in_double = True
        elif ch == "'":
            in_single = True
        elif ch == "#" and (i == 0 or line[i - 1] in (" ", "\t")):
            return line[:i].rstrip()
    return line


def _strip_comment_safe(line: str) -> str:
    """Remove trailing ``# comment`` outside single/double quotes (handling ``''`` escapes)."""
    in_single = False
    in_double = False
    escaped = False
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if in_double:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_double = False
            i += 1
            continue
        if in_single:
            if ch == "'":
                if i + 1 < n and line[i + 1] == "'":
                    i += 2
                    continue
                in_single = False
            i += 1
            continue
        if ch == '"':
            in_double = True
        elif ch == "'":
            in_single = True
        elif ch == "#" and (i == 0 or line[i - 1] in (" ", "\t")):
            return line[:i].rstrip()
        i += 1
    return line


def _unescape_double_quoted(raw: str) -> str:
    """Unescape content inside double quotes (without outer quotes)."""
    out: list[str] = []
    i = 0
    n = len(raw)
    simple_escapes = {
        "\\": "\\",
        '"': '"',
        "/": "/",
        "n": "\n",
        "r": "\r",
        "t": "\t",
        "b": "\b",
        "f": "\f",
        "0": "\0",
        "a": "\a",
        "v": "\v",
        " ": " ",
    }
    while i < n:
        ch = raw[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        i += 1
        if i >= n:
            raise YAMLError("Trailing backslash in double-quoted string")
        esc = raw[i]
        if esc in simple_escapes:
            out.append(simple_escapes[esc])
            i += 1
        elif esc == "x" and i + 2 < n:
            hex_part = raw[i + 1 : i + 3]
            try:
                out.append(chr(int(hex_part, 16)))
                i += 3
            except ValueError as exc:
                raise YAMLError(f"Invalid \\x escape: \\x{hex_part}") from exc
        elif esc == "u" and i + 4 < n:
            hex_part = raw[i + 1 : i + 5]
            try:
                out.append(chr(int(hex_part, 16)))
                i += 5
            except ValueError as exc:
                raise YAMLError(f"Invalid \\u escape: \\u{hex_part}") from exc
        elif esc == "U" and i + 8 < n:
            hex_part = raw[i + 1 : i + 9]
            try:
                out.append(chr(int(hex_part, 16)))
                i += 9
            except ValueError as exc:
                raise YAMLError(f"Invalid \\U escape: \\U{hex_part}") from exc
        elif esc == "\n":
            i += 1
        else:
            out.append(esc)
            i += 1
    return "".join(out)


def _find_quote_end_on_line(text: str, start: int, quote: str) -> int | None:
    """Return closing quote index from ``start`` (opening quote or -1 for continuation), or ``None``."""
    i = start + 1
    n = len(text)
    if quote == "'":
        while i < n:
            if text[i] == "'":
                if i + 1 < n and text[i + 1] == "'":
                    i += 2
                    continue
                return i
            i += 1
        return None
    escaped = False
    while i < n:
        ch = text[i]
        if escaped:
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == '"':
            return i
        i += 1
    return None


def _find_matching_quote_end(text: str, start: int, quote: str) -> int:
    """Return index of closing quote starting from opening quote at ``start``."""
    end = _find_quote_end_on_line(text, start, quote)
    if end is not None:
        return end
    raise YAMLError("Unterminated single-quoted string" if quote == "'" else "Unterminated double-quoted string")


def _ends_with_unescaped_backslash(s: str) -> bool:
    bs = 0
    i = len(s) - 1
    while i >= 0 and s[i] == "\\":
        bs += 1
        i -= 1
    return (bs % 2) == 1


def _strip_trailing_unescaped_ws(s: str, *, is_double: bool) -> str:
    if not s:
        return s
    i = len(s)
    while i > 0 and s[i - 1] in (" ", "\t"):
        i -= 1
    if is_double and 0 < i < len(s) and _ends_with_unescaped_backslash(s[:i]):
        return s[: i + 1]
    return s[:i]


def _append_folded_body(chunks: list[str], body: str, *, is_double: bool) -> bool:
    """Append folded line body (without trailing newline) and return True if line ended with ``\\`` escape."""
    if is_double and _ends_with_unescaped_backslash(body):
        chunks.append(body[:-1])
        return True
    chunks.append(_strip_trailing_unescaped_ws(body, is_double=is_double))
    return False


def _flow_depth_delta(text: str) -> int:
    """Return net bracket/brace depth delta outside quotes."""
    depth = 0
    i = 0
    n = len(text)
    in_single = False
    in_double = False
    escaped = False
    while i < n:
        ch = text[i]
        if in_double:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_double = False
        elif in_single:
            if ch == "'":
                if i + 1 < n and text[i + 1] == "'":
                    i += 2
                    continue
                in_single = False
        else:
            if ch == '"':
                in_double = True
            elif ch == "'":
                in_single = True
            elif ch in ("[", "{"):
                depth += 1
            elif ch in ("]", "}"):
                depth -= 1
        i += 1
    return depth


def _parse_flow_value(text: str, pos: int = 0) -> tuple[Any, int]:
    """Parse one flow-mode value starting at or after ``pos``."""
    n = len(text)
    while pos < n and text[pos] in (" ", "\t", "\n"):
        pos += 1
    if pos >= n:
        return None, pos
    ch = text[pos]
    if ch == "[":
        return _parse_flow_list(text, pos)
    if ch == "{":
        return _parse_flow_dict(text, pos)
    if ch == '"':
        end = _find_matching_quote_end(text, pos, '"')
        return _unescape_double_quoted(text[pos + 1 : end]), end + 1
    if ch == "'":
        end = _find_matching_quote_end(text, pos, "'")
        return text[pos + 1 : end].replace("''", "'"), end + 1
    start = pos
    while pos < n and text[pos] not in (",", "]", "}"):
        pos += 1
    return _parse_unquoted_scalar(text[start:pos].strip()), pos


def _parse_flow_list(text: str, pos: int) -> tuple[list[Any], int]:
    assert text[pos] == "["
    pos += 1
    n = len(text)
    items: list[Any] = []
    while True:
        while pos < n and text[pos] in (" ", "\t", "\n"):
            pos += 1
        if pos >= n:
            raise YAMLError("Unterminated flow sequence '['")
        if text[pos] == "]":
            return items, pos + 1
        val, pos = _parse_flow_value(text, pos)
        items.append(val)
        while pos < n and text[pos] in (" ", "\t", "\n"):
            pos += 1
        if pos >= n:
            raise YAMLError("Unterminated flow sequence '['")
        if text[pos] == ",":
            pos += 1
            continue
        if text[pos] == "]":
            return items, pos + 1
        raise YAMLError(f"Expected ',' or ']' in flow sequence at position {pos}")


def _parse_flow_dict(text: str, pos: int) -> tuple[dict[Any, Any], int]:
    assert text[pos] == "{"
    pos += 1
    n = len(text)
    mapping: dict[Any, Any] = {}
    while True:
        while pos < n and text[pos] in (" ", "\t", "\n"):
            pos += 1
        if pos >= n:
            raise YAMLError("Unterminated flow mapping '{'")
        if text[pos] == "}":
            return mapping, pos + 1
        # Parse key up to ':' outside quotes/nested brackets
        key_start = pos
        if text[pos] in ('"', "'"):
            q = text[pos]
            q_end = _find_matching_quote_end(text, pos, q)
            raw_key = text[pos : q_end + 1]
            key = _parse_scalar(raw_key)
            pos = q_end + 1
            while pos < n and text[pos] in (" ", "\t", "\n"):
                pos += 1
            if pos >= n or text[pos] != ":":
                raise YAMLError(f"Expected ':' after quoted key in flow mapping at position {pos}")
        else:
            while pos < n and text[pos] not in (":", ",", "}"):
                pos += 1
            if pos >= n or text[pos] != ":":
                raise YAMLError(f"Expected ':' in flow mapping near {text[key_start:pos]!r}")
            raw_key = text[key_start:pos].strip()
            key = _parse_scalar(raw_key) if raw_key else ""
        pos += 1  # skip ':'
        while pos < n and text[pos] in (" ", "\t", "\n"):
            pos += 1
        if pos < n and text[pos] in (",", "}"):
            val: Any = None
        else:
            val, pos = _parse_flow_value(text, pos)
        mapping[key] = val
        while pos < n and text[pos] in (" ", "\t", "\n"):
            pos += 1
        if pos >= n:
            raise YAMLError("Unterminated flow mapping '{'")
        if text[pos] == ",":
            pos += 1
            continue
        if text[pos] == "}":
            return mapping, pos + 1
        raise YAMLError(f"Expected ',' or '}}' in flow mapping at position {pos}")


def _parse_unquoted_scalar(token: str) -> Any:
    if token == "" or token in ("null", "Null", "NULL", "~"):
        return None
    if token in ("true", "True", "TRUE"):
        return True
    if token in ("false", "False", "FALSE"):
        return False
    if token in (".inf", "+.inf", ".Inf", "+.Inf", ".INF", "+.INF"):
        return float("inf")
    if token in ("-.inf", "-.Inf", "-.INF"):
        return float("-inf")
    if token in (".nan", ".NaN", ".NAN"):
        return float("nan")
    if _INT_RE.fullmatch(token):
        return int(token, 10)
    if _HEX_RE.fullmatch(token):
        return int(token, 16)
    if _FLOAT_RE.fullmatch(token):
        return float(token)
    return token


def _parse_scalar(token: str) -> Any:
    s = token.strip()
    if not s:
        return None
    if s[0] in ('"', "'"):
        quote = s[0]
        end = _find_matching_quote_end(s, 0, quote)
        after = s[end + 1 :].lstrip(" \t")
        if after and not after.startswith("#"):
            raise YAMLError(f"Unexpected trailing content after {quote}-quoted string: {after!r}")
        inner = s[1:end]
        return _unescape_double_quoted(inner) if quote == '"' else inner.replace("''", "'")
    if s[0] in ("[", "{"):
        val, end = _parse_flow_value(s, 0)
        if not s[end:].strip():
            return val
    return _parse_unquoted_scalar(s)


def _split_key_value(s: str) -> tuple[str, str] | None:
    """Split ``key: value`` respecting quotes and flow nesting."""
    n = len(s)
    i = 0
    in_single = False
    in_double = False
    escaped = False
    flow_depth = 0
    while i < n:
        ch = s[i]
        if in_double:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_double = False
        elif in_single:
            if ch == "'":
                if i + 1 < n and s[i + 1] == "'":
                    i += 2
                    continue
                in_single = False
        else:
            if ch == '"':
                in_double = True
            elif ch == "'":
                in_single = True
            elif ch in ("[", "{"):
                flow_depth += 1
            elif ch in ("]", "}") and flow_depth > 0:
                flow_depth -= 1
            elif ch == ":" and flow_depth == 0:
                if i + 1 == n or s[i + 1] in (" ", "\t"):
                    return s[:i].strip(), s[i + 1 :].strip()
        i += 1
    return None


def _is_dash_item(stripped: str) -> bool:
    return stripped == "-" or stripped.startswith("- ") or stripped.startswith("-\t")


class _Parser:
    """Line-oriented recursive-descent YAML subset parser."""

    def __init__(self, text: str) -> None:
        norm = text.replace("\r\n", "\n").replace("\r", "\n")
        self.raw_lines = norm.split("\n")
        self.n = len(self.raw_lines)
        self.idx = 0
        self._prepare_document_bounds()

    def _prepare_document_bounds(self) -> None:
        # Skip leading blank/comment lines and optional '---'
        while self.idx < self.n:
            clean = _strip_comment_safe(self.raw_lines[self.idx]).strip()
            if not clean:
                self.idx += 1
                continue
            if clean == "---":
                self.idx += 1
                break
            if clean.startswith("--- "):
                # Inline value on document marker line; leave remaining text after '--- '
                self.raw_lines[self.idx] = self.raw_lines[self.idx].split("---", 1)[1]
                break
            break
        # Stop at explicit document end marker '...'
        for j in range(self.idx, self.n):
            raw = self.raw_lines[j]
            if not raw.startswith((" ", "\t")) and _strip_comment_safe(raw).strip() == "...":
                self.n = j
                break

    def _next_content_line(self) -> tuple[int, int, str] | None:
        """Peek next non-empty/non-comment line as ``(idx, indent, clean_stripped)``."""
        j = self.idx
        while j < self.n:
            raw = self.raw_lines[j]
            clean = _strip_comment_safe(raw)
            stripped = clean.lstrip(" ")
            if not stripped:
                j += 1
                continue
            if "\t" in clean[: len(clean) - len(stripped)]:
                raise YAMLError(f"Tabs are not allowed in YAML indentation (line {j + 1})")
            indent = len(clean) - len(stripped)
            return j, indent, stripped.rstrip()
        return None

    def _gather_flow(self, initial: str) -> Any:
        parts = [initial]
        depth = _flow_depth_delta(initial)
        while depth > 0:
            if self.idx >= self.n:
                raise YAMLError("Unterminated multi-line flow collection")
            nxt = _strip_comment_safe(self.raw_lines[self.idx]).strip()
            self.idx += 1
            if not nxt:
                continue
            parts.append(nxt)
            depth += _flow_depth_delta(nxt)
        joined = " ".join(parts)
        val, end = _parse_flow_value(joined, 0)
        if joined[end:].strip():
            raise YAMLError(f"Unexpected trailing content after flow value: {joined[end:].strip()!r}")
        return val

    def _parse_block_scalar(self, header: str, parent_indent: int) -> str:
        m = _BLOCK_SCALAR_RE.fullmatch(header.strip())
        if not m:
            raise YAMLError(f"Invalid block scalar header {header!r}")
        style = m.group(1)
        chomp = (m.group(2) or m.group(5) or "")
        explicit_str = (m.group(3) or m.group(4) or "")
        explicit_indent = int(explicit_str) if explicit_str else None
        if explicit_indent is not None and explicit_indent <= 0:
            raise YAMLError(f"Invalid block scalar indent {header!r}")

        block_indent: int | None = (parent_indent + explicit_indent) if explicit_indent is not None else None
        collected: list[str] = []
        leading_blanks = 0

        while self.idx < self.n:
            raw = self.raw_lines[self.idx]
            if not raw.strip(" "):
                if block_indent is None:
                    leading_blanks += 1
                    self.idx += 1
                    continue
                if len(raw) > block_indent:
                    collected.append(raw[block_indent:])
                else:
                    collected.append("")
                self.idx += 1
                continue
            indent = len(raw) - len(raw.lstrip(" "))
            if block_indent is None:
                if indent <= parent_indent:
                    break
                block_indent = indent
                if leading_blanks:
                    collected.extend([""] * leading_blanks)
                    leading_blanks = 0
            elif indent < block_indent:
                break
            collected.append(raw[block_indent:])
            self.idx += 1

        if block_indent is None:
            if chomp == "+" and leading_blanks:
                return "\n" * leading_blanks
            return ""

        # Trim trailing empty lines while tracking count for chomping
        trailing_blanks = 0
        while collected and collected[-1] == "":
            collected.pop()
            trailing_blanks += 1

        if not collected:
            return ("\n" * trailing_blanks) if chomp == "+" else ""

        if style == "|":
            body = "\n".join(collected)
        else:
            body = _fold_block_lines(collected)

        if chomp == "-":
            return body
        if chomp == "+":
            return body + "\n" * (1 + trailing_blanks)
        return body + "\n"

    def _gather_quoted_scalar(self, val_str: str) -> str:
        quote = val_str[0]
        is_double = quote == '"'
        if _find_quote_end_on_line(val_str, 0, quote) is not None:
            return str(_parse_scalar(val_str))

        trailing_ws = ""
        if self.idx > 0:
            raw_first = self.raw_lines[self.idx - 1]
            trailing_ws = raw_first[len(raw_first.rstrip()) :]
        first_body = val_str[1:] + trailing_ws

        chunks: list[str] = []
        escaped_nl = _append_folded_body(chunks, first_body, is_double=is_double)
        blank_count = 0

        while self.idx < self.n:
            raw_line = self.raw_lines[self.idx]
            self.idx += 1
            if not raw_line.strip(" \t"):
                blank_count += 1
                continue
            end_idx = _find_quote_end_on_line(raw_line, -1, quote)
            sep = ("\n" * blank_count) if blank_count > 0 else ("" if escaped_nl else " ")
            if end_idx is None:
                chunks.append(sep)
                blank_count = 0
                escaped_nl = _append_folded_body(chunks, raw_line.lstrip(" \t"), is_double=is_double)
                continue

            after = raw_line[end_idx + 1 :].lstrip(" \t")
            if after and not after.startswith("#"):
                raise YAMLError(f"Unexpected trailing content after {quote}-quoted string: {after!r}")
            chunks.append(sep)
            chunks.append(raw_line[:end_idx].lstrip(" \t"))
            joined = "".join(chunks)
            return _unescape_double_quoted(joined) if is_double else joined.replace("''", "'")

        raise YAMLError("Unterminated double-quoted string" if is_double else "Unterminated single-quoted string")

    def _gather_plain_scalar(self, val_str: str, parent_indent: int) -> Any:
        chunks = [val_str.strip()]
        blank_count = 0
        j = self.idx
        while j < self.n:
            raw = self.raw_lines[j]
            if not raw.strip(" \t"):
                blank_count += 1
                j += 1
                continue
            no_ws = raw.lstrip(" \t")
            if no_ws.startswith("#"):
                break
            stripped_spaces = raw.lstrip(" ")
            indent = len(raw) - len(stripped_spaces)
            if indent <= parent_indent:
                break
            if stripped_spaces.startswith("\t"):
                raise YAMLError(f"Tabs are not allowed in YAML indentation (line {j + 1})")
            clean = _strip_comment_safe(raw).strip()
            if not clean:
                break
            if _split_key_value(clean) is not None:
                raise YAMLError(f"Mapping values are not allowed in multi-line scalar at line {j + 1}: {clean!r}")
            chunks.append("\n" * blank_count if blank_count > 0 else " ")
            chunks.append(clean)
            blank_count = 0
            j += 1
            self.idx = j
        if len(chunks) == 1:
            return _parse_scalar(val_str)
        return _parse_scalar("".join(chunks))

    def _parse_value_expr(self, val_str: str, parent_indent: int, *, allow_same_indent_seq: bool = False) -> Any:
        if val_str == "":
            nxt = self._next_content_line()
            if nxt is None:
                return None
            _, next_indent, next_stripped = nxt
            if next_indent > parent_indent:
                return self.parse_block(next_indent)
            if allow_same_indent_seq and next_indent == parent_indent and _is_dash_item(next_stripped):
                return self._parse_sequence(next_indent)
            return None
        if _BLOCK_SCALAR_RE.fullmatch(val_str):
            return self._parse_block_scalar(val_str, parent_indent)
        if val_str[0] in ("[", "{"):
            return self._gather_flow(val_str)
        if val_str[0] in ("'", '"'):
            return self._gather_quoted_scalar(val_str)
        return self._gather_plain_scalar(val_str, parent_indent)

    def _parse_sequence(self, base_indent: int) -> list[Any]:
        items: list[Any] = []
        while True:
            nxt = self._next_content_line()
            if nxt is None:
                break
            line_idx, indent, stripped = nxt
            if indent < base_indent or indent > base_indent or not _is_dash_item(stripped):
                break
            self.idx = line_idx + 1
            after_dash = stripped[1:]
            if not after_dash:
                items.append(self._parse_value_expr("", base_indent))
                continue
            lead_spaces = len(after_dash) - len(after_dash.lstrip(" "))
            rest = after_dash.lstrip(" ")
            item_indent = base_indent + 1 + lead_spaces
            if _is_dash_item(rest):
                # Nested inline sequence: `- - item`
                # Push synthetic remainder by parsing inline sequence element
                sub_rest = rest[1:].lstrip(" ")
                sub_items = [self._parse_value_expr(sub_rest, item_indent)]
                nxt_sub = self._next_content_line()
                if nxt_sub is not None and nxt_sub[1] == item_indent and _is_dash_item(nxt_sub[2]):
                    sub_items.extend(self._parse_sequence(item_indent))
                items.append(sub_items)
                continue
            kv = _split_key_value(rest)
            if kv is not None:
                # Inline mapping starting on the `- ` line
                k_raw, v_raw = kv
                key = _parse_scalar(k_raw) if (k_raw.startswith(('"', "'"))) else k_raw
                val = self._parse_value_expr(v_raw, item_indent, allow_same_indent_seq=True)
                mapping: dict[Any, Any] = {key: val}
                nxt_map = self._next_content_line()
                if nxt_map is not None and nxt_map[1] == item_indent and not _is_dash_item(nxt_map[2]):
                    if _split_key_value(nxt_map[2]) is not None:
                        mapping.update(self._parse_mapping(item_indent))
                items.append(mapping)
                continue
            items.append(self._parse_value_expr(rest, base_indent))
        return items

    def _parse_mapping(self, base_indent: int) -> dict[Any, Any]:
        mapping: dict[Any, Any] = {}
        while True:
            nxt = self._next_content_line()
            if nxt is None:
                break
            line_idx, indent, stripped = nxt
            if indent != base_indent or _is_dash_item(stripped):
                break
            kv = _split_key_value(stripped)
            if kv is None:
                raise YAMLError(f"Expected 'key: value' mapping entry at line {line_idx + 1}: {stripped!r}")
            self.idx = line_idx + 1
            k_raw, v_raw = kv
            key = _parse_scalar(k_raw) if (k_raw.startswith(('"', "'"))) else k_raw
            val = self._parse_value_expr(v_raw, base_indent, allow_same_indent_seq=True)
            mapping[key] = val
        return mapping

    def parse_block(self, expected_indent: int | None = None) -> Any:
        nxt = self._next_content_line()
        if nxt is None:
            return None
        line_idx, indent, stripped = nxt
        if expected_indent is not None and indent < expected_indent:
            return None
        if _is_dash_item(stripped):
            return self._parse_sequence(indent)
        if _split_key_value(stripped) is not None:
            return self._parse_mapping(indent)
        self.idx = line_idx + 1
        scalar_parent_indent = (expected_indent - 1) if expected_indent is not None else -1
        return self._parse_value_expr(stripped, scalar_parent_indent)


def _fold_block_lines(lines: list[str]) -> str:
    """Fold ``>`` block scalar lines (blank lines become newlines; indented lines stay verbatim)."""
    out: list[str] = []
    prev_was_folded = False
    for line in lines:
        if line == "":
            if prev_was_folded:
                out.append("\n")
            else:
                out.append("\n")
            prev_was_folded = False
            continue
        is_more_indented = line[0] in (" ", "\t")
        if is_more_indented:
            if out and not out[-1].endswith("\n"):
                out.append("\n")
            out.append(line + "\n")
            prev_was_folded = False
        else:
            if prev_was_folded:
                out.append(" ")
            out.append(line)
            prev_was_folded = True
    res = "".join(out)
    return res.rstrip("\n")


def safe_load(stream: Any) -> Any:
    """Safely parse YAML text/bytes/stream into Python primitives using pure stdlib."""
    text = _to_text(stream)
    if not text.strip():
        return None
    parser = _Parser(text)
    result = parser.parse_block()
    leftover = parser._next_content_line()
    if leftover is not None:
        line_idx, _indent, stripped = leftover
        raise YAMLError(f"Unexpected YAML content at line {line_idx + 1}: {stripped!r}")
    return result


def load(stream: Any, Loader: Any = None) -> Any:  # noqa: N803 - PyYAML API compatibility
    """Compatibility wrapper accepting only ``SafeLoader`` / ``CSafeLoader``."""
    if Loader is not None and not (isinstance(Loader, type) and issubclass(Loader, SafeLoader)):
        raise YAMLError(f"Unsafe YAML Loader {Loader!r} refused by cns_yaml_fallback")
    return safe_load(stream)


def _needs_quotes(s: str) -> bool:
    if s == "":
        return True
    if s[0] in (" ", "\t") or s[-1] in (" ", "\t"):
        return True
    if s[0] in "-?:,[]{}#&*!|>'\"%@`~":
        return True
    if any(ch in s for ch in ("\n", "\r", "\t", "\0")) or any(ord(ch) < 32 for ch in s):
        return True
    if ": " in s or " #" in s or s.endswith(":"):
        return True
    if s.lower() in ("true", "false", "null", "~", "yes", "no", "on", "off", ".inf", "-.inf", "+.inf", ".nan"):
        return True
    if _INT_RE.fullmatch(s) or _HEX_RE.fullmatch(s) or _FLOAT_RE.fullmatch(s):
        return True
    return False


def _dump_scalar_str(s: str, *, allow_unicode: bool = True) -> str:
    if not _needs_quotes(s):
        return s
    escaped: list[str] = ['"']
    for ch in s:
        if ch == "\\":
            escaped.append("\\\\")
        elif ch == '"':
            escaped.append('\\"')
        elif ch == "\n":
            escaped.append("\\n")
        elif ch == "\r":
            escaped.append("\\r")
        elif ch == "\t":
            escaped.append("\\t")
        elif ch == "\b":
            escaped.append("\\b")
        elif ch == "\f":
            escaped.append("\\f")
        elif ord(ch) < 32 or (not allow_unicode and ord(ch) > 127):
            escaped.append(f"\\u{ord(ch):04x}" if ord(ch) <= 0xFFFF else f"\\U{ord(ch):08x}")
        else:
            escaped.append(ch)
    escaped.append('"')
    return "".join(escaped)


def _dump_key(k: Any, *, allow_unicode: bool = True) -> str:
    if isinstance(k, str):
        if _SIMPLE_SAFE_KEY_RE.fullmatch(k) and k.lower() not in ("true", "false", "null", "yes", "no", "on", "off"):
            return k
        return _dump_scalar_str(k, allow_unicode=allow_unicode)
    if isinstance(k, bool):
        return "true" if k else "false"
    if isinstance(k, (int, float)):
        return _dump_node_scalar(k, allow_unicode=allow_unicode)
    if k is None:
        return "null"
    raise YAMLError(f"Unsupported YAML mapping key type: {type(k).__name__}")


def _dump_node_scalar(val: Any, *, allow_unicode: bool = True) -> str:
    if val is None:
        return "null"
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, int):
        return str(val)
    if isinstance(val, float):
        if math.isnan(val):
            return ".nan"
        if math.isinf(val):
            return ".inf" if val > 0 else "-.inf"
        return repr(val)
    if isinstance(val, datetime):
        return _dump_scalar_str(val.strftime("%Y-%m-%d %H:%M:%S"), allow_unicode=allow_unicode)
    if isinstance(val, date):
        return _dump_scalar_str(val.isoformat(), allow_unicode=allow_unicode)
    if isinstance(val, str):
        return _dump_scalar_str(val, allow_unicode=allow_unicode)
    raise YAMLError(f"Unsupported YAML value type: {type(val).__name__}")


def _dump_lines(
    val: Any,
    *,
    indent: int = 0,
    step: int = 2,
    sort_keys: bool = False,
    allow_unicode: bool = True,
) -> list[str]:
    pad = " " * indent
    if isinstance(val, dict):
        if not val:
            return [f"{pad}{{}}"]
        items = sorted(val.items(), key=lambda kv: str(kv[0])) if sort_keys else list(val.items())
        lines: list[str] = []
        for k, v in items:
            k_str = _dump_key(k, allow_unicode=allow_unicode)
            if isinstance(v, dict):
                if not v:
                    lines.append(f"{pad}{k_str}: {{}}")
                else:
                    lines.append(f"{pad}{k_str}:")
                    lines.extend(_dump_lines(v, indent=indent + step, step=step, sort_keys=sort_keys, allow_unicode=allow_unicode))
            elif isinstance(v, (list, tuple)):
                if not v:
                    lines.append(f"{pad}{k_str}: []")
                else:
                    lines.append(f"{pad}{k_str}:")
                    lines.extend(_dump_lines(list(v), indent=indent + step, step=step, sort_keys=sort_keys, allow_unicode=allow_unicode))
            else:
                lines.append(f"{pad}{k_str}: {_dump_node_scalar(v, allow_unicode=allow_unicode)}")
        return lines
    if isinstance(val, (list, tuple)):
        seq = list(val)
        if not seq:
            return [f"{pad}[]"]
        lines = []
        for elem in seq:
            if isinstance(elem, dict):
                if not elem:
                    lines.append(f"{pad}- {{}}")
                else:
                    sub_lines = _dump_lines(elem, indent=indent + step, step=step, sort_keys=sort_keys, allow_unicode=allow_unicode)
                    first = sub_lines[0][indent + step :]
                    lines.append(f"{pad}- {first}")
                    lines.extend(sub_lines[1:])
            elif isinstance(elem, (list, tuple)):
                if not elem:
                    lines.append(f"{pad}- []")
                else:
                    lines.append(f"{pad}-")
                    lines.extend(_dump_lines(list(elem), indent=indent + step, step=step, sort_keys=sort_keys, allow_unicode=allow_unicode))
            else:
                lines.append(f"{pad}- {_dump_node_scalar(elem, allow_unicode=allow_unicode)}")
        return lines
    return [f"{pad}{_dump_node_scalar(val, allow_unicode=allow_unicode)}"]


def safe_dump(
    data: Any,
    stream: Any = None,
    *,
    sort_keys: bool = False,
    allow_unicode: bool = True,
    default_flow_style: bool | None = False,
    indent: int = 2,
    **_kwargs: Any,
) -> Any:
    """Safely serialize Python primitives to YAML using pure stdlib."""
    _ = default_flow_style
    lines = _dump_lines(
        data,
        indent=0,
        step=max(1, int(indent or 2)),
        sort_keys=bool(sort_keys),
        allow_unicode=bool(allow_unicode),
    )
    rendered = "\n".join(lines) + "\n"
    if stream is not None:
        stream.write(rendered)
        return None
    return rendered


def dump(
    data: Any,
    stream: Any = None,
    *,
    Dumper: Any = None,  # noqa: N803 - PyYAML API compatibility
    sort_keys: bool = False,
    allow_unicode: bool = True,
    default_flow_style: bool | None = False,
    indent: int = 2,
    **kwargs: Any,
) -> Any:
    """Compatibility alias for ``safe_dump``."""
    if Dumper is not None and not (isinstance(Dumper, type) and issubclass(Dumper, SafeDumper)):
        raise YAMLError(f"Unsafe YAML Dumper {Dumper!r} refused by cns_yaml_fallback")
    return safe_dump(
        data,
        stream,
        sort_keys=sort_keys,
        allow_unicode=allow_unicode,
        default_flow_style=default_flow_style,
        indent=indent,
        **kwargs,
    )
