#!/usr/bin/env python3
"""Read-only Bunny CDN helper for Muse custom connectors (and standalone use).

Operations (all reads, no writes):
  list-pull-zones   GET https://api.bunny.net/pullzone
  get-pull-zone     GET https://api.bunny.net/pullzone/{id}
  statistics        GET https://api.bunny.net/statistics
  logs              GET https://logging.bunnycdn.com/v2/pullzones/{id}/logs
  origin-errors     GET https://cdn-origin-logging.bunny.net/{id}/{MM-dd-yyyy}

Auth:
  --auth muse (default)  credential surrogate from Muse Secure Vault
                         (registered connection "custom.bunny", AccessKey header)
  --auth env             standalone/community use: key from $BUNNY_API_KEY.
                         Never use env mode inside Muse; never pass keys as
                         command-line arguments.

Official docs:
  https://bunny.net/docs/api-reference/core.md
  https://bunny.net/docs/api-reference/cdn-logging.md
  https://bunny.net/docs/api-reference/origin-errors.md
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")

CREDENTIAL = "custom.bunny"
HOSTS = ["api.bunny.net", "logging.bunnycdn.com", "cdn-origin-logging.bunny.net"]
ENV_VAR = "BUNNY_API_KEY"
TIMEOUT = 30


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirects on authenticated requests (credential-leak guard)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D102
        raise RuntimeError(f"redirect refused ({code} to {newurl}); verify the endpoint")


def build_url(base: str, path: str, params: dict | None = None) -> str:
    url = base.rstrip("/") + "/" + path.lstrip("/")
    clean = {k: v for k, v in (params or {}).items() if v is not None and v != ""}
    if clean:
        url += "?" + urllib.parse.urlencode(clean)
    return url


def build_request(method: str, url: str, body: dict | None = None) -> urllib.request.Request:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Accept", "application/json")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    return req


def apply_auth(req: urllib.request.Request, mode: str) -> None:
    if mode == "env":
        key = os.environ.get(ENV_VAR, "").strip()
        if not key:
            raise RuntimeError(f"--auth env requires ${ENV_VAR} to be set")
        req.add_header("AccessKey", key)
        return
    from dynamic_credentials import add_surrogate_to_request

    add_surrogate_to_request(req, CREDENTIAL, allowed_hosts=HOSTS)


def execute(req: urllib.request.Request, opener=None):
    opener = opener or urllib.request.build_opener(NoRedirect())
    try:
        with opener.open(req, timeout=TIMEOUT) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"HTTP {exc.code} from {urllib.parse.urlparse(req.full_url).hostname}: {detail}") from exc
    if not raw:
        return {}
    try:
        return json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError:
        return {"raw": raw.decode("utf-8", "replace")[:5000]}


def call(method: str, url: str, body: dict | None = None, auth: str = "muse", opener=None):
    req = build_request(method, url, body)
    apply_auth(req, auth)
    return execute(req, opener=opener)


# --- Operation builders (pure: return method, url, body) --------------------

def op_list_pull_zones(args) -> tuple[str, str, None]:
    return "GET", build_url("https://api.bunny.net", "/pullzone"), None


def op_get_pull_zone(args) -> tuple[str, str, None]:
    return "GET", build_url("https://api.bunny.net", f"/pullzone/{args.pull_zone_id}"), None


def op_statistics(args) -> tuple[str, str, None]:
    params = {
        "dateFrom": args.date_from,
        "dateTo": args.date_to,
        "pullZone": args.pull_zone,
        "serverZoneId": args.server_zone_id,
    }
    return "GET", build_url("https://api.bunny.net", "/statistics", params), None


def op_logs(args) -> tuple[str, str, None]:
    """Logging API v2. Retention is 3 days; range must fit that window."""
    params = {
        "from": args.from_ts,
        "to": args.to_ts,
        "status": args.status,
        "cacheStatus": args.cache_status,
        "country": args.country,
        "search": args.search,
        "urlContains": args.url_contains,
        "edgeLocation": args.edge_location,
        "limit": args.limit,
        "offset": args.offset,
        "order": args.order,
    }
    path = f"/v2/pullzones/{args.pull_zone_id}/logs"
    return "GET", build_url("https://logging.bunnycdn.com", path, params), None


def op_origin_errors(args) -> tuple[str, str, None]:
    date = args.date or _dt.datetime.now(_dt.timezone.utc).strftime("%m-%d-%Y")
    path = f"/{args.pull_zone_id}/{date}"
    return "GET", build_url("https://cdn-origin-logging.bunny.net", path), None


OPS = {
    "list-pull-zones": op_list_pull_zones,
    "get-pull-zone": op_get_pull_zone,
    "statistics": op_statistics,
    "logs": op_logs,
    "origin-errors": op_origin_errors,
}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Read-only Bunny CDN helper (pull zones, statistics, logs, origin errors).")
    p.add_argument("--auth", choices=["muse", "env"], default="muse",
                   help="muse = Secure Vault surrogate (default); env = $BUNNY_API_KEY (standalone only)")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("list-pull-zones", help="List pull zones (scoped key: PullZone.Read)")

    g = sub.add_parser("get-pull-zone", help="Get one pull zone by id")
    g.add_argument("pull_zone_id", type=int)

    s = sub.add_parser("statistics", help="Bandwidth/requests/cache statistics (scoped key: PullZone.Statistics)")
    s.add_argument("--pull-zone", type=int, default=None, help="pull zone id; omit for account-wide")
    s.add_argument("--date-from", default=None, help="ISO 8601 date-time")
    s.add_argument("--date-to", default=None, help="ISO 8601 date-time")
    s.add_argument("--server-zone-id", type=int, default=None)

    log = sub.add_parser("logs", help="Logging API v2 raw request logs (3-day retention)")
    log.add_argument("pull_zone_id", type=int)
    log.add_argument("--from", dest="from_ts", default=None, help="ISO 8601 UTC, inclusive")
    log.add_argument("--to", dest="to_ts", default=None, help="ISO 8601 UTC, exclusive")
    log.add_argument("--status", default=None, help="e.g. 5xx or 404,502")
    log.add_argument("--cache-status", default=None, help="e.g. MISS or HIT,MISS")
    log.add_argument("--country", default=None, help="ISO alpha-2 list, e.g. CN or CN,RU")
    log.add_argument("--search", default=None, help="free-text tokens (host, path, user agent, referer)")
    log.add_argument("--url-contains", default=None)
    log.add_argument("--edge-location", default=None)
    log.add_argument("--limit", type=int, default=100, help="default 100, max 10000")
    log.add_argument("--offset", type=int, default=0)
    log.add_argument("--order", choices=["asc", "desc"], default="desc")

    oe = sub.add_parser("origin-errors", help="Origin error logs for a pull zone and date")
    oe.add_argument("pull_zone_id", type=int)
    oe.add_argument("--date", default=None, help="MM-dd-yyyy (default: today UTC)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    method, url, body = OPS[args.command](args)
    try:
        result = call(method, url, body, auth=args.auth)
    except Exception as exc:  # surfaced without secrets by construction
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
