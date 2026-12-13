"""Optional zero-CDN UI Highlight Deck generator for EOS (EPIC_008_BPL S1-03).

Strictly opt-in for UI epics: builds a single self-contained HTML slide deck with
base64-embedded raster screenshots, keyboard navigation (Left/Right/Home/End/Esc),
click-to-zoom lightbox, filmstrip thumbnails, per-slide caption/card/epic/commit/timestamp
metadata, dark/light theme toggle, and optional ``--history`` multi-epic visual evolution.

Pure Python 3.10+ stdlib only; zero external CDN links; strict XSS & JSON script-breakout escaping.
"""

from __future__ import annotations

import base64
import html
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from _atomic import atomic_write_text

ALLOWED_IMAGE_EXTS: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
}
MAX_IMAGE_BYTES = 15 * 1024 * 1024
_CARD_IN_NAME_RE = re.compile(r"\b((?:S[1-9][0-9]*|BUG|EXP|REL|INC|LN|X|Z)-\d+(?:-[A-Za-z0-9]+)?)\b", re.IGNORECASE)
_EPIC_IN_PATH_RE = re.compile(r"(EPIC_\d+_[A-Z0-9]{3})")


class ShowcaseError(Exception):
    """Raised when a UI Highlight Deck cannot be built safely."""


def _safe_json_for_script(payload: Any) -> str:
    """Serialize JSON safely for embedding inside an HTML ``<script>`` tag."""
    raw = json.dumps(payload, ensure_ascii=False)
    return (
        raw.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _git_short_sha(path: Path, repo_root: Path | None) -> str:
    if repo_root is None:
        return ""
    try:
        rel = path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return ""
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "log", "-n", "1", "--format=%h", "--", rel],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0:
            return proc.stdout.strip()[:12]
    except Exception:
        pass
    return ""


def _file_timestamp_utc(path: Path) -> str:
    try:
        ts = path.stat().st_mtime
        return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except OSError:
        return ""


def _load_sidecar_captions(folder: Path) -> dict[str, dict[str, Any]]:
    for name in ("captions.json", "slides.json"):
        cand = folder / name
        if not cand.is_file() or cand.is_symlink():
            continue
        try:
            data = json.loads(cand.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, dict):
            out: dict[str, dict[str, Any]] = {}
            for k, v in data.items():
                if isinstance(v, str):
                    out[str(k)] = {"caption": v}
                elif isinstance(v, dict):
                    out[str(k)] = dict(v)
            return out
        if isinstance(data, list):
            out = {}
            for row in data:
                if isinstance(row, dict) and row.get("file"):
                    out[str(row["file"])] = dict(row)
            return out
    return {}


def _humanize_stem(stem: str) -> str:
    cleaned = re.sub(r"^\d+[_-]+", "", stem)
    cleaned = re.sub(r"[_-]+", " ", cleaned).strip()
    return cleaned.capitalize() if cleaned else stem


def _encode_image_data_uri(img_path: Path) -> str:
    if img_path.is_symlink():
        raise ShowcaseError(f"Refusing symlinked image file {img_path}")
    mime = ALLOWED_IMAGE_EXTS.get(img_path.suffix.lower())
    if not mime:
        raise ShowcaseError(f"Unsupported image extension {img_path.suffix!r} for {img_path.name}")
    size = img_path.stat().st_size
    if size <= 0 or size > MAX_IMAGE_BYTES:
        raise ShowcaseError(f"Image {img_path.name} size {size} exceeds allowed bounds (1..{MAX_IMAGE_BYTES} bytes)")
    b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _collect_images_from_dir(
    folder: Path,
    *,
    epic_id: str,
    epic_title: str,
    repo_root: Path | None,
) -> list[dict[str, Any]]:
    if not folder.is_dir() or folder.is_symlink():
        return []
    sidecar = _load_sidecar_captions(folder)
    slides: list[dict[str, Any]] = []
    for p in sorted(folder.iterdir()):
        if not p.is_file() or p.is_symlink():
            continue
        if p.suffix.lower() not in ALLOWED_IMAGE_EXTS:
            continue
        meta = sidecar.get(p.name) or sidecar.get(p.stem) or {}
        card_match = _CARD_IN_NAME_RE.search(p.stem)
        card_id = str(meta.get("card_id") or (card_match.group(1).upper() if card_match else "")).strip()
        caption = str(meta.get("caption") or _humanize_stem(p.stem)).strip()
        commit_sha = str(meta.get("commit_sha") or _git_short_sha(p, repo_root)).strip()
        ts = str(meta.get("timestamp") or _file_timestamp_utc(p)).strip()
        slides.append({
            "filename": p.name,
            "caption": caption,
            "card_id": card_id,
            "epic_id": str(meta.get("epic_id") or epic_id).strip(),
            "epic_title": str(meta.get("epic_title") or epic_title).strip(),
            "commit_sha": commit_sha,
            "timestamp": ts,
            "data_uri": _encode_image_data_uri(p),
        })
    return slides


def _discover_epic_slides(
    epic_dir: Path,
    *,
    images_dir: Path | None = None,
    repo_root: Path | None = None,
    epic_title: str = "",
) -> list[dict[str, Any]]:
    resolved_epic = epic_dir.expanduser().resolve()
    m = _EPIC_IN_PATH_RE.search(resolved_epic.name)
    epic_id = m.group(1) if m else resolved_epic.name
    if not epic_title:
        meta_dir = resolved_epic / "_cns" if (resolved_epic / "_cns").is_dir() else resolved_epic / "_eos"
        epic_md = meta_dir / "EPIC.md"
        if epic_md.is_file():
            for ln in epic_md.read_text(encoding="utf-8", errors="replace").splitlines():
                if ln.startswith("title:"):
                    epic_title = ln.split(":", 1)[1].strip().strip("\"'")
                    break
    epic_title = epic_title or epic_id

    candidate_dirs: list[Path] = []
    if images_dir is not None:
        cand = images_dir.expanduser().resolve()
        if not cand.is_dir():
            raise ShowcaseError(f"Images directory not found: {cand}")
        candidate_dirs.append(cand)
    else:
        for sub in ("screenshots", "showcase", "ui", "evidence"):
            d = resolved_epic / sub
            if d.is_dir() and not d.is_symlink():
                candidate_dirs.append(d)

    slides: list[dict[str, Any]] = []
    seen_files: set[str] = set()
    for folder in candidate_dirs:
        for s in _collect_images_from_dir(
            folder,
            epic_id=epic_id,
            epic_title=epic_title,
            repo_root=repo_root,
        ):
            key = f"{folder.resolve()}/{s['filename']}"
            if key not in seen_files:
                seen_files.add(key)
                slides.append(s)
    return slides


def _discover_repo_epics_chronological(repo_root: Path) -> list[Path]:
    epics: list[Path] = []
    skip = {".git", ".cns-site", ".cns-board", ".cns-chat", ".cns-local", ".eos-site", ".eos-board", ".eos-chat", ".eos-local", "node_modules", "__pycache__", ".venv"}
    for dirpath, dirnames, _ in os.walk(repo_root, followlinks=False):
        cur = Path(dirpath)
        dirnames[:] = [d for d in sorted(dirnames) if d not in skip]
        if any((cur / m / "EPIC.md").is_file() for m in ("_cns", "_eos")):
            epics.append(cur)
            dirnames[:] = [d for d in dirnames if d not in ("_cns", "_eos")]
    return sorted(epics, key=lambda p: p.name)


def render_showcase_html(
    *,
    title: str,
    subtitle: str,
    slides: list[dict[str, Any]],
    history_mode: bool = False,
) -> str:
    """Render a self-contained, zero-CDN HTML UI Highlight Deck."""
    safe_title = html.escape(title, quote=True)
    safe_subtitle = html.escape(subtitle, quote=True)
    payload_json = _safe_json_for_script({
        "title": title,
        "subtitle": subtitle,
        "history_mode": history_mode,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "slides": slides,
    })

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>{safe_title}</title>
<style>
:root {{
  --bg: #0b0f17;
  --panel: #131a27;
  --panel-2: #1a2335;
  --border: #26324a;
  --text: #e6edf7;
  --muted: #93a4be;
  --accent: #38bdf8;
  --accent-soft: rgba(56, 189, 248, 0.16);
}}
html[data-theme="light"] {{
  --bg: #f4f7fb;
  --panel: #ffffff;
  --panel-2: #eef3f9;
  --border: #d5dfec;
  --text: #0f172a;
  --muted: #52627a;
  --accent: #0284c7;
  --accent-soft: rgba(2, 132, 199, 0.12);
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  background: var(--bg);
  color: var(--text);
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}}
header {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 24px;
  background: var(--panel);
  border-bottom: 1px solid var(--border);
}}
.brand h1 {{ margin: 0; font-size: 18px; font-weight: 700; }}
.brand p {{ margin: 2px 0 0; font-size: 12px; color: var(--muted); }}
.controls {{ display: flex; align-items: center; gap: 10px; }}
button {{
  background: var(--panel-2);
  color: var(--text);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 7px 12px;
  font-size: 13px;
  cursor: pointer;
}}
button:hover {{ border-color: var(--accent); }}
button.active {{ background: var(--accent-soft); border-color: var(--accent); color: var(--accent); }}
.epic-filter {{
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 10px 24px;
  background: var(--panel);
  border-bottom: 1px solid var(--border);
}}
.epic-filter.hidden {{ display: none; }}
main {{
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 20px 24px 12px;
  gap: 14px;
}}
.stage {{
  width: 100%;
  max-width: 1280px;
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 14px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}}
.frame {{
  background: var(--panel-2);
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 460px;
  max-height: 66vh;
  cursor: zoom-in;
  padding: 12px;
}}
.frame img {{
  max-width: 100%;
  max-height: 63vh;
  border-radius: 8px;
  object-fit: contain;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.35);
}}
.meta-bar {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 18px;
  border-top: 1px solid var(--border);
}}
.caption {{ font-size: 15px; font-weight: 600; }}
.badges {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
.badge {{
  font-size: 12px;
  padding: 3px 9px;
  border-radius: 999px;
  background: var(--panel-2);
  border: 1px solid var(--border);
  color: var(--muted);
}}
.badge.accent {{ color: var(--accent); border-color: var(--accent); background: var(--accent-soft); }}
.filmstrip {{
  width: 100%;
  max-width: 1280px;
  display: flex;
  gap: 10px;
  overflow-x: auto;
  padding: 6px 2px 14px;
}}
.thumb {{
  flex: 0 0 148px;
  background: var(--panel);
  border: 2px solid var(--border);
  border-radius: 10px;
  overflow: hidden;
  cursor: pointer;
  padding: 0;
  text-align: left;
}}
.thumb.active {{ border-color: var(--accent); }}
.thumb img {{ width: 100%; height: 84px; object-fit: cover; display: block; }}
.thumb .tcap {{
  padding: 5px 8px;
  font-size: 11px;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}}
.empty {{ padding: 48px; text-align: center; color: var(--muted); }}
.lightbox {{
  position: fixed;
  inset: 0;
  background: rgba(5, 8, 15, 0.92);
  display: none;
  align-items: center;
  justify-content: center;
  flex-direction: column;
  gap: 12px;
  padding: 24px;
  z-index: 999;
}}
.lightbox.open {{ display: flex; }}
.lightbox img {{ max-width: 96vw; max-height: 86vh; border-radius: 8px; cursor: zoom-out; }}
.lightbox .lb-cap {{ color: #e6edf7; font-size: 14px; }}
</style>
</head>
<body>
<header>
  <div class="brand">
    <h1>{safe_title}</h1>
    <p>{safe_subtitle}</p>
  </div>
  <div class="controls">
    <button id="btnPrev" type="button" aria-label="Previous slide">&larr; Prev</button>
    <span id="counter" class="badge">0 / 0</span>
    <button id="btnNext" type="button" aria-label="Next slide">Next &rarr;</button>
    <button id="btnTheme" type="button">Light / Dark</button>
  </div>
</header>
<div id="epicFilter" class="epic-filter hidden"></div>
<main>
  <section class="stage">
    <div id="frame" class="frame" title="Click to zoom"></div>
    <div class="meta-bar">
      <div id="caption" class="caption"></div>
      <div id="badges" class="badges"></div>
    </div>
  </section>
  <nav id="filmstrip" class="filmstrip" aria-label="Slide thumbnails"></nav>
</main>
<div id="lightbox" class="lightbox" role="dialog" aria-modal="true" aria-label="Zoomed slide">
  <img id="lbImg" alt="">
  <div id="lbCap" class="lb-cap"></div>
</div>
<script>
const DECK = {payload_json};
function esc(v) {{
  return String(v == null ? "" : v)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}}
let activeEpic = "ALL";
let idx = 0;
function filteredSlides() {{
  if (activeEpic === "ALL") return DECK.slides || [];
  return (DECK.slides || []).filter((s) => s.epic_id === activeEpic);
}}
function applyTheme(t) {{
  document.documentElement.setAttribute("data-theme", t);
  try {{ localStorage.setItem("cns_showcase_theme", t); }} catch (_) {{}}
}}
try {{
  const saved = localStorage.getItem("cns_showcase_theme");
  if (saved === "light" || saved === "dark") applyTheme(saved);
}} catch (_) {{}}

function renderEpicFilter() {{
  const bar = document.getElementById("epicFilter");
  const epics = [];
  const seen = new Set();
  for (const s of (DECK.slides || [])) {{
    if (s.epic_id && !seen.has(s.epic_id)) {{
      seen.add(s.epic_id);
      epics.push(s.epic_id);
    }}
  }}
  if (!DECK.history_mode && epics.length <= 1) {{
    bar.classList.add("hidden");
    return;
  }}
  bar.classList.remove("hidden");
  bar.textContent = "";
  const allBtn = document.createElement("button");
  allBtn.type = "button";
  allBtn.textContent = "All Epics (" + (DECK.slides || []).length + ")";
  if (activeEpic === "ALL") allBtn.classList.add("active");
  allBtn.onclick = () => {{ activeEpic = "ALL"; idx = 0; render(); }};
  bar.appendChild(allBtn);
  for (const ep of epics) {{
    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = ep;
    if (activeEpic === ep) btn.classList.add("active");
    btn.onclick = () => {{ activeEpic = ep; idx = 0; render(); }};
    bar.appendChild(btn);
  }}
}}

function render() {{
  renderEpicFilter();
  const slides = filteredSlides();
  const frame = document.getElementById("frame");
  const cap = document.getElementById("caption");
  const badges = document.getElementById("badges");
  const counter = document.getElementById("counter");
  const strip = document.getElementById("filmstrip");
  frame.textContent = "";
  badges.textContent = "";
  strip.textContent = "";
  if (!slides.length) {{
    const empty = document.createElement("div");
    empty.className = "empty";
    empty.textContent = "No UI screenshots matched for this Highlight Deck.";
    frame.appendChild(empty);
    cap.textContent = "";
    counter.textContent = "0 / 0";
    return;
  }}
  if (idx < 0) idx = 0;
  if (idx >= slides.length) idx = slides.length - 1;
  const cur = slides[idx];
  const img = document.createElement("img");
  img.src = cur.data_uri;
  img.alt = cur.caption || cur.filename || "Slide";
  frame.appendChild(img);
  frame.onclick = () => openLightbox(cur);
  cap.textContent = cur.caption || cur.filename || "";
  counter.textContent = (idx + 1) + " / " + slides.length;
  const addBadge = (text, accent) => {{
    if (!text) return;
    const b = document.createElement("span");
    b.className = accent ? "badge accent" : "badge";
    b.textContent = text;
    badges.appendChild(b);
  }};
  addBadge(cur.epic_id, true);
  addBadge(cur.card_id, true);
  if (cur.commit_sha) addBadge("commit " + cur.commit_sha, false);
  addBadge(cur.timestamp, false);

  slides.forEach((s, i) => {{
    const t = document.createElement("button");
    t.type = "button";
    t.className = i === idx ? "thumb active" : "thumb";
    const ti = document.createElement("img");
    ti.src = s.data_uri;
    ti.alt = s.caption || s.filename || ("Slide " + (i + 1));
    const tc = document.createElement("div");
    tc.className = "tcap";
    tc.textContent = (s.card_id ? s.card_id + " · " : "") + (s.caption || s.filename);
    t.appendChild(ti);
    t.appendChild(tc);
    t.onclick = () => {{ idx = i; render(); }};
    strip.appendChild(t);
  }});
}}

function openLightbox(slide) {{
  const lb = document.getElementById("lightbox");
  const img = document.getElementById("lbImg");
  const lbCap = document.getElementById("lbCap");
  img.src = slide.data_uri;
  img.alt = slide.caption || slide.filename || "";
  lbCap.textContent = [slide.epic_id, slide.card_id, slide.caption].filter(Boolean).join(" · ");
  lb.classList.add("open");
}}
function closeLightbox() {{
  document.getElementById("lightbox").classList.remove("open");
}}
document.getElementById("lightbox").onclick = closeLightbox;
document.getElementById("btnPrev").onclick = () => {{ const n = filteredSlides().length; if (n) {{ idx = (idx - 1 + n) % n; render(); }} }};
document.getElementById("btnNext").onclick = () => {{ const n = filteredSlides().length; if (n) {{ idx = (idx + 1) % n; render(); }} }};
document.getElementById("btnTheme").onclick = () => {{
  const cur = document.documentElement.getAttribute("data-theme") || "dark";
  applyTheme(cur === "dark" ? "light" : "dark");
}};
document.addEventListener("keydown", (e) => {{
  const n = filteredSlides().length;
  if (e.key === "Escape") closeLightbox();
  else if (e.key === "ArrowLeft" && n) {{ idx = (idx - 1 + n) % n; render(); }}
  else if (e.key === "ArrowRight" && n) {{ idx = (idx + 1) % n; render(); }}
  else if (e.key === "Home" && n) {{ idx = 0; render(); }}
  else if (e.key === "End" && n) {{ idx = n - 1; render(); }}
  else if (e.key === "t" || e.key === "T") {{
    const cur = document.documentElement.getAttribute("data-theme") || "dark";
    applyTheme(cur === "dark" ? "light" : "dark");
  }}
}});
render();
</script>
</body>
</html>
"""


def build_showcase_deck(
    *,
    epic_dir: Path | str | None = None,
    repo_root: Path | str | None = None,
    images_dir: Path | str | None = None,
    out_path: Path | str | None = None,
    title: str | None = None,
    history: bool = False,
) -> dict[str, Any]:
    """Build a zero-CDN UI Highlight Deck HTML file for a single epic or multi-epic ``--history``."""
    resolved_repo = Path(repo_root).expanduser().resolve() if repo_root is not None else None
    slides: list[dict[str, Any]] = []
    if history:
        if resolved_repo is None:
            if epic_dir is not None:
                resolved_repo = Path(epic_dir).expanduser().resolve().parent
            else:
                raise ShowcaseError("--history requires --repo or --epic")
        epics = _discover_repo_epics_chronological(resolved_repo)
        for ep in epics:
            slides.extend(_discover_epic_slides(ep, repo_root=resolved_repo))
        if images_dir is not None:
            slides.extend(
                _collect_images_from_dir(
                    Path(images_dir).expanduser().resolve(),
                    epic_id=resolved_repo.name,
                    epic_title=resolved_repo.name,
                    repo_root=resolved_repo,
                )
            )
        deck_title = title or f"{resolved_repo.name} — UI Evolution Highlight Deck"
        deck_sub = f"Chronological multi-epic UI history ({len(slides)} slides)"
        site_dir = resolved_repo / ".eos-site" if (resolved_repo / ".eos-site").exists() and not (resolved_repo / ".cns-site").exists() else resolved_repo / ".cns-site"
        default_out = site_dir / "showcase-history.html"
    else:
        if epic_dir is None:
            raise ShowcaseError("Provide --epic <EPIC_DIR> (or pass --history --repo <REPO_ROOT>)")
        ep_path = Path(epic_dir).expanduser().resolve()
        slides = _discover_epic_slides(
            ep_path,
            images_dir=Path(images_dir) if images_dir is not None else None,
            repo_root=resolved_repo,
        )
        m = _EPIC_IN_PATH_RE.search(ep_path.name)
        ep_label = m.group(1) if m else ep_path.name
        deck_title = title or f"{ep_label} — UI Highlight Deck"
        deck_sub = f"Verified UI screenshots ({len(slides)} slides)"
        base_dir = resolved_repo or ep_path
        site_dir = base_dir / ".eos-site" if (base_dir / ".eos-site").exists() and not (base_dir / ".cns-site").exists() else base_dir / ".cns-site"
        default_out = site_dir / f"showcase-{ep_label}.html"

    target_out = Path(out_path).expanduser().resolve() if out_path is not None else default_out
    target_out.parent.mkdir(parents=True, exist_ok=True)
    html_doc = render_showcase_html(
        title=deck_title,
        subtitle=deck_sub,
        slides=slides,
        history_mode=history,
    )
    atomic_write_text(target_out, html_doc, encoding="utf-8")
    return {
        "ok": True,
        "out": str(target_out),
        "slide_count": len(slides),
        "history": history,
        "title": deck_title,
        "epics": sorted({s["epic_id"] for s in slides if s.get("epic_id")}),
    }
