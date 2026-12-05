"""Write the dog-walk map layers for Google My Maps.

Usage:
    python scripts/walk_map.py [snapshot.json]

Writes one CSV per layer to derived/walk-map/. Import each file into its own
layer in My Maps, with lat and lon as the position and name as the title.
My Maps takes up to 2,000 rows per import.

Pins carry the species, the city's diameter, the old label's diameter and
what to check. Places are a park or a street name, never a house number.
Note text is never copied onto a pin, because some notes name residents.
"""

import csv
import json
import random
import sys

from fs_common import ROOT, load_snapshot

OUT = ROOT / "derived" / "walk-map"
SEED = 20261205
FIELDS = ["name", "lat", "lon", "check", "species", "city_in", "old_label_in", "place", "tree_id"]

FIELD_DAY = {
    146146: "Champion shot. Widest listed in Colorado is 28 in.",
    150928: "Champion shot. Widest listed is 38.4 in.",
    151036: "Big elm. Measure from two sides.",
    153508: "Inspection date says Oct 30, 2029. Photo for the plaque.",
    153510: "Inspection date says Oct 30, 2029. Photo for the plaque.",
    153624: "Inspection date says Oct 30, 2029. Photo for the plaque.",
    152013: "Check it is one trunk. Could beat the state champion.",
    152012: "Left as a wildlife tree. Photo what lives in it.",
    146922: "Ghost. Was a 26 in silver maple. Look for a stump.",
    146924: "Ghost. Was a 24 in bur oak. Look for a stump.",
    262245: "Listed at 2 in since 2018. Measure it.",
    148137: "Champion shot. Widest listed is 25.6 in.",
    152497: "120 in, or a typo? 87 in would be the next widest.",
    159109: "Old label says 12 in, now 18. Check the species too.",
}

STORY_TAGS = {
    "swing": "Swing note. Still hanging?",
    "rope ladder": "Rope ladder note. Still there?",
    "slack line": "Slack line note. Still used?",
    "lights": "Lights note. Still strung?",
    "birdhouses": "Birdhouse note. Still up?",
    "things attached": "Something attached. What is it?",
    "beaver": "Beaver note. Look for chew marks.",
    "woodpecker": "Woodpecker note. Look for holes.",
    "squirrel": "Squirrel note. Look for a nest.",
    "nests": "Nest note. Still there?",
    "bees": "Bee note. Look from a distance.",
    "wildlife tree": "Left as a wildlife tree. Who lives there?",
    "cavity": "Cavity note. Photo it.",
    "lightning": "Lightning note. Look for the scar.",
    "fire scar": "Fire scar note. Photo it.",
    "stabbed": "Something stabbed into it. Still there?",
    "double tree": "Double tree note. Photo it.",
    "fallen or stump": "Listed as fallen or a stump. What stands there now?",
    "transplanted": "Transplanted note. Did it take?",
}


def num(v):
    return "" if v in (None, "") else (int(v) if float(v).is_integer() else v)


def write(name, rows):
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / name, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"{name}: {len(rows)}")


def main():
    path, _ = load_snapshot(sys.argv[1] if len(sys.argv) > 1 else None)
    trees = {int(r["id"]): r for r in csv.DictReader(open(ROOT / "derived" / "trees.csv"))}
    used = set()

    def pin(tid, check):
        r = trees.get(int(tid))
        if not r or not r["lat"]:
            return None
        used.add(int(tid))
        city = num(r["diameter"])
        return {
            "name": f"{r['species']}, {city} in" if city != "" else r["species"],
            "lat": r["lat"], "lon": r["lon"], "check": check,
            "species": r["species"], "city_in": city, "old_label_in": num(r["old_diameter"]),
            "place": r["park"] or (f"{r['street']} (street tree)" if r["street"] else ""),
            "tree_id": tid,
        }

    def layer(items):
        return [p for p in (pin(t, c) for t, c in items) if p]

    write("1-field-day.csv", layer(FIELD_DAY.items()))

    champs = json.loads((ROOT / "derived" / "champions.json").read_text())
    write("2-champion-contenders.csv", layer(
        (c["id"], f"Champion contender. On the state list this species runs "
                  f"{c['smallest_listed_dbh_in']} to {c['top_listed_dbh_in']} in.")
        for c in champs["shortlist"] if not c["multi_stem"] and c["id"] not in used))

    odd = json.loads((ROOT / "derived" / "oddities.json").read_text())
    write("3-ghost-trees.csv", layer(
        (g["id"], f"Ghost. Was {g['was_label'].title()} at {num(g['was_diameter_in'])} in. Look for a stump.")
        for g in odd["ghost_trees"]["trees"] if g["id"] not in used))

    notes = json.loads((ROOT / "derived" / "tree_notes.json").read_text())["notes"]
    story = {}
    for n in notes:
        if "resident" in " ".join(n["tags"]) or n["id"] in used:
            continue
        for tag in n["tags"]:
            if tag in STORY_TAGS:
                story.setdefault(n["id"], STORY_TAGS[tag])
    write("4-story-trees.csv", layer(story.items()))

    rng = random.Random(SEED)
    two = sorted(t for t, r in trees.items() if r["diameter"] in ("2", "2.0") and not r["inspected"]
                 and r["lat"] and t not in used)
    write("5-two-inch-never-measured.csv", layer(
        (t, "Listed at 2 in and never inspected. How wide is it now?") for t in rng.sample(two, 400)))

    rest = sorted(t for t, r in trees.items() if r["lat"] and t not in used)
    write("6-check-sample.csv", layer(
        (t, "Random check. Is it here, the right species, about the listed size?") for t in rng.sample(rest, 200)))


if __name__ == "__main__":
    main()
