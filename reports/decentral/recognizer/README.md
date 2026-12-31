# Step 4: the offline recognizer

`python scripts/dpr_recognizer.py`. Trained on windows (the last 2 s, as one of our players perceives it) from recorded central games with full 10 Hz tracking, about half of whose plays start partly staffed; tested on separate games. Accuracy: the top belief names the running play; within group: it names a play the soft target counts as about as good (within 10% of the called play's central score). Confidence: the top belief's probability.

| View | Target | 0.2 s | 0.5 s | 1.0 s | 2.0 s | 3.0 s | Random times |
|---|---|---|---|---|---|---|---|
| degraded | exact | 69% / 70% / 0.71 | 76% / 76% / 0.76 | 77% / 78% / 0.78 | 79% / 79% / 0.78 | 77% / 77% / 0.76 | 75% / 75% / 0.77 |
| degraded | soft | 69% / 70% / 0.68 | 76% / 76% / 0.73 | 78% / 78% / 0.75 | 78% / 79% / 0.76 | 77% / 77% / 0.75 | 76% / 77% / 0.76 |
| perfect | exact | 69% / 69% / 0.70 | 76% / 76% / 0.76 | 77% / 78% / 0.78 | 79% / 79% / 0.78 | 77% / 77% / 0.77 | 74% / 75% / 0.77 |
| perfect | soft | 69% / 70% / 0.67 | 75% / 76% / 0.73 | 77% / 78% / 0.76 | 79% / 79% / 0.76 | 77% / 77% / 0.75 | 75% / 75% / 0.76 |

Cells: accuracy / within group / mean confidence.

## Plays most often confused (degraded view, exact target, after the start)

| Running play | Taken for | Count |
|---|---|---|
| counterpress_five_seconds | mid_block_compact | 91 |
| switch_of_play | winger_checks_short | 85 |
| recycle_possession | winger_checks_short | 84 |
| winger_checks_short | fullback_outlet_bounce | 75 |
| recycle_possession | gen_94f04338a8 | 70 |
| long_ball_to_target | fullback_outlet_bounce | 68 |
| recycle_possession | fullback_outlet_bounce | 67 |
| recycle_possession | switch_of_play | 66 |
| fullback_outlet_bounce | long_ball_to_target | 62 |
| pivot_drop_back_three | fullback_outlet_bounce | 61 |
| one_two_wall_pass | recycle_possession | 60 |
| recycle_possession | wide_overlap_cross | 60 |
| third_man_combination | recycle_possession | 55 |
| cb_carry_into_midfield | fullback_outlet_bounce | 54 |
| recycle_possession | one_two_wall_pass | 52 |
| fullback_outlet_bounce | winger_checks_short | 52 |
| fullback_outlet_bounce | cb_carry_into_midfield | 49 |
| pivot_drop_back_three | cb_carry_into_midfield | 49 |
| recycle_possession | cb_carry_into_midfield | 46 |
| long_ball_to_target | gen_a05b691027 | 43 |

## Per play: accuracy 1 s after the start (degraded, exact) and catch-on time (degraded, soft: first offset at which the mean belief in the running play reaches the confidence threshold; 4 = never within 3 s)

| Play | Accuracy at 1 s | Catch-on (s) |
|---|---|---|
| build_out_short_goal_kick | 100% | 0.2 |
| low_block_box_protection | 100% | 0.2 |
| mid_block_compact | 99% | 0.2 |
| edge_of_box_shot | 90% | 0.5 |
| gen_a05b691027 | 88% | 0.5 |
| gen_7b767b3b49 | 86% | 0.2 |
| cb_carry_into_midfield | 81% | 2.0 |
| direct_counterattack | 80% | 4.0 |
| gen_94f04338a8 | 79% | 1.0 |
| gen_e9b1723f45 | 78% | 0.2 |
| winger_checks_short | 78% | 3.0 |
| fullback_outlet_bounce | 77% | 4.0 |
| counterpress_five_seconds | 70% | 0.2 |
| high_press_sideline_trap | 70% | 2.0 |
| switch_of_play | 67% | 4.0 |
| gen_cf5c9636cf | 59% | 0.2 |
| recycle_possession | 56% | 4.0 |
| long_ball_to_target | 47% | 4.0 |
| gen_6cd6536e86 | 42% | 4.0 |
| wide_overlap_cross | 40% | 4.0 |
| one_two_wall_pass | 37% | 4.0 |
| gen_7ed866b92a | 31% | 4.0 |
| pivot_drop_back_three | 30% | 4.0 |
| gen_5fa1f3645f | 0% | 4.0 |
| gen_7ae398e5e4 | 0% | 4.0 |
| gen_9f93f75d8f | 0% | 4.0 |
| gen_a20edbb411 | 0% | 4.0 |
| gen_d0cee3c696 | 0% | 4.0 |
| gen_edcabe7a8b | 0% | 4.0 |
| switch_through_keeper | 0% | 4.0 |
| third_man_combination | 0% | 4.0 |
| through_ball_behind_high_line | 0% | 4.0 |
