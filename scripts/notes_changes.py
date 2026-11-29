"""Log what changed between the two latest tree snapshots.

Usage:
    python scripts/notes_changes.py [older.json newer.json]

Appends one entry to derived/changes.json with trees added and removed,
re-measured trunks, condition changes and new, changed or removed forester
notes. A new swing or a new beaver shows up here first. Resident-request
notes are counted but never quoted.
"""

import json
import re
import sys

from fs_common import COND, ROOT, place, species_name

TRACKED = ["DIAMETER", "Condshort", "Comments", "SPECIES", "TREATED"]
RESIDENT = re.compile(r"resident|homeowner|notified|request", re.I)


def safe_note(text):
    return None if text and RESIDENT.search(text) else text


def main():
    if len(sys.argv) == 3:
        paths = [ROOT / sys.argv[1], ROOT / sys.argv[2]]
    else:
        paths = sorted((ROOT / "snapshots" / "trees").glob("*.json"))[-2:]
    if len(paths) < 2:
        print("Need two snapshots")
        return
    old, new = (json.loads(p.read_text()) for p in paths)
    sp = new["domains"]["SPECIES"]
    A = {f["OBJECTID"]: f for f in old["features"]}
    B = {f["OBJECTID"]: f for f in new["features"]}

    def brief(f):
        return {"id": f["OBJECTID"], "species": species_name(sp.get(f["SPECIES"], f["SPECIES"])),
                "diameter_in": f.get("DIAMETER"), "place": place(f)}

    entry = {"from": paths[0].name, "to": paths[1].name,
             "added": [brief(B[k]) for k in sorted(B.keys() - A.keys())],
             "removed": [brief(A[k]) for k in sorted(A.keys() - B.keys())],
             "remeasured": [], "condition": [], "notes": []}
    for k in sorted(A.keys() & B.keys()):
        a, b = A[k], B[k]
        if a.get("DIAMETER") != b.get("DIAMETER"):
            entry["remeasured"].append({**brief(b), "was_in": a.get("DIAMETER")})
        if a.get("Condshort") != b.get("Condshort"):
            entry["condition"].append({**brief(b), "was": COND.get(a.get("Condshort")), "now": COND.get(b.get("Condshort"))})
        na, nb = (a.get("Comments") or "").strip(), (b.get("Comments") or "").strip()
        if na != nb:
            kind = "new" if not na else "removed" if not nb else "changed"
            entry["notes"].append({**brief(b), "kind": kind, "was": safe_note(na) or None, "now": safe_note(nb) or None})

    out_path = ROOT / "derived" / "changes.json"
    log = json.loads(out_path.read_text()) if out_path.exists() else {"entries": []}
    log["entries"] = [e for e in log["entries"] if (e["from"], e["to"]) != (entry["from"], entry["to"])] + [entry]
    out_path.write_text(json.dumps(log, indent=1))
    print(f"{entry['from']} -> {entry['to']}: {len(entry['added'])} added, {len(entry['removed'])} removed, "
          f"{len(entry['remeasured'])} re-measured, {len(entry['condition'])} condition changes, {len(entry['notes'])} note changes")


if __name__ == "__main__":
    main()
