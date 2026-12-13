"""Verify the database and host mapping while the existing Uptime job checks landing pages."""
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

SITES = {
    "www.supplementprice.app": "supplements",
    "www.printercartridgeprices.com": "printercartridges",
    "www.powerbankprice.com": "powerbanks",
    "www.memoryprices.app": "memory",
    "www.solarpanelprices.app": "solarpanels",
    "www.coffeeprices.app": "coffee",
    "www.petfoodprices.app": "petfood",
    "www.razorbladeprices.com": "razorblades",
    "www.contactlensprice.com": "contactlenses",
}


def check(host):
    # A running server intentionally keeps HTTP 200 on database failure so cached pages stay up.
    try:
        out = subprocess.run(
            ["curl", "-q", "--proto", "=https", "--silent", "--max-time", "8",
             "--max-filesize", "262144", "--write-out", "\n%{http_code}",
             f"https://{host}/api/health"],
            capture_output=True, timeout=10,
        )
        if out.returncode:
            return f"curl exit {out.returncode}"
        body, _, code = out.stdout.rpartition(b"\n")
        if code != b"200":
            return "unexpected HTTP status"
        data = json.loads(body)
        if data.get("ok") is not True:
            return "database probe failed"
        site = SITES[host]
        if data.get("site") != site or not any(
            row.get("id") == site and row.get("host") == host for row in data["sites"]
        ):
            return "site or host mismatch"
    except (ValueError, KeyError, TypeError, AttributeError, OSError, subprocess.SubprocessError):
        return "missing or invalid health response"
    return None


def main():
    pending = list(SITES)
    with ThreadPoolExecutor(max_workers=2) as pool:
        for attempt in range(2):
            errors = dict(zip(pending, pool.map(check, pending)))
            pending = [host for host, problem in errors.items() if problem]
            if not pending:
                print(f"Verified database health and host routing for {len(SITES)} sites")
                return 0
            if attempt == 0:
                time.sleep(8)
    for host in pending:
        print(f"::error::{host} {errors[host]} on both attempts")
    return 1


if __name__ == "__main__":
    sys.exit(main())
