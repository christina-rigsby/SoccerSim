# Paired comparisons (step 6 follow-ups and step 7)

`python scripts/dpr_compare.py`. Each row: the team's games minus the baseline's on the same recorded games (120 s each), ± one standard error. ** marks a difference of more than two standard errors. Agreed in time: share of the team's calls whose every role player knew the call by the role's deadline.

## Design choices not tested before (styles as in step 6: play preferences only)

Baseline: caller-b_cmp, sensing_cmp.

| Team or change | Games | Paired xG | Paired goals | Agreed in time | Messages/game |
|---|---|---|---|---|---|
| Caller (b): acknowledgements | 70 | -0.045 ± 0.032 | +0.00 ± 0.06 | 73% | 75,430 |
| Caller (b): k by position (same total links) | 70 | -0.049 ± 0.038 | -0.03 ± 0.07 | 80% | 7,552 |
| Caller (b): k by urgency (same total links) | 20 | -0.095 ± 0.058 | -0.10 ± 0.10 | 77% | 7,158 |

## Extension: held-out styles

Share of calls agreed in time, against the training styles and against the two held-out styles (possession, wing play).

| Team | Training styles | Held-out styles |
|---|---|---|
| caller-a_cmp | 75% | nan% |
| caller-b_cmp | 73% | nan% |
| sensing_cmp | 50% | nan% |
