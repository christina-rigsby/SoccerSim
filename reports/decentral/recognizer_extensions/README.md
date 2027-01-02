# Step 7: recognizer extensions

`python scripts/dpr_recognizer_ext.py`. Step 4's tracking games (degraded view); accuracy = the top belief names the running play, from 0.2 to 3 s after it starts.

## Held-out styles

| Recognizer | Training styles | Held-out styles (possession, wing play) |
|---|---|---|
| Step 4 (trained against all 7 styles) | 75.1% ± 0.4% | 75.0% ± 0.8% |
| Trained against the 5 training styles only | 75.6% ± 0.4% | 76.1% ± 0.8% |

## Opponents reading our plays

Accuracy after the start, teammates (step 4 recognizer, a teammate's view) against opponents (the same architecture trained on an opponent's view of our plays).

| Seconds after the start | Teammates | Opponents |
|---|---|---|
| 0.2 | 69% | 68% |
| 0.5 | 76% | 75% |
| 1.0 | 78% | 78% |
| 2.0 | 78% | 80% |
| 3.0 | 76% | 77% |

Per play (at least 10 windows each): correlation between readability to teammates and to opponents **0.96** over 29 plays.

| Play | Teammates | Opponents | Windows |
|---|---|---|---|
| build_out_short_goal_kick | 100% | 100% | 467 |
| low_block_box_protection | 100% | 100% | 1370 |
| mid_block_compact | 95% | 94% | 2440 |
| edge_of_box_shot | 93% | 87% | 439 |
| gen_e9b1723f45 | 86% | 91% | 351 |
| gen_7b767b3b49 | 85% | 73% | 467 |
| gen_cf5c9636cf | 82% | 80% | 55 |
| gen_94f04338a8 | 80% | 66% | 319 |
| gen_a05b691027 | 78% | 78% | 441 |
| cb_carry_into_midfield | 77% | 71% | 401 |
| winger_checks_short | 72% | 59% | 575 |
| high_press_sideline_trap | 71% | 57% | 293 |
| direct_counterattack | 67% | 53% | 233 |
| fullback_outlet_bounce | 66% | 71% | 923 |
| counterpress_five_seconds | 66% | 81% | 394 |
| wide_overlap_cross | 54% | 33% | 76 |
| recycle_possession | 52% | 60% | 1280 |
| switch_of_play | 49% | 65% | 538 |
| long_ball_to_target | 49% | 52% | 457 |
| one_two_wall_pass | 45% | 58% | 224 |
| pivot_drop_back_three | 42% | 45% | 218 |
| gen_6cd6536e86 | 29% | 29% | 99 |
| gen_7ed866b92a | 24% | 29% | 59 |
| through_ball_behind_high_line | 13% | 13% | 23 |
| gen_a20edbb411 | 7% | 21% | 14 |
| third_man_combination | 4% | 1% | 160 |
| gen_9f93f75d8f | 0% | 0% | 23 |
| gen_d0cee3c696 | 0% | 0% | 34 |
| gen_edcabe7a8b | 0% | 0% | 10 |

## Plays never seen (stand-in for generated plays)

Left out of training: one_two_wall_pass, switch_of_play, mid_block_compact, counterpress_five_seconds. The network predicts, for the observer, whether it has a role in the running play and where it will be 2 s later.

| Windows after a play starts | Role: accuracy | Role: base rate | Position error in 2 s (m) | Constant-velocity guess (m) | Standing still (m) |
|---|---|---|---|---|---|
| plays seen in training (8799) | 88% | 60% | 3.03 | 4.49 | 6.21 |
| plays never seen (3596) | 69% | 75% | 3.46 | 4.84 | 6.90 |

