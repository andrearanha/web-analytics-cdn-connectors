# Architecture

## Design

Three independent Python helpers, one per provider, stdlib only. Each helper
is a single self-contained file on purpose: copying it to
`~/workspace/custom-connectors/custom.<provider>/bin/` is the whole install,
and the same file runs standalone outside Muse.

```
Muse ──► helper (bin/*.py) ──HTTPS──► provider API
              │
              ├─ --auth muse: hsurr: surrogate from the Secure Vault
              │   (dynamic_credentials.py; swapped for the real credential
              │    only on an approved request to a registered host)
              └─ --auth env: environment variable (standalone/community)
```

## Decisions

- **Read-only by construction.** No write operation exists in the helpers; a
  unit test asserts no operation name suggests create/update/delete/submit/
  purge/block. Mitigation (blocking, edge rules, purge) is a human action in
  the dashboard, informed by evidence collected here.
- **One file per connector, duplicated core.** The HTTP/auth snippet (~60
  lines) repeats across the three helpers. That duplication is deliberate: no
  cross-folder imports, each connector is shareable alone and auditable alone.
- **Pure builders + injectable transport.** Each operation first builds
  `(method, url, body)` without network; `execute()` takes an opener. That
  makes URL, encoding, headers and body fully testable offline.
- **Redirects refused.** A handler raises on any redirect of an authenticated
  request, so the credential never follows to another host.
- **Per-connector host allowlist.** Bunny: `api.bunny.net`,
  `logging.bunnycdn.com`, `cdn-origin-logging.bunny.net`. GA4:
  `analyticsdata.googleapis.com`, `analyticsadmin.googleapis.com`. GSC:
  `www.googleapis.com`, `searchconsole.googleapis.com`. Off-list host = the
  credential is not applied and Muse egress refuses the call.
- **Generic request bodies for GA4/GSC.** `run-report`, `search-analytics`
  etc. take the API's JSON (`--request-json` or `--request-file`) instead of
  dozens of flags. Ready-made examples live in `examples/`. The caller (human
  or agent) composes the query; the helper invents no dimensions or metrics.
- **Raw JSON output.** No opinionated formatting; the agent/human interprets.
  HTTP errors become a short message with status, host and up to 500 chars of
  body — never echoing the credential.

## Credential flow inside Muse

1. `credentials.request_api_access` registers `custom.<provider>` with hosts,
   scheme and placement/scopes (exact parameters in `SETUP-AT-HOME.md`).
2. The user pastes the key or authorizes OAuth on the secure card; the value
   goes straight to the Secure Vault, never through chat.
3. The helper requests a surrogate from `dynamic_credentials.py` and places
   it where the provider reads the credential (`AccessKey` for Bunny,
   `Authorization: Bearer` for Google).
4. Muse infrastructure swaps the surrogate for the real credential only on
   approved egress to a registered host.

Placement and hosts cannot be edited after registration: a mistake means
reconnecting and re-entering the credential. That is why every parameter was
checked against official documentation before this package was written.

## Known limits

- Bunny Logging/Origin Errors: 3-day retention; logging rate limit of
  30 req/10s per pull zone; client IP anonymized by default.
- GA4 Data API: per-property/project quotas; realtime covers ~30 minutes.
- GSC: URL Inspection reports the indexed version (no live test), quota of
  2,000/day per property; Search Analytics typically lags 2–3 days.
- Google OAuth in Testing mode can expire refresh tokens; see setup.
