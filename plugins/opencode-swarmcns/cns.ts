// SwarmCNS-Plugin-Version: 2.5.1
/**
 * Official zero-dependency SwarmCNS lifecycle hooks plugin for OpenCode.
 *
 * Install globally (`~/.config/opencode/plugins/cns.ts`) or repo-locally
 * (`.opencode/plugins/cns.ts`) via:
 *   python3 scripts/install_plugin.py --target opencode
 *
 * Pure Node/Bun built-ins only (`node:fs`, `node:path`, `node:os`).
 * Zero npm dependencies, zero network access, zero subprocesses.
 *
 * Provides parity with Antigravity & Claude Code SwarmCNS hooks:
 * 1. `tool.execute.before`: mechanical card-guard blocking raw file creation/overwrites
 *    and shell writes targeting `_cns/EPIC.md`, `_cns/work/<ID>.md` (and legacy `_eos/`),
 *    while allowing targeted edits to existing compliant cards, `cns` CLI invocations, and non-card files.
 * 2. `experimental.chat.system.transform` + `session.created`: bounded,
 *    symlink-safe live `.cns-board/` unread directive and open follow-on radar
 *    injection (failing open silently in non-SwarmCNS repositories).
 */

import * as fs from "node:fs";
import * as os from "node:os";
import * as path from "node:path";

export const SWARMCNS_OPENCODE_PLUGIN_VERSION = "2.5.1";

const MAX_BOARD_FILE_BYTES = 512 * 1024;
const MAX_INJECTED_DIRECTIVES = 5;
const MAX_BODY_CHARS = 500;

// File-creation / blind-overwrite tools — unconditionally blocked on protected SwarmCNS cards/epics
// (mirroring cns_card_guard.py parity across Antigravity, Claude Code, Cursor, and OpenCode).
const CREATE_OVERWRITE_TOOLS = new Set<string>([
  "write",
  "write_file",
  "write_to_file",
  "create_file",
  "createfile",
]);

// Targeted edit/patch tools — allowed on existing compliant cards (matching cns_card_guard.py &
// cns-card SKILL.md), while still blocking raw creation/deletion/move of non-existent cards.
const TARGETED_EDIT_TOOLS = new Set<string>([
  "edit",
  "patch",
  "multiedit",
  "replace_file_content",
  "multi_replace_file_content",
  "str_replace",
  "apply_patch",
]);

const SHELL_TOOLS = new Set<string>([
  "bash",
  "shell",
  "run_command",
  "execute_command",
  "terminal",
]);

const PATH_ARG_KEYS = [
  "filePath",
  "file_path",
  "path",
  "Path",
  "target_file",
  "TargetFile",
  "absolute_path",
  "AbsolutePath",
  "filename",
  "file",
] as const;

const COMMAND_ARG_KEYS = ["command", "CommandLine", "cmd", "script"] as const;

const TEMP_OR_TEST_SEGMENTS = new Set<string>([
  "tmp",
  "tests",
  "test",
  "fixtures",
  "pytest",
]);

const CNS_CARD_OR_EPIC_RE = /(?:^|\/)(?:_cns|_eos)\/(?:EPIC\.md|work\/[^/]+\.md)$/i;
const CNS_WORK_DIR_RE = /(?:^|\/)(?:_cns|_eos)\/work\/?$/i;
const SHELL_CNS_TARGET_RE = /(?:_cns|_eos)\/(?:EPIC\.md|work(?:\/[^\s"'`|;&)]*)?)/i;
const SHELL_CNS_CLI_RE =
  /^\s*(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*(?:(?:\/[^\s]*\/)?(?:python3?(?:\.\d+)?\s+)?(?:(?:[^\s]*\/)?(?:epic\.py|cns|scns|swarmcns)))\b/i;

export interface OpenCodePluginContext {
  directory?: string;
  worktree?: string;
  project?: { worktree?: string };
}

export interface ToolBeforeInput {
  tool?: string;
  sessionID?: string;
  callID?: string;
}

export interface ToolBeforeOutput {
  args?: Record<string, unknown>;
}

export interface SystemTransformInput {
  sessionID?: string;
  model?: unknown;
}

export interface SystemTransformOutput {
  system?: string[];
}

export interface SessionEventInput {
  event?: {
    type?: string;
    properties?: Record<string, unknown>;
  };
}

export interface OpenCodePluginHooks {
  "tool.execute.before": (
    input: ToolBeforeInput,
    output: ToolBeforeOutput,
  ) => Promise<void>;
  "experimental.chat.system.transform": (
    input: SystemTransformInput,
    output: SystemTransformOutput,
  ) => Promise<void>;
  event?: (input: SessionEventInput) => Promise<void>;
  "session.created"?: (input: Record<string, unknown>) => Promise<void>;
}

export function normalizePosixPath(rawPath: string, cwd?: string): string {
  let cleaned = String(rawPath || "").trim().replace(/\\/g, "/");
  if (!cleaned) {
    return "";
  }
  if (cwd && !cleaned.startsWith("/") && !/^[A-Za-z]:\//.test(cleaned)) {
    const base = String(cwd).trim().replace(/\\/g, "/").replace(/\/+$/, "");
    if (base) {
      cleaned = `${base}/${cleaned}`;
    }
  }
  const parts: string[] = [];
  for (const seg of cleaned.split("/")) {
    if (!seg || seg === ".") {
      continue;
    }
    if (seg === ".." && parts.length > 0 && parts[parts.length - 1] !== "..") {
      parts.pop();
    } else {
      parts.push(seg);
    }
  }
  const prefix = cleaned.startsWith("/") ? "/" : "";
  return prefix + parts.join("/");
}

export function isTempOrTestPath(normPath: string, cwd?: string): boolean {
  const low = normPath.toLowerCase();
  const tempPrefixes = [
    "/tmp/",
    "/private/tmp/",
    "/var/tmp/",
    "/var/folders/",
    "/private/var/folders/",
  ];
  try {
    const sysTmp = os.tmpdir();
    for (const cand of [sysTmp, fs.realpathSync(sysTmp)]) {
      const normTmp = normalizePosixPath(cand).replace(/\/+$/, "").toLowerCase();
      if (normTmp && normTmp !== "/") {
        tempPrefixes.push(`${normTmp}/`);
      }
    }
  } catch {
    // Best-effort temp dir resolution only.
  }
  if (tempPrefixes.some((pfx) => low.startsWith(pfx))) {
    return true;
  }

  let relLow = "";
  if (cwd) {
    const normCwd = normalizePosixPath(cwd).replace(/\/+$/, "").toLowerCase();
    if (normCwd && (low === normCwd || low.startsWith(`${normCwd}/`))) {
      relLow = low.slice(normCwd.length).replace(/^\/+/, "");
    }
  } else if (!low.startsWith("/") && !/^[a-z]:\//.test(low)) {
    relLow = low;
  }
  if (!relLow) {
    return false;
  }
  const segs = relLow.split("/").filter(Boolean);
  return segs.some(
    (seg) => TEMP_OR_TEST_SEGMENTS.has(seg) || seg.startsWith("pytest") || seg.startsWith("tmp_path"),
  );
}

export function isProtectedCnsCardPath(rawPath: string, cwd?: string): boolean {
  const norm = normalizePosixPath(rawPath, cwd);
  if (!norm) {
    return false;
  }
  if (!CNS_CARD_OR_EPIC_RE.test(norm)) {
    return false;
  }
  if (isTempOrTestPath(norm, cwd)) {
    return false;
  }
  return true;
}

interface PatchTarget {
  filePath: string;
  forcesBlock: boolean;
}

function extractPatchTargets(patchText: string): PatchTarget[] {
  const targets: PatchTarget[] = [];
  for (const line of patchText.split(/\r?\n/)) {
    const trimmed = line.trim();
    const mOp = trimmed.match(/^\*\*\*\s+(Add\s+File|Update\s+File|Delete\s+File|Move\s+to):\s+(.+)$/i);
    if (mOp && mOp[2]) {
      const op = mOp[1].toLowerCase();
      targets.push({
        filePath: mOp[2].trim(),
        forcesBlock: op !== "update file",
      });
      continue;
    }
    const mDiff = trimmed.match(/^(?:\+\+\+\s+(?:b\/)?|---\s+(?:a\/)?)(.+)$/);
    if (mDiff && mDiff[1]) {
      targets.push({ filePath: mDiff[1].trim(), forcesBlock: false });
    }
  }
  return targets;
}

function extractPathsFromArgs(args: Record<string, unknown> | undefined): PatchTarget[] {
  if (!args || typeof args !== "object") {
    return [];
  }
  const paths: PatchTarget[] = [];
  for (const key of PATH_ARG_KEYS) {
    const val = args[key];
    if (typeof val === "string" && val.trim()) {
      paths.push({ filePath: val.trim(), forcesBlock: false });
    }
  }
  if (Array.isArray(args.files)) {
    for (const item of args.files) {
      if (typeof item === "string" && item.trim()) {
        paths.push({ filePath: item.trim(), forcesBlock: false });
      } else if (item && typeof item === "object") {
        paths.push(...extractPathsFromArgs(item as Record<string, unknown>));
      }
    }
  }
  for (const patchKey of ["patch", "patchText", "diff"]) {
    const rawPatch = args[patchKey];
    if (typeof rawPatch === "string" && rawPatch.trim()) {
      paths.push(...extractPatchTargets(rawPatch));
    }
  }
  return paths;
}

function tokenizeShellSegment(seg: string): string[] {
  const tokens: string[] = [];
  const re = /"([^"\\]*(?:\\.[^"\\]*)*)"|'([^']*)'|(\S+)/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(seg)) !== null) {
    const tok = m[1] ?? m[2] ?? m[3] ?? "";
    if (tok) {
      tokens.push(tok);
    }
  }
  return tokens;
}

function isProtectedCardExists(rawPath: string, cwd?: string): boolean {
  try {
    const resolved = path.isAbsolute(rawPath) ? rawPath : path.resolve(cwd || process.cwd(), rawPath);
    const lst = fs.lstatSync(resolved);
    return lst.isFile() && !lst.isSymbolicLink();
  } catch {
    return false;
  }
}

function isProtectedCnsWorkDirPath(rawPath: string, cwd?: string): boolean {
  const norm = normalizePosixPath(rawPath, cwd);
  if (!norm || !CNS_WORK_DIR_RE.test(norm)) {
    return false;
  }
  return !isTempOrTestPath(norm, cwd);
}

export function isShellMutatingProtectedCnsCard(command: string, cwd?: string): boolean {
  const rawCmd = String(command || "").trim();
  if (!rawCmd || !SHELL_CNS_TARGET_RE.test(rawCmd)) {
    return false;
  }

  // Strip benign fd duplications / stderr null redirects (e.g. `2>&1`, `2>/dev/null`) before inspecting write ops.
  const cleaned = rawCmd
    .replace(/(?:^|\s)(?:\d+)?\s*>&\s*\d+(?=\s|$|[;|&])/g, " ")
    .replace(/(?:^|\s)2>\s*\/dev\/null(?=\s|$|[;|&])/g, " ");

  // Split into sub-commands on `;`, `&&`, `||`, newlines, and standalone pipes (preserving `>|` and `&>`).
  const segments = cleaned
    .split(/(?:&&|\|\||[;\r\n]|(?<![>&])\|)+/)
    .map((s) => s.trim())
    .filter(Boolean);

  for (const seg of segments) {
    if (!SHELL_CNS_TARGET_RE.test(seg)) {
      continue;
    }

    // 1. Check explicit output redirections (`>`, `>>`, `>|`, `&>`, `&>>`, `1>`, etc.) with or without leading space.
    const redirRe = /(?:&>>?|\d*>>|\d*>\|?)\s*(?:"([^"]+)"|'([^']+)'|([^\s;|&]+))/g;
    let rm: RegExpExecArray | null;
    while ((rm = redirRe.exec(seg)) !== null) {
      const target = (rm[1] ?? rm[2] ?? rm[3] ?? "").trim();
      if (target && isProtectedCnsCardPath(target, cwd)) {
        return true;
      }
    }

    // Remove output redirections (`> target`) when inspecting the base command & operands.
    const baseSeg = seg.replace(/(?:&>>?|\d*>>|\d*>\|?)\s*(?:"([^"]+)"|'([^']+)'|([^\s;|&]+))/g, " ").trim();
    if (!baseSeg || !SHELL_CNS_TARGET_RE.test(baseSeg)) {
      continue;
    }

    // Allow legitimate SwarmCNS CLI invocations (redirections into cards were already checked above).
    if (SHELL_CNS_CLI_RE.test(baseSeg)) {
      continue;
    }

    const tokens = tokenizeShellSegment(baseSeg);
    let idx = 0;
    while (idx < tokens.length && /^[A-Za-z_][A-Za-z0-9_]*=/.test(tokens[idx])) {
      idx += 1;
    }
    if (idx >= tokens.length) {
      continue;
    }
    const bin = path.basename(tokens[idx]).toLowerCase();
    const rest = tokens.slice(idx + 1);
    const operands = rest.filter((t) => !t.startsWith("-"));

    // 2. `tee` writes to all file operands.
    if (bin === "tee") {
      if (operands.some((op) => isProtectedCnsCardPath(op, cwd))) {
        return true;
      }
      continue;
    }

    // 3. `rm` / `unlink` / `truncate` / `touch` mutates/removes any card operand.
    if (bin === "rm" || bin === "unlink" || bin === "truncate" || bin === "touch") {
      if (operands.some((op) => isProtectedCnsCardPath(op, cwd))) {
        return true;
      }
      continue;
    }

    // 4. `dd of=<card>` writes directly to card/epic.
    if (bin === "dd") {
      for (const t of rest) {
        if (t.startsWith("of=")) {
          const dest = t.slice(3).trim();
          if (dest && isProtectedCnsCardPath(dest, cwd)) {
            return true;
          }
        }
      }
      continue;
    }

    // 5. `sed` / `perl` in-place (`-i` anywhere in flags, e.g. `sed -e ... -i <card>`).
    if (bin === "sed" || bin === "perl") {
      const hasInPlace = rest.some((t) => t === "--in-place" || /^-[A-Za-z]*i/.test(t));
      if (hasInPlace && rest.some((t) => isProtectedCnsCardPath(t, cwd))) {
        return true;
      }
      continue;
    }

    // 6. `cp` / `mv`: block when destination is a protected card or `_cns/work/` dir (or `mv` moves a card away);
    // allow read-only `cp <card> /tmp/backup`.
    if (bin === "cp" || bin === "mv") {
      let targetDirOpt = "";
      const posArgs: string[] = [];
      for (let i = 0; i < rest.length; i += 1) {
        const t = rest[i];
        if (t === "-t" || t === "--target-directory") {
          targetDirOpt = rest[i + 1] || "";
          i += 1;
        } else if (t.startsWith("--target-directory=")) {
          targetDirOpt = t.slice("--target-directory=".length);
        } else if (!t.startsWith("-")) {
          posArgs.push(t);
        }
      }
      if (bin === "mv" && posArgs.some((op) => isProtectedCnsCardPath(op, cwd))) {
        return true;
      }
      if (targetDirOpt && (isProtectedCnsCardPath(targetDirOpt, cwd) || isProtectedCnsWorkDirPath(targetDirOpt, cwd))) {
        return true;
      }
      if (posArgs.length >= 2) {
        const dest = posArgs[posArgs.length - 1];
        if (isProtectedCnsCardPath(dest, cwd) || isProtectedCnsWorkDirPath(dest, cwd)) {
          return true;
        }
      }
      continue;
    }

    // 7. Inline script writers (`python -c` / `node -e`) targeting a protected card with write primitives.
    if (/^python3?(?:\.\d+)?$/.test(bin) || bin === "node") {
      const hasInline = rest.some((t) => t === "-c" || t === "-e");
      const hasWriteOp = /\b(?:open|write|write_text|write_bytes|writeFile|unlink|rename|replace|truncate)\b/i.test(
        baseSeg,
      );
      if (hasInline && hasWriteOp) {
        const cardTokens = baseSeg.match(/[^\s"'`|;&)]*(?:_cns|_eos)\/(?:EPIC\.md|work\/[^\s"'`|;&)]+\.md)/gi) || [];
        if (cardTokens.some((tok) => isProtectedCnsCardPath(tok, cwd))) {
          return true;
        }
      }
    }
  }

  return false;
}

function safeReadUtf8Bounded(filePath: string, maxBytes: number = MAX_BOARD_FILE_BYTES): string | null {
  try {
    const lst = fs.lstatSync(filePath);
    if (lst.isSymbolicLink() || !lst.isFile()) {
      return null;
    }
    if (lst.size > maxBytes) {
      const fd = fs.openSync(filePath, "r");
      try {
        const start = Math.max(0, lst.size - maxBytes);
        const buf = Buffer.alloc(maxBytes);
        const bytesRead = fs.readSync(fd, buf, 0, maxBytes, start);
        return buf.subarray(0, bytesRead).toString("utf8");
      } finally {
        fs.closeSync(fd);
      }
    }
    return fs.readFileSync(filePath, "utf8");
  } catch {
    return null;
  }
}

function safeIsDir(dirPath: string): boolean {
  try {
    const lst = fs.lstatSync(dirPath);
    return !lst.isSymbolicLink() && lst.isDirectory();
  } catch {
    return false;
  }
}

export function resolveGitCommonRoot(startDir: string): string | null {
  let cur: string;
  try {
    cur = path.resolve(startDir);
  } catch {
    return null;
  }
  for (let depth = 0; depth < 32; depth += 1) {
    const dotGit = path.join(cur, ".git");
    try {
      const st = fs.lstatSync(dotGit);
      if (st.isDirectory()) {
        return cur;
      }
      if (st.isFile() && !st.isSymbolicLink()) {
        const raw = fs.readFileSync(dotGit, "utf8");
        for (const line of raw.split(/\r?\n/)) {
          const trimmed = line.trim();
          if (trimmed.toLowerCase().startsWith("gitdir:")) {
            const gitdirRaw = trimmed.slice("gitdir:".length).trim();
            if (!gitdirRaw) {
              break;
            }
            const gitdir = path.resolve(cur, gitdirRaw);
            const commonFile = path.join(gitdir, "commondir");
            try {
              const cst = fs.lstatSync(commonFile);
              if (cst.isFile() && !cst.isSymbolicLink()) {
                const commonRaw = fs.readFileSync(commonFile, "utf8").trim();
                if (commonRaw) {
                  return path.dirname(path.resolve(gitdir, commonRaw));
                }
              }
            } catch {
              // Fall through to worktree parent convention.
            }
            const parentDir = path.dirname(gitdir);
            if (path.basename(parentDir) === "worktrees" && path.basename(path.dirname(parentDir)) === ".git") {
              return path.dirname(path.dirname(parentDir));
            }
            return cur;
          }
        }
        return cur;
      }
    } catch {
      // Keep walking upward.
    }
    const parent = path.dirname(cur);
    if (parent === cur) {
      break;
    }
    cur = parent;
  }
  return null;
}

function findBoardDir(startDir: string): string | null {
  const candidates: string[] = [];
  const seen = new Set<string>();
  const addRoot = (rootPath: string | null) => {
    if (!rootPath) {
      return;
    }
    try {
      const resolved = path.resolve(rootPath);
      if (!seen.has(resolved)) {
        seen.add(resolved);
        candidates.push(resolved);
      }
    } catch {
      // Ignore invalid paths.
    }
  };

  addRoot(startDir);
  addRoot(resolveGitCommonRoot(startDir));

  for (const root of candidates) {
    for (const bname of [".cns-board", ".eos-board"]) {
      const bdir = path.join(root, bname);
      if (safeIsDir(bdir)) {
        return bdir;
      }
    }
  }
  return null;
}

interface BoardMessage {
  id?: string;
  ts?: string;
  from?: string;
  to?: string;
  priority?: string;
  kind?: string;
  message?: string;
  body?: string;
}

function targetsCoordinatorOrEpic(msg: BoardMessage): boolean {
  const rawTo = String(msg.to || "@all").trim() || "@all";
  const tokens = rawTo.split(/[\s,]+/).filter(Boolean);
  for (const tok of tokens) {
    const low = tok.toLowerCase();
    if (low === "coordinator" || low === "@coordinator" || low === "@all" || low === "all" || low === "*") {
      return true;
    }
    if (low.startsWith("epic:") || tok.toUpperCase().startsWith("EPIC_")) {
      return true;
    }
  }
  return false;
}

export function collectCnsLiveDirectivesAndFollowons(startDir: string): string[] {
  const bdir = findBoardDir(startDir);
  if (!bdir) {
    return [];
  }
  const chunks: string[] = [];

  // 1. Read unread board directives addressed to coordinator / @all / epic.
  const msgRaw = safeReadUtf8Bounded(path.join(bdir, "messages.jsonl"));
  if (msgRaw) {
    const messages: BoardMessage[] = [];
    for (const line of msgRaw.split(/\r?\n/)) {
      const s = line.trim();
      if (!s) {
        continue;
      }
      try {
        const parsed = JSON.parse(s) as BoardMessage;
        if (parsed && typeof parsed === "object" && typeof parsed.id === "string" && parsed.id.trim()) {
          messages.push(parsed);
        }
      } catch {
        // Ignore malformed JSONL line.
      }
    }

    let cursorId = "";
    let cursorTs = "";
    const curRaw = safeReadUtf8Bounded(path.join(bdir, "cursors.json"));
    if (curRaw) {
      try {
        const curDoc = JSON.parse(curRaw) as Record<string, unknown>;
        const coordCur = curDoc?.coordinator as Record<string, unknown> | undefined;
        if (coordCur && typeof coordCur === "object") {
          cursorId = String(coordCur.last_read_id || "").trim();
          cursorTs = String(coordCur.last_read_ts || "").trim();
        }
      } catch {
        // Ignore invalid cursor file.
      }
    }

    let cursorIdx = -1;
    if (cursorId) {
      for (let i = 0; i < messages.length; i += 1) {
        if (String(messages[i].id || "").trim() === cursorId) {
          cursorIdx = i;
        }
      }
    }

    const unread: BoardMessage[] = [];
    for (let i = 0; i < messages.length; i += 1) {
      const m = messages[i];
      if (cursorIdx >= 0) {
        if (i <= cursorIdx) {
          continue;
        }
      } else if (cursorTs) {
        const ts = String(m.ts || "");
        const mid = String(m.id || "");
        if (ts < cursorTs || (ts === cursorTs && cursorId && mid <= cursorId)) {
          continue;
        }
      }
      if (!targetsCoordinatorOrEpic(m)) {
        continue;
      }
      unread.push(m);
    }

    if (unread.length > 0) {
      const shown = unread.slice(-MAX_INJECTED_DIRECTIVES);
      const lines = shown.map((m) => {
        const mid = String(m.id || "").trim();
        const sender = String(m.from || "unknown").trim();
        const prio = String(m.priority || "normal").trim();
        const kind = String(m.kind || "note").trim();
        const rawBody = String(m.message ?? m.body ?? "").replace(/\s+/g, " ").trim();
        const body = rawBody.length > MAX_BODY_CHARS ? `${rawBody.slice(0, MAX_BODY_CHARS - 3)}...` : rawBody;
        return `- [${mid}] (${prio}/${kind}) from ${sender}: ${body}`;
      });
      const lastId = String(shown[shown.length - 1].id || "").trim();
      chunks.push(
        `[CNS BOARD DIRECTIVES] ${unread.length} unread (ack via \`cns board ack --agent coordinator --up-to ${lastId}\`):\n${lines.join("\n")}`,
      );
    }
  }

  // 2. Read open follow-ons radar.
  const foRaw = safeReadUtf8Bounded(path.join(bdir, "followons.json"));
  if (foRaw) {
    try {
      const foDoc = JSON.parse(foRaw) as { items?: unknown };
      if (Array.isArray(foDoc?.items)) {
        let openCount = 0;
        let highCount = 0;
        for (const item of foDoc.items) {
          if (!item || typeof item !== "object") {
            continue;
          }
          const rec = item as Record<string, unknown>;
          const status = String(rec.status || "open").trim().toLowerCase();
          if (status !== "open") {
            continue;
          }
          openCount += 1;
          const sev = String(rec.severity || "P2").trim().toUpperCase();
          if (sev === "P0" || sev === "P1" || sev === "HIGH" || sev === "CRITICAL") {
            highCount += 1;
          }
        }
        if (openCount > 0) {
          chunks.push(`[CNS FOLLOW-ONS] open=${openCount} (high=${highCount})`);
        }
      }
    } catch {
      // Ignore malformed followons.json.
    }
  }

  return chunks;
}

export async function SwarmCnsPlugin(ctx?: OpenCodePluginContext): Promise<OpenCodePluginHooks> {
  const workDir = String(ctx?.worktree || ctx?.directory || ctx?.project?.worktree || process.cwd());
  let lastSessionId = "";

  return {
    "session.created": async (input: Record<string, unknown>): Promise<void> => {
      try {
        const sid = input?.sessionID ?? input?.sessionId ?? input?.id;
        if (typeof sid === "string" && sid.trim()) {
          lastSessionId = sid.trim();
        }
      } catch {
        // Observe-only hook: always fail open.
      }
    },

    event: async (input: SessionEventInput): Promise<void> => {
      try {
        if (input?.event?.type === "session.created") {
          const props = input.event.properties;
          const sid = props?.sessionID ?? props?.id;
          if (typeof sid === "string" && sid.trim()) {
            lastSessionId = sid.trim();
          }
        }
      } catch {
        // Observe-only event handler: always fail open.
      }
    },

    "tool.execute.before": async (input: ToolBeforeInput, output: ToolBeforeOutput): Promise<void> => {
      const toolName = String(input?.tool || "").trim().toLowerCase();
      if (!toolName) {
        return;
      }
      const args = output?.args;

      if (CREATE_OVERWRITE_TOOLS.has(toolName)) {
        const targetPaths = extractPathsFromArgs(args);
        for (const { filePath: candidate } of targetPaths) {
          if (isProtectedCnsCardPath(candidate, workDir)) {
            throw new Error(
              `SwarmCNS card-guard blocked raw '${toolName}' creation/overwrite of '${candidate}'. ` +
                "Never hand-write or overwrite _cns/EPIC.md or _cns/work/<ID>.md directly — " +
                "use the SwarmCNS CLI instead: `cns init`, `cns new`, `cns card`, `cns bug`, `cns claim`, `cns verify`, or `cns release`.",
            );
          }
        }
        return;
      }

      if (TARGETED_EDIT_TOOLS.has(toolName)) {
        const targetPaths = extractPathsFromArgs(args);
        for (const { filePath: candidate, forcesBlock } of targetPaths) {
          if (isProtectedCnsCardPath(candidate, workDir) && (forcesBlock || !isProtectedCardExists(candidate, workDir))) {
            throw new Error(
              `SwarmCNS card-guard blocked raw '${toolName}' creation/move/deletion of '${candidate}'. ` +
                "Use the SwarmCNS CLI (`cns init`, `cns new`, `cns card`, `cns bug`, `cns claim`, `cns release`) to create or manage cards; " +
                "targeted edits are only permitted on existing compliant cards.",
            );
          }
        }
        return;
      }

      if (SHELL_TOOLS.has(toolName) && args && typeof args === "object") {
        for (const key of COMMAND_ARG_KEYS) {
          const cmd = args[key];
          if (typeof cmd === "string" && isShellMutatingProtectedCnsCard(cmd, workDir)) {
            throw new Error(
              `SwarmCNS card-guard blocked raw shell write to a SwarmCNS card/epic via '${toolName}'. ` +
                "Use the SwarmCNS CLI (`cns init`, `cns new`, `cns card`, `cns bug`, `cns claim`, `cns release`) instead of raw shell file writes.",
            );
          }
        }
      }
    },

    "experimental.chat.system.transform": async (
      input: SystemTransformInput,
      output: SystemTransformOutput,
    ): Promise<void> => {
      try {
        if (!output || !Array.isArray(output.system)) {
          return;
        }
        const sid = input?.sessionID || lastSessionId;
        const blocks = collectCnsLiveDirectivesAndFollowons(workDir);
        if (blocks.length === 0) {
          return;
        }
        const header = sid ? `[SwarmCNS Live Radar | session=${sid}]` : "[SwarmCNS Live Radar]";
        output.system.push(`${header}\n${blocks.join("\n")}`);
      } catch {
        // Always fail open in non-SwarmCNS workspaces or transient read errors.
      }
    },
  };
}

export default SwarmCnsPlugin;
