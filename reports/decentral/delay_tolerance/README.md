# Step 1: delay tolerance and deadlines D

Decentralized play recognition study, subquestion 1 (`python scripts/dpr_delay_tolerance.py`). 401 play-call moments of the central system in recorded games (library team v the seven styles). Each moment is replayed with one role's players unaware of the play for 0.3, 0.6, 0.9, 1.2, 1.5, 2.0, 3.0 s (they act on their own defaults meanwhile), and with one task held back by the same delays, everything else unchanged and common random numbers across delays. Value: xG difference from the call to the end of the possession, and possession kept (for a defending play: won back) at the end of the possession or the 20 s cut-off.

**Deadline** = the largest delay at which both the mean xG difference and P(kept) stay within 10% of no delay (a measure near zero at no delay is ignored), where a drop counts only if it is also more than two standard errors of the paired difference (same moment and seeds, over moments), so noise in small values does not set a deadline; `3.0` means no loss within the grid. The role deadline is that of its first task (measured by the role-delay replays). Per-moment deadlines vary: their median and interquartile range are shown, and the correlation of the per-moment deadline with the role's travel time to its start.

| Play | Moments | Role | Deadline (s) | Limited by | Per-moment median (IQR) | Corr. with travel | P(kept) at 0 / 1.5 / 3 s | xG at 0 / 1.5 / 3 s |
Roles: 120; deadline under 0.3 s: 7, 0.3–1.5 s: 7, 2 s: 2, no loss within 3 s: 104. Median 3.0 s. Figures: `figures/<play>.png`.

|---|---|---|---|---|---|---|---|---|
| build_out_short_goal_kick | 12 | GK | 3.0 | none within grid | 3.0 (2.4–3.0) | 0.173 | 0.29 / 0.29 / 0.29 | +0.003 / +0.003 / +0.003 |
| build_out_short_goal_kick | 12 | C1 | 3.0 | none within grid | 3.0 (0.44999999999999996–3.0) | None | 0.29 / 0.31 / 0.43 | +0.003 / +0.002 / +0.001 |
| build_out_short_goal_kick | 12 | C2 | 3.0 | none within grid | 3.0 (0.675–3.0) | None | 0.29 / 0.28 / 0.27 | +0.003 / +0.003 / +0.003 |
| build_out_short_goal_kick | 12 | D1 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.29 / 0.29 / 0.29 | +0.003 / +0.003 / +0.003 |
| build_out_short_goal_kick | 12 | F1 | 3.0 | none within grid | 1.6 (0.22499999999999998–3.0) | None | 0.29 / 0.32 / 0.32 | +0.003 / +0.003 / +0.003 |
| build_out_short_goal_kick | 12 | F2 | 3.0 | none within grid | 3.0 (2.25–3.0) | None | 0.29 / 0.29 / 0.29 | +0.003 / +0.003 / +0.003 |
| build_out_short_goal_kick | 12 | S1 | 3.0 | none within grid | 3.0 (1.05–3.0) | None | 0.29 / 0.28 / 0.29 | +0.003 / +0.002 / +0.002 |
| cb_carry_into_midfield | 12 | R1 | 3.0 | none within grid | 0.75 (0.0–3.0) | 0.083 | 0.24 / 0.32 / 0.23 | +0.003 / +0.004 / +0.007 |
| cb_carry_into_midfield | 12 | R2 | 3.0 | none within grid | 0.6 (0.3–3.0) | 0.353 | 0.24 / 0.30 / 0.39 | +0.003 / +0.003 / +0.005 |
| cb_carry_into_midfield | 12 | R3 | 3.0 | none within grid | 2.5 (0.6–3.0) | 0.383 | 0.24 / 0.30 / 0.25 | +0.003 / +0.003 / +0.003 |
| counterpress_five_seconds | 12 | P1 | 3.0 | none within grid | 3.0 (1.575–3.0) | 0.197 | 0.85 / 0.81 / 0.81 | -0.018 / -0.018 / -0.019 |
| counterpress_five_seconds | 12 | P2 | 3.0 | none within grid | 3.0 (0.3–3.0) | -0.526 | 0.85 / 0.83 / 0.84 | -0.018 / -0.014 / -0.013 |
| counterpress_five_seconds | 12 | P3 | 3.0 | none within grid | 3.0 (0.525–3.0) | None | 0.85 / 0.80 / 0.77 | -0.018 / -0.015 / -0.015 |
| counterpress_five_seconds | 12 | REST | 3.0 | none within grid | 0.8999999999999999 (0.44999999999999996–3.0) | 0.32 | 0.85 / 0.82 / 0.83 | -0.018 / -0.013 / -0.016 |
| direct_counterattack | 12 | R1 | 3.0 | none within grid | 0.3 (0.0–1.425) | None | 0.10 / 0.11 / 0.11 | +0.044 / +0.046 / +0.042 |
| direct_counterattack | 12 | R2 | 3.0 | none within grid | 0.44999999999999996 (0.0–3.0) | -0.0 | 0.10 / 0.09 / 0.08 | +0.044 / +0.042 / +0.039 |
| direct_counterattack | 12 | R3 | 3.0 | none within grid | 0.6 (0.0–3.0) | 0.163 | 0.10 / 0.10 / 0.11 | +0.044 / +0.040 / +0.042 |
| direct_counterattack | 12 | R4 | 0.0 | possession | 0.0 (0.0–3.0) | 0.586 | 0.10 / 0.10 / 0.10 | +0.044 / +0.045 / +0.042 |
| edge_of_box_shot | 12 | R1 | 3.0 | none within grid | 0.6 (0.22499999999999998–2.25) | -0.138 | 0.08 / 0.08 / 0.11 | +0.046 / +0.057 / +0.061 |
| edge_of_box_shot | 12 | R2 | 1.5 | possession | 3.0 (0.0–3.0) | -0.229 | 0.08 / 0.06 / 0.07 | +0.046 / +0.051 / +0.050 |
| fullback_outlet_bounce | 12 | R1 | 0.3 | xG | 0.6 (0.0–1.65) | -0.125 | 0.22 / 0.28 / 0.21 | +0.014 / +0.005 / +0.010 |
| fullback_outlet_bounce | 12 | R2 | 3.0 | none within grid | 2.1 (0.22499999999999998–3.0) | 0.294 | 0.22 / 0.27 / 0.24 | +0.014 / +0.014 / +0.012 |
| fullback_outlet_bounce | 12 | R3 | 3.0 | none within grid | 0.3 (0.0–3.0) | -0.252 | 0.22 / 0.23 / 0.27 | +0.014 / +0.013 / +0.013 |
| fullback_outlet_bounce | 12 | R4 | 0.6 | xG | 1.75 (0.525–3.0) | None | 0.22 / 0.29 / 0.22 | +0.014 / +0.009 / +0.007 |
| gen_5fa1f3645f | 10 | R1 | 0.0 | possession | 0.0 (0.0–0.525) | None | 0.06 / 0.05 / 0.08 | +0.043 / +0.052 / +0.077 |
| gen_5fa1f3645f | 10 | R2 | 3.0 | none within grid | 0.3 (0.0–1.8) | -0.031 | 0.06 / 0.07 / 0.07 | +0.043 / +0.039 / +0.042 |
| gen_5fa1f3645f | 10 | R3 | 3.0 | none within grid | 0.6 (0.0–1.8) | -0.3 | 0.06 / 0.05 / 0.05 | +0.043 / +0.040 / +0.042 |
| gen_5fa1f3645f | 10 | R4 | 3.0 | none within grid | 1.6 (0.15–3.0) | -0.405 | 0.06 / 0.06 / 0.06 | +0.043 / +0.048 / +0.047 |
| gen_692b502c31 | 9 | R1 | 3.0 | none within grid | 1.2 (0.6–3.0) | -0.625 | 0.08 / 0.07 / 0.09 | +0.075 / +0.054 / +0.079 |
| gen_692b502c31 | 9 | R2 | 3.0 | none within grid | 3.0 (3.0–3.0) | -0.432 | 0.08 / 0.08 / 0.08 | +0.075 / +0.066 / +0.066 |
| gen_692b502c31 | 9 | R3 | 3.0 | none within grid | 3.0 (0.6–3.0) | None | 0.08 / 0.07 / 0.05 | +0.075 / +0.067 / +0.037 |
| gen_6cd6536e86 | 12 | R1 | 3.0 | none within grid | 0.3 (0.0–1.2) | 0.043 | 0.10 / 0.10 / 0.14 | +0.089 / +0.098 / +0.110 |
| gen_6cd6536e86 | 12 | R2 | 3.0 | none within grid | 0.6 (0.0–3.0) | 0.6 | 0.10 / 0.12 / 0.12 | +0.089 / +0.081 / +0.080 |
| gen_7ae398e5e4 | 12 | R1 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.08 / 0.09 / 0.08 | +0.121 / +0.124 / +0.125 |
| gen_7ae398e5e4 | 12 | R2 | 3.0 | none within grid | 3.0 (3.0–3.0) | 0.286 | 0.08 / 0.08 / 0.08 | +0.121 / +0.121 / +0.121 |
| gen_7b767b3b49 | 12 | R1 | 3.0 | none within grid | 0.3 (0.0–3.0) | -0.513 | 0.04 / 0.06 / 0.13 | +0.030 / +0.032 / +0.017 |
| gen_7b767b3b49 | 12 | R2 | 3.0 | none within grid | 3.0 (0.22499999999999998–3.0) | 0.159 | 0.04 / 0.04 / 0.05 | +0.030 / +0.030 / +0.033 |
| gen_7b767b3b49 | 12 | R3 | 3.0 | none within grid | 3.0 (0.3–3.0) | None | 0.04 / 0.03 / 0.04 | +0.030 / +0.029 / +0.031 |
| gen_7b767b3b49 | 12 | R4 | 3.0 | none within grid | 3.0 (0.3–3.0) | 0.292 | 0.04 / 0.03 / 0.05 | +0.030 / +0.029 / +0.030 |
| gen_7ed866b92a | 12 | R1 | 3.0 | none within grid | 0.0 (0.0–1.425) | 0.166 | 0.07 / 0.07 / 0.11 | +0.036 / +0.063 / +0.076 |
| gen_7ed866b92a | 12 | R2 | 3.0 | none within grid | 0.3 (0.0–1.2) | -0.122 | 0.07 / 0.06 / 0.07 | +0.036 / +0.035 / +0.035 |
| gen_81eaa89b15 | 12 | R1 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.11 / 0.11 / 0.11 | +0.153 / +0.153 / +0.153 |
| gen_81eaa89b15 | 12 | R2 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.11 / 0.11 / 0.11 | +0.153 / +0.153 / +0.153 |
| gen_81eaa89b15 | 12 | R3 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.11 / 0.11 / 0.11 | +0.153 / +0.153 / +0.153 |
| gen_81eaa89b15 | 12 | R4 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.11 / 0.11 / 0.11 | +0.153 / +0.153 / +0.153 |
| gen_81eaa89b15 | 12 | R5 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.11 / 0.11 / 0.11 | +0.153 / +0.153 / +0.153 |
| gen_94f04338a8 | 12 | R1 | 3.0 | none within grid | 0.0 (0.0–0.375) | 0.322 | 0.08 / 0.04 / 0.09 | +0.019 / +0.019 / +0.022 |
| gen_94f04338a8 | 12 | R2 | 3.0 | none within grid | 0.3 (0.0–3.0) | -0.413 | 0.08 / 0.09 / 0.09 | +0.019 / +0.022 / +0.019 |
| gen_9f93f75d8f | 12 | R1 | 3.0 | none within grid | 3.0 (0.3–3.0) | -0.407 | 0.05 / 0.07 / 0.06 | +0.017 / +0.020 / +0.017 |
| gen_9f93f75d8f | 12 | R2 | 3.0 | none within grid | 3.0 (3.0–3.0) | 0.135 | 0.05 / 0.05 / 0.06 | +0.017 / +0.016 / +0.017 |
| gen_9f93f75d8f | 12 | R3 | 3.0 | none within grid | 3.0 (3.0–3.0) | 0.135 | 0.05 / 0.05 / 0.05 | +0.017 / +0.017 / +0.017 |
| gen_9f93f75d8f | 12 | R4 | 3.0 | none within grid | 3.0 (3.0–3.0) | 0.272 | 0.05 / 0.05 / 0.05 | +0.017 / +0.017 / +0.017 |
| gen_a05b691027 | 12 | R1 | 0.0 | possession | 0.15 (0.0–1.2) | -0.478 | 0.09 / 0.21 / 0.22 | +0.006 / +0.005 / +0.003 |
| gen_a05b691027 | 12 | R2 | 3.0 | none within grid | 2.1 (0.0–3.0) | None | 0.09 / 0.10 / 0.10 | +0.006 / +0.005 / +0.004 |
| gen_a05b691027 | 12 | R3 | 3.0 | none within grid | 0.15 (0.0–3.0) | None | 0.09 / 0.10 / 0.12 | +0.006 / +0.004 / +0.006 |
| gen_a20edbb411 | 12 | R1 | 3.0 | none within grid | 3.0 (3.0–3.0) | 0.193 | 0.35 / 0.41 / 0.41 | +0.307 / +0.340 / +0.341 |
| gen_a20edbb411 | 12 | R2 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.35 / 0.35 / 0.35 | +0.307 / +0.307 / +0.308 |
| gen_a20edbb411 | 12 | R3 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.35 / 0.36 / 0.36 | +0.307 / +0.307 / +0.307 |
| gen_a20edbb411 | 12 | R4 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.35 / 0.35 / 0.36 | +0.307 / +0.306 / +0.306 |
| gen_cf5c9636cf | 12 | R1 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.12 / 0.13 / 0.14 | +0.018 / +0.018 / +0.018 |
| gen_cf5c9636cf | 12 | R2 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.12 / 0.12 / 0.12 | +0.018 / +0.018 / +0.018 |
| gen_cf5c9636cf | 12 | R3 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.12 / 0.12 / 0.12 | +0.018 / +0.017 / +0.018 |
| gen_cf5c9636cf | 12 | R4 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.12 / 0.12 / 0.12 | +0.018 / +0.017 / +0.017 |
| gen_cf5c9636cf | 12 | R5 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.12 / 0.13 / 0.13 | +0.018 / +0.018 / +0.018 |
| gen_d0cee3c696 | 12 | R1 | 3.0 | none within grid | 2.5 (0.22499999999999998–3.0) | -0.274 | 0.24 / 0.24 / 0.24 | +0.009 / +0.010 / +0.008 |
| gen_d0cee3c696 | 12 | R2 | 3.0 | none within grid | 3.0 (0.22499999999999998–3.0) | None | 0.24 / 0.25 / 0.25 | +0.009 / +0.011 / +0.009 |
| gen_d0cee3c696 | 12 | R3 | 3.0 | none within grid | 3.0 (1.725–3.0) | None | 0.24 / 0.24 / 0.23 | +0.009 / +0.010 / +0.010 |
| gen_e2f3c88f31 | 7 | R1 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.29 / 0.29 / 0.29 | +0.005 / +0.005 / +0.005 |
| gen_e2f3c88f31 | 7 | R2 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.29 / 0.29 / 0.29 | +0.005 / +0.005 / +0.005 |
| gen_e2f3c88f31 | 7 | R3 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.29 / 0.29 / 0.29 | +0.005 / +0.005 / +0.005 |
| gen_e2f3c88f31 | 7 | R4 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.29 / 0.29 / 0.29 | +0.005 / +0.005 / +0.005 |
| gen_e9b1723f45 | 12 | R1 | 3.0 | none within grid | 0.0 (0.0–1.425) | -0.288 | 0.07 / 0.06 / 0.04 | +0.063 / +0.037 / +0.034 |
| gen_e9b1723f45 | 12 | R2 | 3.0 | none within grid | 3.0 (0.0–3.0) | None | 0.07 / 0.09 / 0.10 | +0.063 / +0.061 / +0.061 |
| gen_edcabe7a8b | 12 | R1 | 3.0 | none within grid | 3.0 (2.625–3.0) | -0.245 | 0.06 / 0.09 / 0.08 | +0.033 / +0.048 / +0.041 |
| gen_edcabe7a8b | 12 | R2 | 3.0 | none within grid | 3.0 (3.0–3.0) | 0.242 | 0.06 / 0.06 / 0.07 | +0.033 / +0.037 / +0.036 |
| high_press_sideline_trap | 12 | P1 | 0.0 | possession | 0.44999999999999996 (0.0–1.175) | None | 0.78 / 0.73 / 0.65 | -0.005 / -0.005 / -0.004 |
| high_press_sideline_trap | 12 | P2 | 2.0 | possession | 1.05 (0.3–2.25) | None | 0.78 / 0.73 / 0.65 | -0.005 / -0.005 / -0.002 |
| high_press_sideline_trap | 12 | M1 | 3.0 | none within grid | 3.0 (1.875–3.0) | 0.442 | 0.78 / 0.81 / 0.78 | -0.005 / -0.004 / -0.003 |
| high_press_sideline_trap | 12 | F1 | 3.0 | none within grid | 1.75 (0.675–3.0) | None | 0.78 / 0.72 / 0.72 | -0.005 / -0.002 / -0.002 |
| high_press_sideline_trap | 12 | B | 3.0 | none within grid | 3.0 (0.825–3.0) | 0.139 | 0.78 / 0.72 / 0.78 | -0.005 / -0.002 / -0.001 |
| long_ball_to_target | 12 | R1 | 3.0 | none within grid | 0.3 (0.0–0.75) | -0.06 | 0.08 / 0.08 / 0.11 | +0.011 / +0.006 / +0.014 |
| long_ball_to_target | 12 | R2 | 3.0 | none within grid | 3.0 (0.0–3.0) | -0.063 | 0.08 / 0.12 / 0.15 | +0.011 / +0.012 / +0.011 |
| long_ball_to_target | 12 | R3 | 3.0 | none within grid | 0.15 (0.0–1.2) | -0.067 | 0.08 / 0.11 / 0.09 | +0.011 / +0.012 / +0.012 |
| low_block_box_protection | 12 | G_BACK | 3.0 | none within grid | 3.0 (1.875–3.0) | 0.677 | 0.93 / 0.94 / 0.93 | -0.055 / -0.059 / -0.061 |
| low_block_box_protection | 12 | G_MID | 3.0 | none within grid | 3.0 (1.125–3.0) | 0.105 | 0.93 / 0.94 / 0.95 | -0.055 / -0.039 / -0.036 |
| low_block_box_protection | 12 | F1 | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.93 / 0.93 / 0.92 | -0.055 / -0.056 / -0.056 |
| low_block_box_protection | 12 | F2 | 3.0 | none within grid | 3.0 (3.0–3.0) | 0.251 | 0.93 / 0.93 / 0.94 | -0.055 / -0.053 / -0.059 |
| low_block_box_protection | 12 | GK | 3.0 | none within grid | 3.0 (3.0–3.0) | None | 0.93 / 0.92 / 0.92 | -0.055 / -0.060 / -0.062 |
| mid_block_compact | 12 | G_FWD | 3.0 | none within grid | 2.5 (0.22499999999999998–3.0) | 0.03 | 0.77 / 0.74 / 0.71 | -0.013 / -0.008 / -0.006 |
| mid_block_compact | 12 | G_MID | 3.0 | none within grid | 0.44999999999999996 (0.0–3.0) | -0.228 | 0.77 / 0.76 / 0.83 | -0.013 / -0.007 / -0.003 |
| mid_block_compact | 12 | G_BACK | 3.0 | none within grid | 1.45 (0.3–3.0) | 0.438 | 0.77 / 0.74 / 0.74 | -0.013 / -0.011 / -0.014 |
| one_two_wall_pass | 12 | R1 | 2.0 | possession | 0.3 (0.0–1.875) | 0.315 | 0.08 / 0.07 / 0.04 | +0.027 / +0.036 / +0.050 |
| one_two_wall_pass | 12 | R2 | 3.0 | none within grid | 0.44999999999999996 (0.0–1.875) | 0.608 | 0.08 / 0.06 / 0.07 | +0.027 / +0.025 / +0.033 |
| pivot_drop_back_three | 12 | R1 | 3.0 | none within grid | 0.44999999999999996 (0.0–3.0) | 0.354 | 0.18 / 0.17 / 0.19 | +0.005 / +0.002 / +0.003 |
| pivot_drop_back_three | 12 | R2 | 3.0 | none within grid | 3.0 (0.22499999999999998–3.0) | 0.253 | 0.18 / 0.19 / 0.21 | +0.005 / +0.006 / +0.005 |
| pivot_drop_back_three | 12 | R3 | 3.0 | none within grid | 1.45 (0.525–3.0) | 0.201 | 0.18 / 0.19 / 0.19 | +0.005 / +0.005 / +0.005 |
| pivot_drop_back_three | 12 | R4 | 3.0 | none within grid | 1.05 (0.825–3.0) | None | 0.18 / 0.18 / 0.20 | +0.005 / +0.005 / +0.004 |
| recycle_possession | 12 | R1 | 0.9 | possession | 0.3 (0.0–0.375) | -0.195 | 0.12 / 0.11 / 0.07 | +0.023 / +0.028 / +0.025 |
| switch_of_play | 12 | R1 | 0.6 | possession | 0.3 (0.0–0.5249999999999999) | 0.385 | 0.16 / 0.11 / 0.14 | +0.020 / +0.024 / +0.025 |
| switch_of_play | 12 | R2 | 0.0 | possession | 0.15 (0.0–1.65) | 0.502 | 0.16 / 0.16 / 0.11 | +0.020 / +0.022 / +0.023 |
| switch_of_play | 12 | R3 | 0.0 | possession | 0.15 (0.0–1.2) | -0.225 | 0.16 / 0.15 / 0.15 | +0.020 / +0.019 / +0.023 |
| switch_of_play | 12 | R4 | 0.0 | possession | 0.3 (0.0–1.65) | -0.206 | 0.16 / 0.16 / 0.15 | +0.020 / +0.020 / +0.024 |
| switch_through_keeper | 3 | R1 | 3.0 | none within grid | 0.0 (0.0–0.3) | -1.0 | 0.40 / 0.19 / 0.21 | +0.003 / +0.007 / +0.006 |
| switch_through_keeper | 3 | GK | 3.0 | none within grid | 1.5 (0.9–2.25) | None | 0.40 / 0.44 / 0.40 | +0.003 / +0.003 / +0.002 |
| switch_through_keeper | 3 | R2 | 3.0 | none within grid | 0.3 (0.3–1.65) | None | 0.40 / 0.46 / 0.38 | +0.003 / +0.002 / +0.005 |
| third_man_combination | 12 | R1 | 0.6 | possession | 0.15 (0.0–0.75) | -0.088 | 0.14 / 0.12 / 0.07 | +0.019 / +0.018 / +0.017 |
| third_man_combination | 12 | R2 | 1.5 | xG | 0.0 (0.0–0.075) | 0.457 | 0.14 / 0.17 / 0.14 | +0.019 / +0.015 / +0.015 |
| third_man_combination | 12 | R3 | 3.0 | none within grid | 0.44999999999999996 (0.0–1.65) | 0.262 | 0.14 / 0.17 / 0.18 | +0.019 / +0.022 / +0.024 |
| third_man_combination | 12 | R4 | 3.0 | none within grid | 0.44999999999999996 (0.0–3.0) | None | 0.14 / 0.13 / 0.15 | +0.019 / +0.023 / +0.026 |
| through_ball_behind_high_line | 12 | R1 | 3.0 | none within grid | 0.75 (0.44999999999999996–3.0) | -0.066 | 0.07 / 0.15 / 0.22 | +0.017 / +0.020 / +0.021 |
| through_ball_behind_high_line | 12 | R2 | 3.0 | none within grid | 3.0 (0.0–3.0) | 0.254 | 0.07 / 0.10 / 0.08 | +0.017 / +0.016 / +0.015 |
| through_ball_behind_high_line | 12 | R3 | 3.0 | none within grid | 3.0 (0.825–3.0) | 0.21 | 0.07 / 0.09 / 0.10 | +0.017 / +0.014 / +0.021 |
| wide_overlap_cross | 12 | R1 | 3.0 | none within grid | 0.0 (0.0–1.2) | 0.291 | 0.05 / 0.07 / 0.02 | +0.014 / +0.011 / +0.010 |
| wide_overlap_cross | 12 | R2 | 3.0 | none within grid | 1.2 (0.3–3.0) | 0.287 | 0.05 / 0.05 / 0.03 | +0.014 / +0.018 / +0.012 |
| wide_overlap_cross | 12 | R3 | 3.0 | none within grid | 0.44999999999999996 (0.0–3.0) | -0.44 | 0.05 / 0.06 / 0.09 | +0.014 / +0.010 / +0.018 |
| wide_overlap_cross | 12 | R4 | 3.0 | none within grid | 2.5 (0.75–3.0) | -0.134 | 0.05 / 0.05 / 0.04 | +0.014 / +0.018 / +0.012 |
| wide_overlap_cross | 12 | R5 | 3.0 | none within grid | 1.35 (0.3–3.0) | -0.217 | 0.05 / 0.04 / 0.03 | +0.014 / +0.010 / +0.014 |
| winger_checks_short | 12 | R1 | 3.0 | none within grid | 1.2 (0.8999999999999999–3.0) | -0.419 | 0.21 / 0.19 / 0.20 | +0.009 / +0.011 / +0.023 |
| winger_checks_short | 12 | R2 | 3.0 | none within grid | 0.9 (0.0–1.875) | 0.493 | 0.21 / 0.24 / 0.22 | +0.009 / +0.010 / +0.014 |
| winger_checks_short | 12 | R3 | 3.0 | none within grid | 0.6 (0.0–3.0) | 0.352 | 0.21 / 0.23 / 0.23 | +0.009 / +0.005 / +0.005 |

## Task deadlines

| Play | Task (step:actor) | Deadline (s) | Limited by | Moments |
|---|---|---|---|---|
| build_out_short_goal_kick | s1:C1 | 3.0 | none within grid | 8 |
| build_out_short_goal_kick | s1:C2 | 3.0 | none within grid | 8 |
| build_out_short_goal_kick | s1:D1 | 3.0 | none within grid | 8 |
| build_out_short_goal_kick | s1:F1 | 3.0 | none within grid | 8 |
| build_out_short_goal_kick | s1:F2 | 3.0 | none within grid | 8 |
| build_out_short_goal_kick | s1:S1 | 3.0 | none within grid | 8 |
| build_out_short_goal_kick | s2:GK | 3.0 | none within grid | 8 |
| build_out_short_goal_kick | s3:S1 | 3.0 | none within grid | 8 |
| build_out_short_goal_kick | s3:ball_holder | 3.0 | none within grid | 8 |
| cb_carry_into_midfield | s1:R1 | 3.0 | none within grid | 8 |
| cb_carry_into_midfield | s1:R3 | 3.0 | none within grid | 8 |
| cb_carry_into_midfield | s1:R2 | 3.0 | none within grid | 8 |
| cb_carry_into_midfield | s2:R1 | 3.0 | none within grid | 8 |
| counterpress_five_seconds | s1:P1 | 3.0 | none within grid | 8 |
| counterpress_five_seconds | s1:P2 | 3.0 | none within grid | 8 |
| counterpress_five_seconds | s1:P3 | 3.0 | none within grid | 8 |
| counterpress_five_seconds | s1:REST | 3.0 | none within grid | 8 |
| direct_counterattack | s1:R2 | 3.0 | none within grid | 8 |
| direct_counterattack | s1:R3 | 3.0 | none within grid | 8 |
| direct_counterattack | s1:R4 | 3.0 | none within grid | 8 |
| direct_counterattack | s1b:R1 | 3.0 | none within grid | 8 |
| direct_counterattack | s2:R4 | 3.0 | none within grid | 8 |
| direct_counterattack | s2:ball_holder | 3.0 | none within grid | 8 |
| direct_counterattack | s3:ball_holder | 0.3 | possession | 8 |
| edge_of_box_shot | s1:R1 | 0.9 | xG | 8 |
| edge_of_box_shot | s1:R2 | 3.0 | none within grid | 8 |
| edge_of_box_shot | s2:R1 | 3.0 | none within grid | 8 |
| fullback_outlet_bounce | s1:R4 | 3.0 | none within grid | 8 |
| fullback_outlet_bounce | s1:R3 | 3.0 | none within grid | 8 |
| fullback_outlet_bounce | s1:R1 | 0.3 | xG | 8 |
| fullback_outlet_bounce | s2:R2 | 3.0 | none within grid | 8 |
| gen_5fa1f3645f | s1:R2 | 3.0 | none within grid | 6 |
| gen_5fa1f3645f | s1:R3 | 3.0 | none within grid | 6 |
| gen_5fa1f3645f | s1:R4 | 3.0 | none within grid | 6 |
| gen_5fa1f3645f | s2:R1 | 3.0 | none within grid | 6 |
| gen_5fa1f3645f | s3:R2 | 3.0 | none within grid | 6 |
| gen_5fa1f3645f | s4:R4 | 3.0 | none within grid | 6 |
| gen_5fa1f3645f | s4:R3 | 3.0 | none within grid | 6 |
| gen_692b502c31 | s1:R2 | 3.0 | none within grid | 6 |
| gen_692b502c31 | s1:R3 | 3.0 | none within grid | 6 |
| gen_692b502c31 | s1:R1 | 3.0 | none within grid | 6 |
| gen_692b502c31 | s2:R2 | 3.0 | none within grid | 6 |
| gen_692b502c31 | s3:R1 | 3.0 | none within grid | 6 |
| gen_692b502c31 | s4:R2 | 3.0 | none within grid | 6 |
| gen_692b502c31 | s4:R3 | 3.0 | none within grid | 6 |
| gen_6cd6536e86 | s1:R1 | 3.0 | none within grid | 8 |
| gen_6cd6536e86 | s2:R1 | 3.0 | none within grid | 8 |
| gen_6cd6536e86 | s3:R2 | 3.0 | none within grid | 8 |
| gen_6cd6536e86 | s4:R1 | 3.0 | none within grid | 8 |
| gen_7ae398e5e4 | s1:R1 | 3.0 | none within grid | 8 |
| gen_7ae398e5e4 | s2:R1 | 3.0 | none within grid | 8 |
| gen_7ae398e5e4 | s3:R2 | 3.0 | none within grid | 8 |
| gen_7ae398e5e4 | s4:R1 | 3.0 | none within grid | 8 |
| gen_7ae398e5e4 | s5:R1 | 3.0 | none within grid | 8 |
| gen_7b767b3b49 | s1:R4 | 3.0 | none within grid | 8 |
| gen_7b767b3b49 | s1:R1 | 3.0 | none within grid | 8 |
| gen_7ed866b92a | s1:R1 | 3.0 | none within grid | 8 |
| gen_7ed866b92a | s2:R1 | 3.0 | none within grid | 8 |
| gen_7ed866b92a | s3:R2 | 3.0 | none within grid | 8 |
| gen_7ed866b92a | s4:R1 | 3.0 | none within grid | 8 |
| gen_81eaa89b15 | s1:R1 | 3.0 | none within grid | 8 |
| gen_81eaa89b15 | s1:R2 | 3.0 | none within grid | 8 |
| gen_81eaa89b15 | s1:R3 | 3.0 | none within grid | 8 |
| gen_81eaa89b15 | s1:R4 | 3.0 | none within grid | 8 |
| gen_81eaa89b15 | s2:ball_holder | 3.0 | none within grid | 8 |
| gen_81eaa89b15 | s3:ball_holder | 3.0 | none within grid | 8 |
| gen_81eaa89b15 | s4:R3 | 3.0 | none within grid | 8 |
| gen_81eaa89b15 | s4:R4 | 3.0 | none within grid | 8 |
| gen_81eaa89b15 | s5:R3 | 3.0 | none within grid | 8 |
| gen_81eaa89b15 | s5:R4 | 3.0 | none within grid | 8 |
| gen_94f04338a8 | s3:ball_holder | 3.0 | none within grid | 8 |
| gen_94f04338a8 | s2:R1 | 3.0 | none within grid | 8 |
| gen_94f04338a8 | s2:ball_holder | 3.0 | none within grid | 8 |
| gen_94f04338a8 | s2:R2 | 3.0 | none within grid | 8 |
| gen_94f04338a8 | s1:R1 | 0.0 | xG | 8 |
| gen_9f93f75d8f | s1:R4 | 3.0 | none within grid | 8 |
| gen_9f93f75d8f | s1:R1 | 3.0 | none within grid | 8 |
| gen_9f93f75d8f | s2:R1 | 3.0 | none within grid | 8 |
| gen_9f93f75d8f | s3:R2 | 3.0 | none within grid | 8 |
| gen_a05b691027 | s1:R2 | 3.0 | none within grid | 8 |
| gen_a05b691027 | s1:R3 | 3.0 | none within grid | 8 |
| gen_a05b691027 | s1:R1 | 3.0 | none within grid | 8 |
| gen_a05b691027 | s2:R2 | 3.0 | none within grid | 8 |
| gen_a20edbb411 | s1:R2 | 3.0 | none within grid | 8 |
| gen_a20edbb411 | s1:R3 | 3.0 | none within grid | 8 |
| gen_a20edbb411 | s1:R4 | 3.0 | none within grid | 8 |
| gen_a20edbb411 | s2:R1 | 3.0 | none within grid | 8 |
| gen_a20edbb411 | s3:R4 | 3.0 | none within grid | 8 |
| gen_a20edbb411 | s3:ball_holder | 3.0 | none within grid | 8 |
| gen_a20edbb411 | s4:ball_holder | 3.0 | none within grid | 8 |
| gen_cf5c9636cf | s1:R1 | 3.0 | none within grid | 8 |
| gen_cf5c9636cf | s1:R2 | 3.0 | none within grid | 8 |
| gen_cf5c9636cf | s1:R3 | 3.0 | none within grid | 8 |
| gen_cf5c9636cf | s1:R4 | 3.0 | none within grid | 8 |
| gen_cf5c9636cf | s2:ball_holder | 3.0 | none within grid | 8 |
| gen_cf5c9636cf | s3:ball_holder | 3.0 | none within grid | 8 |
| gen_cf5c9636cf | s4:R3 | 3.0 | none within grid | 8 |
| gen_cf5c9636cf | s4:R4 | 3.0 | none within grid | 8 |
| gen_cf5c9636cf | s5:R3 | 3.0 | none within grid | 8 |
| gen_cf5c9636cf | s5:R4 | 3.0 | none within grid | 8 |
| gen_d0cee3c696 | s1:R1 | 3.0 | none within grid | 8 |
| gen_d0cee3c696 | s1:R2 | 3.0 | none within grid | 8 |
| gen_d0cee3c696 | s2:R1 | 0.9 | possession | 8 |
| gen_e2f3c88f31 | s1:R2 | 3.0 | none within grid | 5 |
| gen_e2f3c88f31 | s1:R3 | 3.0 | none within grid | 5 |
| gen_e2f3c88f31 | s1:R4 | 3.0 | none within grid | 5 |
| gen_e2f3c88f31 | s2:R1 | 3.0 | none within grid | 5 |
| gen_e2f3c88f31 | s3:ball_holder | 3.0 | none within grid | 5 |
| gen_e9b1723f45 | s1:R1 | 3.0 | none within grid | 8 |
| gen_e9b1723f45 | s1:R2 | 3.0 | none within grid | 8 |
| gen_e9b1723f45 | s2:R1 | 3.0 | none within grid | 8 |
| gen_e9b1723f45 | s3:ball_holder | 3.0 | none within grid | 8 |
| gen_edcabe7a8b | s1:R1 | 3.0 | none within grid | 8 |
| gen_edcabe7a8b | s2:R1 | 3.0 | none within grid | 8 |
| gen_edcabe7a8b | s3:R2 | 3.0 | none within grid | 8 |
| gen_edcabe7a8b | s4:R1 | 3.0 | none within grid | 8 |
| high_press_sideline_trap | s1:P1 | 3.0 | none within grid | 8 |
| high_press_sideline_trap | s1:P2 | 3.0 | none within grid | 8 |
| high_press_sideline_trap | s1:M1 | 3.0 | none within grid | 8 |
| high_press_sideline_trap | s1:F1 | 3.0 | none within grid | 8 |
| high_press_sideline_trap | s1:B | 3.0 | none within grid | 8 |
| long_ball_to_target | s1:R2 | 3.0 | none within grid | 8 |
| long_ball_to_target | s1:R3 | 3.0 | none within grid | 8 |
| long_ball_to_target | s1:R1 | 3.0 | none within grid | 8 |
| long_ball_to_target | s2:R2 | 3.0 | none within grid | 8 |
| low_block_box_protection | s1:G_BACK | 3.0 | none within grid | 8 |
| low_block_box_protection | s1:G_MID | 3.0 | none within grid | 8 |
| low_block_box_protection | s1:F2 | 3.0 | none within grid | 8 |
| low_block_box_protection | s1:F1 | 3.0 | none within grid | 8 |
| low_block_box_protection | s1:GK | 3.0 | none within grid | 8 |
| low_block_box_protection | s2:nearest:G_BACK | 3.0 | none within grid | 8 |
| low_block_box_protection | s2:nearest:G_MID | 3.0 | none within grid | 8 |
| mid_block_compact | s1:G_FWD | 3.0 | none within grid | 8 |
| mid_block_compact | s1:G_MID | 3.0 | none within grid | 8 |
| mid_block_compact | s1:G_BACK | 3.0 | none within grid | 8 |
| mid_block_compact | s2:nearest:G_MID | 3.0 | none within grid | 8 |
| one_two_wall_pass | s1:R1 | 3.0 | none within grid | 8 |
| one_two_wall_pass | s2:R1 | 3.0 | none within grid | 8 |
| one_two_wall_pass | s2:R2 | 3.0 | none within grid | 8 |
| one_two_wall_pass | s2:ball_holder | 3.0 | none within grid | 8 |
| one_two_wall_pass | fin:ball_holder | 3.0 | none within grid | 8 |
| pivot_drop_back_three | s1:R2 | 3.0 | none within grid | 8 |
| pivot_drop_back_three | s3:ball_holder | 3.0 | none within grid | 8 |
| pivot_drop_back_three | s1:R3 | 3.0 | none within grid | 8 |
| pivot_drop_back_three | s1:R4 | 3.0 | none within grid | 8 |
| pivot_drop_back_three | s2:R1 | 3.0 | none within grid | 8 |
| recycle_possession | s1:R1 | 0.0 | possession | 8 |
| switch_of_play | s1:R3 | 3.0 | none within grid | 8 |
| switch_of_play | s1:R1 | 0.3 | possession | 8 |
| switch_of_play | s1:R2 | 3.0 | none within grid | 8 |
| switch_of_play | s2:R3 | 3.0 | none within grid | 8 |
| switch_of_play | s2:R4 | 3.0 | none within grid | 8 |
| switch_of_play | s2:R2 | 3.0 | none within grid | 8 |
| switch_of_play | s2:ball_holder | 3.0 | none within grid | 8 |
| switch_through_keeper | s1:R2 | 3.0 | none within grid | 3 |
| switch_through_keeper | s1:R1 | 3.0 | none within grid | 3 |
| switch_through_keeper | s2:GK | 3.0 | none within grid | 3 |
| third_man_combination | s1:R2 | 0.0 | xG | 8 |
| third_man_combination | s1:R3 | 3.0 | none within grid | 8 |
| third_man_combination | s1:R4 | 3.0 | none within grid | 8 |
| third_man_combination | s1:R1 | 3.0 | none within grid | 8 |
| third_man_combination | s2:R2 | 3.0 | none within grid | 8 |
| third_man_combination | s2:ball_holder | 3.0 | none within grid | 8 |
| third_man_combination | s3:R4 | 3.0 | none within grid | 8 |
| third_man_combination | s3:R3 | 3.0 | none within grid | 8 |
| third_man_combination | s3:ball_holder | 3.0 | none within grid | 8 |
| through_ball_behind_high_line | s1:R2 | 3.0 | none within grid | 7 |
| through_ball_behind_high_line | s1:R3 | 3.0 | none within grid | 7 |
| through_ball_behind_high_line | s1:R1 | 3.0 | none within grid | 7 |
| through_ball_behind_high_line | s2:ball_holder | 3.0 | none within grid | 7 |
| through_ball_behind_high_line | s2:R3 | 3.0 | none within grid | 7 |
| wide_overlap_cross | s1:R1 | 1.5 | xG | 8 |
| wide_overlap_cross | s1:R2 | 3.0 | none within grid | 8 |
| wide_overlap_cross | s1:R3 | 3.0 | none within grid | 8 |
| wide_overlap_cross | s1:R4 | 3.0 | none within grid | 8 |
| wide_overlap_cross | s1:R5 | 3.0 | none within grid | 8 |
| wide_overlap_cross | s2:R1 | 3.0 | none within grid | 8 |
| wide_overlap_cross | s3:R2 | 3.0 | none within grid | 8 |
| wide_overlap_cross | s3:R5 | 3.0 | none within grid | 8 |
| wide_overlap_cross | s3:ball_holder | 3.0 | none within grid | 8 |
| wide_overlap_cross | fin:ball_holder | 3.0 | none within grid | 8 |
| winger_checks_short | s1:R2 | 3.0 | none within grid | 8 |
| winger_checks_short | s3:ball_holder | 3.0 | none within grid | 8 |
| winger_checks_short | s1:R3 | 0.9 | xG | 8 |
| winger_checks_short | s3:R2 | 3.0 | none within grid | 8 |
| winger_checks_short | s2:R1 | 3.0 | none within grid | 8 |
