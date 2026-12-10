/**
 * Cloudflare Turnstile Web Contact & Support Form Worker -> EOS Quarantined #1 Inbox (v1.9.1)
 *
 * Hardened edge bridge for static contact forms (e.g., epicos.dev/contact):
 *   - Server-side Cloudflare Turnstile verification (`siteverify`) with `ALLOWED_HOSTNAMES`
 *     check and single-use token replay rejection.
 *   - Strict CORS / `ALLOWED_ORIGINS` allowlist and `POST` / `OPTIONS` method guard.
 *   - Per-IP sliding-window rate limiting (Cloudflare KV when bound, or bounded
 *     in-memory isolate fallback).
 *   - Strict `<= 32 KiB` (`32768` bytes) body cap + HTTP request size cap (`<= 64 KiB`).
 *   - HTML/script/tracking-pixel/Markdown-beacon stripping and C0/C1/ANSI/BiDi control
 *     character sanitization.
 *   - HMAC-SHA256 signing (`X-EOS-Signature` / `X-EOS-Signature-256`, `X-EOS-Timestamp`,
 *     `X-EOS-Nonce`) compatible with `framework/eos_intake.py::verify_cloudflare_hmac_envelope`.
 *   - Strict `SAFE_OWNER_REPO_RE` validation on `GITHUB_PRIVATE_REPO` before dispatching
 *     `repository_dispatch` (`event_type: "eos-intake-web"`) into EOS's quarantined
 *     `#1 Inbox` (`channel: "web_turnstile"`, `source_visibility: "private_email"`,
 *     `trust_tier: "untrusted_external"`, `auto_dispatch: false`).
 */

export const DEFAULT_MAX_BODY_BYTES = 32768;
export const DEFAULT_MAX_REQUEST_BYTES = 65536;
export const DEFAULT_REPLAY_WINDOW_SECONDS = 300;
export const DEFAULT_RATE_LIMIT_MAX_REQUESTS = 5;
export const DEFAULT_RATE_LIMIT_WINDOW_SECONDS = 600;
export const DEFAULT_TOKEN_TTL_SECONDS = 600;
export const TURNSTILE_SITEVERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify";
export const SAFE_OWNER_REPO_RE = /^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/;
export const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

export const VALID_CATEGORIES = Object.freeze([
  "Bug Report",
  "Feature Request",
  "Support",
  "Security Disclosure",
  "Partnership",
]);

const VALID_CATEGORY_SET = new Set(VALID_CATEGORIES);
const DEFAULT_RATE_STORE = new Map();
const DEFAULT_USED_TOKENS = new Map();

export function parseCsvList(rawCsv) {
  return String(rawCsv || "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

export function sanitizeControlChars(input, { singleLine = false } = {}) {
  let text = String(input || "");
  // Strip ANSI/OSC/DCS/CSI escape sequences
  text = text.replace(/\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)/g, "");
  text = text.replace(/\x1b[PX^_][^\x1b\x07]*(?:\x07|\x1b\\)/g, "");
  text = text.replace(/\x9b[0-?]*[ -/]*[@-~]/g, "");
  text = text.replace(/\x1b\[[0-?]*[ -/]*[@-~]/g, "");
  text = text.replace(/\x1b(?:[ -/]+[@-~]|[@-Z\\-_]|.)?/g, "");
  // Strip C0/C1 control characters except \t (0x09) and \n (0x0A)
  text = text.replace(/[\x00-\x08\x0b-\x1f\x7f-\x9f]/g, "");
  // Strip Unicode BiDi overrides, directional marks, and invisible tag block
  text = text.replace(/[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]/g, "");
  text = text.replace(/[\u{e0000}-\u{e007f}]/gu, "");
  // Neutralize closing untrusted fence tags
  text = text.replace(/<\s*\/\s*(untrusted_)/gi, "<\\/$1");
  if (singleLine) {
    text = text.replace(/[\r\n\t]+/g, " ").replace(/\s{2,}/g, " ").trim();
  }
  return text;
}

export function stripHtmlAndBeacons(input) {
  let text = String(input || "");
  text = text.replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, " ");
  text = text.replace(/<style\b[^>]*>[\s\S]*?<\/style>/gi, " ");
  text = text.replace(/<(?:iframe|svg|object|embed|noscript)\b[^>]*>[\s\S]*?<\/(?:iframe|svg|object|embed|noscript)>/gi, " ");
  text = text.replace(/<img\b[^>]*>/gi, "");
  text = text.replace(/<\/?(?:p|div|br|li|tr|h[1-6]|blockquote|pre|hr)\b[^>]*>/gi, "\n");
  text = text.replace(/<[^>]+>/g, " ");
  text = text.replace(/!\[[^\]]*\]\([^)]*\)/g, "");
  text = text.replace(/!\[[^\]]*\]\[[^\]]*\]/g, "");
  text = text.replace(/data:[a-zA-Z0-9/+.-]+(?:;[a-zA-Z0-9=._+-]+)*,[^\s)\]>'"`]*/gi, "[removed-data-uri]");
  text = text.replace(/\b(?:javascript|vbscript):[^\s)\]>'"`]*/gi, "[removed-uri]");
  text = sanitizeControlChars(text, { singleLine: false });
  return text.replace(/\n{3,}/g, "\n\n").trim();
}

export function truncateUtf8(text, maxBytes = DEFAULT_MAX_BODY_BYTES) {
  const cap = Math.min(Math.max(1, Number(maxBytes) || DEFAULT_MAX_BODY_BYTES), DEFAULT_MAX_BODY_BYTES);
  const str = String(text || "");
  const enc = new TextEncoder();
  const raw = enc.encode(str);
  if (raw.byteLength <= cap) {
    return { text: str, truncated: false, byteLength: raw.byteLength };
  }
  const suffix = "\n\n[truncated to 32 KiB cap]";
  const suffixBytes = enc.encode(suffix).byteLength;
  const budget = Math.max(0, cap - suffixBytes);
  const dec = new TextDecoder("utf-8", { fatal: false });
  let clipped = dec.decode(raw.subarray(0, budget)).replace(/\uFFFD+$/g, "").trimEnd();
  let candidate = clipped ? clipped + suffix : dec.decode(raw.subarray(0, cap)).replace(/\uFFFD+$/g, "");
  while (enc.encode(candidate).byteLength > cap && clipped.length > 0) {
    clipped = clipped.slice(0, -1).trimEnd();
    candidate = clipped + suffix;
  }
  return {
    text: candidate,
    truncated: true,
    byteLength: enc.encode(candidate).byteLength,
  };
}

export async function sha256Hex(bytes) {
  const buf = typeof bytes === "string" ? new TextEncoder().encode(bytes) : bytes;
  const digest = await crypto.subtle.digest("SHA-256", buf);
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

export function timingSafeEqualHex(aHex, bHex) {
  const a = String(aHex || "").toLowerCase();
  const b = String(bHex || "").toLowerCase();
  if (a.length !== b.length || a.length === 0) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i += 1) {
    diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  }
  return diff === 0;
}

export async function signIntakePayload(payloadString, secret, timestampSec, nonce) {
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(String(secret || "")),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"]
  );
  const message = new TextEncoder().encode(`${timestampSec}.${nonce}.${payloadString}`);
  const sigBuf = await crypto.subtle.sign("HMAC", key, message);
  const sigHex = Array.from(new Uint8Array(sigBuf))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
  return `sha256=${sigHex}`;
}

export async function verifySignature({
  payloadString,
  signatureHeader,
  timestampHeader,
  nonce,
  secret,
  replayWindowSeconds = DEFAULT_REPLAY_WINDOW_SECONDS,
  nowSec = Math.floor(Date.now() / 1000),
}) {
  if (!secret || !nonce || !String(nonce).trim()) return false;
  const ts = Number.parseInt(String(timestampHeader || ""), 10);
  const windowSec = Math.min(
    Math.max(1, Number(replayWindowSeconds) || DEFAULT_REPLAY_WINDOW_SECONDS),
    DEFAULT_REPLAY_WINDOW_SECONDS
  );
  if (!Number.isFinite(ts) || Math.abs(nowSec - ts) > windowSec) {
    return false;
  }
  const match = /^sha256=([0-9a-fA-F]{64})$/.exec(String(signatureHeader || "").trim());
  if (!match) return false;
  const expected = await signIntakePayload(payloadString, secret, ts, String(nonce).trim());
  return timingSafeEqualHex(match[1], expected.slice(7));
}

export function getClientIp(request) {
  const cfIp = request.headers.get("CF-Connecting-IP");
  if (cfIp && cfIp.trim()) return cfIp.trim();
  const xff = request.headers.get("X-Forwarded-For");
  if (xff && xff.trim()) return xff.split(",")[0].trim();
  return "unknown";
}

export async function checkRateLimit(
  clientIp,
  env = {},
  nowMs = Date.now(),
  memoryStore = DEFAULT_RATE_STORE
) {
  const maxRequests = Math.max(
    1,
    Number.parseInt(String(env.RATE_LIMIT_MAX_REQUESTS || DEFAULT_RATE_LIMIT_MAX_REQUESTS), 10) ||
      DEFAULT_RATE_LIMIT_MAX_REQUESTS
  );
  const windowSeconds = Math.max(
    1,
    Number.parseInt(String(env.RATE_LIMIT_WINDOW_SECONDS || DEFAULT_RATE_LIMIT_WINDOW_SECONDS), 10) ||
      DEFAULT_RATE_LIMIT_WINDOW_SECONDS
  );
  const windowMs = windowSeconds * 1000;
  const cutoff = nowMs - windowMs;
  const key = `rl:${clientIp || "unknown"}`;

  if (env.RATE_LIMIT_KV && typeof env.RATE_LIMIT_KV.get === "function") {
    const raw = await env.RATE_LIMIT_KV.get(key);
    let timestamps = [];
    if (raw) {
      try {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed)) {
          timestamps = parsed.filter((t) => typeof t === "number" && t >= cutoff);
        }
      } catch {
        timestamps = [];
      }
    }
    if (timestamps.length >= maxRequests) {
      const oldest = Math.min(...timestamps);
      const retryAfterSeconds = Math.max(1, Math.ceil((oldest + windowMs - nowMs) / 1000));
      return { allowed: false, remaining: 0, limit: maxRequests, retryAfterSeconds };
    }
    timestamps.push(nowMs);
    await env.RATE_LIMIT_KV.put(key, JSON.stringify(timestamps), { expirationTtl: windowSeconds + 60 });
    return {
      allowed: true,
      remaining: Math.max(0, maxRequests - timestamps.length),
      limit: maxRequests,
      retryAfterSeconds: 0,
    };
  }

  // Prune stale IP entries when map grows to keep isolate memory bounded
  if (memoryStore.size > 4096) {
    for (const [k, list] of memoryStore.entries()) {
      const fresh = list.filter((t) => t >= cutoff);
      if (fresh.length === 0) {
        memoryStore.delete(k);
      } else {
        memoryStore.set(k, fresh);
      }
    }
  }

  const existing = (memoryStore.get(key) || []).filter((t) => t >= cutoff);
  if (existing.length >= maxRequests) {
    memoryStore.set(key, existing);
    const oldest = Math.min(...existing);
    const retryAfterSeconds = Math.max(1, Math.ceil((oldest + windowMs - nowMs) / 1000));
    return { allowed: false, remaining: 0, limit: maxRequests, retryAfterSeconds };
  }
  existing.push(nowMs);
  memoryStore.set(key, existing);
  return {
    allowed: true,
    remaining: Math.max(0, maxRequests - existing.length),
    limit: maxRequests,
    retryAfterSeconds: 0,
  };
}

export async function claimTurnstileTokenOnce(
  token,
  env = {},
  nowMs = Date.now(),
  tokenStore = DEFAULT_USED_TOKENS
) {
  const clean = String(token || "").trim();
  if (!clean) return { ok: false, reason: "missing_token" };
  const digest = await sha256Hex(clean);
  const ttlSec = DEFAULT_TOKEN_TTL_SECONDS;
  const expiresAt = nowMs + ttlSec * 1000;

  if (env.TURNSTILE_USED_TOKENS && typeof env.TURNSTILE_USED_TOKENS.get === "function") {
    const existing = await env.TURNSTILE_USED_TOKENS.get(`tok:${digest}`);
    if (existing !== null) {
      return { ok: false, reason: "token_reused" };
    }
    await env.TURNSTILE_USED_TOKENS.put(`tok:${digest}`, "1", { expirationTtl: ttlSec });
    return { ok: true, tokenHash: digest };
  }

  if (tokenStore.size > 4096) {
    for (const [k, exp] of tokenStore.entries()) {
      if (exp <= nowMs) tokenStore.delete(k);
    }
  }
  const prevExp = tokenStore.get(digest);
  if (typeof prevExp === "number" && prevExp > nowMs) {
    return { ok: false, reason: "token_reused" };
  }
  tokenStore.set(digest, expiresAt);
  return { ok: true, tokenHash: digest };
}

export async function verifyTurnstileToken({
  token,
  clientIp,
  secretKey,
  allowedHostnames = "",
  fetchImpl = fetch,
}) {
  const cleanToken = String(token || "").trim();
  if (!cleanToken) {
    return { ok: false, status: 400, reason: "missing_turnstile_token" };
  }
  if (!secretKey || !String(secretKey).trim()) {
    return { ok: false, status: 500, reason: "missing_turnstile_secret" };
  }

  const formBody = new URLSearchParams({
    secret: String(secretKey).trim(),
    response: cleanToken,
  });
  if (clientIp && clientIp !== "unknown") {
    formBody.set("remoteip", clientIp);
  }

  const resp = await fetchImpl(TURNSTILE_SITEVERIFY_URL, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: formBody.toString(),
  });

  if (!resp.ok) {
    return { ok: false, status: 502, reason: `siteverify_http_${resp.status}` };
  }

  const outcome = await resp.json();
  if (!outcome || outcome.success !== true) {
    return {
      ok: false,
      status: 403,
      reason: "turnstile_verification_failed",
      errorCodes: Array.isArray(outcome && outcome["error-codes"]) ? outcome["error-codes"] : [],
    };
  }

  const allowedList = parseCsvList(allowedHostnames).map((h) => h.toLowerCase());
  if (allowedList.length > 0) {
    const respHost = String(outcome.hostname || "").trim().toLowerCase();
    if (!respHost || !allowedList.includes(respHost)) {
      return { ok: false, status: 403, reason: "turnstile_hostname_not_allowed" };
    }
  }

  return {
    ok: true,
    status: 200,
    outcome,
  };
}

export function validateContactFields(rawInput) {
  const data = rawInput && typeof rawInput === "object" ? rawInput : {};
  const category = sanitizeControlChars(data.category, { singleLine: true });
  const name = stripHtmlAndBeacons(sanitizeControlChars(data.name, { singleLine: true })).slice(0, 120).trim();
  const email = sanitizeControlChars(data.email, { singleLine: true }).toLowerCase().slice(0, 200).trim();
  const subject = stripHtmlAndBeacons(sanitizeControlChars(data.subject, { singleLine: true })).slice(0, 200).trim();
  const rawMessage = stripHtmlAndBeacons(data.message);
  const turnstileToken = sanitizeControlChars(
    data["cf-turnstile-response"] || data.turnstile_token || "",
    { singleLine: true }
  );

  if (!VALID_CATEGORY_SET.has(category)) {
    return { ok: false, status: 400, error: "Invalid category." };
  }
  if (!name) {
    return { ok: false, status: 400, error: "Name is required." };
  }
  if (!email || !EMAIL_RE.test(email)) {
    return { ok: false, status: 400, error: "A valid email address is required." };
  }
  if (!subject) {
    return { ok: false, status: 400, error: "Subject is required." };
  }
  if (!rawMessage) {
    return { ok: false, status: 400, error: "Message is required." };
  }
  if (!turnstileToken) {
    return { ok: false, status: 400, error: "Missing Cloudflare Turnstile token." };
  }

  return {
    ok: true,
    fields: {
      category,
      name,
      email,
      subject,
      rawMessage,
      turnstileToken,
    },
  };
}

function buildCorsHeaders(request, env) {
  const allowedOrigins = parseCsvList(env.ALLOWED_ORIGINS);
  const reqOrigin = request.headers.get("Origin");
  const headers = {
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    Vary: "Origin",
  };
  if (allowedOrigins.length > 0) {
    if (reqOrigin && allowedOrigins.includes(reqOrigin)) {
      headers["Access-Control-Allow-Origin"] = reqOrigin;
      headers["Access-Control-Allow-Methods"] = "POST, OPTIONS";
      headers["Access-Control-Allow-Headers"] = "Content-Type, Accept";
      headers["Access-Control-Max-Age"] = "86400";
    }
  } else if (reqOrigin) {
    headers["Access-Control-Allow-Origin"] = reqOrigin;
    headers["Access-Control-Allow-Methods"] = "POST, OPTIONS";
    headers["Access-Control-Allow-Headers"] = "Content-Type, Accept";
  }
  return headers;
}

function jsonResponse(body, status, headers = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers,
  });
}

async function parseSubmittedBody(request, maxRequestBytes) {
  const contentLengthHdr = request.headers.get("Content-Length");
  if (contentLengthHdr !== null) {
    const declared = Number.parseInt(contentLengthHdr, 10);
    if (Number.isFinite(declared) && declared > maxRequestBytes) {
      return { ok: false, status: 413, error: "Request payload exceeds size limit." };
    }
  }

  const rawBuf = await request.arrayBuffer();
  if (rawBuf.byteLength > maxRequestBytes) {
    return { ok: false, status: 413, error: "Request payload exceeds size limit." };
  }

  const rawText = new TextDecoder("utf-8", { fatal: false }).decode(rawBuf);
  const contentType = String(request.headers.get("Content-Type") || "").toLowerCase();

  if (contentType.includes("application/json")) {
    try {
      const parsed = JSON.parse(rawText);
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
        return { ok: false, status: 400, error: "Request body must be a JSON object." };
      }
      return { ok: true, data: parsed };
    } catch {
      return { ok: false, status: 400, error: "Malformed JSON request body." };
    }
  }

  if (contentType.includes("application/x-www-form-urlencoded")) {
    const params = new URLSearchParams(rawText);
    return { ok: true, data: Object.fromEntries(params.entries()) };
  }

  return { ok: false, status: 415, error: "Unsupported Content-Type (expected application/json)." };
}

export async function handleContactRequest(request, env = {}, options = {}) {
  const fetchImpl = options.fetchImpl || fetch;
  const nowMs = typeof options.nowMs === "number" ? options.nowMs : Date.now();
  const rateStore = options.rateStore || DEFAULT_RATE_STORE;
  const tokenStore = options.tokenStore || DEFAULT_USED_TOKENS;

  const corsHeaders = buildCorsHeaders(request, env);
  const allowedOrigins = parseCsvList(env.ALLOWED_ORIGINS);
  const reqOrigin = request.headers.get("Origin");

  if (allowedOrigins.length > 0 && reqOrigin && !allowedOrigins.includes(reqOrigin)) {
    return jsonResponse({ ok: false, error: "Origin not allowed." }, 403, corsHeaders);
  }

  if (request.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: corsHeaders });
  }

  if (request.method !== "POST") {
    return jsonResponse({ ok: false, error: "Method not allowed." }, 405, {
      ...corsHeaders,
      Allow: "POST, OPTIONS",
    });
  }

  const clientIp = getClientIp(request);
  const rl = await checkRateLimit(clientIp, env, nowMs, rateStore);
  if (!rl.allowed) {
    return jsonResponse(
      { ok: false, error: "Too many submissions. Please try again later." },
      429,
      {
        ...corsHeaders,
        "Retry-After": String(rl.retryAfterSeconds),
      }
    );
  }

  const maxRequestBytes = Math.min(
    Math.max(1024, Number.parseInt(String(env.MAX_REQUEST_BYTES || DEFAULT_MAX_REQUEST_BYTES), 10) || DEFAULT_MAX_REQUEST_BYTES),
    DEFAULT_MAX_REQUEST_BYTES
  );
  const parsedBody = await parseSubmittedBody(request, maxRequestBytes);
  if (!parsedBody.ok) {
    return jsonResponse({ ok: false, error: parsedBody.error }, parsedBody.status, corsHeaders);
  }

  const validation = validateContactFields(parsedBody.data);
  if (!validation.ok) {
    return jsonResponse({ ok: false, error: validation.error }, validation.status, corsHeaders);
  }
  const { category, name, email, subject, rawMessage, turnstileToken } = validation.fields;

  const tokenClaim = await claimTurnstileTokenOnce(turnstileToken, env, nowMs, tokenStore);
  if (!tokenClaim.ok) {
    return jsonResponse(
      { ok: false, error: "Turnstile token was already used or invalid." },
      403,
      corsHeaders
    );
  }

  const turnstileRes = await verifyTurnstileToken({
    token: turnstileToken,
    clientIp,
    secretKey: env.TURNSTILE_SECRET_KEY,
    allowedHostnames: env.ALLOWED_HOSTNAMES || "",
    fetchImpl,
  });
  if (!turnstileRes.ok) {
    return jsonResponse(
      { ok: false, error: "Turnstile verification failed." },
      turnstileRes.status,
      corsHeaders
    );
  }

  if (String(env.GITHUB_PRIVATE_REPO_CONFIRMED || "").toLowerCase() !== "true") {
    return jsonResponse(
      { ok: false, error: "Worker misconfigured: GITHUB_PRIVATE_REPO_CONFIRMED must be 'true'." },
      500,
      corsHeaders
    );
  }

  const secret = String(env.EOS_INTAKE_HMAC_SECRET || "").trim();
  const ghToken = String(env.GITHUB_DISPATCH_TOKEN || "").trim();
  const ghRepo = String(env.GITHUB_PRIVATE_REPO || "").trim();
  if (!secret || !ghToken || !ghRepo) {
    return jsonResponse(
      { ok: false, error: "Worker misconfigured: missing dispatch credentials." },
      500,
      corsHeaders
    );
  }
  if (!SAFE_OWNER_REPO_RE.test(ghRepo) || ghRepo.includes("..")) {
    return jsonResponse(
      { ok: false, error: "Worker misconfigured: invalid GITHUB_PRIVATE_REPO." },
      500,
      corsHeaders
    );
  }

  const maxBodyBytes = Math.min(
    Math.max(256, Number.parseInt(String(env.MAX_BODY_BYTES || DEFAULT_MAX_BODY_BYTES), 10) || DEFAULT_MAX_BODY_BYTES),
    DEFAULT_MAX_BODY_BYTES
  );
  const bodyPrefix = `Category: ${category}\nSender: ${name} <${email}>\n\n`;
  const { text: cappedBody, truncated } = truncateUtf8(`${bodyPrefix}${rawMessage}`, maxBodyBytes);

  const timestampSec = Math.floor(nowMs / 1000);
  const nonce = crypto.randomUUID();
  const submissionId = `wt-${timestampSec}-${nonce.slice(0, 12)}`;

  const intakePayload = {
    channel: "web_turnstile",
    source_channel: "web_turnstile",
    source_visibility: "private_email",
    trust_tier: "untrusted_external",
    auto_dispatch: false,
    quarantine: true,
    category,
    sender: `${name} <${email}>`,
    sender_name: name,
    sender_email: email,
    reply_to: email,
    subject: `[${category}] ${subject}`.slice(0, 200),
    message_id: submissionId,
    body: cappedBody,
    truncated,
    turnstile: {
      verified: true,
      hostname: String((turnstileRes.outcome && turnstileRes.outcome.hostname) || ""),
      action: String((turnstileRes.outcome && turnstileRes.outcome.action) || ""),
      challenge_ts: String((turnstileRes.outcome && turnstileRes.outcome.challenge_ts) || ""),
    },
  };

  const payloadString = JSON.stringify(intakePayload);
  const signature = await signIntakePayload(payloadString, secret, timestampSec, nonce);

  const dispatchResp = await fetchImpl(`https://api.github.com/repos/${ghRepo}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${ghToken}`,
      Accept: "application/vnd.github+json",
      "User-Agent": "eos-cloudflare-turnstile-bridge/1.9.1",
      "Content-Type": "application/json",
      "X-EOS-Signature": signature,
      "X-EOS-Signature-256": signature,
      "X-EOS-Timestamp": String(timestampSec),
      "X-EOS-Nonce": nonce,
    },
    body: JSON.stringify({
      event_type: "eos-intake-web",
      client_payload: {
        ...intakePayload,
        hmac_envelope: {
          payload: payloadString,
          signature,
          timestamp: timestampSec,
          nonce,
        },
      },
    }),
  });

  if (!dispatchResp.ok) {
    return jsonResponse(
      { ok: false, error: "Upstream intake delivery failed. Please try again later." },
      502,
      corsHeaders
    );
  }

  return jsonResponse(
    {
      ok: true,
      submission_id: submissionId,
      channel: "web_turnstile",
    },
    200,
    corsHeaders
  );
}

export default {
  async fetch(request, env) {
    return handleContactRequest(request, env);
  },
};
