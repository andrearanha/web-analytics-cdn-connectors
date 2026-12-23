# Security

## Least privilege

- **Bunny**: use a scoped API key with exactly these read-only permissions
  (dashboard labels): **CDN Pull Zones** (`Read`, `Statistics`, `Logs`) and
  **Audit Log** (`Read`). Validated live: all four operations (list pull
  zones, statistics, origin errors, raw logs) work with this set, and raw
  logs return `403` without the `Logs` permission. The Bunny account key can
  manage and delete everything and is not needed here; treat it as a
  high-power secret if you ever use it elsewhere.
- **Google**: scopes `analytics.readonly` and `webmasters.readonly`. No
  `analytics.edit` / `webmasters` (write) for monitoring.
- **Google account**: authorize with an account that sees only the properties
  needed, if you have that separation.

## Where the credential lives

- Inside Muse: the Secure Vault, via the secure card. The helper only
  handles an `hsurr:` surrogate; the swap for the real credential happens in
  the infrastructure, on an approved request to a registered host.
- Never in: code, docs, command-line arguments, logs, chat, `config.json`,
  commits. CLI arguments show up in `ps` and shell history.
- Standalone: a session environment variable. Do not store it in a `.env`
  inside the repo; `.gitignore` covers `.env` and `config.json`, but
  discipline beats gitignore.

## Real power of each credential

| Credential | If it leaks, an attacker can |
|---|---|
| Bunny scoped read-only | Read pull zones, statistics and logs (country, UA, URLs). Change nothing. |
| Bunny account key | Everything: change/delete pull zones, DNS, storage, billing. |
| OAuth GA4 read-only | Read reports for properties the account can access. |
| OAuth GSC read-only | Read performance, sitemaps and inspection for those properties. |

CDN logs contain URLs, user agents, referers and country — treat the output
as sensitive operational data. Do not paste raw logs into public issues.

## What this package deliberately does not do

- No IP/country blocking, no edge rules, no cache purge, no sitemap
  submission, no indexing requests. Evidence here; decision and action in the
  dashboard.
- No history storage. Log retention beyond 3 days is a different design
  (e.g. Bunny Permanent Log Storage to Edge Storage) and deserves its own
  privacy/cost decision.

## Rotation and revocation

- Bunny: revoke the scoped key in the dashboard and reconnect the connector
  with the new one (`reconnect: true`, same parameters).
- Google: revoke the app's access at myaccount.google.com/permissions or
  delete the OAuth client; then reconnect.
- Leaked in chat/commit by accident: revoke first, investigate second.
