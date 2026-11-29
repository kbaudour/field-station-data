# Records and ribbons

Records come from one snapshot and can change any month. Ribbons compare the December snapshots of two years and are handed out once a year at the awards night. Every figure is computed by a script, so the checker can trace it to tree ids.

`scripts/records.py` computes the records below and writes `derived/records.json`.

## Records

| Record | Rule | Holder, Nov 27, 2026 |
| --- | --- | --- |
| Widest single trunk | Largest diameter with no multi-stem note | Plains cottonwood, Hamm Park, 120 in (unverified, next widest is 87) |
| Widest multi-stem tree | Largest diameter among multi-stem trees | Plains cottonwood, Union Reservoir, 97 in |
| One of a kind | Species with exactly one public tree | 20 species |
| Most common species | Most trees of one species | Plains cottonwood, 1,255 trees, 5.7% |
| The most average tree | Most common species, median trunk, most common condition, nearest the center of all trees | An 8-inch plains cottonwood on Hover, in fair condition |
| Leafiest street | Most street trees, parks excluded | Main, 507 |
| Most varied street | Most species, streets with 50+ trees | 3rd, 79 species in 499 trees |
| Most uniform street | Highest single-species share, streets with 30+ trees | Grand, 42 of 42 trees are Rocky Mountain juniper |
| Most loved street | Most trees with people notes | Emery, 5 |
| Biggest swing tree | Widest tree with a swing note | Siberian elm on Sumner, 42 in |
| Busiest beaver park | Most beaver notes | Izaak Walton Park, 6 |
| Healthiest common species | Lowest poor-or-worse share, species with 150+ trees | Swamp white oak, 2.6% |
| Hardest-pressed common species | Highest poor-or-worse share, same rule | Scotch pine, 16.7% |
| Biggest ash still defended | Widest treated ash | Green ash on Kimbark, 50 in |
| Giant of each family | Widest single trunk in each top-10 genus | 10 trees |
| Biggest grove | Park with the most trees | Sandstone Ranch, 668 |
| Inspected in the future | Inspection date after the snapshot date | 3 trees dated 2029 |
| Planting favorite | Most new records since January of last year | Kentucky coffeetree, 105 of 1,642 |

## Yearly ribbons

These need two December snapshots, so the first ones are computed in December 2027. A tree is matched across years by its id.

| Ribbon | Rule |
| --- | --- |
| Rookie of the Year | Species with the most trees added during the year |
| Fastest Grower | Biggest diameter gain among trees re-measured during the year, single trunks only, gains over 6 inches flagged as likely corrections |
| Fallen Giant | Widest tree removed during the year |
| Comeback Ash | Ash trees moved back onto the treatment list |
| Leafiest Gain | Street with the largest net gain in trees |
| Most Improved Species | Largest drop in poor-or-worse share, species with 150+ trees in both years |
| New Swing | Trees that gained a swing, ladder or slack line note |
| Busiest Beaver | Park with the most new beaver notes |
| Steady Hand | Inspector letter with the least round-number heaping among new measurements |
| People's Choice | Reader vote among the year's plaques |

## Rules every ribbon follows

- **Inspectors stay letters.** No staff names.
- **No house numbers.** Places are a park or a street.
- **Typos are not winners.** A figure that looks like an entry error is flagged, shown as a candidate and settled by a tape measure or a city answer.
- **Counts carry their caveat.** Note-based ribbons only count what foresters happened to write down.

## Champion contenders

`scripts/champions.py` writes `derived/champions.json` from the 2026 state list in `reference/`.

- **Rule.** A tree is a contender when its city diameter reaches the smallest diameter on the state list for its species.
- **What it can't say.** Champions win on points (circumference, height, crown). The city records only diameter, so no plaque may call a tree a champion. "Bigger around than any listed X in Colorado" is the furthest a plaque can go, and only for a single trunk.
- **Multi-stem trees never contend.** They are listed in the file and stay off plaques.
- **Round numbers carry the typo caveat,** the same as the widest-trunk record.
- **Longmont's own champions aren't city trees.** The state list puts a London planetree (49.7 in) and an American sycamore (52.5 in) in Longmont. The city's widest are 6 in and 38 in. Those champions grow where the inventory doesn't look.
