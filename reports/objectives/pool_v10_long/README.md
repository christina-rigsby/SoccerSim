# Objective success rates

50 fixed situations per objective, against every opponent; 95% Wilson intervals. Headline: the rate against the team's weakest opponent. See soccersim/selfplay/objectives.py.

| Objective | Condition | Team | Overall | Weakest opponent | Beats library against every opponent | Target (weakest) | Met |
|---|---|---|---|---|---|---|---|
| chance_180 | fresh | best@objective | 41% (36%–46%) | 26% (16%–40%) v high_press | no | 60% | no |
| chance_180 | fresh | library | 47% (42%–52%) | 38% (26%–52%) v high_press | — | 60% | — |
| chance_180 | fresh | selector_latest | 38% (33%–43%) | 20% (11%–33%) v high_press | no | 60% | no |

## Every pairing

| Objective | Condition | Team | Opponent | n | Rate (95%) |
|---|---|---|---|---|---|
| chance_180 | fresh | best@objective | chaotic | 50 | 40% (28%–54%) |
| chance_180 | fresh | best@objective | direct | 50 | 30% (19%–44%) |
| chance_180 | fresh | best@objective | high_press | 50 | 26% (16%–40%) |
| chance_180 | fresh | best@objective | low_block_counter | 50 | 44% (31%–58%) |
| chance_180 | fresh | best@objective | mid_block | 50 | 50% (37%–63%) |
| chance_180 | fresh | best@objective | possession | 50 | 58% (44%–71%) |
| chance_180 | fresh | best@objective | wing_play | 50 | 40% (28%–54%) |
| chance_180 | fresh | library | chaotic | 50 | 54% (40%–67%) |
| chance_180 | fresh | library | direct | 50 | 44% (31%–58%) |
| chance_180 | fresh | library | high_press | 50 | 38% (26%–52%) |
| chance_180 | fresh | library | low_block_counter | 50 | 48% (35%–61%) |
| chance_180 | fresh | library | mid_block | 50 | 48% (35%–61%) |
| chance_180 | fresh | library | possession | 50 | 42% (29%–56%) |
| chance_180 | fresh | library | wing_play | 50 | 54% (40%–67%) |
| chance_180 | fresh | selector_latest | chaotic | 50 | 38% (26%–52%) |
| chance_180 | fresh | selector_latest | direct | 50 | 32% (21%–46%) |
| chance_180 | fresh | selector_latest | high_press | 50 | 20% (11%–33%) |
| chance_180 | fresh | selector_latest | low_block_counter | 50 | 48% (35%–61%) |
| chance_180 | fresh | selector_latest | mid_block | 50 | 50% (37%–63%) |
| chance_180 | fresh | selector_latest | possession | 50 | 38% (26%–52%) |
| chance_180 | fresh | selector_latest | wing_play | 50 | 40% (28%–54%) |
