# Precondition checks (before step 1)

`python scripts/dpr_preconditions.py`: 60 recorded games (central team v the seven styles, 120 s), sampled every 0.5 s; baseline perception (configs/decentral.yaml: sight 30.0 m, position error 0.03 m per m).

## Urgency: thresh_u and self-assessment

| Mode | Samples (player-ticks) | thresh_u (top 30%) | Share of players above | Corr. self v true | Mean abs error / mean | Most urgent player knows it is most urgent | Self-assessed above thresh_u, precision / recall |
|---|---|---|---|---|---|---|---|
| defence | 83776 | 0.00009 | 30% | 0.90 | 0.34 | 86% | 87% / 91% |
| offence | 74624 | 0.00014 | 30% | 0.97 | 0.18 | 97% | 85% / 83% |

## Worked example: a cross towards an opponent in our box

21 ticks with an opponent's cross in the air towards a receiver in our penalty area. Rank of the outfield defender nearest that receiver by urgency (0 = most urgent): most urgent 48%, top two 81%, top three 81%.

## Calling and relay: time until all 11 have heard a call

Median over 40 calls from a central midfielder (s; never = not all within 6 s).

| k \ f | 0.1 | 0.25 | 0.5 | 1.0 |
|---|---|---|---|---|
| 1 | never | never | never | never |
| 2 | 2.5 (28% all) | 4.0 (22% all) | 3.6 (18% all) | 4.1 (12% all) |
| 3 | 1.3 (50% all) | 1.4 (50% all) | 1.6 (45% all) | 2.1 (40% all) |
| 5 | 0.3 (80% all) | 0.4 (80% all) | 0.6 (80% all) | 1.1 (75% all) |
| 10 | 0.1 (100% all) | 0.1 (100% all) | 0.1 (100% all) | 0.1 (100% all) |

## Repositioning plays

155 moments where a repositioning play was available (16 replays each, common seeds). Repositioning and then carrying on, minus the best play in reach: xG difference -0.013 ± 0.008, P(kept) +0.000 ± 0.011 (± one standard error over moments). The repositioning completed (got in shape) in 39% of replays.

| Repositioning play | Moments | Best play in reach (most often) | xG: repositioning / best | P(kept): repositioning / best |
|---|---|---|---|---|
| reposition_overlap_runner | 153 | gen_e9b1723f45 | +0.035 / +0.048 | 0.07 / 0.07 |
| reposition_runner_onside | 2 | switch_of_play | +0.029 / +0.000 | 0.06 / 0.00 |
