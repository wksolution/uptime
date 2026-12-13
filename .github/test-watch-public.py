"""Offline regression checks for the independent monitor."""
from collections import Counter
import json
from pathlib import Path
from runpy import run_path
import unittest

here = Path(__file__).resolve().parent
watch = run_path(str(here / "watch-public.py"))
validate = watch["validate"]


class PublicMonitor(unittest.TestCase):
    def test_upptime_inventory(self):
        lines = (here.parent / ".upptimerc.yml").read_text().splitlines()
        urls = [s.split("url: ", 1)[1] for s in lines if s.startswith("    url: ")]
        self.assertEqual(len(urls), 23)
        self.assertEqual(set(urls) - set(watch["PAGES"]), set())
        self.assertEqual(len(set(watch["TARGETS"])), 34)
        self.assertEqual(len(watch["TARGETS"]), 34)

    def test_redirect(self):
        url = "https://example.com/"
        self.assertIsNone(validate(url, "200", "https://www.example.com/de", b"page"))
        for final in ["http://example.com/", "https://example.com.invalid/", "https://other.invalid/"]:
            self.assertEqual(validate(url, "200", final, b"page"), "unexpected-redirect")

    def test_health(self):
        url = "https://example.com/healthz"
        self.assertIsNone(validate(url, "200", url, b"ok\n"))
        for code, final, body in [("503", url, b"ok"), ("200", url, b" "), ("200", url, b"login"),
                                  ("200", url + "/login", b"ok")]:
            self.assertTrue(validate(url, code, final, body))

    def test_database_and_tenant(self):
        host, site = next(iter(watch["PRICES"].items()))
        url = "https://" + host + "/api/health"
        data = dict(ok=True, site=site, sites=[dict(host=host, id=site)])
        self.assertIsNone(validate(url, "200", url, json.dumps(data).encode()))
        for change in (dict(ok=False), dict(ok=1), dict(site="other"), dict(sites=[]),
                       dict(sites=[dict(host="wrong", id=site)])):
            self.assertTrue(validate(url, "200", url, json.dumps({**data, **change}).encode()))
        self.assertTrue(validate(url, "200", url + "/other", json.dumps(data).encode()))

    def test_retry_only_failures_once(self):
        urls = watch["TARGETS"]
        calls = Counter()
        waits = []

        def probe(url):
            calls[url] += 1
            if url == urls[0] or (url == urls[1] and calls[url] == 1):
                return "temporary"

        self.assertEqual(watch["run"](probe, waits.append), {urls[0]: "temporary"})
        self.assertEqual(waits, [10])
        self.assertEqual(calls, Counter(urls + urls[:2]))


if __name__ == "__main__":
    unittest.main()
