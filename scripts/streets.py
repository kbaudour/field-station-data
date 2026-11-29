"""Roll trees up by street for the street profile pages.

Usage:
    python scripts/streets.py [snapshot.json]

Writes derived/streets.json: one entry per street with its tree count,
species mix, condition mix, biggest tree and note counts. Park trees are
left out, so a street's profile is its street trees only. No house numbers.
"""

import collections
import json
import statistics
import sys

from fs_common import COND, POOR_OR_WORSE, ROOT, load_snapshot, species_name, street_name, tree_card


def slug(s):
    return "".join(c if c.isalnum() else "-" for c in s.lower()).strip("-").replace("--", "-")


def main():
    path, snap = load_snapshot(sys.argv[1] if len(sys.argv) > 1 else None)
    sp = snap["domains"]["SPECIES"]
    notes_path = ROOT / "derived" / "tree_notes.json"
    notes = {n["id"]: n for n in json.loads(notes_path.read_text())["notes"]} if notes_path.exists() else {}

    by = collections.defaultdict(list)
    for f in snap["features"]:
        if f.get("STREET_NAME") and not f.get("PARK_BUILDING"):
            by[street_name(f["STREET_NAME"])].append(f)

    streets = []
    for name, fs in by.items():
        spc = collections.Counter(f["SPECIES"] for f in fs)
        cats = collections.Counter(c for f in fs for c in notes.get(f["OBJECTID"], {}).get("categories", []))
        big = max(fs, key=lambda f: f["DIAMETER"] or 0)
        streets.append({
            "street": name,
            "slug": slug(name),
            "trees": len(fs),
            "species": len(spc),
            "top_species": [{"species": species_name(sp.get(c, c)), "count": n} for c, n in spc.most_common(5)],
            "median_diameter_in": statistics.median(f["DIAMETER"] or 0 for f in fs),
            "biggest": tree_card(big, sp),
            "condition": {COND.get(k, "Unknown"): v for k, v in
                          collections.Counter(f.get("Condshort") for f in fs).most_common()},
            "poor_or_worse_pct": round(sum(1 for f in fs if f.get("Condshort") in POOR_OR_WORSE) / len(fs) * 100, 1),
            "notes": dict(cats),
        })
    streets.sort(key=lambda s: -s["trees"])
    out = {"snapshot": path.name, "count": len(streets), "streets": streets}
    (ROOT / "derived" / "streets.json").write_text(json.dumps(out, separators=(",", ":")))
    print(f"{len(streets)} streets, {sum(s['trees'] for s in streets)} street trees")
    for s in streets[:5]:
        print(f"  {s['street']:<14} {s['trees']:>4} trees  {s['species']:>3} species  biggest {s['biggest']['diameter_in']:g} in")


if __name__ == "__main__":
    main()
