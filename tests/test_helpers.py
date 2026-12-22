"""Offline unit tests: mocked HTTP, no network, no real credentials.

Run: python3 -m unittest discover -s tests -v
"""
import argparse
import importlib.util
import io
import json
import os
import pathlib
import sys
import unittest
import urllib.request
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(name, relpath):
    spec = importlib.util.spec_from_file_location(name, ROOT / relpath)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


bunny = load("bunny", "connectors/bunny/bin/bunny.py")
ga4 = load("ga4", "connectors/ga4/bin/ga4.py")
gsc = load("gsc", "connectors/gsc/bin/gsc.py")


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


class FakeOpener:
    def __init__(self, payload):
        self.payload = payload
        self.requests = []

    def open(self, req, timeout=None):
        self.requests.append(req)
        return FakeResponse(json.dumps(self.payload).encode())


def ns(**kw):
    return argparse.Namespace(**kw)


class BunnyTests(unittest.TestCase):
    def test_list_pull_zones_url(self):
        method, url, body = bunny.op_list_pull_zones(ns())
        self.assertEqual((method, url, body), ("GET", "https://api.bunny.net/pullzone", None))

    def test_logs_filters_encoded(self):
        args = ns(pull_zone_id=123, from_ts="2026-01-01T00:00:00Z", to_ts=None,
                  status="5xx", cache_status="MISS", country="CN", search="bot",
                  url_contains=None, edge_location=None, limit=50, offset=0, order="desc")
        method, url, _ = bunny.op_logs(args)
        self.assertTrue(url.startswith("https://logging.bunnycdn.com/v2/pullzones/123/logs?"))
        for fragment in ["status=5xx", "cacheStatus=MISS", "country=CN", "limit=50"]:
            self.assertIn(fragment, url)

    def test_origin_errors_date_format(self):
        _, url, _ = bunny.op_origin_errors(ns(pull_zone_id=7, date="01-02-2026"))
        self.assertEqual(url, "https://cdn-origin-logging.bunny.net/7/01-02-2026")

    def test_env_auth_sets_accesskey_header(self):
        req = bunny.build_request("GET", "https://api.bunny.net/pullzone")
        with mock.patch.dict(os.environ, {"BUNNY_API_KEY": "test-key"}):
            bunny.apply_auth(req, "env")
        self.assertEqual(req.get_header("Accesskey"), "test-key")

    def test_env_auth_missing_key_raises(self):
        req = bunny.build_request("GET", "https://api.bunny.net/pullzone")
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError):
                bunny.apply_auth(req, "env")

    def test_call_with_mocked_opener(self):
        opener = FakeOpener({"Items": []})
        with mock.patch.dict(os.environ, {"BUNNY_API_KEY": "test-key"}):
            result = bunny.call("GET", "https://api.bunny.net/pullzone", auth="env", opener=opener)
        self.assertEqual(result, {"Items": []})
        self.assertEqual(opener.requests[0].get_header("Accesskey"), "test-key")


class Ga4Tests(unittest.TestCase):
    def test_normalize_property(self):
        self.assertEqual(ga4.normalize_property("properties/123456789"), "123456789")
        self.assertEqual(ga4.normalize_property("123456789"), "123456789")
        with self.assertRaises(ValueError):
            ga4.normalize_property("G-XXXXXXX")

    def test_run_report_url_and_body(self):
        args = ns(property="123456789", request_json='{"metrics":[{"name":"sessions"}]}', request_file=None)
        method, url, body = ga4.op_run_report(args)
        self.assertEqual(method, "POST")
        self.assertEqual(url, "https://analyticsdata.googleapis.com/v1beta/properties/123456789:runReport")
        self.assertEqual(body["metrics"][0]["name"], "sessions")

    def test_account_summaries_url(self):
        _, url, _ = ga4.op_account_summaries(ns(page_size=50, page_token=None))
        self.assertEqual(url, "https://analyticsadmin.googleapis.com/v1beta/accountSummaries?pageSize=50")

    def test_env_auth_bearer(self):
        req = ga4.build_request("GET", "https://analyticsadmin.googleapis.com/v1beta/accountSummaries")
        with mock.patch.dict(os.environ, {"GA4_ACCESS_TOKEN": "tok"}):
            ga4.apply_auth(req, "env")
        self.assertEqual(req.get_header("Authorization"), "Bearer tok")


class GscTests(unittest.TestCase):
    def test_search_analytics_encodes_site(self):
        args = ns(site="sc-domain:example.com",
                  request_json='{"startDate":"2026-01-01","endDate":"2026-01-07"}', request_file=None)
        method, url, body = gsc.op_search_analytics(args)
        self.assertEqual(method, "POST")
        self.assertIn("sc-domain%3Aexample.com", url)
        self.assertTrue(url.endswith("/searchAnalytics/query"))
        self.assertEqual(body["startDate"], "2026-01-01")

    def test_inspect_url_body(self):
        args = ns(site="sc-domain:example.com", url="https://www.example.com/", language="pt-BR")
        method, url, body = gsc.op_inspect_url(args)
        self.assertEqual(url, "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect")
        self.assertEqual(body["siteUrl"], "sc-domain:example.com")
        self.assertEqual(body["languageCode"], "pt-BR")

    def test_list_sites_url(self):
        _, url, _ = gsc.op_list_sites(ns())
        self.assertEqual(url, "https://www.googleapis.com/webmasters/v3/sites")


class SafetyTests(unittest.TestCase):
    def test_redirects_refused(self):
        for mod in (bunny, ga4, gsc):
            handler = mod.NoRedirect()
            with self.assertRaises(RuntimeError):
                handler.redirect_request(None, None, 302, "Found", {}, "https://evil.example/")

    def test_hosts_are_https_allowlisted(self):
        for mod in (bunny, ga4, gsc):
            for host in mod.HOSTS:
                self.assertNotIn("/", host)
                self.assertNotIn(":", host)

    def test_no_write_operations(self):
        for mod in (bunny, ga4, gsc):
            for name in mod.OPS:
                for verb in ("create", "update", "delete", "submit", "purge", "block"):
                    self.assertNotIn(verb, name)


if __name__ == "__main__":
    unittest.main()
