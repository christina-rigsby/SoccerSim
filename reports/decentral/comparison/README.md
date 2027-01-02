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

## Step 6 again against the distinct styles (pool v10, D-065)

Baseline: central_cmp_v10.

| Team or change | Games | Paired xG | Paired goals | Agreed in time | Messages/game |
|---|---|---|---|---|---|
| No coordination (instincts only) ** | 70 | +0.164 ± 0.050 | +0.20 ± 0.10 | nan% | 0 |
| Without sensing (a) perfect-view caller | 70 | -0.056 ± 0.045 | +0.04 ± 0.08 | 75% | 6,839 |
| Without sensing (b) degraded-view caller | 70 | -0.036 ± 0.051 | -0.06 ± 0.09 | 75% | 6,855 |
| With sensing | 70 | +0.033 ± 0.063 | -0.04 ± 0.08 | 54% | 72,893 |
| Sensing only (k = 0) | 70 | -0.055 ± 0.057 | -0.09 ± 0.08 | 60% | 0 |

## Extension: information quality (distinct styles; against the same team at sight 30 m)

Baseline: caller-b_cmp_v10, sensing_cmp_v10.

| Team or change | Games | Paired xG | Paired goals | Agreed in time | Messages/game |
|---|---|---|---|---|---|
| Caller (b): sight 10 m | 70 | -0.001 ± 0.045 | +0.06 ± 0.09 | 65% | 6,831 |
| Caller (b): sight 20 m | 70 | +0.056 ± 0.047 | +0.14 ± 0.10 | 72% | 6,878 |
| Caller (b): sight 50 m | 70 | -0.070 ± 0.042 | +0.01 ± 0.05 | 75% | 6,870 |
| Caller (b): whole pitch in sight | 70 | -0.065 ± 0.043 | +0.03 ± 0.05 | 74% | 6,864 |
| Caller (b): no noise | 70 | +0.034 ± 0.045 | +0.06 ± 0.08 | 71% | 6,856 |
| Caller (b): twice the noise | 70 | +0.019 ± 0.035 | +0.09 ± 0.08 | 75% | 6,831 |
| Sensing: sight 10 m | 70 | -0.073 ± 0.045 | +0.00 ± 0.08 | 43% | 71,096 |
| Sensing: sight 20 m | 70 | -0.103 ± 0.058 | -0.09 ± 0.09 | 46% | 72,205 |
| Sensing: sight 50 m | 70 | +0.007 ± 0.040 | +0.06 ± 0.10 | 64% | 72,823 |
| Sensing: whole pitch in sight | 70 | -0.011 ± 0.048 | +0.06 ± 0.09 | 68% | 72,597 |
| Sensing: no noise | 70 | -0.086 ± 0.049 | -0.06 ± 0.08 | 54% | 72,831 |
| Sensing: twice the noise | 38 | -0.048 ± 0.054 | -0.08 ± 0.09 | 51% | 73,336 |

## Extension: held-out styles

Share of calls agreed in time, against the training styles and against the two held-out styles (possession, wing play).

| Team | Training styles | Held-out styles |
|---|---|---|
| caller-a_cmp | 75% | nan% |
| caller-b_cmp | 73% | nan% |
| sensing_cmp | 50% | nan% |
| caller-a_cmp_v10 | 75% | nan% |
| caller-b_cmp_v10 | 75% | nan% |
| sensing_cmp_v10 | 54% | nan% |
