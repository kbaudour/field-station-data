"""Pull daily snowpack and creek flow for the water pillar.

Usage:
    python scripts/pull_water.py            # update every series
    python scripts/pull_water.py --full     # refetch full history

Each series lives in one CSV of date,value under snapshots/water/. A normal
run refetches the last 30 days and merges, because provisional values get
revised. Then it writes derived/water_latest.json: each series' latest value
beside the median for the same day of the year.

Sources
  Snow water equivalent (inches), NRCS SNOTEL, AWDB REST API.
  Creek flow (cubic feet per second), USGS Water Data OGC API and Colorado DWR.

USGS 06725450, St. Vrain below Longmont, stopped reporting in September 2015.
Its history, 2013 flood included, is kept as an archive and pulled with --full.
"""

import argparse
import csv
import datetime as dt
import json
import statistics
import sys
import time
from collections import defaultdict

import requests

from fs_common import ROOT

SNOW = {
    "lake-irene": ("565:CO:SNTL", "Lake Irene", "Colorado River headwaters, west of the Divide, 10,680 ft"),
    "wild-basin": ("1042:CO:SNTL", "Wild Basin", "St. Vrain headwaters, 9,410 ft"),
    "copeland-lake": ("412:CO:SNTL", "Copeland Lake", "St. Vrain headwaters, 8,570 ft"),
    "niwot": ("663:CO:SNTL", "Niwot", "Boulder Creek headwaters"),
}
FLOW = {
    "st-vrain-hwy-119": ("usgs", "USGS-06730525", "St. Vrain Creek below Boulder Creek at Hwy 119"),
    "left-hand-hover": ("usgs", "USGS-06724970", "Left Hand Creek at Hover Road"),
    "st-vrain-lyons": ("dwr", "SVCLYOCO", "St. Vrain Creek at Lyons"),
    "st-vrain-below-longmont": ("usgs-archive", "USGS-06725450", "St. Vrain Creek below Longmont, retired 2015"),
}
USGS = "https://api.waterdata.usgs.gov/ogcapi/v1/collections/daily/items"
AWDB = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data"
PEAKS = {
    "st-vrain-below-longmont": ("USGS-06725450", "St. Vrain Creek below Longmont"),
    "st-vrain-lyons-usgs": ("USGS-06724000", "St. Vrain Creek at Lyons"),
    "st-vrain-hwy-119": ("USGS-06730525", "St. Vrain Creek below Boulder Creek at Hwy 119"),
    "left-hand-hover": ("USGS-06724970", "Left Hand Creek at Hover Road"),
}
USGS_PEAKS = "https://api.waterdata.usgs.gov/ogcapi/v1/collections/peaks/items"
DWR = "https://dwr.state.co.us/Rest/GET/api/v2/surfacewater/surfacewatertsday/"
OUT = ROOT / "snapshots" / "water"


def get(url, params):
    for attempt in range(4):
        try:
            r = requests.get(url, params=params, timeout=90)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            if attempt == 3:
                raise
            print(f"  retry after {e}", file=sys.stderr)
            time.sleep(3 * 2 ** attempt)


def fetch_snow(triplet, start, end):
    body = get(AWDB, {"stationTriplets": triplet, "elements": "WTEQ", "duration": "DAILY",
                      "beginDate": start.isoformat(), "endDate": end.isoformat()})
    vals = body[0]["data"][0]["values"] if body and body[0].get("data") else []
    return {v["date"][:10]: v["value"] for v in vals if v.get("value") is not None}


def fetch_usgs(site, start, end):
    out, url = {}, USGS
    params = {"monitoring_location_id": site, "parameter_code": "00060", "statistic_id": "00003",
              "time": f"{start.isoformat()}/{end.isoformat()}", "limit": 10000, "f": "json",
              "properties": "time,value"}
    while url:
        body = get(url, params)
        for f in body.get("features", []):
            p = f["properties"]
            if p.get("value") not in (None, ""):
                out[p["time"][:10]] = float(p["value"])
        url = next((l["href"] for l in body.get("links", []) if l.get("rel") == "next"), None)
        params = None
    return out


def fetch_dwr(abbrev, start, end):
    body = get(DWR, {"format": "json", "abbrev": abbrev, "pageSize": 50000,
                     "min-measDate": start.strftime("%m/%d/%Y"), "max-measDate": end.strftime("%m/%d/%Y")})
    return {r["measDate"][:10]: r["value"] for r in body.get("ResultList", []) if r.get("value") is not None}


def fetch_peaks(site):
    body = get(USGS_PEAKS, {"monitoring_location_id": site, "parameter_code": "00060", "limit": 1000, "f": "json"})
    rows = []
    for f in body.get("features", []):
        p = f["properties"]
        if p.get("value") not in (None, ""):
            q = p.get("qualifier")
            rows.append({"date": p["time"][:10], "value": float(p["value"]),
                         "qualifier": ";".join(q) if isinstance(q, list) else (q or "")})
    return sorted(rows, key=lambda r: r["date"])


def load(path):
    if not path.exists():
        return {}
    with path.open() as fh:
        return {r["date"]: float(r["value"]) for r in csv.DictReader(fh)}


def save(path, series):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["date", "value"])
        for d in sorted(series):
            w.writerow([d, series[d]])


def summary(series):
    """Latest value beside the median of earlier years for the same month and day."""
    if not series:
        return None
    last = max(series)
    md = last[5:]
    year = int(last[:4])
    same_day = [v for d, v in series.items() if d[5:] == md and int(d[:4]) < year]
    med = statistics.median(same_day) if len(same_day) >= 5 else None
    return {"date": last, "value": series[last], "median_same_day": med,
            "pct_of_median": round(series[last] / med * 100) if med else None,
            "years_of_history": len(same_day), "first": min(series)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true")
    args = ap.parse_args()
    today = dt.date.today()
    latest = {"pulled_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "snow": {}, "flow": {}}

    for key, (triplet, name, about) in SNOW.items():
        path = OUT / "snow" / f"{key}.csv"
        series = load(path)
        start = dt.date(1975, 1, 1) if args.full or not series else today - dt.timedelta(days=30)
        series.update(fetch_snow(triplet, start, today))
        save(path, series)
        latest["snow"][key] = {"name": name, "about": about, "unit": "inches of snow water", "source": f"NRCS SNOTEL {triplet}",
                               **(summary(series) or {})}
        print(f"snow {key}: {len(series)} days, latest {latest['snow'][key].get('date')} = {latest['snow'][key].get('value')}")

    for key, (kind, site, name) in FLOW.items():
        path = OUT / "flow" / f"{key}.csv"
        series = load(path)
        if kind == "usgs-archive" and series and not args.full:
            pass
        else:
            start = dt.date(1975, 1, 1) if args.full or not series else today - dt.timedelta(days=30)
            fetch = fetch_dwr if kind == "dwr" else fetch_usgs
            series.update(fetch(site, start, today))
            save(path, series)
        latest["flow"][key] = {"name": name, "unit": "cubic feet per second", "source": site,
                               "retired": kind == "usgs-archive", **(summary(series) or {})}
        print(f"flow {key}: {len(series)} days, latest {latest['flow'][key].get('date')} = {latest['flow'][key].get('value')}")

    # Annual peaks. The daily gauges failed during the September 2013 flood,
    # so the flood only survives in the peak records.
    peaks = []
    for key, (site, name) in PEAKS.items():
        rows = fetch_peaks(site)
        path = OUT / "peaks" / f"{key}.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["date", "value", "qualifier"])
            w.writeheader()
            w.writerows(rows)
        peaks += [{**r, "gauge": name, "source": site} for r in rows]
        print(f"peaks {key}: {len(rows)} years")
    top = sorted(peaks, key=lambda r: -r["value"])[:15]
    (ROOT / "derived" / "high_water.json").write_text(json.dumps(
        {"unit": "cubic feet per second", "note": "Annual peak flows. Qualifier codes are USGS peak codes.",
         "top": top}, indent=1))

    (ROOT / "derived" / "water_latest.json").write_text(json.dumps(latest, indent=1))


if __name__ == "__main__":
    main()
