# Decentralized play recognition study: results

Branch `decentralized_play_recognition_study`. Study text: STUDY.md; implementation: PLAN.md; full tables:
`reports/decentral/*/README.md`. All games: 120 s recorded games (central library team's scenarios, the
seven opponent styles, common seeds). "±" is one standard error. Differences of about two standard errors
are treated as evidence, not as clear wins.

## Headline

1. **In this simulator, the plays add little value over the players' own instincts.** A team that never
   runs a play (every player on its own defaults) created more xG than the central system,
   **+0.187 ± 0.063 per game** (70 paired games), with the same goal difference (+0.04 ± 0.10). Step 1
   points the same way: 104 of 120 roles lose no detectable value when their player learns of the play
   3 s late. Most of what a play asks, a player's instincts already do. This limits what every later
   step can show, and it is the first thing to look at before drawing design conclusions.
2. **Without sensing, coordination works but never reaches 90% in time.** With k = 3, f = 0.5 s, 72-75%
   of calls reach every role by its deadline; even k = 10, f = 0.1 s reaches only 82-87%, because some
   roles have a 0-second deadline (any delay misses it).
3. **With sensing, the team rarely settles on one play.** At k = 3, f = 0.5 s, only 50% of plays are
   staffed in time and a role is never filled in 47%. The team is split across plays in 29% of
   rescores and a player keeps switching in 20%. Its value is about the central system's (xG
   −0.001 ± 0.047, goals +0.01 ± 0.08 per game, paired); with sensing only (k = 0) it is worse
   (xG −0.074 ± 0.042, goals −0.20 ± 0.09).
4. **Disagreement comes from differing pictures, not from rule parameters.** At the central system's calls,
   all 11 players reach the same play 53% of the time; changing thresh_d, delta, thresh_g, tau, s_tol or
   thresh_u, or switching off rule 2, 3 or 4, moves that by at most 2 points. Almost all removals are by
   rule 1 (a trigger condition that looks unmet from the player's own picture).

## Before step 1

- **Urgency** (`reports/decentral/preconditions/`): thresh_u (top 30%) from 60 games. Self-assessed
  urgency tracks the true value (correlation 0.90 defending, 0.97 attacking); the most urgent player knows
  it is most urgent 86% / 97% of the time. Worked example (a cross into our box): the defender nearest the
  receiver is the most urgent player 48% of the time and in the top two 81% (21 moments only).
- **Relay**: with k nearest, 1 never reaches the whole team (nearest neighbours pair off); k = 3 reaches
  all 11 within 6 s in 40-50% of calls; k = 5 in 75-80% (0.3-1.1 s); k = 10 always (0.1 s).
- **Repositioning plays**: repositioning then carrying on v the best play in reach, 155 moments: xG
  −0.013 ± 0.008, P(kept) +0.000 ± 0.011. No benefit; the team got into shape in 39% of replays. One of
  the two repositioning plays was almost never available (its triggers need loosening).

## Step 1: delay tolerance (`reports/decentral/delay_tolerance/`)

401 moments, 35 plays (12 per play where available; 2 plays never called). Deadline = largest delay
keeping both xG and P(kept) within 10% of no delay, where a drop must also exceed two standard errors of
the paired difference (without that rule, noise in small P(kept) set most deadlines). 16 of 120 roles have
a deadline under 3 s (14 under 1.5 s), among them all roles of switch_of_play, the first presser of
high_press_sideline_trap, and recycle_possession R1 (0.9 s); 10 of 186 tasks. Per-moment deadlines vary
widely (interquartile ranges often 0-3 s) and correlate only weakly with travel time.

## Step 2: consensus rules (`reports/decentral/consensus/`)

233 central calls, 40 games; each player applies rules 1-4 to its own degraded picture; callers above
thresh_u (3.4 per moment) are all heard. All 11 on one play 53%; largest group 89% of players; players on
a green play (executed or within 10% of its score) 78%; all on green 49%. Rule 1 removes 92% of (player,
play) evaluations (mostly plays not available at all), rule 2 2%, rules 3-4 under 1%. Parameter settings
and rule ablations change agreement by at most 2 points (table in the report; example per player x play
tables with green cells: tables.html).

## Step 3: k-f frontier without sensing (`reports/decentral/frontier/`)

40 games per cell, k 0-10 x f 0.1-2 s, variants (a) perfect-view and (b) degraded-view caller.

- **Agreement in time** rises with k and falls with f: k = 2 → ~59%, k = 3 → ~73-75%, k = 5 → ~80%,
  k = 10 → 82-87% (f = 0.5 s). No cell reaches 90%, so the 90% frontier is empty; at 80% it is k ≈ 5 at
  f ≤ 0.5 s for both variants.
- **Value** does not follow agreement: k = 0 (only the caller knows) has the best game xG of the grid
  (a: +0.144 ± 0.060, b: +0.208 ± 0.070 v central −0.136 ± 0.058), consistent with the headline. Goal
  differences are within noise everywhere (+0.1 to +0.4 ± 0.2).
- **Variant (b) v (a)**: the degraded-view caller picks the central system's play 86% of the time; regret
  (central value lost) is small, 0.0007-0.0025, and value is not worse (paired, k 3, f 0.5: xG +0.062 ±
  0.044 v central, a: +0.007 ± 0.049).

## Step 4: recognizer (`reports/decentral/recognizer/`)

Per-tick attention over the 22 players and the ball, GRU over 2 s; trained on 600 games, tested on 120.
Accuracy (top belief = running play): 69% at 0.2 s, 76% at 0.5 s, 77-79% at 1-3 s; within the group of
about-as-good plays barely higher (+0-1 point). Degraded and perfect views do equally well, and exact and
value-aware soft targets do equally well. The 69% at 0.2 s, before much movement, suggests the recognizer
reads the situation (possession, ball position) more than the movement. Common confusions:
counterpress_five_seconds → mid_block_compact, switch_of_play / recycle_possession → winger_checks_short.

## Step 5: frontier with sensing

30 games per cell, k {0, 1, 2, 3, 5} x f {0.25, 0.5, 1}. Agreement in time stays at 49-60% everywhere,
and roles never filled at 38-48%: messages do not fix sensing's disagreement, because several players
start or call different plays. Value is within noise of the central system across the grid (game xG
−0.14 to −0.00 ± ~0.05). The team-level classes barely move with k: agrees on the central play 18-28%,
on another play 5-9%, splits 22-36%, keeps switching 19-25%, no play 18-23%.

## Step 6: team comparison and design choices (70 paired games, k 3, f 0.5)

| Team | xG per game | Paired xG v central | Paired goals v central | Plays staffed in time |
|---|---|---|---|---|
| Central | −0.026 ± 0.039 | — | — | 100% |
| No coordination (instincts only) | +0.161 ± 0.049 | **+0.187 ± 0.063** | +0.04 ± 0.10 | — |
| Without sensing (a) perfect-view caller | −0.019 ± 0.040 | +0.007 ± 0.049 | −0.07 ± 0.10 | 74% |
| Without sensing (b) degraded-view caller | +0.036 ± 0.032 | +0.062 ± 0.044 | +0.01 ± 0.09 | 72% |
| With sensing | −0.027 ± 0.032 | −0.001 ± 0.047 | +0.01 ± 0.08 | 50% |
| With sensing, recognizer off | +0.002 ± 0.032 | +0.028 ± 0.048 | −0.03 ± 0.08 | 52% |
| Sensing only (k = 0) | −0.100 ± 0.033 | −0.074 ± 0.042 | **−0.20 ± 0.09** | 59% |

Design choices, one at a time, paired against the baseline sensing team (or caller (b)):

| Change | Paired xG | Paired goals |
|---|---|---|
| Switching margin 0 | +0.011 ± 0.018 | −0.06 ± 0.04 |
| Switching margin 0.05 | identical to baseline (the margin never decided a choice) | |
| Delay-unaware calling (no D in rules 2, 4) | +0.043 ± 0.041 | −0.06 ± 0.07 |
| Calls carry only the top play | +0.023 ± 0.038 | −0.06 ± 0.05 |
| Confidence threshold 0.4 / 0.8 | +0.013 ± 0.039 / +0.010 ± 0.040 | −0.06 ± 0.06 / −0.04 ± 0.07 |
| Recognizer trained on exact names | −0.001 ± 0.032 | −0.06 ± 0.06 |
| delta 0.05 | −0.004 ± 0.030 | −0.09 ± 0.04 |
| tau 20% | −0.029 ± 0.012 | −0.04 ± 0.02 |
| Caller (b): hold-down 1 s | −0.002 ± 0.018 | +0.04 ± 0.03 |
| Caller (b): ball holder calls | −0.060 ± 0.043 | −0.06 ± 0.07 |

No design choice changes value clearly; the largest effects are small and about two standard errors
(tau 20% slightly worse in xG; delta 0.05 slightly worse in goals). Not yet tested: acknowledgements, k by
position or urgency, weight on committing actions. Step 7 (extensions) not started.

## Answers to the research questions

1. **k and f needed to converge in time.** Without sensing, ~80% of calls reach every role in time at
   k ≈ 5, f ≤ 0.5 s, and 90% is not reached at any k ≤ 10 because of roles with 0-second deadlines. With
   sensing, agreement in time stays near 50% at every k and f tried: messages do not make up for
   players starting different plays.
2. **Is a different play than the recorded one worse?** Mostly no measurable loss: regret is small
   (0.002 of central score for sensing, 0.001 for the degraded-view caller), and the sensing team's value
   is the central system's within noise even though it runs the central play only 46% of the time.
   This is consistent with plays mattering little here (headline 1).
3. **Costs and rewards against the degraded-view caller and the central system.** Sensing costs many more
   messages (73k v about 6.9k per game for the caller at k 3, f 0.5 s, as every high-urgency player calls), splits and
   switching, and gains nothing measurable in value; sensing alone (no messages) is worse by about two
   standard errors in goals. The degraded-view caller is as good as the perfect-view caller and the central
   system.
4. **Best design choices.** None stands out: every one-at-a-time change is within about two standard
   errors. (Follow-ups: k by position raises the caller's agreement in time to 80%.) A designated (central midfield) caller is at least as good as the ball holder; a hold-down
   does nothing measurable.

## Caveats and next steps

- The main limitation is headline 1: if instincts already do most of what plays ask, the study cannot
  separate good from bad coordination. Before refining the rules, check why (are the plays' tasks close
  to the instinct defaults; does the xG gain of the no-coordination team come from more shots of lower
  quality, given equal goals?) and consider plays whose value depends on coordination.
- Goals are noisy at 70 games; xG (unblocked shot credit) is the more precise measure, but the two disagree
  for the no-coordination team.
- Opponent styles barely differed in defence (D-064); they now do (pool v10, D-065), and step 6 was rerun
  against them (follow-ups below).
- Step 1 has 12 moments per play; per-role deadlines are uncertain.

## Follow-ups (after steps 1-6)

Full tables: `reports/decentral/comparison/`, `reports/decentral/xg_gap/`,
`reports/decentral/recognizer_extensions/`. Paired over the same 70 recorded games, k 3, f 0.5 s unless stated.

### Why instincts alone beat the central system on xG (the first caveat above)

The gap is **more and closer shots, not better ones** (`scripts/dpr_xg_gap.py`, the step 6 games replayed
exactly). Per game, without plays compared with the central system (styles as in step 6):

| | Central | No coordination | Difference |
|---|---|---|---|
| Shots | 1.23 | 2.40 | +1.17 ± 0.24 |
| Mean shot distance (m) | 18.3 | 15.4 | −3.1 ± 0.6 |
| xG per shot | 0.104 | 0.119 | +0.016 ± 0.012 |
| Passes completed | 7.8 | 2.3 | −5.5 ± 0.5 |
| Possession losses | 5.1 | 4.1 | −1.0 ± 0.3 |
| Opponent shots | 1.14 | 0.66 | −0.49 ± 0.17 |

The plays spend possession on passing (recycling, building out) and lose the ball slightly more often;
instinct carriers go forward and shoot sooner. Against the distinct styles (pool v10, D-065) the gap also
shows in goals: **+0.20 ± 0.10 per game** (xG +0.16 ± 0.05). So headline 1 now holds in goals as well as
xG, at about two standard errors. The library's plays, as written, are too patient for this simulator.

### Design choices not tested before (styles as in step 6, paired against the same team)

| Change | Paired xG | Paired goals | Agreed in time | Messages/game |
|---|---|---|---|---|
| Caller (b): acknowledgements | −0.045 ± 0.032 | +0.00 ± 0.06 | 73% (baseline 72%) | 75,430 (about 11 times) |
| Caller (b): k by position, same total links | −0.049 ± 0.038 | −0.03 ± 0.07 | **80%** (baseline 72%) | 7,552 |
| Caller (b): k by urgency, same total links | −0.090 ± 0.042 | −0.09 ± 0.06 | 75% | 7,111 |
| Sensing: k by position | +0.016 ± 0.034 | −0.04 ± 0.06 | 52% (baseline 50%) | 77,098 |
| Sensing: k by urgency | −0.010 ± 0.033 | −0.11 ± 0.06 | 52% | 77,642 |
| Sensing: weight on committing actions 0.3 | +0.023 ± 0.035 | −0.11 ± 0.06 | 50% | 73,235 |
| Sensing: weight on committing actions 0.6 | +0.004 ± 0.041 | −0.04 ± 0.08 | 56% | 72,974 |

- **k by position** (central midfielders 5 links, the keeper 1) is the one change that helps agreement:
  80% of calls reach every role in time, against 72%, with the same total links. Value does not move
  measurably.
- **k by urgency** is slightly worse in xG (about two standard errors): links follow the most urgent
  players, who are near the ball, not the roles the call must reach.
- **Acknowledgements** cost about 11 times the messages and change nothing measurable.
- **Weight on committing actions** 0.6 raises agreement from 50% to 56%; no change in value.

### Step 6 against the distinct styles (pool v10)

| Team | Paired xG v central | Paired goals v central | Agreed in time |
|---|---|---|---|
| No coordination | **+0.164 ± 0.050** | **+0.20 ± 0.10** | — |
| Perfect-view caller (a) | −0.056 ± 0.045 | +0.04 ± 0.08 | 75% |
| Degraded-view caller (b) | −0.036 ± 0.051 | −0.06 ± 0.09 | 75% |
| With sensing | +0.033 ± 0.063 | −0.04 ± 0.08 | 54% |
| Sensing only (k = 0) | −0.055 ± 0.057 | −0.09 ± 0.08 | 60% |

The conclusions of step 6 stand. Against the distinct styles, sensing only (k = 0) is no longer clearly
worse than the central system (it was −0.20 ± 0.09 in goals).

### Step 7: held-out styles

- **Convergence:** calls agree in time as often against the two held-out styles as against the training
  styles (caller (b) 76% v 74%, sensing 51% v 55%; pool v10).
- **Recognition:** a recognizer trained only against the five training styles names the running play as
  well against the held-out styles (76.1% ± 0.8%) as against the training styles (75.6% ± 0.4%). The step 4
  recognizer saw all seven. Recognition does not depend on knowing the opponent.

### Step 7: information quality (sight distance and noise; distinct styles)

| Change (against sight 30 m) | Caller (b): agreed in time / paired xG | Sensing: agreed in time / paired xG |
|---|---|---|
| Sight 10 m | 65% / −0.001 ± 0.045 | 43% / −0.073 ± 0.045 |
| Sight 20 m | 72% / +0.056 ± 0.047 | 46% / −0.103 ± 0.058 |
| Sight 30 m (baseline) | 75% | 54% |
| Sight 50 m | 75% / −0.070 ± 0.042 | 64% / +0.007 ± 0.040 |
| Whole pitch | 74% / −0.065 ± 0.043 | 68% / −0.011 ± 0.048 |
| No noise | 71% / +0.034 ± 0.045 | 54% / −0.086 ± 0.049 |
| Twice the noise | 75% / +0.019 ± 0.035 | 52% / −0.040 ± 0.050 |

- **Sight distance matters for sensing, noise does not.** Sensing agreement rises from 43% at 10 m to
  68% with the whole pitch in sight; removing or doubling position noise leaves it at 52-54%. Players
  disagree mostly about what they cannot see, not about how precisely they see it. This agrees with
  headline 4: rule 1 removals come from trigger conditions that look unmet from a player's own picture.
- The caller only needs its own picture; its agreement changes only at 10 m (65%).
- No setting changes value by more than about two standard errors (sensing at 20 m: −0.10 ± 0.06).

### Step 7: opponents reading our plays

A recognizer with the same architecture, trained on an opponent's view of our plays, reads them as well
as our teammates do: 68-80% from 0.2 to 3 s, against 69-78% for teammates. Per play, readability to
teammates and to opponents correlate at **0.96** (29 plays). What makes a play recognizable (the
situation it starts in, its shape) is equally visible to the other side. There is no readable but
unpredictable play in this library. A few plays are clearly less readable to opponents than to
teammates (wide overlap cross 33% v 54%, direct counterattack 53% v 67%, high press sideline trap 57% v 71%);
a few the other way (switch of play 65% v 49%, counterpress 81% v 66%).

### Step 7: plays never seen (stand-in for generated plays)

Four library plays were left out of training. Instead of a play's name, the network predicts for the
observer whether it has a role and where it will be in 2 s:

| | Role: accuracy (base rate) | Position error in 2 s | Constant-velocity guess |
|---|---|---|---|
| Plays seen in training | 88% (60%) | 3.0 m | 4.5 m |
| Plays never seen | **69% (75%)** | 3.5 m | 4.8 m |

- **Where a teammate is going carries over:** on unseen plays the position error is 3.5 m, against
  3.0 m on seen plays and 4.8 m for a constant-velocity guess.
- **Whether a teammate has a role does not:** 69% is below the 75% of always guessing "has a role".
  A recognizer could help players follow a generated play's movement, not tell who is in it.

### Repositioning plays

The runner play (v2) now triggers when the runner is offside or more than 5 m short of their last line.
It stays rare, because it inherits the through ball's other triggers (a midfielder or near-side centre
back on the ball with time, their line high): the through ball itself is available at about 1% of the
central system's decisions. Re-test (200 games, distinct styles, `reports/decentral/repositioning/`): it
was available at 38 moments (v1: 2). Against the best play in reach (usually the through ball itself):
xG −0.006 ± 0.005, possession kept +0.049 ± 0.027 (about two standard errors), and the runner got
into position in only 18% of replays. The overlap runner play: xG −0.004 ± 0.006, kept +0.002 ± 0.009
(162 moments). Repositioning first still brings no measurable gain in chances.

### What the follow-ups change

- The central finding is now clearer: **the plays, as written, lose to instincts because they are too
  patient** (fewer, longer shots, more passes, more turnovers), and against the distinct styles this
  shows in goals too. Coordination cannot add value while the plays it coordinates lose value. The next
  useful step is plays that attack faster (fewer passes before a shot), then rerun step 6.
- Of the design choices, **k by position** is worth adopting for a designated caller (agreement 72% → 80%
  at no extra messages).
- For sensing, **how far players see** is the information dial that matters; noise is not.
