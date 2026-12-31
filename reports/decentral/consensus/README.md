# Step 2: consensus rules and removal tables

`python scripts/dpr_consensus_tables.py`: 233 moments where the central system called a play (40 recorded games). Every player applies rules 1-4 to its own degraded picture; players above thresh_u call their lists, all calls are heard, every player applies rules 5-7. Green plays: the executed play and those within s_tol of its central score.

## Agreement, per parameter setting

| Setting | All 11 on one play | Largest group (share of players) | Players on a green play | All on green | Players on the executed play | Callers per moment |
|---|---|---|---|---|---|---|
| baseline | 53% | 89% | 78% | 49% | 77% | 3.4 |
| thresh_d 0.1 | 53% | 89% | 78% | 49% | 77% | 3.4 |
| thresh_d 0.4 | 55% | 89% | 76% | 48% | 75% | 3.4 |
| delta 0.01 | 53% | 89% | 78% | 48% | 78% | 3.4 |
| delta 0.05 | 53% | 89% | 78% | 49% | 77% | 3.4 |
| thresh_g 0.1 | 53% | 89% | 78% | 49% | 77% | 3.4 |
| thresh_g 0.4 | 55% | 89% | 78% | 50% | 77% | 3.4 |
| tau 5% | 53% | 89% | 78% | 49% | 77% | 3.4 |
| tau 20% | 53% | 89% | 78% | 49% | 77% | 3.4 |
| s_tol 5% | 53% | 89% | 77% | 48% | 77% | 3.4 |
| s_tol 20% | 53% | 89% | 80% | 50% | 77% | 3.4 |
| thresh_u top 15% | 52% | 88% | 78% | 48% | 77% | 1.8 |
| thresh_u top 50% | 53% | 89% | 78% | 49% | 77% | 5.4 |

## Which rule breaks consensus (baseline with one of rules 2-4 switched off; rule 1's removals would all fall to rule 3)

| Setting | All 11 on one play | Largest group | Players on a green play | All on green | Players on the executed play | Callers |
|---|---|---|---|---|---|---|
| without rule 2 | 53% | 89% | 78% | 49% | 77% | 3.4 |
| without rule 3 | 53% | 89% | 78% | 49% | 77% | 3.4 |
| without rule 4 | 52% | 88% | 79% | 48% | 78% | 3.4 |

## Removals (baseline): share of (player, play) evaluations removed by each rule

| Rule 1 hard gates | Rule 2 value guard | Rule 3 gate sanity | Rule 4 deadline sanity |
|---|---|---|---|
| 92% | 2% | 0% | 0% |

## The executed play: which rule removed it, per position (baseline)

| Position | Moments | Kept | Rule 1 | Rule 2 | Rule 3 | Rule 4 | Not in phase |
|---|---|---|---|---|---|---|---|
| AM | 158 | 87% | 9% | 1% | 0% | 3% | 0% |
| CB | 554 | 80% | 13% | 5% | 0% | 2% | 0% |
| CM | 396 | 88% | 7% | 3% | 0% | 3% | 0% |
| DM | 233 | 87% | 9% | 3% | 0% | 2% | 0% |
| FB | 466 | 79% | 14% | 4% | 0% | 2% | 0% |
| GK | 233 | 61% | 29% | 10% | 0% | 0% | 0% |
| ST | 233 | 84% | 11% | 3% | 0% | 3% | 0% |
| W | 290 | 85% | 11% | 1% | 0% | 2% | 0% |

Deciding rule over all players and moments (baseline): rule 5 100%, rule 6 0%, rule 7 0%.

Example tables (per player x play: `r<n>` = removed by rule n, `#<i> <value>` = place in its ranked list and value at the expected delay; green = the executed or a similarly good play; the last column is the play it chooses): tables.html.
