# Remote Trusted Assistants via Cloudflare Tunnel + Access (`mcp.swarmcns.ai`)

Expose your local SwarmCNS™ board, `#1 Inbox` triage queue, and coordinator messages to trusted remote personal assistants (**Grokbot**, **Claude Web/Mobile**, **OpenAI Connectors**, **Devin Cloud**) at `https://mcp.swarmcns.ai/mcp` — with **zero open host ports**, **zero desktop approval popups**, and **strict read-only isolation** (`owner_readonly`).

---

## Defense-in-Depth Architecture

| Layer | Control | Failure Mode |
| :--- | :--- | :--- |
| **1. Edge Identity** | Cloudflare Access Service Token (`CF-Access-Client-Id` + `CF-Access-Client-Secret`) | Unauthenticated Internet traffic is blocked at Cloudflare's edge before reaching your machine. |
| **2. Zero-Port Tunnel** | Outbound-only `cloudflared` tunnel to `http://127.0.0.1:8766` | No public IP exposure, no router port-forwarding, and `cns_mcp_http` unconditionally refuses `0.0.0.0` or LAN binds. |
| **3. Loopback Transport Auth** | `0o600` `.cns-local/mcp_http_tokens.json` (SHA-256 + `hmac.compare_digest`), `60 req/min` per-token rate limiter, `0o600` `.cns-local/mcp_http_audit.jsonl` | Missing/bad bearer returns `401`; burst overflow returns `429` with `Retry-After`; raw tokens never hit disk logs. |
| **4. Least-Privilege Profile** | `owner_readonly` (or `readonly` for public-only assistants) | Allows read-only tools/resources only; denies `cos_write`, `inbox_intake`, `execution_claim`, and all `human_only_escape` tools. |

---

## Step 1: Mint a `0o600` `owner_readonly` Bearer Token

Run from your EOS-managed repository root (Python 3.9+):

```sh
python3 -c '
import sys
sys.path.insert(0, "/path/to/swarmcns/framework")
import cns_mcp_http
res = cns_mcp_http.ensure_mcp_http_token(".", label="remote-owner-assistant", profile="owner_readonly")
print("fingerprint:", res["fingerprint"])
print("token (save once, never stored in plaintext):", res["token"])
'
```

Store the printed `token` in your password manager (it is hashed with SHA-256 in `.cns-local/mcp_http_tokens.json` with `0o600` permissions and cannot be recovered later).

- Use `--profile owner_readonly` for **your own trusted assistants** that need opt-in local `#1 Inbox` and `.cns-board/` visibility.
- Use `--profile readonly` for **public-only or external assistants** to enforce `exclude_private=true`.

---

## Step 2: Start the Loopback Streamable-HTTP MCP Server

Start the server bound strictly to `127.0.0.1:8766`:

```sh
python3 /path/to/swarmcns/framework/epic.py mcp serve --transport http --host 127.0.0.1 --port 8766 --profile owner_readonly
```

Or launch directly via `cns_mcp_http.serve_mcp_http`:

```sh
python3 -c '
import sys
sys.path.insert(0, "/path/to/swarmcns/framework")
import cns_mcp_http
cns_mcp_http.serve_mcp_http(".", host="127.0.0.1", port=8766, profile="owner_readonly", rate_limit_per_min=60)
'
```

Verify the loopback health endpoint locally (returns status with zero secrets):

```sh
curl -fsS http://127.0.0.1:8766/health
```

---

## Step 3: Create the Cloudflare Tunnel (`cloudflared`)

Install `cloudflared` and authenticate once with your Cloudflare account:

```sh
cloudflared tunnel login
cloudflared tunnel create eos-remote-mcp
cloudflared tunnel route dns eos-remote-mcp mcp.swarmcns.ai
```

Create `~/.cloudflared/config.yml` (replace `<TUNNEL_UUID>` with the UUID returned by `tunnel create`):

```yaml
tunnel: <TUNNEL_UUID>
credentials-file: ~/.cloudflared/<TUNNEL_UUID>.json

ingress:
  - hostname: mcp.swarmcns.ai
    service: http://127.0.0.1:8766
    originRequest:
      httpHostHeader: localhost
      noTLSVerify: false
      connectTimeout: 10s
  - service: http_status:404
```

Setting `httpHostHeader: localhost` ensures `cloudflared` forwards a strict loopback `Host` header so SwarmCNS's DNS-rebinding guard (`is_allowed_http_host_header`) accepts tunneled requests cleanly without weakening local header validation.

Run the tunnel (or install as a system service):

```sh
cloudflared tunnel run eos-remote-mcp
```

---

## Step 4: Protect `mcp.swarmcns.ai` with Cloudflare Access Service Tokens

In **Cloudflare Zero Trust -> Access -> Applications -> Add an application (Self-hosted)**:

1. **Application domain:** `mcp.swarmcns.ai` (path `/mcp`).
2. **Service Auth -> Service Tokens:** Create a token (e.g., `eos-remote-assistants`) and record:
   - `CF-Access-Client-Id`
   - `CF-Access-Client-Secret`
3. **Access Policy:**
   - **Action:** `Service Auth` (not `Allow` interactive login, so headless MCP clients never hit a browser SSO redirect).
   - **Include:** `Service Token` = `eos-remote-assistants`.
4. **Optional:** Disable Access on `/health` only if you want unauthenticated uptime probes, or keep the entire hostname protected behind Service Auth.

---

## Step 5: Connect Trusted Personal Assistants

Configure your remote assistant with the Streamable-HTTP endpoint and three headers:

- **Endpoint URL:** `https://mcp.swarmcns.ai/mcp`
- **Transport:** Streamable HTTP (`POST` JSON-RPC 2.0)
- **Required Headers:**
  - `Authorization: Bearer <CNS_MCP_HTTP_TOKEN>`
  - `CF-Access-Client-Id: <CF_ACCESS_CLIENT_ID>`
  - `CF-Access-Client-Secret: <CF_ACCESS_CLIENT_SECRET>`
  - `Content-Type: application/json`

Example generic remote MCP client configuration:

```json
{
  "mcpServers": {
    "eos-remote": {
      "type": "streamable-http",
      "url": "https://mcp.swarmcns.ai/mcp",
      "headers": {
        "Authorization": "Bearer <CNS_MCP_HTTP_TOKEN>",
        "CF-Access-Client-Id": "<CF_ACCESS_CLIENT_ID>",
        "CF-Access-Client-Secret": "<CF_ACCESS_CLIENT_SECRET>"
      }
    }
  }
}
```

### Client Mapping

| Remote Assistant | Setup Location | Notes |
| :--- | :--- | :--- |
| **Grokbot** | Custom Remote MCP / Webhook HTTP Connector | Pass all 3 headers (`Authorization`, `CF-Access-Client-Id`, `CF-Access-Client-Secret`); use `owner_readonly` for private `#1 Inbox` + board digest reads. |
| **Claude Web / Mobile** | Settings -> Connectors -> Add custom connector | Enter `https://mcp.swarmcns.ai/mcp` and configure Bearer + Cloudflare Access headers. |
| **OpenAI Connectors** | Custom MCP Connector (Streamable HTTP) | Point to `https://mcp.swarmcns.ai/mcp` with custom headers; keep `owner_readonly` or `readonly`. |
| **Devin Cloud** | Workspace MCP Integrations (HTTP) | Prefer `readonly` unless Devin explicitly requires private stream context. |

---

## Step 6: Verify Security Controls & Audit Logs

1. Confirm unauthenticated `POST /mcp` returns `401`:

```sh
curl -i -X POST https://mcp.swarmcns.ai/mcp \
  -H "CF-Access-Client-Id: $CF_ACCESS_CLIENT_ID" \
  -H "CF-Access-Client-Secret: $CF_ACCESS_CLIENT_SECRET" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"ping"}'
```

2. Confirm authenticated `tools/list` succeeds and exposes **read-only** tools only:

```sh
curl -fsS -X POST https://mcp.swarmcns.ai/mcp \
  -H "Authorization: Bearer $CNS_MCP_HTTP_TOKEN" \
  -H "CF-Access-Client-Id: $CF_ACCESS_CLIENT_ID" \
  -H "CF-Access-Client-Secret: $CF_ACCESS_CLIENT_SECRET" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}'
```

3. Inspect the `0o600` append-only audit log (only the 12-char SHA-256 fingerprint is logged, never the raw token):

```sh
tail -n 10 .cns-local/mcp_http_audit.jsonl
```

---

## Rotating Tokens

Rotate the bearer token immediately if a remote connector is decommissioned or suspected exposed:

```sh
python3 -c '
import sys
sys.path.insert(0, "/path/to/swarmcns/framework")
import cns_mcp_http
res = cns_mcp_http.ensure_mcp_http_token(".", label="remote-owner-assistant", profile="owner_readonly", rotate=True)
print("new fingerprint:", res["fingerprint"])
print("new token:", res["token"])
'
```
