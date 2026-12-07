"""Write the findings shown on the Late Works page.

Usage:
    python scripts/findings.py [snapshot.json]

Reads the other derived files and writes derived/findings.json. Every number
is recomputed each month, so the page never shows a stale figure. Half the
findings are fond and half are odd, and none of them blames anyone.

Add a finding by adding a function to FINDINGS. The page shows them in order.
"""

import csv
import json
import sys

from fs_common import ROOT, load_snapshot

D = ROOT / "derived"


def read(name):
    return json.loads((D / name).read_text())


def words(n):
    """Spell out small counts that start a sentence."""
    names = "Zero One Two Three Four Five Six Seven Eight Nine".split()
    return names[n] if n < 10 else f"{n:,}"


def record(rid):
    return next(r for r in read("records.json")["records"] if r["id"] == rid)


def swings(trees):
    notes = read("tree_notes.json")["notes"]
    n = len({x["id"] for x in notes if "swing" in x["tags"]})
    return {"id": "swing-trees", "kind": "fond", "title": "Trees with a swing",
            "honoree": "From the foresters' notes", "figure": {"value": n, "unit": "trees"},
            "text": f"The city's foresters noted each one. {n} public trees carry a note about a swing, "
                    "and a few more hold a rope ladder or a slack line."}


def uniform_street(trees):
    w = record("most-uniform-street")["winners"][0]
    species = w["species"].replace("Rocky Mtn.", "Rocky Mountain")
    species = species[0].lower() + species[1:] if species.split()[0].islower() else species
    return {"id": "uniform-street", "kind": "fond", "title": f"{w['street']} matches",
            "honoree": f"Street trees on {w['street']}", "figure": {"value": w["count"], "unit": f"of {w['trees']} trees"},
            "text": f"Every street tree on {w['street']} is a {species}. "
                    "No other street in town is that sure of itself."}


def one_of_a_kind(trees):
    r = record("loneliest-species")
    n = len(r["winners"])
    return {"id": "one-of-a-kind", "kind": "fond", "title": "One of a kind",
            "honoree": "Species with a single tree", "figure": {"value": n, "unit": "species"},
            "text": f"{n} kinds of tree grow exactly once on public land in Longmont. "
                    "One sourwood. One Adams crabapple. Each is the whole collection."}


def two_inches(trees):
    n = sum(1 for t in trees if t["diameter"] in ("2", "2.0"))
    return {"id": "two-inches", "kind": "odd", "title": "Exactly two inches",
            "honoree": "The most common trunk size", "figure": {"value": n, "unit": "trees"},
            "text": f"{n:,} trees are listed at exactly 2 inches across, the size a young tree comes from the nursery. "
                    "Many were written down at planting and haven't been measured since."}


def future(trees):
    w = record("inspected-in-the-future")["winners"]
    when = w[0]["inspected"]
    return {"id": "inspected-in-the-future", "kind": "odd", "title": "Inspected in the future",
            "honoree": "Honeylocusts on Main Street", "figure": {"value": len(w), "unit": "trees"},
            "text": f"{words(len(w))} honeylocusts on Main have a last inspection date of {when[:4]}. "
                    "Probably one digit typed wrong, and the record has been waiting for that day ever since."}


def got_smaller(trees):
    n = read("oddities.json")["fossil_layer"]["narrower_now"]
    return {"id": "got-smaller", "kind": "odd", "title": "Trees that shrank",
            "honoree": "Old labels against new readings", "figure": {"value": n, "unit": "trees"},
            "text": f"An old label in the record keeps an earlier reading for most trees. {n} trees are narrower now "
                    "than that label says. Trees don't shrink. Most likely the old tree came down and a new one took over its record."}


FINDINGS = [swings, two_inches, uniform_street, future, one_of_a_kind, got_smaller]


def main():
    path, _ = load_snapshot(sys.argv[1] if len(sys.argv) > 1 else None)
    trees = list(csv.DictReader(open(D / "trees.csv")))
    out = {
        "as_of": path.stem,
        "trees": len(trees),
        "findings": [f(trees) for f in FINDINGS],
    }
    (D / "findings.json").write_text(json.dumps(out, indent=1))
    print(f"{len(out['findings'])} findings as of {out['as_of']}, {out['trees']:,} trees.")


if __name__ == "__main__":
    main()
