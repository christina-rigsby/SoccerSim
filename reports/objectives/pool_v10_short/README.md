# Objective success rates

100 fixed situations per objective, against every opponent; 95% Wilson intervals. Headline: the rate against the team's weakest opponent. See soccersim/selfplay/objectives.py.

| Objective | Condition | Team | Overall | Weakest opponent | Beats library against every opponent | Target (weakest) | Met |
|---|---|---|---|---|---|---|---|
| keep_15 | fresh | best@objective | 71% (68%–74%) | 49% (39%–59%) v high_press | yes | 75% | no |
| keep_15 | fresh | library | 28% (25%–32%) | 19% (13%–28%) v high_press | — | 75% | — |
| keep_15 | fresh | selector_latest | 54% (50%–58%) | 40% (31%–50%) v high_press | yes | 75% | no |
| shot_60 | fresh | best@objective | 70% (66%–73%) | 68% (58%–76%) v chaotic | no | 90% | no |
| shot_60 | fresh | library | 71% (67%–74%) | 68% (58%–76%) v mid_block | — | 90% | — |
| shot_60 | fresh | selector_latest | 70% (66%–73%) | 68% (58%–76%) v chaotic | no | 90% | no |
| win_back_20 | fresh | best@objective | 77% (74%–80%) | 59% (49%–68%) v possession | no | 75% | no |
| win_back_20 | fresh | library | 79% (76%–82%) | 70% (60%–78%) v possession | — | 75% | — |
| win_back_20 | fresh | selector_latest | 77% (74%–80%) | 59% (49%–68%) v possession | no | 75% | no |

## Every pairing

| Objective | Condition | Team | Opponent | n | Rate (95%) |
|---|---|---|---|---|---|
| keep_15 | fresh | best@objective | chaotic | 100 | 66% (56%–75%) |
| keep_15 | fresh | best@objective | direct | 100 | 78% (69%–85%) |
| keep_15 | fresh | best@objective | high_press | 100 | 49% (39%–59%) |
| keep_15 | fresh | best@objective | low_block_counter | 100 | 79% (70%–86%) |
| keep_15 | fresh | best@objective | mid_block | 100 | 75% (66%–82%) |
| keep_15 | fresh | best@objective | possession | 100 | 77% (68%–84%) |
| keep_15 | fresh | best@objective | wing_play | 100 | 73% (64%–81%) |
| keep_15 | fresh | library | chaotic | 100 | 26% (18%–35%) |
| keep_15 | fresh | library | direct | 100 | 29% (21%–39%) |
| keep_15 | fresh | library | high_press | 100 | 19% (13%–28%) |
| keep_15 | fresh | library | low_block_counter | 100 | 41% (32%–51%) |
| keep_15 | fresh | library | mid_block | 100 | 32% (24%–42%) |
| keep_15 | fresh | library | possession | 100 | 29% (21%–39%) |
| keep_15 | fresh | library | wing_play | 100 | 22% (15%–31%) |
| keep_15 | fresh | selector_latest | chaotic | 100 | 41% (32%–51%) |
| keep_15 | fresh | selector_latest | direct | 100 | 48% (38%–58%) |
| keep_15 | fresh | selector_latest | high_press | 100 | 40% (31%–50%) |
| keep_15 | fresh | selector_latest | low_block_counter | 100 | 63% (53%–72%) |
| keep_15 | fresh | selector_latest | mid_block | 100 | 63% (53%–72%) |
| keep_15 | fresh | selector_latest | possession | 100 | 59% (49%–68%) |
| keep_15 | fresh | selector_latest | wing_play | 100 | 63% (53%–72%) |
| shot_60 | fresh | best@objective | chaotic | 100 | 68% (58%–76%) |
| shot_60 | fresh | best@objective | direct | 100 | 72% (63%–80%) |
| shot_60 | fresh | best@objective | high_press | 100 | 68% (58%–76%) |
| shot_60 | fresh | best@objective | low_block_counter | 100 | 73% (64%–81%) |
| shot_60 | fresh | best@objective | mid_block | 100 | 72% (63%–80%) |
| shot_60 | fresh | best@objective | possession | 100 | 68% (58%–76%) |
| shot_60 | fresh | best@objective | wing_play | 100 | 68% (58%–76%) |
| shot_60 | fresh | library | chaotic | 100 | 70% (60%–78%) |
| shot_60 | fresh | library | direct | 100 | 74% (65%–82%) |
| shot_60 | fresh | library | high_press | 100 | 69% (59%–77%) |
| shot_60 | fresh | library | low_block_counter | 100 | 77% (68%–84%) |
| shot_60 | fresh | library | mid_block | 100 | 68% (58%–76%) |
| shot_60 | fresh | library | possession | 100 | 70% (60%–78%) |
| shot_60 | fresh | library | wing_play | 100 | 68% (58%–76%) |
| shot_60 | fresh | selector_latest | chaotic | 100 | 68% (58%–76%) |
| shot_60 | fresh | selector_latest | direct | 100 | 72% (63%–80%) |
| shot_60 | fresh | selector_latest | high_press | 100 | 68% (58%–76%) |
| shot_60 | fresh | selector_latest | low_block_counter | 100 | 73% (64%–81%) |
| shot_60 | fresh | selector_latest | mid_block | 100 | 72% (63%–80%) |
| shot_60 | fresh | selector_latest | possession | 100 | 68% (58%–76%) |
| shot_60 | fresh | selector_latest | wing_play | 100 | 68% (58%–76%) |
| win_back_20 | fresh | best@objective | chaotic | 100 | 84% (76%–90%) |
| win_back_20 | fresh | best@objective | direct | 100 | 83% (74%–89%) |
| win_back_20 | fresh | best@objective | high_press | 100 | 86% (78%–91%) |
| win_back_20 | fresh | best@objective | low_block_counter | 100 | 82% (73%–88%) |
| win_back_20 | fresh | best@objective | mid_block | 100 | 66% (56%–75%) |
| win_back_20 | fresh | best@objective | possession | 100 | 59% (49%–68%) |
| win_back_20 | fresh | best@objective | wing_play | 100 | 78% (69%–85%) |
| win_back_20 | fresh | library | chaotic | 100 | 80% (71%–87%) |
| win_back_20 | fresh | library | direct | 100 | 84% (76%–90%) |
| win_back_20 | fresh | library | high_press | 100 | 86% (78%–91%) |
| win_back_20 | fresh | library | low_block_counter | 100 | 83% (74%–89%) |
| win_back_20 | fresh | library | mid_block | 100 | 71% (61%–79%) |
| win_back_20 | fresh | library | possession | 100 | 70% (60%–78%) |
| win_back_20 | fresh | library | wing_play | 100 | 79% (70%–86%) |
| win_back_20 | fresh | selector_latest | chaotic | 100 | 84% (76%–90%) |
| win_back_20 | fresh | selector_latest | direct | 100 | 83% (74%–89%) |
| win_back_20 | fresh | selector_latest | high_press | 100 | 86% (78%–91%) |
| win_back_20 | fresh | selector_latest | low_block_counter | 100 | 82% (73%–88%) |
| win_back_20 | fresh | selector_latest | mid_block | 100 | 66% (56%–75%) |
| win_back_20 | fresh | selector_latest | possession | 100 | 59% (49%–68%) |
| win_back_20 | fresh | selector_latest | wing_play | 100 | 78% (69%–85%) |
