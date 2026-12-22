#!/usr/bin/env python3
"""Read-only Google Analytics 4 helper for Muse custom connectors.

Operations (all reads):
  account-summaries  GET  https://analyticsadmin.googleapis.com/v1beta/accountSummaries
  run-report         POST https://analyticsdata.googleapis.com/v1beta/properties/{id}:runReport
  realtime           POST https://analyticsdata.googleapis.com/v1beta/properties/{id}:runRealtimeReport

OAuth scope (least privilege): https://www.googleapis.com/auth/analytics.readonly

Auth:
  --auth muse (default)  OAuth surrogate from Muse Secure Vault
                         (registered connection "custom.ga4", Bearer header)
  --auth env             standalone/community use: access token from
                         $GA4_ACCESS_TOKEN (short-lived, ~1h). Never use env
                         mode inside Muse; never pass tokens as arguments.

Official docs:
  https://developers.google.com/analytics/devguides/reporting/data/v1
  https://developers.google.com/analytics/devguides/config/admin/v1
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")

CREDENTIAL = "custom.ga4"
HOSTS = ["analyticsdata.googleapis.com", "analyticsadmin.googleapis.com"]
ENV_VAR = "GA4_ACCESS_TOKEN"
TIMEOUT = 30


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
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
        token = os.environ.get(ENV_VAR, "").strip()
        if not token:
            raise RuntimeError(f"--auth env requires ${ENV_VAR} to be set")
        req.add_header("Authorization", f"Bearer {token}")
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


def normalize_property(value: str) -> str:
    """Accept '123456789' or 'properties/123456789'; return the numeric id."""
    value = value.strip()
    if value.startswith("properties/"):
        value = value[len("properties/"):]
    if not value.isdigit():
        raise ValueError(f"property id must be numeric (got {value!r}); find it in GA4 Admin > Property details")
    return value


def load_body(args) -> dict:
    if args.request_file:
        with open(args.request_file, encoding="utf-8") as fh:
            return json.load(fh)
    if args.request_json:
        return json.loads(args.request_json)
    raise ValueError("pass --request-json '<json>' or --request-file <path>")


def op_account_summaries(args) -> tuple[str, str, None]:
    params = {"pageSize": args.page_size, "pageToken": args.page_token}
    return "GET", build_url("https://analyticsadmin.googleapis.com", "/v1beta/accountSummaries", params), None


def op_run_report(args) -> tuple[str, str, dict]:
    pid = normalize_property(args.property)
    url = build_url("https://analyticsdata.googleapis.com", f"/v1beta/properties/{pid}:runReport")
    return "POST", url, load_body(args)


def op_realtime(args) -> tuple[str, str, dict]:
    pid = normalize_property(args.property)
    url = build_url("https://analyticsdata.googleapis.com", f"/v1beta/properties/{pid}:runRealtimeReport")
    return "POST", url, load_body(args)


OPS = {
    "account-summaries": op_account_summaries,
    "run-report": op_run_report,
    "realtime": op_realtime,
}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Read-only GA4 helper (account summaries, runReport, realtime).")
    p.add_argument("--auth", choices=["muse", "env"], default="muse",
                   help="muse = Secure Vault OAuth surrogate (default); env = $GA4_ACCESS_TOKEN (standalone only)")
    sub = p.add_subparsers(dest="command", required=True)

    a = sub.add_parser("account-summaries", help="List GA4 accounts and properties the caller can access")
    a.add_argument("--page-size", type=int, default=50)
    a.add_argument("--page-token", default=None)

    for name, help_text in [
        ("run-report", "Data API runReport; body via --request-json/--request-file"),
        ("realtime", "Data API runRealtimeReport (last 30 min); body via --request-json/--request-file"),
    ]:
        r = sub.add_parser(name, help=help_text)
        r.add_argument("--property", required=True, help="numeric GA4 property id, e.g. 123456789")
        r.add_argument("--request-json", default=None, help="request body as JSON string")
        r.add_argument("--request-file", default=None, help="path to a JSON file with the request body")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        method, url, body = OPS[args.command](args)
        result = call(method, url, body, auth=args.auth)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
