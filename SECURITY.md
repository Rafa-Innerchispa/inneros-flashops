# Security notes

## Scope

FlashOps is a local demo and pilot prototype, not an internet-facing service.
The server binds `127.0.0.1` by default and has no authentication. Do not expose
it to an untrusted network. For a customer deployment, put it behind SSO,
TLS, authorization, rate limiting and an audit log first.

## Controls implemented in this staging export

- **Human approval is server-enforced.** `POST /api/remediate` returns 409
  without an approval receipt matching the current snapshot. The approved
  snapshot is frozen until remediation so a page reload cannot change its
  digest. Failed runs cannot be approved.
- **Bounded mutation.** Remediation only stops burner PIDs whose
  `/proc/<pid>/cmdline` contains `FLASHOPS_DEMO_BURNER_V1` and removes the
  fill file created by `fault.start()`. Caps: 300 s, 32 processes (also capped
  by CPU count), 1024 MB fill, 256 MB free-space reserve.
- **Paid calls are fail-closed.** Nexus requires task opt-in, explicit owner
  authorization, API key, non-zero limits, kill switch off, and SQLite
  `BEGIN IMMEDIATE` reservation. Explicit Nexus chat mode never silently calls
  local; Local mode never calls Nexus.
- **Input and output bounds.** JSON bodies capped at 64 KB; chat messages at
  8000 chars; task prompts at 20,000 chars; task IDs validated by pattern; list
  limits bounded.
- **Browser output escaping.** All dynamic strings in `/`, `/chat` and `/ops`
  are HTML-escaped before insertion. No CDN or third-party script is loaded.
- **HTTP headers.** `X-Content-Type-Options: nosniff`,
  `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` and a self-only
  Content-Security-Policy are sent.
- **No secrets in the repository.** The staging export contains no API key,
  password, private IP, internal hostname, owner email or private filesystem
  path. `.env.example` has placeholders/defaults only.

## Secrets and publication checklist

- Never commit `FIREWORKS_API_KEY`, platform keys, provider keys or owner
  credentials.
- Keep the raw historical receipts (which contain an internal hostname) and
  original `.bat` scripts private.
- Run a content and history secret scan before making the repository public.
- Make the repository public only after Rafael's explicit approval.
- Rotate any key that was ever pasted into chat, Notion or a screenshot.

## Reporting

For a private security concern, contact the repository owner directly; do not
open a public issue containing secrets, internal hostnames or customer data.
