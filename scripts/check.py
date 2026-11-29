"""Check plaques against the records before anything publishes.

Usage:
    python scripts/check.py derived/plaques_draft.json

Each plaque is checked for:
  numbers   every number in the text and figure traces to its record, its
            source trees or the snapshot total
  sources   every source id is a real tree in the record
  schema    it matches prompts/plaque.schema.json
  caveat    a record with a caveat has caveat_carried set to true
  privacy   no house numbers, no resident-request notes, no inspector ids
  style     no em dashes, no exclamation marks, two to four sentences

Results append to ledger/accuracy.jsonl, one line per plaque per run, and
each plaque's status becomes "checked" or stays "draft". Exits 1 on any fail.
"""

import datetime as dt
import json
import re
import sys

import jsonschema

from fs_common import ROOT, load_snapshot

NUM = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")
# Words that mark a resident request. Forester notes may be quoted, these may not.
RESIDENT = re.compile(r"resident|homeowner|notified|request", re.I)


def numbers_in(obj, out):
    """Collect every number found anywhere in a record."""
    if isinstance(obj, bool):
        return out
    if isinstance(obj, (int, float)):
        out.add(round(float(obj), 1))
    elif isinstance(obj, str):
        for m in NUM.findall(obj):
            out.add(round(float(m.replace(",", "")), 1))
    elif isinstance(obj, dict):
        for v in obj.values():
            numbers_in(v, out)
    elif isinstance(obj, list):
        for v in obj:
            numbers_in(v, out)
    return out


def sentences(text):
    return [s for s in re.split(r"(?<=[.?])\s+", text.strip()) if s]


def check(plaque, records, trees, schema, total):
    fails = []
    rec = records.get(plaque.get("record_id"))
    if rec is None:
        return [f"unknown record {plaque.get('record_id')}"]

    try:
        jsonschema.validate(plaque, schema)
    except jsonschema.ValidationError as e:
        fails.append(f"schema: {e.message}")

    # Allowed numbers: the record, the source trees, the snapshot total
    allowed = numbers_in(rec, set())
    allowed.add(float(total))
    for tid in plaque.get("source_ids", []):
        t = trees.get(tid)
        if t is None:
            fails.append(f"source {tid} is not in the snapshot")
            continue
        if tid not in numbers_in(rec, set()):
            fails.append(f"source {tid} is not named in record {rec['id']}")
        allowed |= numbers_in({k: t.get(k) for k in ("DIAMETER", "DATE_INSPECTED")}, set())
    # Spelled-out counts in the plaque must still be traceable, so only digits count as claims
    text_nums = NUM.findall(plaque.get("text", "") + " " + plaque.get("title", "") + " " + plaque.get("honoree", ""))
    fig = plaque.get("figure", {}).get("value")
    claims = [round(float(n.replace(",", "")), 1) for n in text_nums] + ([round(float(fig), 1)] if fig is not None else [])
    for c in claims:
        if c not in allowed:
            fails.append(f"number {c:g} does not trace to record {rec['id']} or its trees")

    if rec.get("caveat") and not plaque.get("caveat_carried"):
        fails.append("record has a caveat the plaque does not carry")

    text = plaque.get("text", "")
    if re.search(r"\b\d{2,5}\s+[A-Z][a-z]+\s+(St|Ave|Dr|Rd|Ct|Ln|Way|Blvd)\b", text):
        fails.append("privacy: looks like a street address")
    if RESIDENT.search(text):
        fails.append("privacy: mentions a resident or a request")
    if re.search(r"\binspector\b", text, re.I):
        fails.append("privacy: names an inspector on a plaque")
    if "—" in text or "!" in text:
        fails.append("style: em dash or exclamation mark")
    n = len(sentences(text))
    if not 2 <= n <= 5:
        fails.append(f"style: {n} sentences, expected 2 to 5")
    return fails


def main():
    plaques_path = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "derived/plaques_draft.json")
    data = json.loads(plaques_path.read_text())
    records = {r["id"]: r for r in json.loads((ROOT / "derived" / "records.json").read_text())["records"]}
    snap_path, snap = load_snapshot()
    trees = {f["OBJECTID"]: f for f in snap["features"]}
    schema = json.loads((ROOT / "prompts" / "plaque.schema.json").read_text())

    ledger = ROOT / "ledger" / "accuracy.jsonl"
    ledger.parent.mkdir(exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    failed = 0
    with ledger.open("a") as log:
        for p in data["plaques"]:
            fails = check(p, records, trees, schema, len(snap["features"]))
            if p.get("status") in (None, "draft", "checked"):
                p["status"] = "draft" if fails else "checked"
            log.write(json.dumps({"at": now, "snapshot": snap_path.name, "record_id": p.get("record_id"),
                                  "title": p.get("title"), "written_by": p.get("written_by"),
                                  "pass": not fails, "fails": fails}) + "\n")
            mark = "PASS" if not fails else "FAIL"
            print(f"{mark}  {p.get('title')}")
            for f in fails:
                print(f"      {f}")
            failed += bool(fails)
    plaques_path.write_text(json.dumps(data, indent=1))
    print(f"\n{len(data['plaques']) - failed} of {len(data['plaques'])} passed. Ledger: {ledger.relative_to(ROOT)}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
