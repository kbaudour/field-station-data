"""Pull every feature from an ArcGIS MapServer layer and save a dated snapshot.

Usage:
    python scripts/pull_layer.py --url <layer url> --out snapshots/trees

The script asks the layer for all object ids, then fetches features in
chunks by id. That works whether or not the server supports paging.
Points are saved as lat and lon. Polygons keep their rings in lat/lon.
Date fields are converted from epoch milliseconds to ISO dates.
"""

import argparse
import datetime as dt
import json
import pathlib
import sys
import time
from zoneinfo import ZoneInfo

import requests

CHUNK = 500
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    )
}


def get(session, url, **params):
    params["f"] = "json"
    for attempt in range(4):
        try:
            r = session.post(url, data=params, headers=HEADERS, timeout=60)
            r.raise_for_status()
            body = r.json()
            if "error" in body:
                raise RuntimeError(body["error"])
            return body
        except Exception as e:
            if attempt == 3:
                raise
            print(f"Retrying after error: {e}", file=sys.stderr)
            time.sleep(2 ** attempt * 3)


def iso(ms):
    if ms is None:
        return None
    return dt.datetime.fromtimestamp(ms / 1000, tz=dt.timezone.utc).strftime("%Y-%m-%d")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="Layer URL ending in /MapServer/<n>")
    ap.add_argument("--out", required=True, help="Folder for the dated snapshot")
    args = ap.parse_args()

    s = requests.Session()
    meta = get(s, args.url)
    fields = [f["name"] for f in meta.get("fields", [])]
    date_fields = {f["name"] for f in meta.get("fields", []) if f["type"] == "esriFieldTypeDate"}
    oid_field = meta.get("objectIdField") or next(
        f["name"] for f in meta["fields"] if f["type"] == "esriFieldTypeOID"
    )

    ids = sorted(get(s, args.url + "/query", where="1=1", returnIdsOnly="true")["objectIds"] or [])
    print(f"{meta.get('name')}: {len(ids)} features")

    features = []
    for i in range(0, len(ids), CHUNK):
        chunk = ids[i : i + CHUNK]
        body = get(
            s,
            args.url + "/query",
            objectIds=",".join(map(str, chunk)),
            outFields="*",
            outSR="4326",
            returnGeometry="true",
        )
        for f in body.get("features", []):
            row = dict(f.get("attributes", {}))
            for k in date_fields & row.keys():
                row[k] = iso(row[k])
            g = f.get("geometry") or {}
            if "x" in g:
                row["lon"] = round(g["x"], 6)
                row["lat"] = round(g["y"], 6)
            elif "rings" in g:
                row["rings"] = [[[round(x, 6), round(y, 6)] for x, y in ring] for ring in g["rings"]]
            features.append(row)
        print(f"  {len(features)} / {len(ids)}")

    if len(features) != len(ids):
        sys.exit(f"Expected {len(ids)} features, got {len(features)}")

    today = dt.datetime.now(ZoneInfo("America/Denver")).strftime("%Y-%m-%d")
    out_dir = pathlib.Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{today}.json"
    # Coded value domains turn codes like COTPLN into names like Plains Cottonwood
    domains = {}
    for f in meta.get("fields", []):
        dom = f.get("domain") or {}
        if dom.get("type") == "codedValue":
            domains[f["name"]] = {str(c["code"]): c["name"] for c in dom.get("codedValues", [])}
    for t in meta.get("types") or []:
        for name, dom in (t.get("domains") or {}).items():
            if dom.get("type") == "codedValue":
                domains.setdefault(name, {}).update({str(c["code"]): c["name"] for c in dom.get("codedValues", [])})

    snapshot = {
        "source": args.url,
        "layer": meta.get("name"),
        "pulled_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "id_field": oid_field,
        "count": len(features),
        "fields": fields,
        "domains": domains,
        "features": features,
    }
    path.write_text(json.dumps(snapshot, separators=(",", ":")))
    print(f"Saved {path} ({path.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
