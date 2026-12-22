# Google Analytics 4

- `custom.ga4` connects Muse to Google Analytics 4 through the Data and Admin APIs. It authenticates with the registered `oauth2_code` credential as a Bearer token and calls only `analyticsdata.googleapis.com` and `analyticsadmin.googleapis.com`.

- The helper lives at `~/workspace/custom-connectors/custom.ga4/bin/ga4.py`. Every operation reads data with the `analytics.readonly` scope.

- Status is prepared but not yet connected. The user configures the OAuth client and authorizes at home. Until then every live call fails for missing credential and that is expected.

## Connect

- Register the connection with `credentials.request_api_access` and these exact details. Reuse them to reconnect:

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

- The authorize and token endpoints sit on subdomains of `google.com`, so the issuer domain above satisfies the same-domain rule. Google offers no dynamic client registration here, so the user creates an OAuth client in Google Cloud and enters its client id and secret on the secure card.

- Prove access with a harmless read after connecting:

```text
python3 ~/workspace/custom-connectors/custom.ga4/bin/ga4.py account-summaries
```

## Credentials

- The registered connection holds the credential. Helpers import `/opt/muse/skills/custom-connector-setup/bin/dynamic_credentials.py`, which returns an `hsurr:` surrogate and places it where the provider reads the key. Muse swaps in the real credential only on an approved request to a registered host.

- Never put a key, token, password or cookie in this doc, a helper, a command argument, an environment variable or a log. Never ask the user to paste one in chat.

- Keep redirects disabled on authenticated requests.

- On a 401 or 403, check the request first. Confirm that the helper attached the credential, that the host is registered and that the placement and scopes match.

- Only when a request that carried the credential is still rejected, call `credentials.request_api_access` with the details above and `"reconnect": true`.

## Account summaries

- List GA4 accounts and properties the authorized Google account can access. Use it to learn numeric property ids. This reads data and is untested against a live account until the user connects.

```text
python3 ~/workspace/custom-connectors/custom.ga4/bin/ga4.py account-summaries
```

## Run report

- Run a Data API report. Pass the request body as JSON with dimensions, metrics and date ranges. This reads data.

```text
python3 ~/workspace/custom-connectors/custom.ga4/bin/ga4.py run-report --property <numeric-id> --request-file <path-to-json>
```

## Realtime report

- Read roughly the last 30 minutes of activity, for example active users by country during a traffic spike. This reads data.

```text
python3 ~/workspace/custom-connectors/custom.ga4/bin/ga4.py realtime --property <numeric-id> --request-file <path-to-json>
```

## Recover from errors

- A 403 usually means the authorized Google account lacks access to that property or the Data and Admin APIs are not enabled in the Google Cloud project. Check both before reconnecting.

- A 401 after weeks of working access can mean an expired refresh token from an OAuth app left in Testing mode. Ask the user to publish the app or reconnect.

- After a failed read, retrying is safe because no operation changes data.

## Limits

- This connector cannot change GA4 configuration or users. The scope is read-only by design.

- GA4 only sees visitors who run JavaScript. Bot traffic that overloads the origin is usually invisible here and belongs in the Bunny logs.

- Live behavior is unverified until the user connects a credential and the first read succeeds.

## Related skills

- Use `muse.skill_search` to find other skills and `muse.connector_search` to find other connectors.
