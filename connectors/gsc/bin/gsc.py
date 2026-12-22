#!/usr/bin/env python3
"""Read-only Google Search Console helper for Muse custom connectors.

Operations (all reads):
  list-sites        GET  https://www.googleapis.com/webmasters/v3/sites
  search-analytics  POST https://www.googleapis.com/webmasters/v3/sites/{siteUrl}/searchAnalytics/query
  list-sitemaps     GET  https://www.googleapis.com/webmasters/v3/sites/{siteUrl}/sitemaps
  inspect-url       POST https://searchconsole.googleapis.com/v1/urlInspection/index:inspect

OAuth scope (least privilege): https://www.googleapis.com/auth/webmasters.readonly
(siteUrl is the exact property string from list-sites, e.g.
"sc-domain:example.com" or "https://www.example.com/".)

Auth:
  --auth muse (default)  OAuth surrogate from Muse Secure Vault
                         (registered connection "custom.gsc", Bearer header)
  --auth env             standalone/community use: access token from
                         $GSC_ACCESS_TOKEN (short-lived, ~1h). Never use env
                         mode inside Muse; never pass tokens as arguments.

Official docs: https://developers.google.com/webmaster-tools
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

CREDENTIAL = "custom.gsc"
HOSTS = ["www.googleapis.com", "searchconsole.googleapis.com"]
ENV_VAR = "GSC_ACCESS_TOKEN"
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


def encode_site(site: str) -> str:
    return urllib.parse.quote(site.strip(), safe="")


def load_body(args) -> dict:
    if args.request_file:
        with open(args.request_file, encoding="utf-8") as fh:
            return json.load(fh)
    if args.request_json:
        return json.loads(args.request_json)
    raise ValueError("pass --request-json '<json>' or --request-file <path>")


def op_list_sites(args) -> tuple[str, str, None]:
    return "GET", build_url("https://www.googleapis.com", "/webmasters/v3/sites"), None


def op_search_analytics(args) -> tuple[str, str, dict]:
    path = f"/webmasters/v3/sites/{encode_site(args.site)}/searchAnalytics/query"
    return "POST", build_url("https://www.googleapis.com", path), load_body(args)


def op_list_sitemaps(args) -> tuple[str, str, None]:
    path = f"/webmasters/v3/sites/{encode_site(args.site)}/sitemaps"
    return "GET", build_url("https://www.googleapis.com", path), None


def op_inspect_url(args) -> tuple[str, str, dict]:
    body = {"inspectionUrl": args.url, "siteUrl": args.site}
    if args.language:
        body["languageCode"] = args.language
    url = build_url("https://searchconsole.googleapis.com", "/v1/urlInspection/index:inspect")
    return "POST", url, body


OPS = {
    "list-sites": op_list_sites,
    "search-analytics": op_search_analytics,
    "list-sitemaps": op_list_sitemaps,
    "inspect-url": op_inspect_url,
}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Read-only Search Console helper (sites, search analytics, sitemaps, URL inspection).")
    p.add_argument("--auth", choices=["muse", "env"], default="muse",
                   help="muse = Secure Vault OAuth surrogate (default); env = $GSC_ACCESS_TOKEN (standalone only)")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("list-sites", help="List Search Console properties the caller can access")

    sa = sub.add_parser("search-analytics", help="Search Analytics query; body via --request-json/--request-file")
    sa.add_argument("--site", required=True, help="exact property string, e.g. sc-domain:example.com")
    sa.add_argument("--request-json", default=None)
    sa.add_argument("--request-file", default=None)

    sm = sub.add_parser("list-sitemaps", help="List sitemaps known for a property")
    sm.add_argument("--site", required=True)

    iu = sub.add_parser("inspect-url", help="URL Inspection (indexed version only, no live test)")
    iu.add_argument("--site", required=True)
    iu.add_argument("--url", required=True, help="full URL belonging to the property")
    iu.add_argument("--language", default=None, help="e.g. pt-BR")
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
