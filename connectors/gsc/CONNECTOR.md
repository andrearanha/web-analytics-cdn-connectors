# Google Search Console

- `custom.gsc` connects Muse to Google Search Console through the Search Console API. It authenticates with the registered `oauth2_code` credential as a Bearer token and calls only `www.googleapis.com` and `searchconsole.googleapis.com`.

- The helper lives at `~/workspace/custom-connectors/custom.gsc/bin/gsc.py`. Every operation reads data with the `webmasters.readonly` scope.

- Status is prepared but not yet connected. The user configures the OAuth client and authorizes at home. Until then every live call fails for missing credential and that is expected.

## Connect

- Register the connection with `credentials.request_api_access` and these exact details. Reuse them to reconnect:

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

- The authorize and token endpoints sit on subdomains of `google.com`, so the issuer domain above satisfies the same-domain rule. The same Google Cloud OAuth client used for GA4 can serve here when the Search Console API is enabled in that project.

- Prove access with a harmless read after connecting:

```text
python3 ~/workspace/custom-connectors/custom.gsc/bin/gsc.py list-sites
```

## Credentials

- The registered connection holds the credential. Helpers import `/opt/muse/skills/custom-connector-setup/bin/dynamic_credentials.py`, which returns an `hsurr:` surrogate and places it where the provider reads the key. Muse swaps in the real credential only on an approved request to a registered host.

- Never put a key, token, password or cookie in this doc, a helper, a command argument, an environment variable or a log. Never ask the user to paste one in chat.

- Keep redirects disabled on authenticated requests.

- On a 401 or 403, check the request first. Confirm that the helper attached the credential, that the host is registered and that the placement and scopes match.

- Only when a request that carried the credential is still rejected, call `credentials.request_api_access` with the details above and `"reconnect": true`.

## List sites

- List Search Console properties and permission levels for the authorized Google account. Keep the exact property string for later calls. This reads data and is untested against a live account until the user connects.

```text
python3 ~/workspace/custom-connectors/custom.gsc/bin/gsc.py list-sites
```

## Search analytics

- Query clicks, impressions, CTR and position. Pass the request body as JSON with dates and dimensions. This reads data.

```text
python3 ~/workspace/custom-connectors/custom.gsc/bin/gsc.py search-analytics --site <exact-property-string> --request-file <path-to-json>
```

## List sitemaps

- List sitemaps Google knows for a property, with errors and warnings. This reads data and never submits or deletes a sitemap.

```text
python3 ~/workspace/custom-connectors/custom.gsc/bin/gsc.py list-sitemaps --site <exact-property-string>
```

## Inspect URL

- Read the indexed version status of one URL. This is not a live test and cannot request indexing. This reads data.

```text
python3 ~/workspace/custom-connectors/custom.gsc/bin/gsc.py inspect-url --site <exact-property-string> --url <full-url>
```

## Recover from errors

- A 403 usually means the authorized Google account lacks access to that property or the Search Console API is not enabled in the Google Cloud project. Check both before reconnecting.

- A 401 after weeks of working access can mean an expired refresh token from an OAuth app left in Testing mode. Ask the user to publish the app or reconnect.

- After a failed read, retrying is safe because no operation changes data.

## Limits

- This connector cannot submit sitemaps, add properties or request indexing. The scope is read-only by design.

- URL Inspection quota is 2000 queries per day per property. Search Analytics data typically lags two to three days.

- Live behavior is unverified until the user connects a credential and the first read succeeds.

## Related skills

- Use `muse.skill_search` to find other skills and `muse.connector_search` to find other connectors.
