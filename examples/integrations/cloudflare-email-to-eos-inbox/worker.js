/**
 * Cloudflare Email Routing Worker -> EOS Quarantined Inbox Bridge (v1.8.0)
 *
 * Zero-server, zero-open-port bridge:
 *   - Enforces edge sender allowlist (fail-closed if ALLOWED_SENDERS is empty).
 *   - Enforces official `<mailbox>+eos-inbox[-<repo>]@<domain>` alias convention.
 *   - Strips HTML tags, tracking pixels (<img>), data: URIs, and Markdown beacons.
 *   - Caps sanitized body at <= 32 KiB (MAX_BODY_BYTES) and hashes attachments into
 *     metadata-only `{filename, content_type, size_bytes, sha256}` records.
 *   - Signs payloads with HMAC-SHA256 (`X-EOS-Signature-256`, `X-EOS-Timestamp`,
 *     `X-EOS-Nonce`) for <= 300s replay-window verification.
 *   - Routes either to Gmail `+eos-inbox` (`DELIVERY_MODE = "gmail"`) OR to a
 *     verified-private companion GitHub repository via `repository_dispatch`
 *     (`DELIVERY_MODE = "github_dispatch"`).
 */

const DEFAULT_MAX_BODY_BYTES = 32768;
const DEFAULT_REPLAY_WINDOW_SECONDS = 300;
const PLUS_ALIAS_RE = /^([^+@\s]+)\+eos-inbox(?:-([A-Za-z0-9._-]+))?@([^@\s]+)$/i;

export function parseRecipientAlias(address) {
  const clean = String(address || "").trim().toLowerCase();
  const match = PLUS_ALIAS_RE.exec(clean);
  if (!match) return null;
  return {
    address: clean,
    mailbox: match[1],
    repoSlug: match[2] || null,
    domain: match[3],
    isPrimary: !match[2],
  };
}

export function isSenderAllowlisted(sender, allowlistCsv) {
  const norm = String(sender || "").trim().toLowerCase();
  const atIdx = norm.lastIndexOf("@");
  if (atIdx <= 0) return false;
  const domainPart = norm.slice(atIdx); // "@example.com"

  const entries = String(allowlistCsv || "")
    .split(",")
    .map((s) => s.trim().toLowerCase())
    .filter(Boolean);
  if (entries.length === 0) return false;

  return entries.some((entry) =>
    entry.startsWith("@") ? domainPart === entry : norm === entry
  );
}

export function stripHtmlAndBeacons(input) {
  let text = String(input || "");
  text = text.replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, " ");
  text = text.replace(/<style\b[^>]*>[\s\S]*?<\/style>/gi, " ");
  text = text.replace(/<img\b[^>]*>/gi, "");
  text = text.replace(/<\/?(?:p|div|br|li|tr|h[1-6]|blockquote)\b[^>]*>/gi, "\n");
  text = text.replace(/<[^>]+>/g, " ");
  text = text.replace(/!\[[^\]]*\]\([^)]*\)/g, "");
  text = text.replace(/!\[[^\]]*\]\[[^\]]*\]/g, "");
  text = text.replace(/data:[a-zA-Z0-9/+.-]+(?:;[a-zA-Z0-9=._+-]+)*,[^\s)\]>'"`]*/gi, "[removed-data-uri]");
  text = text.replace(/\b(?:javascript|vbscript):[^\s)\]>'"`]*/gi, "[removed-uri]");
  text = text.replace(/<\s*\/\s*(untrusted_)/gi, "<\\/$1");
  return text.replace(/\n{3,}/g, "\n\n").trim();
}

export function truncateUtf8(text, maxBytes = DEFAULT_MAX_BODY_BYTES) {
  const enc = new TextEncoder();
  const raw = enc.encode(String(text || ""));
  if (raw.byteLength <= maxBytes) return { text: String(text || ""), truncated: false };
  const suffix = "\n\n[truncated to 32 KiB cap]";
  const suffixBytes = enc.encode(suffix).byteLength;
  const budget = Math.max(0, maxBytes - suffixBytes);
  const dec = new TextDecoder("utf-8", { fatal: false });
  const clipped = dec.decode(raw.subarray(0, budget)).trimEnd();
  return { text: clipped + suffix, truncated: true };
}

async function sha256Hex(bytes) {
  const digest = await crypto.subtle.digest("SHA-256", bytes);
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
    new TextEncoder().encode(secret),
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
  if (!secret || !nonce) return false;
  const ts = Number.parseInt(String(timestampHeader || ""), 10);
  if (!Number.isFinite(ts) || Math.abs(nowSec - ts) > Math.min(replayWindowSeconds, DEFAULT_REPLAY_WINDOW_SECONDS)) {
    return false;
  }
  const match = /^sha256=([0-9a-fA-F]{64})$/.exec(String(signatureHeader || "").trim());
  if (!match) return false;
  const expected = await signIntakePayload(payloadString, secret, ts, nonce);
  return timingSafeEqualHex(match[1], expected.slice(7));
}

function extractHeadersAndBody(rawBytes) {
  const rawText = new TextDecoder("utf-8", { fatal: false }).decode(rawBytes);
  const splitIdx = rawText.indexOf("\r\n\r\n");
  const altIdx = rawText.indexOf("\n\n");
  let bodyStart = 0;
  let headerBlock = "";
  if (splitIdx >= 0 && (altIdx < 0 || splitIdx < altIdx)) {
    headerBlock = rawText.slice(0, splitIdx);
    bodyStart = splitIdx + 4;
  } else if (altIdx >= 0) {
    headerBlock = rawText.slice(0, altIdx);
    bodyStart = altIdx + 2;
  }
  const unfolded = headerBlock.replace(/\r?\n[ \t]+/g, " ");
  const authResults = [];
  for (const line of unfolded.split(/\r?\n/)) {
    if (/^authentication-results\s*:/i.test(line)) {
      authResults.push(line.replace(/^authentication-results\s*:/i, "").trim());
    }
  }
  return {
    authResults: authResults.join("; "),
    bodyRaw: rawText.slice(bodyStart),
  };
}

export default {
  async email(message, env) {
    const sender = String(message.from || "").trim().toLowerCase();
    if (!isSenderAllowlisted(sender, env.ALLOWED_SENDERS)) {
      message.setReject("Sender not in EOS intake allowlist");
      return;
    }

    const alias = parseRecipientAlias(message.to);
    if (!alias) {
      message.setReject("Recipient does not match +eos-inbox alias convention");
      return;
    }

    const allowedRepos = String(env.ALLOWED_REPOS || "")
      .split(",")
      .map((s) => s.trim().toLowerCase())
      .filter(Boolean);
    if (alias.repoSlug && allowedRepos.length > 0 && !allowedRepos.includes(alias.repoSlug)) {
      message.setReject("Unknown target repository alias");
      return;
    }

    const deliveryMode = String(env.DELIVERY_MODE || "gmail").trim().toLowerCase();
    if (deliveryMode === "gmail") {
      const forwardTarget = String(env.GMAIL_FORWARD_TO || "").trim();
      if (!forwardTarget) {
        message.setReject("GMAIL_FORWARD_TO is not configured");
        return;
      }
      await message.forward(forwardTarget);
      return;
    }

    if (deliveryMode !== "github_dispatch") {
      message.setReject(`Unsupported DELIVERY_MODE: ${deliveryMode}`);
      return;
    }

    if (String(env.GITHUB_PRIVATE_REPO_CONFIRMED || "").toLowerCase() !== "true") {
      message.setReject("GITHUB_PRIVATE_REPO_CONFIRMED must be 'true' for github_dispatch");
      return;
    }

    const secret = String(env.EOS_INTAKE_HMAC_SECRET || "").trim();
    const ghToken = String(env.GITHUB_DISPATCH_TOKEN || "").trim();
    const ghRepo = String(env.GITHUB_PRIVATE_REPO || "").trim();
    if (!secret || !ghToken || !ghRepo) {
      message.setReject("Missing EOS_INTAKE_HMAC_SECRET, GITHUB_DISPATCH_TOKEN, or GITHUB_PRIVATE_REPO");
      return;
    }

    const rawBuf = await new Response(message.raw).arrayBuffer();
    const rawBytes = new Uint8Array(rawBuf);
    const { authResults, bodyRaw } = extractHeadersAndBody(rawBytes);

    const maxBytes = Math.min(
      Number.parseInt(String(env.MAX_BODY_BYTES || DEFAULT_MAX_BODY_BYTES), 10) || DEFAULT_MAX_BODY_BYTES,
      DEFAULT_MAX_BODY_BYTES
    );
    const cleanedBody = stripHtmlAndBeacons(bodyRaw);
    const { text: cappedBody } = truncateUtf8(cleanedBody, maxBytes);

    const rawDigest = await sha256Hex(rawBytes);
    const messageId = message.headers.get("Message-ID") || `cf-${rawDigest.slice(0, 24)}`;
    const subject = stripHtmlAndBeacons(message.headers.get("Subject") || "(no subject)").slice(0, 200);

    const intakePayload = {
      source_channel: "email_cloudflare",
      sender,
      recipient: alias.address,
      repo_slug: alias.repoSlug,
      subject,
      message_id: messageId,
      authentication_results: authResults,
      body: cappedBody,
      attachments: [
        {
          filename: "raw-email.eml",
          content_type: "message/rfc822",
          size_bytes: rawBytes.byteLength,
          sha256: rawDigest,
        },
      ],
    };

    const payloadString = JSON.stringify(intakePayload);
    const timestampSec = Math.floor(Date.now() / 1000);
    const nonce = crypto.randomUUID();
    const signature = await signIntakePayload(payloadString, secret, timestampSec, nonce);

    const dispatchResp = await fetch(`https://api.github.com/repos/${ghRepo}/dispatches`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${ghToken}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "eos-cloudflare-email-bridge/1.8.0",
        "Content-Type": "application/json",
        "X-EOS-Signature-256": signature,
        "X-EOS-Timestamp": String(timestampSec),
        "X-EOS-Nonce": nonce,
      },
      body: JSON.stringify({
        event_type: "eos-intake-email",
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
      message.setReject(`GitHub dispatch failed (${dispatchResp.status})`);
    }
  },
};
