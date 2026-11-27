"""Tag every forester comment in a tree snapshot.

Usage:
    python scripts/tag_comments.py snapshots/trees/2026-11-27.json

Comments are split on semicolons into phrases. Each phrase gets one tag
from the rules below, checked in order. The script fails if any phrase
matches no rule, so new wording in a later snapshot gets a human look.

Writes derived/tree_notes.json and derived/comment_tags.json.
"""

import collections
import json
import pathlib
import re
import sys

# (tag, category, regex). First match wins.
RULES = [
    # People: how residents use or care about a tree
    ("swing", "people", r"swing"),
    ("rope ladder", "people", r"rope ladder"),
    ("slack line", "people", r"slack line"),
    ("lights", "people", r"has lights"),
    ("birdhouses", "people", r"birdhouse"),
    ("things attached", "people", r"nailed|shelf|carpet|cables|graffiti"),
    ("stabbed", "people", r"stabbed"),
    ("resident request", "people", r"resident can have a tree|wants to be notified|per resident request"),
    ("resident treating", "people", r"homeowner|resident treating"),
    # Animals
    ("squirrel", "animals", r"squirrel"),
    ("woodpecker", "animals", r"woodpecker"),
    ("beaver", "animals", r"beaver"),
    ("bees", "animals", r"\bbees\b"),
    ("nests", "animals", r"nest"),
    ("wildlife tree", "animals", r"wildlife tree"),
    # Treatment history
    ("removed from treatment", "treatment", r"removed from treatment|taken off list"),
    ("added back to treatment", "treatment", r"added back|readded"),
    ("treated", "treatment", r"treated (in|with)|mectinite|dinotefuran|scale buster"),
    ("biochar", "treatment", r"biochar"),
    # Injury
    ("lightning", "injury", r"lightning"),
    ("fire scar", "injury", r"fire scar"),
    ("wire damage", "injury", r"wire wrapped"),
    ("cavity", "injury", r"cavity"),
    ("crack", "injury", r"crack"),
    ("wound", "injury", r"wound"),
    # Pests, disease and stress
    ("gall", "pest", r"gall"),
    ("insects", "pest", r"insect"),
    ("disease", "pest", r"cytospora|mushroom"),
    ("dry", "pest", r"^dry$"),
    # Status
    ("fallen or stump", "status", r"fallen over|stump|trunk remains"),
    ("leaning", "status", r"leaning"),
    # Origin
    ("transplanted", "origin", r"transplant|spaded in"),
    ("select tree program", "origin", r"select tree"),
    ("cultivar name", "origin", r"exclamation|bloodgood|manzano|autumn splendor|anthracnose"),
    # Form and measurement
    ("multi stem", "form", r"multi stem|all stems"),
    ("measured at base", "form", r"measured at base"),
    ("growth on trunk", "form", r"bulge|protuberence|inclusion"),
    ("double tree", "form", r"double tree"),
    # Access
    ("behind fence", "access", r"fence|hedges"),
]
RULES = [(t, c, re.compile(r)) for t, c, r in RULES]


def tag(phrase):
    for t, c, rx in RULES:
        if rx.search(phrase):
            return t, c
    return None


def main():
    path = pathlib.Path(sys.argv[1])
    snap = json.loads(path.read_text())
    species = snap.get("domains", {}).get("SPECIES", {})
    id_field = snap["id_field"]

    notes, phrase_tags, unmatched = [], {}, collections.Counter()
    for f in snap["features"]:
        raw = re.sub(r"\s+", " ", (f.get("Comments") or "").strip())
        if not raw:
            continue
        tags = []
        for phrase in re.split(r";|: ", raw.lower()):
            phrase = phrase.strip(" .")
            if not phrase:
                continue
            hit = tag(phrase)
            if hit is None:
                unmatched[phrase] += 1
                continue
            phrase_tags[phrase] = {"tag": hit[0], "category": hit[1]}
            if hit not in tags:
                tags.append(hit)
        notes.append(
            {
                "id": f[id_field],
                "comment": raw,
                "tags": [t for t, _ in tags],
                "categories": sorted({c for _, c in tags}),
                "species": species.get(f.get("SPECIES"), f.get("SPECIES")),
                "diameter": f.get("DIAMETER"),
                "street": f.get("STREET_NAME"),
                "park": f.get("PARK_BUILDING") or None,
                "lat": f.get("lat"),
                "lon": f.get("lon"),
            }
        )

    if unmatched:
        sys.exit(f"Untagged phrases, add a rule for each: {dict(unmatched)}")

    out = pathlib.Path("derived")
    out.mkdir(exist_ok=True)
    (out / "tree_notes.json").write_text(
        json.dumps({"snapshot": path.name, "count": len(notes), "notes": notes}, separators=(",", ":"))
    )
    (out / "comment_tags.json").write_text(json.dumps(dict(sorted(phrase_tags.items())), indent=1))

    by_cat = collections.Counter(c for n in notes for c in n["categories"])
    by_tag = collections.Counter(t for n in notes for t in n["tags"])
    print(f"{len(notes)} trees with comments, {len(phrase_tags)} distinct phrases")
    print("By category:", by_cat.most_common())
    print("By tag:", by_tag.most_common())


if __name__ == "__main__":
    main()
