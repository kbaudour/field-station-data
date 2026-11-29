"""Draft plaques with the Claude API, then check them.

Usage:
    export ANTHROPIC_API_KEY=...        # never commit it
    python scripts/write_plaques.py [record-id ...]

With no ids it drafts a plaque for every record that has no plaque yet.
Drafts are appended to derived/plaques_draft.json with status "draft",
then scripts/check.py runs. Nothing publishes until Kyle merges.
Token use per call goes to ledger/cost.jsonl.
"""

import datetime as dt
import json
import os
import subprocess
import sys

import anthropic

from fs_common import ROOT

MODEL = os.environ.get("FIELD_STATION_MODEL", "claude-sonnet-5-5")


def draft(client, voice, schema, record, total):
    system = (
        voice
        + "\n\nYou write one plaque as JSON that matches this schema. Use only facts in the record. "
        "Set status to draft and written_by to the model id. Put every tree id the plaque rests on in source_ids. "
        "If the record has a caveat, carry it and set caveat_carried to true.\n\n"
        + json.dumps(schema)
    )
    msg = client.messages.create(
        model=MODEL,
        max_tokens=800,
        system=system,
        messages=[{"role": "user", "content": f"Snapshot total: {total} public trees.\n\nRecord:\n{json.dumps(record)}\n\nReturn only the JSON."}],
    )
    text = "".join(b.text for b in msg.content if b.type == "text").strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    plaque = json.loads(text)
    plaque["written_by"] = MODEL
    plaque["status"] = "draft"
    return plaque, msg.usage


def main():
    voice = (ROOT / "prompts" / "voice.md").read_text()
    schema = json.loads((ROOT / "prompts" / "plaque.schema.json").read_text())
    recs = json.loads((ROOT / "derived" / "records.json").read_text())
    drafts_path = ROOT / "derived" / "plaques_draft.json"
    drafts = json.loads(drafts_path.read_text()) if drafts_path.exists() else {"plaques": []}
    done = {p["record_id"] for p in drafts["plaques"]}

    wanted = sys.argv[1:] or [r["id"] for r in recs["records"] if r["id"] not in done]
    records = {r["id"]: r for r in recs["records"]}
    client = anthropic.Anthropic()
    cost_log = ROOT / "ledger" / "cost.jsonl"
    cost_log.parent.mkdir(exist_ok=True)

    for rid in wanted:
        plaque, usage = draft(client, voice, schema, records[rid], recs["trees"])
        drafts["plaques"].append(plaque)
        with cost_log.open("a") as log:
            log.write(json.dumps({"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                                  "job": "write_plaques", "record_id": rid, "model": MODEL,
                                  "input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens}) + "\n")
        print(f"drafted {rid}")

    drafts_path.write_text(json.dumps(drafts, indent=1))
    subprocess.run([sys.executable, str(ROOT / "scripts" / "check.py"), "derived/plaques_draft.json"], check=False)


if __name__ == "__main__":
    main()
