# Paired comparisons (step 6 follow-ups and step 7)

`python scripts/dpr_compare.py`. Each row: the team's games minus the baseline's on the same recorded games (120 s each), ± one standard error. ** marks a difference of more than two standard errors. Agreed in time: share of the team's calls whose every role player knew the call by the role's deadline.

## Design choices not tested before (styles as in step 6: play preferences only)

Baseline: caller-b_cmp, sensing_cmp.

| Team or change | Games | Paired xG | Paired goals | Agreed in time | Messages/game |
|---|---|---|---|---|---|
| Caller (b): acknowledgements | 70 | -0.045 ± 0.032 | +0.00 ± 0.06 | 73% | 75,430 |
| Caller (b): k by position (same total links) | 70 | -0.049 ± 0.038 | -0.03 ± 0.07 | 80% | 7,552 |
| Caller (b): k by urgency (same total links) ** | 70 | -0.090 ± 0.042 | -0.09 ± 0.06 | 75% | 7,111 |
| Sensing: k by position | 70 | +0.016 ± 0.034 | -0.04 ± 0.06 | 52% | 77,098 |
| Sensing: k by urgency | 70 | -0.010 ± 0.033 | -0.11 ± 0.06 | 52% | 77,642 |
| Sensing: weight on committing actions 0.3 | 70 | +0.023 ± 0.035 | -0.11 ± 0.06 | 50% | 73,235 |
| Sensing: weight on committing actions 0.6 | 70 | +0.004 ± 0.041 | -0.04 ± 0.08 | 56% | 72,974 |

## Extension: held-out styles

Share of calls agreed in time, against the training styles and against the two held-out styles (possession, wing play).

| Team | Training styles | Held-out styles |
|---|---|---|
| caller-a_cmp | 75% | nan% |
| caller-b_cmp | 73% | nan% |
| sensing_cmp | 50% | nan% |
