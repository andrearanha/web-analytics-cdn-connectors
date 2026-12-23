# Detailed setup

## Bunny CDN

### Create the key (scoped, read-only)

1. Bunny dashboard → **Account → Scoped API keys → Create API Key**.
2. Name it something like `muse-readonly` and set an expiry (e.g. 1 year).
3. Do **not** enable "Grant all permissions and resources". Select exactly
   these read-only permissions (dashboard labels, validated live):
   - **CDN Pull Zones**: `Read`, `Statistics`, `Logs`
   - **Audit Log**: `Read`

   The `Logs` permission is required for the Logging API v2 (raw access
   logs): without it, that endpoint returns `403` ("The scoped API key does
   not have permission to read the logs of this pull zone") even when list,
   statistics and origin errors succeed. Origin errors worked without it.
   Scoped keys cannot be edited — if you missed a permission, create a new
   key with the full set, reconnect the same credential, then delete the old
   key. You do not need the account key (Account Settings → API Keys) for
   this connector; see `security.md`.
4. List endpoints (e.g. list pull zones) need access to all resources of that
   product on the scoped key.
5. Copy the key once and paste it **only** into the Muse secure card
   (or, standalone, into `$BUNNY_API_KEY`).

### Enable logging

Logging API v2 and Origin Errors require **Logging enabled** on the pull
zone. Retention is 3 days. Client IP is anonymized by default; country stays
visible. Full IP requires signing Bunny's DPA and disabling anonymization —
not needed to detect bots by country/user-agent/status/cache.

Official docs:
- https://bunny.net/docs/api-reference/quickstart
- https://bunny.net/docs/api-reference/core.md
- https://bunny.net/docs/api-reference/cdn-logging.md
- https://bunny.net/docs/api-reference/origin-errors.md

## Google (GA4 + Search Console, one project)

1. Google Cloud Console → create or pick a project (e.g. `site-ops`).
2. **APIs & Services → Library**, enable:
   - Google Analytics Data API
   - Google Analytics Admin API
   - Google Search Console API
3. **OAuth consent screen**: External (or Internal for Workspace), any app
   name (e.g. `site-ops-readonly`), your support email. Declare only the
   read-only scopes:
   - `https://www.googleapis.com/auth/analytics.readonly`
   - `https://www.googleapis.com/auth/webmasters.readonly`
   Add your Google account as a test user while the app is in "Testing" —
   for personal use that is enough and avoids Google verification. Note:
   in Testing, refresh tokens can expire after 7 days for some scopes; if the
   connection drops weekly, publish the app (Production). Read-only scopes
   usually avoid heavy verification, but check the console warning at the time.
4. **Credentials → Create credentials → OAuth client ID → Web application**.
   Keep the client ID and secret for the Muse secure card. The exact redirect
   URI is the one the connection card shows; register it under
   **Authorized redirect URIs** on that client before finishing authorization.
5. Authorize with the Google account that can see your sites' GA4 and Search
   Console properties. The connector only sees what that account sees.

### Discover IDs

- GA4: `ga4.py account-summaries` lists accounts/properties and numeric IDs.
  Also GA4 → Admin → Property details.
- GSC: `gsc.py list-sites` lists the exact property string.
- Bunny: `bunny.py list-pull-zones` lists `Id` and hostnames.

Fill a local `config.json` from `config.example.json`. It holds no secrets,
but it holds your IDs — do not commit the filled file.

## Standalone (community, outside Muse)

Helpers accept `--auth env`:

- Bunny: `$BUNNY_API_KEY` (scoped key).
- GA4/GSC: `$GA4_ACCESS_TOKEN` / `$GSC_ACCESS_TOKEN`, a short-lived (~1h)
  OAuth access token with the read-only scope. Mint it with your preferred
  OAuth flow (e.g. OAuth Playground with your own client, or gcloud).
  Expired token = 401; mint another. Never store tokens in repo files.
