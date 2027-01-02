# Repositioning plays (re-test)

`python scripts/dpr_repositioning.py`: 200 recorded games (the precondition check's games), up to 4 moments per play per game where a repositioning play was available; 16 replays each with common seeds. Repositioning and then carrying on, against the best other play in reach (± one standard error over moments).

| Repositioning play | Moments | xG difference | P(kept) difference | Got in shape | Best play in reach (most often) |
|---|---|---|---|---|---|
| reposition_overlap_runner | 162 | -0.004 ± 0.006 | +0.002 ± 0.009 | 40% | gen_e9b1723f45 |
| reposition_runner_onside | 38 | -0.006 ± 0.005 | +0.049 ± 0.027 | 18% | through_ball_behind_high_line |
