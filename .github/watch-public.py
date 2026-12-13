#!/usr/bin/env python3
"""Independent HTTPS probes. Run without credentials on a separate host.

The endpoint list is pinned so repository edits cannot introduce arbitrary
targets on the monitoring host. Reconcile with .upptimerc.yml on rollout.
"""
import concurrent.futures
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

PAGES = [
    "https://checkyourdraft.com/",
    "https://api.checkyourdraft.com/health",
    "https://wksolutions.de/",
    "https://www.swipephotos.com/",
    "https://dejavue.app/",
    "https://www.bloatless.app/",
    "https://www.conferencedeadlines.com/",
    "https://ai-cards.org/",
    "https://citeassist.uni-goettingen.de/",
    "https://jpwahle.github.io/apple-mail-ai-plugin/",
    "https://stats.getemailverified.com/stats/current",
    "https://mensa.larskaesberg.de",
    "https://supplementprice.app/",
    "https://printercartridgeprices.com/",
    "https://powerbankprice.com/",
    "https://memoryprices.app/",
    "https://solarpanelprices.app/",
    "https://coffeeprices.app/",
    "https://petfoodprices.app/",
    "https://razorbladeprices.com/",
    "https://contactlensprice.com/",
    "https://officesquats.app/",
    "https://useclearing.com/",
    "https://dash.wksolutions.de/healthz",
    "https://wksolutions.de/healthz"
]
PRICES = {
    "www.supplementprice.app": "supplements",
    "www.printercartridgeprices.com": "printercartridges",
    "www.powerbankprice.com": "powerbanks",
    "www.memoryprices.app": "memory",
    "www.solarpanelprices.app": "solarpanels",
    "www.coffeeprices.app": "coffee",
    "www.petfoodprices.app": "petfood",
    "www.razorbladeprices.com": "razorblades",
    "www.contactlensprice.com": "contactlenses"
}
TARGETS = PAGES + ["https://" + h + "/api/health" for h in PRICES]


def validate(url, status, final_url, data):
    host = urlsplit(url).hostname
    final = urlsplit(final_url)
    if status != "200":
        return "HTTP-" + status
    if not data.strip():
        return "empty-response"
    if final.scheme != "https" or not final.hostname:
        return "unexpected-redirect"
    # Several sites canonicalize the apex to www (or the reverse).
    if final.hostname.removeprefix("www.") != host.removeprefix("www."):
        return "unexpected-redirect"
    if url.endswith("/healthz") and (final.hostname != host or final.path != "/healthz"):
        return "wrong-health-route"
    if url.endswith("/api/health"):
        if final.hostname != host or final.path != "/api/health":
            return "wrong-health-route"
        obj = json.loads(data)
        if obj.get("ok") is not True:
            return "database-failed"
        if obj.get("site") != PRICES[host] or not any(
            x.get("host") == host and x.get("id") == PRICES[host] for x in obj.get("sites", [])
        ):
            return "wrong-site"
    if url.endswith("/healthz") and data.strip().lower() != b"ok":
        return "unexpected-health-response"
    return None


def check(url):
    try:
        p = subprocess.run(
            ["/usr/bin/curl", "-q", "--proto", "=https", "--proto-redir", "=https",
             "-sL", "--compressed", "--connect-timeout", "4", "--max-time", "9", "--max-redirs", "4",
             "--max-filesize", "4194304", "-A", "WK-Public-Monitor/1.0", "-w", "\n%{http_code} %{url_effective}", url],
            capture_output=True, timeout=11,
        )
        if p.returncode:
            return "curl-" + str(p.returncode)
        data, _, meta = p.stdout.rpartition(b"\n")
        return validate(url, *meta.decode().split(" ", 1), data)
    except (ValueError, KeyError, TypeError, AttributeError, OSError, subprocess.SubprocessError):
        return "invalid-response"


def run(probe=check, pause=time.sleep):
    pending = TARGETS
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for attempt in range(2):
            errors = {url: reason for url, reason in zip(pending, pool.map(probe, pending)) if reason}
            if not errors or attempt:
                return errors
            pending = list(errors)
            pause(10)


def save(path, text):
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as file:
        file.write(text)
    os.replace(file.name, path)


def main():
    failed = run()
    stamp = int(time.time())
    summary = [str(stamp), str(len(failed)), str(len(TARGETS))]
    for url, problem in failed.items():
        summary.append(urlsplit(url).hostname + urlsplit(url).path + "=" + problem)
    line = " ".join(summary)
    if len(sys.argv) > 1:
        directory = Path(sys.argv[1])
        save(directory / "last.json", json.dumps(dict(at=stamp, checked=len(TARGETS), failures=failed)) + "\n")
        save(directory / "state", line + "\n")
        if len(sys.argv) > 2:
            save(Path(sys.argv[2]) / "state", line + "\n")
    print(line)
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
