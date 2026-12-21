"""Pull the daily Longmont pollen forecast from the Google Pollen API.

Usage:
    python scripts/pull_pollen.py                     # needs GOOGLE_POLLEN_KEY
    python scripts/pull_pollen.py --from-file r.json  # parse a saved response

The US has no free pollen history, so this logs Google's forecast every day.
Each run saves the raw response to snapshots/pollen/raw/<issued>.json and
merges its rows into snapshots/pollen/pollen.csv.

CSV columns
  issued      Denver date of the run.
  date        Date the reading is for.
  lead_days   date minus issued. Lead 0 is the closest thing to an observation.
  group       type (grass, tree, weed) or plant (oak, juniper ...).
  code        Google's code, e.g. TREE or JUNIPER.
  in_season   true, false or blank.
  upi         Universal Pollen Index, 0 to 5. Blank when Google omits it,
              which it does out of season when counts are low.
  category    Google's label for the UPI value.

The query uses the Longmont center point, never a home or collar location.
"""

import argparse
import csv
import datetime as dt
import json
import os
import sys
import time
from zoneinfo import ZoneInfo

import requests

from fs_common import ROOT

URL = "https://pollen.googleapis.com/v1/forecast:lookup"
LAT, LON = 40.17, -105.10
DAYS = 5
OUT = ROOT / "snapshots" / "pollen"
CSV = OUT / "pollen.csv"
FIELDS = ["issued", "date", "lead_days", "group", "code", "in_season", "upi", "category"]


def fetch(key):
    params = {"key": key, "location.latitude": LAT, "location.longitude": LON,
              "days": DAYS, "plantsDescription": "false", "languageCode": "en"}
    for attempt in range(4):
        try:
            r = requests.get(URL, params=params, timeout=60)
            if r.status_code in (400, 401, 403):
                sys.exit(f"Pollen API refused the request ({r.status_code}): {r.text[:300]}")
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            if attempt == 3:
                raise
            print(f"  retry after {type(e).__name__}", file=sys.stderr)
            time.sleep(3 * 2 ** attempt)


def rows(body, issued):
    out = []
    for day in body.get("dailyInfo", []):
        d = day["date"]
        date = dt.date(d["year"], d["month"], d["day"])
        lead = (date - issued).days
        for group, key in (("type", "pollenTypeInfo"), ("plant", "plantInfo")):
            for item in day.get(key, []):
                idx = item.get("indexInfo") or {}
                season = item.get("inSeason")
                out.append({
                    "issued": issued.isoformat(),
                    "date": date.isoformat(),
                    "lead_days": lead,
                    "group": group,
                    "code": item.get("code", ""),
                    "in_season": "" if season is None else str(season).lower(),
                    "upi": idx.get("value", ""),
                    "category": idx.get("category", ""),
                })
    return out


def merge(new):
    old = []
    if CSV.exists():
        with CSV.open() as f:
            old = list(csv.DictReader(f))
    issued = {r["issued"] for r in new}
    keep = [r for r in old if r["issued"] not in issued]
    allrows = sorted(keep + new, key=lambda r: (r["issued"], r["date"], r["group"], r["code"]))
    with CSV.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(allrows)
    return len(allrows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-file", help="parse a saved response instead of calling the API")
    ap.add_argument("--issued", help="override the issued date (YYYY-MM-DD)")
    args = ap.parse_args()

    issued = (dt.date.fromisoformat(args.issued) if args.issued
              else dt.datetime.now(ZoneInfo("America/Denver")).date())

    if args.from_file:
        with open(args.from_file) as f:
            body = json.load(f)
    else:
        key = os.environ.get("GOOGLE_POLLEN_KEY")
        if not key:
            sys.exit("GOOGLE_POLLEN_KEY is not set. Add it as a repository secret.")
        body = fetch(key)

    new = rows(body, issued)
    if not new:
        sys.exit("Response held no daily pollen rows.")

    (OUT / "raw").mkdir(parents=True, exist_ok=True)
    (OUT / "raw" / f"{issued.isoformat()}.json").write_text(json.dumps(body, indent=1) + "\n")
    total = merge(new)

    today = [r for r in new if r["lead_days"] == 0 and r["group"] == "type"]
    summary = ", ".join(f"{r['code'].lower()} {r['upi'] or '-'}" for r in today)
    print(f"{issued}: {len(new)} rows, {total} in CSV. Today: {summary}")


if __name__ == "__main__":
    main()
