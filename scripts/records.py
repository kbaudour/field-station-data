"""Find the station's records in a tree snapshot.

Usage:
    python scripts/records.py [snapshot.json]

Writes derived/records.json. Each record names its rule, its winner or
winners with the tree ids behind them, and any caveat a plaque must carry.
Every figure here is computed, never typed, so the checker can trace it.
"""

import collections
import json
import math
import statistics
import sys

from fs_common import (POOR_OR_WORSE, ROOT, genus_name, is_multi_stem, load_snapshot,
                       species_name, street_name, tree_card)


def main():
    path, snap = load_snapshot(sys.argv[1] if len(sys.argv) > 1 else None)
    F = snap["features"]
    sp = snap["domains"]["SPECIES"]
    notes_path = ROOT / "derived" / "tree_notes.json"
    notes = {n["id"]: n for n in json.loads(notes_path.read_text())["notes"]} if notes_path.exists() else {}
    tags = lambda f: notes.get(f["OBJECTID"], {}).get("tags", [])
    name = lambda f: species_name(sp.get(f["SPECIES"], f["SPECIES"]))
    card = lambda f: tree_card(f, sp)
    records = []

    def add(rid, title, rule, winners, value=None, unit=None, caveat=None, extra=None):
        r = {"id": rid, "title": title, "rule": rule, "winners": winners}
        if value is not None:
            r["value"], r["unit"] = value, unit
        if caveat:
            r["caveat"] = caveat
        if extra:
            r.update(extra)
        records.append(r)

    # 1. Widest single trunk
    single = [f for f in F if not is_multi_stem(f)]
    top = sorted(single, key=lambda f: -(f["DIAMETER"] or 0))
    add("widest-trunk", "Widest single trunk",
        "Largest recorded diameter among trees with no multi-stem note.",
        [card(top[0])], top[0]["DIAMETER"], "inches",
        caveat=f"Recorded at {top[0]['DIAMETER']:g} inches. The next widest single trunk is "
               f"{top[1]['DIAMETER']:g} inches, so this may be a typo until someone measures it.",
        extra={"runners_up": [card(f) for f in top[1:5]]})

    # 2. Widest tree counting all stems
    allst = sorted([f for f in F if is_multi_stem(f)], key=lambda f: -(f["DIAMETER"] or 0))
    add("widest-multi-stem", "Widest multi-stem tree",
        "Largest recorded diameter among trees noted as multi-stem, where the figure may add stems together.",
        [card(allst[0])], allst[0]["DIAMETER"], "inches",
        caveat="Multi-stem diameters can be all stems added together, so this is not one trunk.")

    # 3. Loneliest species
    cnt = collections.Counter(f["SPECIES"] for f in F)
    lonely = sorted([f for f in F if cnt[f["SPECIES"]] == 1], key=name)
    add("loneliest-species", "One of a kind",
        "Species or cultivars with exactly one public tree in the inventory.",
        [card(f) for f in lonely], len(lonely), "species")

    # 4. Most common species
    code, n = cnt.most_common(1)[0]
    add("most-common-species", "Most common species",
        "Species with the most public trees.",
        [{"species": species_name(sp.get(code, code)), "count": n, "share_pct": round(n / len(F) * 100, 1)}],
        n, "trees")

    # 5. The most average tree
    med = statistics.median(f["DIAMETER"] for f in F)
    mode_cond = collections.Counter(f.get("Condshort") for f in F).most_common(1)[0][0]
    pool = [f for f in F if f["SPECIES"] == code and f["DIAMETER"] == med and f.get("Condshort") == mode_cond
            and f.get("lat") is not None]
    clat = statistics.mean(f["lat"] for f in F)
    clon = statistics.mean(f["lon"] for f in F)
    avg = min(pool, key=lambda f: math.hypot(f["lat"] - clat, (f["lon"] - clon) * math.cos(math.radians(clat))))
    add("most-average-tree", "The most average tree in Longmont",
        "Of the most common species, at the median trunk size, in the most common condition, "
        "the one nearest the geographic center of all public trees.",
        [card(avg)], extra={"inputs": {"species": species_name(sp.get(code, code)), "median_diameter_in": med,
                                       "condition": card(avg)["condition"], "candidates": len(pool)}})

    # 6. Leafiest street and most varied street
    by_st = collections.defaultdict(list)
    for f in F:
        if f.get("STREET_NAME") and not f.get("PARK_BUILDING"):
            by_st[street_name(f["STREET_NAME"])].append(f)
    leafy = max(by_st.items(), key=lambda kv: len(kv[1]))
    add("leafiest-street", "Leafiest street",
        "Street with the most public street trees, not counting trees inside parks.",
        [{"street": leafy[0], "count": len(leafy[1])}], len(leafy[1]), "trees",
        caveat="Long arterials win on length. A per-block measure needs block lengths, which the station does not have yet.")
    varied = max(((s, fs) for s, fs in by_st.items() if len(fs) >= 50),
                 key=lambda kv: len({f["SPECIES"] for f in kv[1]}))
    add("most-varied-street", "Most varied street",
        "Among streets with at least 50 street trees, the one with the most species.",
        [{"street": varied[0], "species": len({f['SPECIES'] for f in varied[1]}), "trees": len(varied[1])}],
        len({f["SPECIES"] for f in varied[1]}), "species")
    mono = max(((s, fs) for s, fs in by_st.items() if len(fs) >= 30),
               key=lambda kv: collections.Counter(f["SPECIES"] for f in kv[1]).most_common(1)[0][1] / len(kv[1]))
    mcode, mn = collections.Counter(f["SPECIES"] for f in mono[1]).most_common(1)[0]
    add("most-uniform-street", "Most uniform street",
        "Among streets with at least 30 street trees, the one where a single species makes up the largest share.",
        [{"street": mono[0], "species": species_name(sp.get(mcode, mcode)), "count": mn, "trees": len(mono[1]),
          "share_pct": round(mn / len(mono[1]) * 100, 1)}], round(mn / len(mono[1]) * 100, 1), "percent")

    # 7. Most loved street, from people notes
    loved = collections.Counter(street_name(f["STREET_NAME"]) for f in F
                                if f.get("STREET_NAME") and {"swing", "rope ladder", "slack line", "lights",
                                                             "birdhouses", "things attached"} & set(tags(f)))
    if loved:
        s, n = loved.most_common(1)[0]
        add("most-loved-street", "Most loved street",
            "Street with the most trees whose forester notes record swings, ladders, lights, birdhouses or things attached.",
            [{"street": s, "count": n}], n, "trees",
            caveat="Counts only what foresters happened to note.")

    # 8. Swing tree: widest tree with a swing
    swings = sorted([f for f in F if "swing" in tags(f)], key=lambda f: -(f["DIAMETER"] or 0))
    if swings:
        add("biggest-swing-tree", "Biggest swing tree",
            "Widest tree whose forester notes mention a swing.",
            [card(swings[0])], swings[0]["DIAMETER"], "inches",
            extra={"swing_trees": len(swings)})

    # 9. Busiest beaver park
    bv = collections.Counter(f.get("PARK_BUILDING") or "Street trees" for f in F if "beaver" in tags(f))
    if bv:
        p, n = bv.most_common(1)[0]
        add("beaver-park", "Busiest beaver park",
            "Park with the most trees noted for beaver activity.",
            [{"park": p, "count": n}], n, "trees")

    # 10. Healthiest and hardest-pressed common species
    rows = []
    for c, n in cnt.items():
        if n >= 150:
            bad = sum(1 for f in F if f["SPECIES"] == c and f.get("Condshort") in POOR_OR_WORSE)
            rows.append((bad / n, c, n, bad))
    rows.sort()
    for rid, title, r in [("healthiest-species", "Healthiest common species", rows[0]),
                          ("hardest-pressed-species", "Hardest-pressed common species", rows[-1])]:
        add(rid, title, "Among species with 150 or more trees, the share rated poor, very poor or dead.",
            [{"species": species_name(sp.get(r[1], r[1])), "trees": r[2], "poor_or_worse": r[3],
              "share_pct": round(r[0] * 100, 1)}], round(r[0] * 100, 1), "percent",
            caveat="Condition is a judgment call, and inspectors rate differently.")

    # 11. Biggest ash still defended
    ash = sorted([f for f in F if genus_name(sp.get(f["SPECIES"], f["SPECIES"])) == "Ash" and f.get("TREATED") == "Treated"],
                 key=lambda f: -(f["DIAMETER"] or 0))
    add("biggest-treated-ash", "Biggest ash still defended",
        "Widest ash tree marked as treated against emerald ash borer.",
        [card(ash[0])], ash[0]["DIAMETER"], "inches")

    # 12. Giant of each top genus
    gcount = collections.Counter(genus_name(sp.get(f["SPECIES"], f["SPECIES"])) for f in F)
    giants = []
    for g, _ in gcount.most_common(10):
        best = max((f for f in single if genus_name(sp.get(f["SPECIES"], f["SPECIES"])) == g),
                   key=lambda f: f["DIAMETER"] or 0)
        giants.append({**card(best), "genus": g})
    add("genus-giants", "Giant of each family",
        "Widest single trunk in each of the ten most common genera.", giants)

    # 13. Park with the most trees
    pk = collections.Counter(f.get("PARK_BUILDING") for f in F if f.get("PARK_BUILDING"))
    p, n = pk.most_common(1)[0]
    add("biggest-grove", "Biggest grove", "Park or facility with the most public trees.",
        [{"park": p, "count": n}], n, "trees")

    # 14. Trees from the future
    fut = [f for f in F if (f.get("DATE_INSPECTED") or "") > path.stem]
    if fut:
        add("inspected-in-the-future", "Inspected in the future",
            "Trees whose last inspection date is later than the snapshot date.",
            [{**card(f), "inspected": f["DATE_INSPECTED"]} for f in fut], len(fut), "trees",
            caveat="Almost certainly data entry errors.")

    # 15. Newest planting favorite
    recent = [f for f in F if (f.get("created_date") or "")[:4] >= str(int(path.stem[:4]) - 1)]
    if recent:
        rc, rn = collections.Counter(f["SPECIES"] for f in recent).most_common(1)[0]
        add("planting-favorite", "Planting favorite",
            f"Species with the most new inventory records since January {int(path.stem[:4]) - 1}.",
            [{"species": species_name(sp.get(rc, rc)), "count": rn, "of_new_records": len(recent)}], rn, "trees",
            caveat="A new record is close to, but not the same as, a new planting.")

    out = {"snapshot": path.name, "trees": len(F), "records": records}
    (ROOT / "derived" / "records.json").write_text(json.dumps(out, indent=1))
    for r in records:
        w = r["winners"][0] if r["winners"] else {}
        label = w.get("species") or w.get("street") or w.get("park") or ""
        print(f"{r['id']:<26} {r.get('value', ''):>7} {r.get('unit', '') or '':<8} {label} {w.get('place', '')}")


if __name__ == "__main__":
    main()
