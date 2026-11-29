"""Match Longmont's inventory against the Colorado state champion tree list.

Usage:
    python scripts/champions.py [snapshot.json]

Reads reference/champions-2026.csv (from the Colorado Tree Coalition's 2026
list) and writes derived/champions.json.

Champions are ranked by points (circumference in inches, plus height in feet,
plus a quarter of the crown spread in feet). The city records only trunk
diameter, so this script can't rank anything. It finds trees whose diameter
reaches the smallest diameter on the state list for their species. Those trees
are worth a tape measure, nothing more.
"""

import collections
import csv
import json
import sys

from fs_common import ROOT, is_multi_stem, load_snapshot, tree_card

# City name -> champion list name, where the city name is a cultivar or a
# different spelling of one listed species. Genus-only codes ("OAK SPECIES")
# and hybrids with no listed parent stay unmatched on purpose.
SAME_SPECIES = {
    "Hackberry, Western": "Hackberry",
    "Spruce, Colorado": "Spruce, Blue",
    "Spruce, Black Hills": "Spruce, White",
    "Spruce, Bakeri": "Spruce, Blue",
    "Spruce, Hoopsii Blue": "Spruce, Blue",
    "Baby Blue Eyes Spruce": "Spruce, Blue",
    "Pine, Pinon": "Pine, Pinyon",
    "Pine, Mugo": "Pine, Mugho",
    "Pine, Vanderwolf": "Pine, Limber",
    "Pine, Austrian Black": "Pine, Austrian",
    "Catalpa, Western": "Catalpa, Northern (Western)",
    "Catalpa, Heartland": "Catalpa, Northern (Western)",
    "Honeylocust, Shademaster": "Honeylocust, Thornless",
    "Honeylocust, Skyline": "Honeylocust, Thornless",
    "Honeylocust, Imperial": "Honeylocust, Thornless",
    "Streetkeeper Honeylocust": "Honeylocust, Thornless",
    "Juniper, Rocky Mtn.": "Juniper, Rocky Mountain",
    "Juniper, Woodward": "Juniper, Rocky Mountain",
    "Juniper, Witchita Blue": "Juniper, Rocky Mountain",
    "Juniper, Gray Gleam": "Juniper, Rocky Mountain",
    "Skyrocket Juniper": "Juniper, Rocky Mountain",
    "Cedar, Cry Baby Red": "Redcedar, Eastern",
    "Cry Baby Juniper": "Redcedar, Eastern",
    "Ash, Marshall": "Ash, Green",
    "Ash, Summit": "Ash, Green",
    "Ash, Patmore": "Ash, Green",
    "Ash, Bergeson": "Ash, Green",
    "Ash, Cimmaron": "Ash, Green",
    "Ash, Autumn Purple": "Ash, White",
    "Ash, Hessei": "Ash, European",
    "Linden, Greenspire": "Linden, Littleleaf",
    "Linden, Glenleven": "Linden, Littleleaf",
    "Linden, Corinthian": "Linden, Littleleaf",
    "Linden, Redmond": "Linden, American",
    "Sterling Silver Linden": "Linden, Silver",
    "Linden, Silver Lining": "Linden, Silver",
    "Maple, Boxelder": "Boxelder",
    "Maple, Boxelder Sensation": "Boxelder",
    "Maple, Tatarian": "Maple, Tartarian",
    "Maple, Tatarian Hot Wings": "Maple, Tartarian",
    "Pattern Perfect Tatarian Maple": "Maple, Tartarian",
    "Maple, Big Tooth": "Maple, Canyon (Bigtooth)",
    "Maple, Manzano": "Maple, Canyon (Bigtooth)",
    "Mesa Glow Maple": "Maple, Canyon (Bigtooth)",
    "Maple, Green Mountain Sugar": "Maple, Sugar",
    "Flashfire Sugar Maple": "Maple, Sugar",
    "Powederkeg Sugar Maple": "Maple, Sugar",
    "John Pair Sugar Maple": "Maple, Sugar",
    "Maple, Royal Red": "Maple, Norway (Red)",
    "Maple, Deborah": "Maple, Norway",
    "Maple, Emerald Queen": "Maple, Norway",
    "Maple, Emerald Lustre": "Maple, Norway",
    "Hawthorn, Thornless Cockspur": "Hawthorn, Cockspur",
    "Cerro Hawthorn": "Hawthorn, Cerro",
    "Osage, Orange": "Osage Orange",
    "Wichita Osage Orange": "Osage Orange",
    "Lilac, Japanese": "Tree Lilac, Japanese",
    "Cypress, Bald": "Baldcypress",
    "Fir, Douglas": "Douglas-Fir",
    "Fir, Concolor": "Fir, White",
    "Willow, Peach Leaf": "Willow, Peachleaf",
    "Russian Olive": "Olive, Russian",
    "London Planetree": "Planetree, London",
    "Sycamore": "Sycamore, American",
    "Rubber Tree, Hardy": "Rubbertree, Hardy",
    "Alder, Thinleaf": "Alder, Mountain (Thinleaf)",
    "Alder, Black": "Alder, European",
    "Poplar, Silver": "Poplar, Silver (White)",
    "Oak, Red": "Oak, Northern Red",
    "Oak, Cobblestone Bur": "Oak, Bur",
    "Bullet Proof Bur Oak": "Oak, Bur",
    "Oak, English 'Columnar'": "Oak, Columnar English",
    "Oak, Waveyleaf": "Oak, Wavyleaf",
    "Bonnie and Mike Swamp White Oak": "Oak, Swamp White",
    "Red Autumn Chinkapkin Oak": "Oak, Chinkapin",
    "Sawtooth Oak": "Oak, Sawtooth",
    "Gila Monster Gambel Oak": "Oak, Gambel",
    "Lady Oak Gambel": "Oak, Gambel",
    "Goldenrain Tree": "Golden Rain Tree",
    "Arizona Cypress": "Cypress, Arizona",
    "Redbud, Oklahoma": "Redbud, Eastern",
    "Mountain Ash, European": "Mountain-Ash, European",
    "Mountain Ash, Cardinal Royal": "Mountain-Ash, European",
    "Japanese Pagoda Tree": "Pagodatree, Japanese",
    "Tuliptree": "Tuliptree (Yellow Poplar)",
    "Hornbeam, Pyramidal European": "Hornbeam, Columnar European",
    "Amur Maackia": "Maackia, Amur",
    "Briotti Red Horsechestnut": "Horsechestnut, Red",
    "Tree of Heaven": "Tree-of-Heaven",
    "Chinese Pistache": "Pistache, Chinese",
    "American Persimmon": "Persimmon, Common",
    "Hardy Pecan": "Pecan",
    "Persian Ironwood": "Parrotia",
    "Ginkgo, Autumn Gold": "Ginkgo",
    "Sweetgum, Hapdell": "Sweetgum",
    "Slender Silhouette Sweetgum": "Sweetgum",
    "Pear, Seckel": "Pear, Common",
    "Bartlett Pear": "Pear, Common",
    "Pear, Clapps Favorite": "Pear, Common",
    "Summercrisp Pear": "Pear, Common",
    "Cork Tree, Eye Stopper": "Corktree, Amur",
    "Birch, Native River": "Birch, River",
    "Birch, Eastern River": "Birch, River",
    "Locust, Purple Robe": "Locust, Black",
    "Apple, Honeycrisp": "Apple, Common",
    "Apple, Harlred": "Apple, Common",
    "Apple, Haralson": "Apple, Common",
    "Apple, Red Delicious": "Apple, Common",
    "Apple, Sansa": "Apple, Common",
    "Apple, Snowsweet": "Apple, Common",
    "Apple, Pixie Crunch": "Apple, Common",
    "Zestar Apple": "Apple, Common",
    "RubyMac Mcintosh Apple": "Apple, Common",
    "Triumph Apple": "Apple, Common",
    "Cortland Apple": "Apple, Common",
    "Roseland Red Honeycrisp Apple": "Apple, Common",
}
# Every named crabapple goes to the one crabapple entry.
CRAB = "Crabapple"


def champ_name(raw, listed):
    key = raw.strip()
    if key.lower() in listed:
        return listed[key.lower()]
    if key in SAME_SPECIES:
        return SAME_SPECIES[key]
    if "crabapple" in key.lower() and "SPECIES" not in key:
        return CRAB
    return None


def load_champions():
    rows = list(csv.DictReader(open(ROOT / "reference" / "champions-2026.csv")))
    by = collections.defaultdict(list)
    for r in rows:
        if r["dbh_in"]:
            by[r["common_name"]].append(r)
    return by


def main():
    path, snap = load_snapshot(sys.argv[1] if len(sys.argv) > 1 else None)
    sp = snap["domains"]["SPECIES"]
    champs = load_champions()
    listed = {n.lower(): n for n in champs}

    groups = collections.defaultdict(list)
    unmatched = collections.Counter()
    for f in snap["features"]:
        raw = sp.get(f["SPECIES"], f["SPECIES"])
        name = champ_name(raw, listed)
        if name:
            groups[name].append(f)
        else:
            unmatched[raw] += 1

    species = []
    shortlist = []
    for name, trees in sorted(groups.items()):
        entries = champs[name]
        dbhs = [float(e["dbh_in"]) for e in entries]
        bar = min(dbhs)
        single = [t for t in trees if t.get("DIAMETER") and not is_multi_stem(t)]
        big = max(single, key=lambda t: t["DIAMETER"], default=None)
        row = {
            "champion_name": name,
            "longmont_trees": len(trees),
            "listed_entries": len(entries),
            "top_listed_dbh_in": max(dbhs),
            "smallest_listed_dbh_in": bar,
            "listed_locations": sorted({e["location"].strip() for e in entries}),
            "longmont_on_list": any("longmont" in e["location"].lower() for e in entries),
        }
        if big:
            row["longmont_widest"] = tree_card(big, sp)
            row["gap_to_bar_in"] = round(big["DIAMETER"] - bar, 1)
        species.append(row)

        for t in trees:
            d = t.get("DIAMETER") or 0
            if d >= bar:
                c = tree_card(t, sp)
                c.update({
                    "champion_name": name,
                    "smallest_listed_dbh_in": bar,
                    "top_listed_dbh_in": max(dbhs),
                    "beats_top_dbh": d > max(dbhs),
                    "multi_stem": is_multi_stem(t),
                    "round_number": d >= 15 and d % 5 == 0,
                    "inspected": t.get("DATE_INSPECTED"),
                })
                shortlist.append(c)

    shortlist.sort(key=lambda c: (c["multi_stem"], -(c["diameter_in"] - c["smallest_listed_dbh_in"])))
    out = {
        "source": "Colorado Tree Coalition, 2026 State Champion list (coloradotrees.org)",
        "snapshot": path.name,
        "rule": ("A Longmont tree makes the shortlist when its recorded trunk diameter reaches "
                 "the smallest diameter on the state list for its species. Champions are ranked by "
                 "points, which need height and crown spread the city does not record."),
        "caveat": ("City diameters are not champion measurements. Multi-stem trees are measured "
                   "differently under American Forests rules, and diameters that land on round "
                   "numbers may be estimates."),
        "matched_species": len(species),
        "matched_trees": sum(len(v) for v in groups.values()),
        "unmatched_trees": sum(unmatched.values()),
        "species": species,
        "shortlist": shortlist,
    }
    dest = ROOT / "derived" / "champions.json"
    dest.write_text(json.dumps(out, indent=1))
    print(f"{len(species)} species matched, {out['matched_trees']} trees. "
          f"{len(shortlist)} on the shortlist, "
          f"{sum(not c['multi_stem'] for c in shortlist)} single stem.")


if __name__ == "__main__":
    main()
