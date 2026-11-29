"""Make a slim, readable CSV from a tree snapshot for notebooks.

Usage:
    python scripts/make_csv.py snapshots/trees/2026-11-27.json

Writes derived/trees.csv with names in place of codes, one row per tree.
Inspectors appear as letters only. derived/inspector_letters.json keeps
the letters stable from month to month.
"""

import csv
import re
import json
import pathlib
import string
import sys
from collections import Counter

COND = {1: "Dead", 2: "Poor", 3: "Fair", 4: "Good", 5: "Very poor", 6: "Excellent"}
def street_name(raw):
    # Title case, but keep ordinals like 21st lowercase
    s = (raw or "").title()
    return re.sub(r"(\d)(St|Nd|Rd|Th)\b", lambda m: m.group(1) + m.group(2).lower(), s)


COND_RANK = {"Excellent": 6, "Good": 5, "Fair": 4, "Poor": 3, "Very poor": 2, "Dead": 1}

# ADDRQUAL holds an older label, such as "Oak Bur / Rating: Poor / Diameter: 2"
OLD_LABEL = re.compile(r"Rating:\s*([A-Za-z ]+?)\s*/\s*Diameter:\s*([\d.]+)")


def old_reading(f):
    m = OLD_LABEL.search(f.get("ADDRQUAL") or "")
    if not m:
        return "", ""
    rating = m.group(1).strip().capitalize()
    return (rating if rating in COND_RANK else ""), int(float(m.group(2)))


def species_name(raw):
    s = raw or ""
    if s.isupper():
        s = s.title()
    if "," in s:
        genus, kind = [t.strip() for t in s.split(",", 1)]
        s = f"{kind} {genus.lower()}"
    return s.replace(" Species", " (mixed)")


def genus_name(raw):
    return (raw or "").replace(" SPECIES", "").split(",")[0].strip().title()


def main():
    path = pathlib.Path(sys.argv[1])
    snap = json.loads(path.read_text())
    sp = snap["domains"]["SPECIES"]
    out = pathlib.Path("derived")

    # Stable inspector letters: keep old ones, add new editors in order of count
    letters_path = out / "inspector_letters.json"
    letters = json.loads(letters_path.read_text()) if letters_path.exists() else {}
    counts = Counter(f.get("last_edited_user") for f in snap["features"] if f.get("last_edited_user"))
    pool = [c for c in string.ascii_uppercase if c not in letters.values()]
    for user, _ in counts.most_common():
        if user not in letters:
            letters[user] = pool.pop(0)
    letters_path.write_text(json.dumps(letters, indent=1))

    # Comment tags from the tagger, if it has run
    tags = {}
    notes_path = out / "tree_notes.json"
    if notes_path.exists():
        for n in json.loads(notes_path.read_text())["notes"]:
            tags[n["id"]] = ";".join(n["categories"])

    cols = ["id", "species", "genus", "type", "diameter", "condition", "condition_rank",
            "lat", "lon", "street", "park", "inspected", "created", "inspector", "note_groups",
            "old_diameter", "old_condition"]
    with open(out / "trees.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for f in snap["features"]:
            raw = sp.get(f.get("SPECIES"), f.get("SPECIES"))
            cond = COND.get(f.get("Condshort"), "")
            w.writerow([
                f["OBJECTID"],
                species_name(raw),
                genus_name(raw),
                {"DECID": "Deciduous", "CONIF": "Conifer"}.get(f.get("TREE_TYPE"), ""),
                int(f["DIAMETER"] or 0),
                cond,
                COND_RANK.get(cond, ""),
                f.get("lat"),
                f.get("lon"),
                street_name(f.get("STREET_NAME")),
                f.get("PARK_BUILDING") or "",
                f.get("DATE_INSPECTED") or "",
                f.get("created_date") or "",
                letters.get(f.get("last_edited_user"), ""),
                tags.get(f["OBJECTID"], ""),
                old_reading(f)[1],
                old_reading(f)[0],
            ])
    print(f"Wrote {out / 'trees.csv'} ({(out / 'trees.csv').stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
