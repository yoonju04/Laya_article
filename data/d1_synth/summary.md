# Progress indicator dataset audit

Source: the 25 delivered JSONL files, parsed and checked after serialization. No external models were imported.

| Metric | Train | Validation | Total |
|---|---:|---:|---:|
| total | 240/240 (100.00%) | 40/40 (100.00%) | 280/280 (100.00%) |
| dual | 84/240 (35.00%) | 14/40 (35.00%) | 98/280 (35.00%) |
| table | 120/240 (50.00%) | 20/40 (50.00%) | 140/280 (50.00%) |
| timer | 120/240 (50.00%) | 20/40 (50.00%) | 140/280 (50.00%) |
| trap | 124/240 (51.67%) | 20/40 (50.00%) | 144/280 (51.43%) |
| input | 96/240 (40.00%) | 16/40 (40.00%) | 112/280 (40.00%) |

| Template | Train | Validation | Total |
|---|---:|---:|---:|
| continuous | 240 | 40 | 280 |
| dwell | 480 | 80 | 560 |
| entry | 240 | 40 | 280 |

Domains (20 train, 8 validation, zero shared). All belong to the manually specified allowed domain catalog.

| Domain | Train | Validation |
|---|---:|---:|
| aquarium aeration | 12 | 0 |
| archive dust extraction | 0 | 5 |
| bread dough proofing | 12 | 0 |
| ceramic tile pressing | 12 | 0 |
| cheese brining | 0 | 5 |
| climbing wall hold testing | 0 | 5 |
| coffee hopper weighing | 12 | 0 |
| cold room chilling | 12 | 0 |
| concert hall acoustics | 12 | 0 |
| display panel calibration | 12 | 0 |
| district heating storage | 12 | 0 |
| fiber draw alignment | 12 | 0 |
| glass annealing | 0 | 5 |
| grain silo ventilation | 12 | 0 |
| inkjet reservoir conditioning | 0 | 5 |
| lens polishing | 0 | 5 |
| microgrid storage dispatch | 12 | 0 |
| museum illumination | 12 | 0 |
| optical bench isolation | 12 | 0 |
| orchard irrigation | 12 | 0 |
| paper web tension | 12 | 0 |
| pneumatic cushion filling | 12 | 0 |
| potable water filtration | 12 | 0 |
| pottery kiln firing | 12 | 0 |
| rubber sheet calendering | 12 | 0 |
| stage curtain positioning | 0 | 5 |
| textile dye blending | 12 | 0 |
| tidal basin gates | 0 | 5 |

## Executed checks

All assertions passed. Failed systems: 0. Failed requirements: 0. Checked JSON decoding, batch sizes, unique system and requirement IDs, split separation, allowed blocks, upstream references, root bindings, state ranges, guard roots, threshold sources, reciprocal hysteresis at every knot, timers, label partitions, temporal bounds including nested windows, predicate ranges, name traps, upstream and independent distractors, identifier blacklist and split quotas. Each guard contains the root exactly once and any secondary at most once. Domain exclusion was also reviewed against the explicit catalog.

## Model and label conventions

A terminal block named exactly like a continuous port binds that port. Roles are relative to the monitored controller boundary. When the driver is an input, its matching terminal is in the external stimulus fixture, which supplies the root input; the matching terminal of an output driver is inside the plant. This convention permits an explicitly modeled indirect cause in both cases. TransferFcn coefficients are in descending powers, initial_output specifies the initial value of the first-order lag, and lookup interpolation is linear. The first listed state is initial. Timers are conjunctive minimum source-state ages. Independent accessory current may operate a separate chart. Initial entry counts at time zero when the target is initially active; a missing entry has time +infinity. Q1 follows the supplied template labels. No trajectory simulation or model training was performed.
