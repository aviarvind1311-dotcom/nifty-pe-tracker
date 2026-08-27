#!/usr/bin/env python3
"""
Fetch trailing P/E for six NSE broad-market indices from niftyindices.com
and append a dated row to nifty_pe.csv.
"""

import csv
import json
import os
import sys
import time
from datetime import datetime, timezone, timedelta

import requests

CSV_PATH = "nifty_pe.csv"

INDEX_MAP = {
    "Nifty50":       "NIFTY 50",
    "Nifty100":      "NIFTY 100",
    "Nifty500":      "NIFTY 500",
    "NiftyMidcap":   "NIFTY MIDCAP 150",
    "NiftySmallcap": "NIFTY SMALLCAP 250",
    "NiftyMicrocap": "NIFTY MICROCAP 250",
}
HEADERS = ["Date"] + list(INDEX_MAP.keys())

PE_URL   = "https://www.niftyindices.com/Backpage.aspx/getHistoricalPBPEDiv"
BOOT_URL = "https://www.niftyindices.com/reports/historical-data"

IST = timezone(timedelta(hours=5, minutes=30))

BROWSER_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/149.0.0.0 Safari/537.36"),
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Accept-Language": "en-US,en;q=0.9",
    "Content-Type": "application/json; charset=UTF-8",
    "X-Requested-With": "XMLHttpRequest",
    "Referer": BOOT_URL,
    "Origin": "https://www.niftyindices.com",
}


def make_session():
    s = requests.Session()
    s.headers.update(BROWSER_HEADERS)
    try:
        s.get(BOOT_URL, timeout=5)
    except requests.RequestException as e:
        print(f"[bootstrap] skipped ({e}); continuing without cookies", flush=True)
    return s


def fetch_one(session, index_name):
    end   = datetime.now(IST).strftime("%d-%b-%Y")
    start = (datetime.now(IST) - timedelta(days=10)).strftime("%d-%b-%Y")

    cinfo = ("{'name':'%s','startDate':'%s','endDate':'%s','indexName':'%s'}"
             % (index_name, start, end, index_name))
    payload = json.dumps({"cinfo": cinfo})

    for attempt in range(1, 4):
        try:
            r = session.post(PE_URL, data=payload, timeout=15)
            r.raise_for_status()
            outer = r.json()
            rows = json.loads(outer["d"])
            if not rows:
                print(f"[{index_name}] empty result", flush=True)
                return None
            row0 = rows[0]
            for k in ("pe", "PE", "Pe", "PERatio", "peRatio"):
                if k in row0 and str(row0[k]).strip():
                    return float(row0[k])
            print(f"[{index_name}] no P/E field found; keys={list(row0.keys())}",
                  flush=True)
            return None
        except (requests.RequestException, ValueError, KeyError) as e:
            print(f"[{index_name}] attempt {attempt} failed: {e}", flush=True)
            time.sleep(2 * attempt)
    return None


def main():
    today = datetime.now(IST).strftime("%Y-%m-%d")

    if not os.path.exists(CSV_PATH):
        with open(CSV_PATH, "w", newline="") as f:
            csv.writer(f).writerow(HEADERS)

    with open(CSV_PATH, newline="") as f:
        rows = list(csv.reader(f))
    if len(rows) > 1 and rows[-1] and rows[-1][0] == today:
        print(f"Row for {today} already exists; nothing to do.", flush=True)
        return

    session = make_session()
    out = [today]
    got_any = False
    for col, idx_name in INDEX_MAP.items():
        pe = fetch_one(session, idx_name)
        out.append("" if pe is None else round(pe, 2))
        if pe is not None:
            got_any = True
        print(f"{col:14s} -> {pe}", flush=True)
        time.sleep(1)

    if not got_any:
        print("ERROR: every index failed — not writing a blank row.", flush=True)
        sys.exit(1)

    with open(CSV_PATH, "a", newline="") as f:
        csv.writer(f).writerow(out)
    print("Appended:", out, flush=True)


if __name__ == "__main__":
    main()
