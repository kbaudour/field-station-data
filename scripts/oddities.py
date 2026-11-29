"""Count the data oddities behind the lesson series.

Usage:
    python scripts/oddities.py [snapshot.json]

Writes derived/oddities.json. Each block is one oddity with the counts a
lesson needs, so no post has to quote a number that isn't computed here.

The fossil layer is the ADDRQUAL field. It holds a text label such as
"Oak Bur / Rating: Poor / Diameter: 2" that froze an earlier reading of the
tree. The live DIAMETER and Condshort fields have moved on since.
"""

import collections
import json
import re
import statistics
import sys

from fs_common import COND, ROOT, load_snapshot, species_name, tree_card

FOSSIL = re.compile(r"^(?P<species>.*?)\s*/\s*Rating:\s*(?P<rating>[A-Za-z ]+?)\s*/\s*Diameter:\s*(?P<diameter>[\d.]+)")
GHOST_DROP_IN = 10


def fossil(f):
    m = FOSSIL.match(f.get("ADDRQUAL") or "")
    if not m:
        return None
    return {"species": m["species"].strip(), "rating": m["rating"].strip().title().replace("Very Poor", "Very poor"),
            "diameter": float(m["diameter"])}


def year(value):
    return (value or "")[:4] or "none"


def main():
    path, snap = load_snapshot(sys.argv[1] if len(sys.argv) > 1 else None)
    F = snap["features"]
    sp = snap["domains"]["SPECIES"]
    C = collections.Counter

    # Fossil layer
    pairs = [(f, fossil(f)) for f in F]
    pairs = [(f, o) for f, o in pairs if o and f.get("DIAMETER") is not None]
    gains = [f["DIAMETER"] - o["diameter"] for f, o in pairs]
    label_years = C(year(f.get("LAST_UPDATE")) for f, _ in pairs)
    shifts = C((o["rating"], COND.get(f.get("Condshort"), "Unknown")) for f, o in pairs)
    rated = {"Dead", "Very poor", "Poor", "Fair", "Good", "Excellent"}
    rank = {"Dead": 1, "Very poor": 2, "Poor": 3, "Fair": 4, "Good": 5, "Excellent": 6}
    both = [(a, b, n) for (a, b), n in shifts.items() if a in rated and b in rated]

    ghosts = []
    for f, o in pairs:
        drop = o["diameter"] - f["DIAMETER"]
        if drop >= GHOST_DROP_IN:
            card = tree_card(f, sp)
            card.update({"was_label": o["species"], "was_diameter_in": o["diameter"],
                         "drop_in": drop, "inspected": f.get("DATE_INSPECTED")})
            ghosts.append(card)
    ghosts.sort(key=lambda g: -g["drop_in"])

    # Staleness
    two = [f for f in F if f.get("DIAMETER") == 2]
    inspected = C(year(f.get("DATE_INSPECTED")) for f in F)

    # Blanks
    def kinds(field):
        names = {None: "null", "": "empty string"}
        c = C(f.get(field) for f in F)
        return {names.get(k, "whitespace" if isinstance(k, str) and not k.strip() else str(k)): n
                for k, n in c.most_common()}

    excellent = [f for f in F if f.get("Condshort") == 6]
    letters_path = ROOT / "derived" / "inspector_letters.json"
    letters = json.loads(letters_path.read_text()) if letters_path.exists() else {}

    out = {
        "snapshot": path.name,
        "trees": len(F),
        "fossil_layer": {
            "what": "ADDRQUAL holds an older text label with a rating and a diameter. The live fields have changed since.",
            "label_last_updated": dict(sorted(label_years.items())),
            "trees_with_label": len(pairs),
            "wider_now": sum(g > 0 for g in gains),
            "same": sum(g == 0 for g in gains),
            "narrower_now": sum(g < 0 for g in gains),
            "median_gain_in": statistics.median(gains),
            "gain_counts": {str(int(k)): n for k, n in sorted(C(max(-10, min(15, round(g))) for g in gains).items())},
            "caveat": "The label's own date is unknown. Its last update stamp is from 2013 or 2014, so the old reading is that old or older.",
        },
        "rating_shift": {
            "what": "Old label rating against the live rating, for trees that have both.",
            "moved_down": sum(n for a, b, n in both if rank[b] < rank[a]),
            "moved_up": sum(n for a, b, n in both if rank[b] > rank[a]),
            "unchanged": sum(n for a, b, n in both if a == b),
            "good_to_fair": shifts[("Good", "Fair")],
            "fair_to_good": shifts[("Fair", "Good")],
            "pairs": [{"was": a, "now": b, "trees": n} for (a, b), n in shifts.most_common(20)],
            "caveat": "A different inspector did most of the later ratings, so a slide can be the trees or the rater.",
        },
        "ghost_trees": {
            "what": f"Trunks that got narrower by {GHOST_DROP_IN} inches or more. Most likely the old tree came down and its record was reused.",
            "count": len(ghosts),
            "dropped_20_or_more": sum(g["drop_in"] >= 20 for g in ghosts),
            "trees": ghosts,
        },
        "stale_readings": {
            "last_inspected_by_year": dict(sorted(inspected.items())),
            "never_inspected": inspected["none"],
            "two_inch_trees": len(two),
            "two_inch_never_inspected": sum(1 for f in two if not f.get("DATE_INSPECTED")),
            "no_created_date": sum(1 for f in F if not f.get("created_date")),
        },
        "codes_out_of_order": {
            "codes": {str(k): v for k, v in sorted(COND.items())},
            "counts": {COND[k]: n for k, n in sorted(C(f.get("Condshort") for f in F if f.get("Condshort")).items())},
            "excellent_by_inspector": dict(C(letters.get(f.get("last_edited_user"), "?") for f in excellent).most_common()),
        },
        "kinds_of_blank": {
            "IRRIGATED": kinds("IRRIGATED"),
            "TREATED": kinds("TREATED"),
            "WORK_NEEDS": kinds("WORK_NEEDS"),
            "tree_value_nonzero": sum(1 for f in F if f.get("TREE_VALUE")),
        },
        "record_date_vs_tree": {
            "what": "created_date is when the record was typed in, not when the tree was planted.",
            "biggest_days": [{"day": d, "records": n} for d, n in C(f["created_date"] for f in F if f.get("created_date")).most_common(5)],
            "housing_authority_batch": sum(1 for f in F if (f.get("Maintenance_Area") or "").startswith("LHA")),
            "housing_authority_labeled_park": sum(1 for f in F if (f.get("Maintenance_Area") or "").startswith("LHA")
                                                  and f.get("MANAGEMENT_AREA") == "PARK"),
        },
    }
    dest = ROOT / "derived" / "oddities.json"
    dest.write_text(json.dumps(out, indent=1))
    fl = out["fossil_layer"]
    print(f"Fossil labels on {fl['trees_with_label']} trees: {fl['wider_now']} wider, {fl['same']} same, "
          f"{fl['narrower_now']} narrower. {len(ghosts)} ghosts.")


if __name__ == "__main__":
    main()
