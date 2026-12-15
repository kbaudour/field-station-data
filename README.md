# Late Works data

Data behind Late Works, the Longmont Almanac of Trees, Etc., on [kylebaudour.com](https://kylebaudour.com). The almanac finds what is remarkable about Longmont's trees, water and streets and honors it with plaques and yearly ribbons.

All source data is public. Tree, treatment and annexation layers come from the City of Longmont's public GIS server.

## Folders

| Folder | Holds |
| --- | --- |
| `snapshots/trees` | A dated copy of the city's public tree inventory, pulled monthly. Comparing snapshots shows plantings, removals and growth. |
| `snapshots/layers` | Other city layers: ash treatment status and annexations. |
| `snapshots/pollen` | Daily Longmont pollen forecast from the Google Pollen API, logged because the US keeps no free pollen history. |
| `derived` | Files the site reads: records, plaques, street profiles. |
| `prompts` | The Keeper's voice guide, plaque schema and award metrics. |
| `ledger` | The accuracy ledger and the API cost ledger. |
| `scripts` | Pull and build scripts. |

## How data arrives

`.github/workflows/pull-trees.yml` runs `scripts/pull_layer.py` on the first of each month and commits a new snapshot. It can also be run by hand from the Actions tab.

`.github/workflows/daily-pollen.yml` runs `scripts/pull_pollen.py` every morning at 13:00 UTC (6 AM in winter, 7 AM in summer, Mountain time). It needs a `GOOGLE_POLLEN_KEY` repository secret, an API key with the Pollen API enabled. One call a day stays far inside Google's free monthly cap. The query uses the Longmont center point (40.17, -105.10), never a home location.

Run it locally:

```sh
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/pull_layer.py \
  --url https://pwnrmaps.ci.longmont.co.us/arcgis_public/rest/services/FORESTRY/Longmont_Public_Tree_Inventory/MapServer/0 \
  --out snapshots/trees
```

## Snapshot format

Each snapshot is one JSON file named by its pull date:

- `count` is the number of features.
- `fields` lists the layer's attribute names.
- `features` holds one object per feature. Points carry `lat` and `lon`. Dates are `YYYY-MM-DD`.

## Privacy rules

The source data is public, but the station still chooses what to repeat.

- **Inspectors are letters.** City staff usernames never appear on the site or in posts. Charts label them Inspector A, B and so on.
- **Resident-request notes stay off the site.** Notes tagged `resident request` or `resident treating` are used for counts only, never quoted or mapped.
- **No address beside a personal note.** A note about what a household does with a tree shows the street name at most, never the house number.
- **Plaques honor trees, not people.** No resident is named or made identifiable.
