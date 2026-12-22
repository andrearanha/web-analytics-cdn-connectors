# Bunny CDN

- `custom.bunny` connects Muse to Bunny CDN through its Core, Logging and Origin Errors APIs. It authenticates with the registered `api_key` credential in the `AccessKey` header and calls only `api.bunny.net`, `logging.bunnycdn.com` and `cdn-origin-logging.bunny.net`.

- The helper lives at `~/workspace/custom-connectors/custom.bunny/bin/bunny.py`. Every operation reads data. No operation writes, blocks, purges or changes configuration.

- Status is prepared but not yet connected. The user configures the credential at home. Until then every live call fails for missing credential and that is expected.

## Connect

- Register the connection with `credentials.request_api_access` and these exact details. Reuse them to reconnect:

```json
{
  "provider": "bunny",
  "auth_scheme": "api_key",
  "placement": "custom_header:AccessKey",
  "api_hosts": ["api.bunny.net", "logging.bunnycdn.com", "cdn-origin-logging.bunny.net"]
}
```

- Ask the user for a scoped API key with read permissions such as `PullZone.Read` and `PullZone.Statistics`. Accept the account key only if the scoped key proves unable to read logs or origin errors, and warn that the account key can manage and delete everything.

- Prove access with a harmless read after connecting:

```text
python3 ~/workspace/custom-connectors/custom.bunny/bin/bunny.py list-pull-zones
```

## Credentials

- The registered connection holds the credential. Helpers import `/opt/muse/skills/custom-connector-setup/bin/dynamic_credentials.py`, which returns an `hsurr:` surrogate and places it where the provider reads the key. Muse swaps in the real credential only on an approved request to a registered host.

- Never put a key, token, password or cookie in this doc, a helper, a command argument, an environment variable or a log. Never ask the user to paste one in chat.

- Keep redirects disabled on authenticated requests.

- On a 401 or 403, check the request first. Confirm that the helper attached the credential, that the host is registered and that the placement and scopes match.

- Only when a request that carried the credential is still rejected, call `credentials.request_api_access` with the details above and `"reconnect": true`.

## List pull zones

- List pull zones to learn each site pull zone id and hostnames. This reads data and is untested against a live account until the user connects.

```text
python3 ~/workspace/custom-connectors/custom.bunny/bin/bunny.py list-pull-zones
```

- Read the `Id` and `Hostnames` fields from each item in `Items`.

## Get one pull zone

- Get one pull zone by id to inspect its configuration. This reads data.

```text
python3 ~/workspace/custom-connectors/custom.bunny/bin/bunny.py get-pull-zone <pull-zone-id>
```

## Statistics

- Read bandwidth, request and cache statistics for the account or one pull zone. This reads data.

```text
python3 ~/workspace/custom-connectors/custom.bunny/bin/bunny.py statistics --pull-zone <pull-zone-id> --date-from <iso8601> --date-to <iso8601>
```

## Raw request logs

- Query Logging API v2 for bot and overload investigation. Filter by status class, cache status, country and free-text search over host, path, user agent and referer. This reads data.

```text
python3 ~/workspace/custom-connectors/custom.bunny/bin/bunny.py logs <pull-zone-id> --status 5xx --cache-status MISS --limit 200
```

- Retention is 3 days and the requested range must fit that window. The rate limit is 30 requests per 10 seconds per pull zone. Client IP is anonymized by default and country stays visible.

- A `logging_disabled` error means logging is off for that pull zone. Ask the user to enable logging in the Bunny dashboard and retry.

## Origin errors

- Read origin error logs for one pull zone and date. Look for `http_timeout`, `dns_lookup` and `ssl_error` codes. This reads data.

```text
python3 ~/workspace/custom-connectors/custom.bunny/bin/bunny.py origin-errors <pull-zone-id> --date <MM-dd-yyyy>
```

## Recover from errors

- A 401 or 403 usually means a scoped key without the needed permission or a wrong placement. Check the request and the key permissions before reconnecting.

- A 429 means the logging rate limit. Wait and retry with a narrower window.

- After a failed read, retrying is safe because no operation changes data.

## Limits

- This connector cannot block traffic, create edge rules, purge cache or change any configuration. Mitigation stays a human decision in the Bunny dashboard.

- Live behavior is unverified until the user connects a credential and the first read succeeds.

## Related skills

- Use `muse.skill_search` to find other skills and `muse.connector_search` to find other connectors.
