# Setup at home — exact sequence with Muse

Goal: connect the three connectors (Bunny, GA4, GSC) with credentials in the
Secure Vault and run the first verification call for each. Nothing here asks
for a key in chat: everything goes through the secure card.

Your prerequisites (5–10 min, details in `docs/setup.md`):

1. Bunny: create a **scoped, read-only API key** with exactly: **CDN Pull Zones** (`Read`, `Statistics`, `Logs`) and **Audit Log** (`Read`). Without `Logs`, raw access logs return 403.
2. Google Cloud: project with the APIs enabled + an OAuth 2.0 client
   (Web application).
3. Know which GA4 properties and Search Console properties belong to your
   sites (authorize with the Google account that can see all of them).

## Step 1 — Bunny (start here: this is what investigates the spike)

Ask Muse to call `credentials.request_api_access` with:

```json
{
  "provider": "bunny",
  "auth_scheme": "api_key",
  "placement": "custom_header:AccessKey",
  "api_hosts": ["api.bunny.net", "logging.bunnycdn.com", "cdn-origin-logging.bunny.net"]
}
```

Paste the scoped API key into the secure card. Then verify:

```bash
python3 ~/workspace/custom-connectors/custom.bunny/bin/bunny.py list-pull-zones
```

Expected: a JSON array listing your pull zones (the full config per zone — parse out `Id`/`Name`/`Hostnames`, do not dump it raw). Note each site's `Id`
and fill a local `config.json` from `config.example.json` (never commit the
filled one).

Second check (logs; requires Logging enabled on the pull zone):

```bash
python3 ~/workspace/custom-connectors/custom.bunny/bin/bunny.py logs <PULL_ZONE_ID> --limit 5
```

If it returns `logging_disabled`, enable Logging on the pull zone in the
Bunny dashboard and retry. Logs are retained for 3 days.

## Step 2 — GA4

Ask Muse to call `credentials.request_api_access` with:

```json
{
  "provider": "ga4",
  "auth_scheme": "oauth2_code",
  "issuer_domain": "google.com",
  "authorization_url": "https://accounts.google.com/o/oauth2/v2/auth",
  "token_url": "https://oauth2.googleapis.com/token",
  "token_endpoint_auth_method": "client_secret_post",
  "scopes": "https://www.googleapis.com/auth/analytics.readonly",
  "api_hosts": ["analyticsdata.googleapis.com", "analyticsadmin.googleapis.com"]
}
```

On the card, enter your Google Cloud OAuth client ID/secret and authorize
with the Google account that has access to the properties. If the card shows
a redirect URI, register it on the OAuth client (Authorized redirect URIs)
before finishing.

Verify:

```bash
python3 ~/workspace/custom-connectors/custom.ga4/bin/ga4.py account-summaries
```

Expected: accessible accounts and properties. Confirm your sites' properties
appear; note the numeric IDs in your local `config.json`.

## Step 3 — Search Console

Ask Muse to call `credentials.request_api_access` with:

```json
{
  "provider": "gsc",
  "auth_scheme": "oauth2_code",
  "issuer_domain": "google.com",
  "authorization_url": "https://accounts.google.com/o/oauth2/v2/auth",
  "token_url": "https://oauth2.googleapis.com/token",
  "token_endpoint_auth_method": "client_secret_post",
  "scopes": "https://www.googleapis.com/auth/webmasters.readonly",
  "api_hosts": ["www.googleapis.com", "searchconsole.googleapis.com"]
}
```

The same OAuth client as GA4 works, as long as the Search Console API is
enabled in that project.

Verify:

```bash
python3 ~/workspace/custom-connectors/custom.gsc/bin/gsc.py list-sites
```

Expected: properties with `permissionLevel`. Note the exact property string
(`sc-domain:...` or `https://.../`) in your local `config.json`.

## If something fails

- **401/403**: first check that the request carried the credential, the host
  is registered, and scopes/permissions match. Only then reconnect with
  `reconnect: true` and the same parameters above.
- **OAuth setup declined**: authorize (`accounts.google.com`) and token
  (`oauth2.googleapis.com`) are subdomains of `google.com`, so the
  `issuer_domain` above is correct. If setup still declines, the documented
  fallback is GA4/GSC through your own Chrome (read-only) plus the Bunny
  connector — bot investigation does not depend on Google.
- **Never** paste a key, client secret or token in chat to "test quickly".

## After connecting

Ask Muse for monitoring: see `docs/monitoring.md` for spike/bot queries and
a cheap alerting sketch (deterministic script, summary only on change).
