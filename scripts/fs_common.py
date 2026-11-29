"""Shared helpers for Field Station scripts."""

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent

COND = {1: "Dead", 2: "Poor", 3: "Fair", 4: "Good", 5: "Very poor", 6: "Excellent"}
POOR_OR_WORSE = {1, 2, 5}


def latest_snapshot():
    files = sorted((ROOT / "snapshots" / "trees").glob("*.json"))
    return files[-1]


def load_snapshot(path=None):
    path = pathlib.Path(path) if path else latest_snapshot()
    snap = json.loads(path.read_text())
    return path, snap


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


def street_name(raw):
    s = (raw or "").title()
    return re.sub(r"(\d)(St|Nd|Rd|Th)\b", lambda m: m.group(1) + m.group(2).lower(), s)


def is_multi_stem(f):
    c = (f.get("Comments") or "").lower()
    return "multi stem" in c or "all stems" in c or "measured at base" in c


def place(f):
    """Where a tree is, safe to publish: park name or street name, never a house number."""
    park = f.get("PARK_BUILDING")
    if park:
        return park
    st = street_name(f.get("STREET_NAME"))
    return f"{st} (street tree)" if st else "No location on file"


def tree_card(f, sp):
    raw = sp.get(f.get("SPECIES"), f.get("SPECIES"))
    return {
        "id": f["OBJECTID"],
        "species": species_name(raw),
        "genus": genus_name(raw),
        "diameter_in": f.get("DIAMETER"),
        "condition": COND.get(f.get("Condshort"), "Unknown"),
        "place": place(f),
        "lat": f.get("lat"),
        "lon": f.get("lon"),
    }
