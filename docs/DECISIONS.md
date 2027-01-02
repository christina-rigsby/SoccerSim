# Decision Log

Newest first. Every entry records the **alternatives that were viable** and a **backtrack
trigger** — the concrete, observable condition that should send us back to one of them. An
alternative recorded without that condition is trivia; the trigger is what makes this log
useful in six months.

Statuses: `active` · `superseded by D-0xx` · `provisional` (implemented to unblock work, not
actually settled — always paired with an `OPEN_QUESTIONS.md` entry).

---

## D-047 · Shoot when on, a possession horizon, and a library-only learned selector (pool v3)
**Date:** 2026-11-10 · **Status:** `active`

Teams almost never shot (36 shots in 13,500 training games) because a player only shot inside
the few plays with a `shoot` step, and the learning signal per play was mostly noise.

- **Shoot when on** (`soccersim/executor/shooting.py`, `configs/ranking.yaml: shooting`): any
  ball carrier except the keeper shoots when its xG (already reduced by defender pressure) is
  at least 0.10 and no outfield defender is in the cone to the posts within 10 m. The
  simulator does not model blocked shots, so the cone check is explicit. Plays can use the same
  check as the condition `shot_clear: {ref}`; the new play `edge_of_box_shot` does. In 400
  library games: shots 41 -> 77, goals 1 -> 5.
- **Shots count by quality**: a shot adds 0.5 x its xG to the play's reward (an opponent's shot
  subtracts it), so a good chance earns credit even when missed.
- **Possession horizon** (`rewards.target: possession_return`): the critic and the generator
  learn from each play's reward plus the discounted rewards of its team's later plays in the
  same possession (until the ball is lost or a goal falls), so a set-up play shares the
  credit of the shot it leads to. The per-play reward is still logged and reported.
- **A second model, the learned selector** (`soccersim/selfplay/selector.py`): it never writes
  plays; a value model (the critic's architecture) ranks the feasible library plays on its own
  (the hand-written score is not used). It trains iteratively on its own games with
  exploration (a random feasible play 20% -> 5% of the time). The validation round-robin
  includes it, so the generator agent can be compared with "the best you can do with the
  library alone".
- These change how every team plays, so the opponent pool is bumped to **v3**, which also
  adopts run 3's promoted plays (36 library plays).

**Rationale:** both weak results (critic barely beats the per-play average; the generator does
not beat the library) share a root cause in the learning signal; fix it before scaling up.
The critic's training curve (`reports/run_3/critic_training.png`) shows held-out error flat
from epoch 2 while training loss keeps falling, which points to the data's predictability,
not model size; a learning curve over data size and a capacity comparison would tell them apart.

## D-046 · A larger library: six build-up plays, and promoted plays adopted in place
**Date:** 2026-10-03 · **Status:** `active` (part of opponent pool v2, D-045)

Most possession decisions had no option but recycling (82 % per decision, 55 % of
possessions never got past it; 95 % in our own third). The library grows two ways:

- **Six hand-written build-up plays** in `plays/offensive/`: `cb_carry_into_midfield`,
  `fullback_outlet_bounce`, `long_ball_to_target`, `pivot_drop_back_three`,
  `switch_through_keeper`, `winger_checks_short`. Each starts only before the relevant
  opposition line is broken (a trigger), and succeeds only once a named receiver has the
  ball beyond it, so a play cannot "succeed" on the state it started in.
- **Promoted plays join the library without moving.** `configs/library.yaml` lists the
  runs whose `plays/generated_and_promoted/run_<N>/` plays are loaded as library plays
  (`source: library`, provenance kept, marked `adopted_into_library`). `plays/offensive/`
  and `plays/defensive/` hold hand-written plays only. On adoption, two things are added
  in memory (files unchanged):
  - **its niche as a trigger** (`ball_in_zone` of the archive cell's start band and lane):
    a promoted play has almost no triggers of its own and was only shown to beat the
    library there. Without it, promoted plays were feasible in 94 % of decisions anywhere
    on the pitch and won 70 % of selections with negative reward;
  - **a cooldown of at least 8 s** (`adopted_min_cooldown_s`): the generator never sets
    one, and without it two promoted plays were re-run back to back (5.8 decisions per
    possession, 75 % of selections).

The library is part of the opponent pool (scripted styles choose from it), so its content
is in the pool fingerprint. Plays promoted by later runs join the library only at the next
deliberate pool version, never mid-lineage. A 400-game preview with all of this: decisions
where only recycling fits fell from 82 % to 21 %, possessions that never get past
recycling from 55 % to 8 %, and recycle's share of choices from 88 % to 40 %. Most of the
remaining gaps are "weak fit": a real play fits but scores under the generator's 0.03
threshold.

The quick-profile critic now trains on every Phase A decision (it was capped at 40,000 of
~200,000).

Run 3 (pool v1) was skipped, so the library adopts the promoted plays of runs 1 and 2.

**Rationale:** the critic can only improve choices when there is a choice; more decisions
with real options, and more of them, give it varied outcomes to learn from.

**Alternatives considered viable:** copying promoted plays into `plays/offensive/` after
review (rejected by the user: that folder is for hand-written plays); adopting promoted
plays without a niche restriction (measured: they crowd out everything else).

## D-045 · Opponent pool v2: seven styles, two held out, formations never tied to a style
**Date:** 2026-10-01 · **Status:** `active`

The scripted opponent pool is versioned (`pool_version` in `configs/league.yaml`) and frozen
at v2. Changing anything in `runs.pool_definition` is a version bump and starts a new run
lineage (D-044), so runs only ever continue along one pool.

- **Seven styles:** `high_press`, `mid_block`, `low_block_counter`, `possession`, `direct`,
  `wing_play`, `chaotic`. Each is defined by play preferences only: score bonuses for the
  library plays it likes and negative bonuses for the ones it avoids, plus a selection
  temperature (`chaotic` has no preferences and a higher temperature, so it is unpredictable).
- **No formation per style.** Every style, and every forced play evaluation (archive
  refinement, archive seeds, promotion), draws its formation at random from `formations`.
  A style can only be recognised from what it does, not from its shape.
- **Two held-out styles, `possession` and `wing_play`,** used only for evaluation and the
  regression gate. They are also kept out of Phase A self-play data, so the critic, response
  model and behaviour cloning never see them (in pool v1, `possession` was in Phase A data
  and only kept out of league training). Promotion still needs the library's median reward
  against them; that comes from separate held-out reference games
  (`data/heldout_reference_pool_v2/`) that no training step reads.
- **Base models are tied to a pool.** `meta.json` records the pool fingerprint the critic
  and generator were trained for; a league run refuses to start on models trained for a
  different pool. Pool v1 models are kept in `data/models/pool_v1/`, and runs 1–3 keep
  their own copies.
- **Carried-in plays are re-judged.** Promoted plays from runs on a different pool still
  seed the archive (D-044, option 3) but without their old evaluations, which were earned
  against different opponents; the run re-evaluates them against its training styles first.
- **The reward does not change with the pool** (same xT surface, same reward config), so
  scores across pools stay comparable.

**Rationale:** the v1 styles differed only by a small bonus on one to three plays, so
"beats every style" said little. More distinct styles widen what the generator must cope
with, and two held-out styles make the generalisation check less dependent on one opponent.
Fixing formations per style was rejected: the generator could learn to key on formation, a
shortcut that fails as soon as a real team plays a style in a different shape.

**Alternatives considered viable:** a learned or randomly perturbed style each game
(domain randomisation over preferences) instead of seven fixed styles; rotating which
styles are held out across lineages.

## D-044 · League runs build on earlier runs, but only along a consistent opponent pool
**Date:** 2026-10-01 · **Status:** `active` (see Q-037)

Runs are numbered (`data/models/runs/run_<N>/`, promoted plays in
`plays/generated_and_promoted/run_<N>/`). Each run:

1. mutates earlier runs' promoted plays alongside the library plays in generator pretraining;
2. imitates them (behaviour cloning) in the states where they were replayed;
3. seeds its QD archive with them, so a new play only takes a niche by beating them there,
   and never promotes a carried-in play again;
4. continues training the previous run's generator **only if** the opponent pool (scripted
   styles and their play weights, held-out styles, PFSP weighting, learner set, snapshot and
   exploiter-reset cadence) is identical — checked by fingerprint — **and** the previous run
   passed its regression gate. The gate replays fixed games against every scripted style,
   including the held-out one, with the run's starting and final generators; the run fails
   if the final one is worse than the start by more than `max(0.002, 25 % of |start|)`
   mean play reward against any style. On failure the next run starts from the generator
   the failed run started from (if that was itself a continuation), otherwise from the
   newly pretrained generator. Payoff and Elo carry over; the previous run's final
   generator joins the opponent pool. The PPO KL anchor is always the run's own pretrained
   generator.

**Rationale:** continuing training is only sound when consecutive runs optimise the same
objective. Switching the opponent mix between runs could leave the generator in a basin fit
to the old opponents; the fingerprint forbids it, and the per-style gate catches a run that
got worse against any one style even with the same pool.

**Alternatives considered viable:** one generator per opponent style, each continuing only
from itself and selected by the opponent model at match time (less data per generator,
exposed to style misclassification); a single generator conditioned on the opponent's
estimated style (Q-037).

**Backtrack trigger:** the gate fails repeatedly against the same style while passing the
others — the single generator cannot serve every style, and Q-037's conditioned or
per-style generators become necessary.

---

## D-043 · The self-play spec is built as a second stack beside the M1a play engine
**Date:** 2026-10-01 · **Status:** `active`

`docs/soccer_selfplay_spec.md` (the implementation spec for self-play play generation)
takes precedence over the design doc where they disagree. It specifies its own play
schema (YAML + pydantic, `plays/**`), a tick simulator, Module 2 scoring and Module 3. It
is implemented inside the existing `soccersim` package (`schema/`, `sim/`,
`controllers/`, `executor/`, `ranking/`, `generator/`, `selfplay/`, `eval/`, plus new
files in `dashboard/` and `viz/`) rather than the spec's `src/soccer_sim/` layout.

**Rationale:** the M1a JSON play DAG (`soccersim/plays`, `data/plays`) and the spec's
step state machine are different languages for the same idea; translating the twelve spec
plays into the DAG would have lost `choose`, `start_when`, group roles and dynamic actors.
Keeping one package avoids two `pyproject`s and lets the new stack reuse `Pitch`,
`draw_pitch` and the D-013 pitch-control form.

**Alternatives considered viable:**
- *Extend the M1a DAG to the spec's vocabulary.* Less code, but every spec play would need
  hand translation and the generator's grammar would target a schema the spec does not define.
- *Replace M1a outright.* Its 529 tests and the dashboard estimators still pass and still
  document real behaviour; deleting them buys nothing yet.

**Backtrack trigger:** a feature has to be implemented twice (once per stack), or someone
edits a play in the wrong library. Then port the dashboard estimators onto `TeamView` and
retire `soccersim/plays` + `data/plays`.

---

## D-042 · Score in EPV utilities; the generator is consulted on library gaps
**Date:** 2026-10-01 · **Status:** `active` (closes Q-001, Q-002, Q-003; provisional for Q-017)

Every ranking term is in EPV units and they are summed: graph path value − soft penalties −
λ·assignment cost + critic value (spec §9.4). The critic is trained on realised play
reward, so its output is commensurable with the rest by construction. Module 3 is called
when no non-fallback library play is feasible, or the best library score is below
`ranking.yaml: generator.threshold` (`activation: on_gap`); the league trains with
`activation: always` (spec Phase C samples k = 4 per decision).

**Alternatives considered viable:** log-probabilities (Q-001's leaning) — principled for
independently trained terms, but the spec fixes EPV as the currency and rewards are EPV
deltas; *always-on* generation at match time — more novelty, but at a cost of ~0.2 s CPU per
decision and against the design doc's "comes online when nothing scores above threshold".

**Backtrack trigger:** generated plays win almost every decision they enter (the critic is
over-optimistic for out-of-distribution token sequences) or never win any (Q-003's failure
mode). Either shows up as `main_generated_share` pinned near 1 or 0 in the league history.

---

## D-041 · Custom 2D simulator with pass outcomes sampled from the lane model
**Date:** 2026-10-01 · **Status:** `active` (closes Q-016)

The simulator resolves a pass at release: execution noise first, then per-opponent
interception sampled from the same probabilities `lane_open` reads, with the interceptor
steered to its interception point. Movement, ball flight, control, duels, shots, restarts
and offside are the spec §7.2 models, all parameters in `configs/sim.yaml`.

**Alternatives considered viable:** fully physical interception (ball and players move,
first touch decides) — more emergent, but `lane_open` and execution could then disagree,
which the spec forbids; Google Research Football — deferred to M10.

**Backtrack trigger:** replays show interceptions by players who visibly could not reach the
ball, or the logged interception rate drifts from the model's predicted rate (the test
`test_execution_samples_the_same_intercept_model` pins it).

---

## D-040 · Triggers are evaluated after role assignment
**Date:** 2026-10-01 · **Status:** `active`

Spec §9.1 evaluates triggers with only the ball role provisionally bound, then assigns.
Several starter triggers name other roles (`dist: role:R2 role:R1`, `lane_open R1 -> R2`),
so Module 2 runs the Hungarian assignment first and evaluates triggers and hard
constraints against the full binding.

**Backtrack trigger:** assignment becomes the bottleneck of a decision (it is ~1 ms per play
today), at which point split triggers into ball-role-only atoms (pre-filter) and the rest.

---

## D-039 · Self-anchored movement targets resolve once; pitch-control targets every 0.5 s
**Date:** 2026-10-01 · **Status:** `provisional` (see Q-034)

Spec §3.3 evaluates anchors live each tick. A `carry` or `run_to` whose target is anchored
on the ball, the ball holder or the mover's own role would chase itself forever, so those
resolve when the action is issued. `zone` / `pc_best` targets refresh every 0.5 s so the
mover does not jitter between grid cells. Everything else is live.

**Backtrack trigger:** a play needs a target that deliberately tracks the ball (e.g. "stay
5 m behind the ball") — then make freezing an explicit schema option instead.

---

## D-038 · Extra end reason `completed`
**Date:** 2026-10-01 · **Status:** `active`

A play whose steps run out without its `success` predicate holding ends `completed`; spec
§5 lists no reason for that case and calling it `success` or `abort` would mislabel critic
training data.

---

## D-037 · Generated plays use a restricted grammar; library plays are tokenized lossily
**Date:** 2026-10-01 · **Status:** `provisional` (see Q-018)

The generator writes possession plays only, in a grammar with ≤ 7 roles (R1 starts with the
ball), ≤ 5 sequential steps, ≤ 4 actions per step, `choose` with ≤ 3 branches, 15 predicate
atoms, 8 target forms and binned numbers. The grammar is a Python coroutine that yields the
allowed tokens, so decoding is masked and detokenization is the same code; validity is
100 % by construction (target > 99 %). Library plays are mapped into the subset for
behaviour cloning, dropping predicates the grammar cannot express.

**Alternatives considered viable:** a full-schema grammar (defensive plays, gotos, group
roles) — larger vocabulary and many more invalid-but-grammatical plays; a diffusion model
over continuous waypoints — spec §16.3 keeps it behind the same `sample(obs, n)` interface.

**Backtrack trigger:** the archive fills only with near-copies of library plays, or
generated plays repeatedly need a construct the grammar lacks (visible in replays).

---

## D-036 · Dense GATv2 in PyTorch instead of PyTorch Geometric
**Date:** 2026-10-01 · **Status:** `active`

The state graph is always 23 nodes, fully connected. A dense attention layer over a
(B, 23, 23) edge tensor is simpler and faster on CPU than sparse message passing, and
removes a heavy dependency. Torch itself is an optional extra (`pip install .[ml]`).

**Backtrack trigger:** variable-size graphs (substitutions, partial tracking from real data).

---

## D-035 · Token-level PPO with a KL leash to the Phase B generator
**Date:** 2026-10-01 · **Status:** `active`

The PPO ratio is clipped per token, with the sequence advantage shared by its tokens. A
single sequence-level ratio over ~100 tokens moved by an order of magnitude after one
update step in tests, which clips every sample and stalls learning.

**Backtrack trigger:** credit assignment matters (e.g. the generator learns good openings
but bad endings) — then add a per-token value head.

---

## D-034 · Execution tests use searched, pinned scenarios
**Date:** 2026-10-01 · **Status:** `active`

Spec §6.13 asks for a hand-crafted scenario per play where its triggers hold.
`scripts/find_play_scenarios.py` searches seeds of matching scenario types until Module 2's
own trigger check instantiates the play, and pins the result in
`tests/fixtures/play_scenarios.json`. The test then replays it deterministically and
checks the pinned end reason.

**Backtrack trigger:** a pinned scenario stops instantiating its play after a simulator
change and the script cannot find a new one within 60 seeds — that play's triggers have
become unreachable, which is a design problem, not a test problem.

---

## D-028 · The dashboard is asymmetric: we measure ourselves, we infer the opponent
**Date:** 2026-09-11 · **Status:** `active`

`Dashboard.team_report()` returns measurements only. `Dashboard.opponent_model()` runs
the estimators.

**Rationale:** we chose our own scheme, so "inferring" it would be measuring our own
intent through a noisy proxy. §2 splits the same way — "team state (self)" is a list of
observables, while the opponent model is explicitly the part that "grows over time".

**Alternatives considered viable:**
- *Run the estimators symmetrically.* Cheap, and would give a sanity check (the model
  should recover the scheme we know we are playing). Worth doing as a **test** technique
  rather than as a product feature — noted as a follow-up.
- *Model ourselves only through the book.* Which is what we do; §5's
  `predictability_penalty` and `historical_success_rate` are self-knowledge, and they are
  recorded rather than inferred.

**Backtrack trigger:** we need to know how *legible* our own play is to an opponent —
at which point running our own estimators against ourselves becomes the natural measure
of predictability, and the asymmetry goes.

---

## D-027 · Marking inference needs four signals, not one
**Date:** 2026-09-11 · **Status:** `provisional` (see Q-027)

A defender reads as man-marking only when all four hold: a consistent nearest attacker
(target stability), movement aligned with that attacker (displacement cosine), mean
separation inside a marking radius, and that separation *held steady*.

**Rationale, learned the hard way:** stability and alignment alone reported the zonal
scenario as `MIXED`. A zonal defender *sliding across with the ball* moves nearly
parallel to the ball carrier, so alignment cannot separate the two hypotheses. What
distinguishes them is separation: a marker holds a couple of metres and keeps holding
it, while a zonal defender's distance to any given attacker swings freely as attackers
rotate through the zone. Being close to your man is close to the definition of marking
them, so gating on proximity is principled rather than a patch.

Frames where the target barely moved are not observed at all, rather than counted as
evidence for zonal: a defender who did not move had nothing to track, and treating
that as evidence would let stationary play accumulate a false verdict.

**Alternatives considered viable:**
- *Alignment alone* — tried, insufficient, as above.
- *Voronoi/assignment-based inference* — solve a bipartite matching between defenders
  and attackers each frame and measure how stable the matching is. More principled and
  handles switching marks; heavier, and needs the Hungarian machinery M1 will bring
  anyway.
- *Classifier trained on labelled tracking data.* The real answer eventually (D-007).

**Backtrack trigger:** Q-027 — a zonal defender who sits permanently close to one
attacker is still misread as a marker (2 of 11 in the zonal scenario). If that rate
rises with more realistic movement, move to the assignment-stability formulation rather
than adding a fifth threshold.

---

## D-026 · Estimators are validated against scripted scenarios with planted ground truth
**Date:** 2026-09-11 · **Status:** `active`

`soccersim/scenarios.py` generates snapshot sequences in which the opponent's behaviour
is known by construction, each carrying a `ScenarioTruth`. Tests assert the estimator
recovers it.

**Rationale:** an estimator infers things that are not directly observable, so without
ground truth you can only check that it *runs*. Planting the answer is the only way to
score it.

**Negative controls are half the point.** An estimator that answers "man-marking" to
everything scores perfectly on a man-marking scenario. So `zonal` runs the *identical*
attacker paths with zonal defenders, and `passive_block` runs the *identical* pass
script with no pressing — anything reported there is an artefact of attacker movement or
pass frequency rather than a finding about the opponent.

**This is not the simulator.** It contains a crude constant-speed position stepper
purely to make positions change. No ball physics, no play execution, no decisions. The
real tick loop stays deferred until M1 gives it something to execute (D-011).

**Alternatives considered viable:**
- *A minimal tick-based sim loop.* Realistic motion, but no ground truth about marking or
  triggers — you would have to script those behaviours anyway, making it this plus
  physics, and committing to movement choices M1 has not settled.
- *Wait for real tracking data.* Honest, but M3 is blocked behind M1, so it shelves most
  of §2 indefinitely.

**Backtrack trigger:** the estimators pass every scenario but fail on real tracking data
— which would mean the scenarios are too clean. Expected, and the reason these are a
floor rather than a ceiling.

---

## D-025 · Press triggers are conditional rates with deferred labelling
**Date:** 2026-09-11 · **Status:** `active`

Every pass is entered as a *trial* keyed by `(direction, third)` and labelled pressed or
unpressed once its lookahead window has elapsed, via a pending queue. Triggers are the
keys whose rate exceeds a floor on mature evidence.

**Rationale:** counting presses that followed backpasses mostly measures how common
backpasses are. What matters is `P(press | backpass in the middle third)`, and that
needs the *unpressed* backpasses counted too. Without it, any team that passes backwards
a lot gets diagnosed as pressing on backpasses, and §5's `mismatch_bonus` acts on an
artefact of pass frequency.

Labelling has to be deferred because at the moment a pass happens you cannot yet know
whether a press followed.

The `passive_block` scenario demonstrates the difference: identical pass script, and the
rate for `back/middle` comes out 0.00 on mature evidence — an *evidenced absence*, not a
lack of data.

**Alternatives considered viable:**
- *Count presses per preceding pass type.* Simpler, and wrong for the reason above.
- *Score triggers by lift over the base press rate* (`P(press|X) / P(press)`). Better
  for spotting a mild but real association; harder to threshold, and needs a stable base
  rate.

**Backtrack trigger:** a trigger that matters is diluted because it fires only in a
narrow sub-case the `(direction, third)` key cannot express — then the key needs more
dimensions (score, scoreline, ball height), with the usual cost that finer keys mean
fewer trials each.

---

## D-024 · A stateful observer, with history bounded by match time
**Date:** 2026-09-11 · **Status:** `active`

`MatchObserver` ingests snapshots, derives events from the deltas, segments possessions,
and retains a buffer bounded by *elapsed match time* rather than frame count.

**Rationale:** every M0/M0.5 function is a pure function of one instant, and §2's
opponent model is defined by things that accumulate. Those cannot be fields on
`GameState`, because there is nowhere for them to accumulate. This is the somewhere.

Bounding by time rather than frames means a 10 Hz feed and a 1 Hz feed retain the same
*window of history*, so an estimator's behaviour does not silently depend on sample rate.

**Events are derived, not supplied.** Watching `ball.carrier_id` change recovers passes
and turnovers, and a pass's direction relative to the passing team is exactly what
trigger inference keys on. No action vocabulary needed — which matters, because that
arrives with M1.

Two deliberate strictnesses: a backwards clock raises rather than being tolerated, since
out-of-order replay would silently corrupt every decayed estimate; and a possession's end
position is taken from the last frame *that team held the ball*, not from the turnover
frame, because progress should measure how far they moved the ball rather than where the
opponent happened to win it.

**Alternatives considered viable:**
- *Pure streaming, no buffer.* Smallest footprint, but press-trigger detection genuinely
  needs the seconds before a press began.
- *Unbounded history with periodic batch refits.* Most accurate offline; sits badly with
  a 0.5–1 s per-epoch budget.

**Backtrack trigger:** an estimator needs a window longer than is affordable to buffer.
Then it keeps its own running summary rather than the buffer growing.

---

## D-033 · Offside is judged at the moment of the pass, not at play selection
**Date:** 2026-09-11 · **Status:** `active`

`InstantiatedPlay.violations()` does **not** check offside. The executor checks it when a
ball-releasing step actually fires, against that step's receivers.

**Rationale:** §5 says "any `run_behind`/receiving waypoint beyond the second-last
defender **at the moment of the pass** is invalid". A run beyond the line is perfectly
legal to *make* — you are only offside if the ball is played to you while you are there.
Checking at selection time rejected every counter-attack involving a run in behind, which
is most of them.

M0's `check_offside` docstring flagged this as a snapshot approximation "pending Q-009".
Resolving Q-009 is what made the correct timing expressible, so this closes that caveat.

**Alternatives considered viable:**
- *Check at instantiation* (what M0 did). Cheap, and wrong in the direction that
  discards good plays.
- *Check both, as a warning at selection and a violation at the pass.* More information,
  but a warning nothing consumes is noise.

**Backtrack trigger:** none expected. Note the related fix in D-032: a delivery target
that ignores the offside line makes every cross illegal, which is an anchor problem
rather than a checking problem.

---

## D-032 · Delivery anchors are line-aware; a releasing action's anchor is a ball target
**Date:** 2026-09-11 · **Status:** `active`

Two related corrections, both about what an anchor *means*.

`ActionSpec.releases_ball` now settles whether a step's anchor is where the **ball** goes
or where the **player** goes. `instantiate` only builds a `Waypoint` for player
destinations. Previously every anchored step produced a waypoint, so a crosser was
required to *run to* the near post — and collided with the player attacking it.

`BoxTarget` pulls its depth back to stay level with or behind the second-last defender.
A striker attacking a cross is onside by definition, so a fixed six-yard-box target is
offside against any deep block. Combined with D-033, every cross in the library aborted
until this anchor became line-aware.

**Rationale:** both are the D-003 principle applied more thoroughly. A delivery target is
a *relationship to the defence*, not a fixed spot, and the distinction between "the ball
goes here" and "the player goes here" is information the action vocabulary already had.

**Alternatives considered viable:**
- *Separate `ball_anchor` and `player_anchor` fields per step.* Explicit, but every step
  needs exactly one of them, so the action already determines which.
- *Leave `BoxTarget` fixed and let plays pick the depth.* Pushes an offside calculation
  into every hand-authored play file.

**Backtrack trigger:** a set piece, where offside does not apply from the restart — hence
the explicit `onside=False`.

---

## D-031 · Every step is bounded: timeouts run from eligibility, not activation
**Date:** 2026-09-11 · **Status:** `active`

A step that is eligible but whose trigger has not fired times out just as one that
activated and did not complete.

**Rationale:** without it a play whose trigger condition never materialises waits
forever. D-002's "be willing to abort mid-play and reselect" needs every step to be
bounded, or a single unmet condition hangs the play and nothing reselects. The failure
was found by rehearsing `switch_and_cross`, which sat waiting on a blocked switch pass
until the harness ran out of frames.

The abort reason names the trigger that never fired, which is the diagnostic that makes
an authored play debuggable.

**Alternatives considered viable:**
- *A separate, longer eligibility timeout.* More expressive; two numbers per step to
  tune for no demonstrated benefit.
- *A play-level deadline only.* Simpler, but loses which step actually stalled.

---

## D-030 · Play roles are filled by a greedy stand-in until the assignment solve lands
**Date:** 2026-09-11 · **Status:** `provisional` (see Q-032)

`plays/assignment.py` fills roles greedily, scarcest role first, breaking ties on
practised-role then fit score.

**Rationale:** the real solve is bipartite matching over capability-match edge weights
(D-004), which belongs with the graph and weight-algebra work. A placeholder lets the
whole pipeline run end to end now, and running it surfaced something worth handing over:
**capability fit alone is not enough.** The greedy pass cheerfully assigned a full-back
30 m from the play's first waypoint, and assigned a left winger to a right-flank play,
because nothing in §4's capability-match edge accounts for *where the player currently
is*. The cost matrix needs a positional term — which the kinematic reachability check
already computes.

**Alternatives considered viable:**
- *Hand-authored assignments per play per fixture.* No inference to get wrong, but
  nothing exercises the role layer.
- *Implement Hungarian now.* Would require inventing the cost semantics Q-001 governs.

**Backtrack trigger:** the real solve arrives. Delete this module; everything downstream
takes a plain `{role: player_id}` mapping either way.

---

## D-029 · A play is a triggered dependency graph over spatial anchors
**Date:** 2026-09-11 · **Status:** `active`

A play is data: named play roles (M0.5), actions (§3's vocabulary), **anchors** that
resolve to points against live state, and **triggers** that fire on events. Steps form a
DAG. Anchors, triggers and whole plays round-trip through JSON.

**Rationale — anchors.** This is the mechanism behind D-003, and the direct answer to
"plays must be flexible, not player A from (x1,y1) to (x2,y2)". §3 names four spatial
references and all four are implemented on M0 machinery: maximum pitch-control gain along
a flank, the midpoint of a measured line gap, N metres behind the last-defender line in a
channel, and the edge of a cover shadow. Because geometry is recomputed each epoch, one
play generalises across opponent shapes instead of needing a variant per formation.

**Rationale — triggers (resolving Q-009).** §3 requires event triggers, not clock times,
and M0's `Waypoint.deadline` was explicitly a placeholder to replace (D-014). Waypoint
deadlines are now *derived* from the graph — the sum of timeouts along the longest path to
a step — so the kinematic check asks the right question: can this player get there before
the play would give up on them? That also links chain depth to feasibility, which is why
§5 penalises depth.

**Rationale — the DAG.** §5 defines `chain_depth_penalty` as computed "directly from the
play's internal action-dependency graph", so the graph has to be the primary structure and
the longest path *is* the chain depth. A flat step list could not express it. The same
graph yields `single_ball` for free: two ball-touching steps conflict exactly when neither
is an ancestor of the other, since then nothing orders them. That check caught a real
error in the hand-authored three-pass counter, where the passer's and receiver's steps
were siblings.

Measured on the shipped library, chain depth tracks football intuition: presses are depth
2 and parallel, the direct counter 3, the three-pass counter 5.

**No weights.** Structural metrics are computed; turning them into penalties waits for
Q-001 (D-022's cut line applied again).

**Alternatives considered viable:**
- *Python predicate objects instead of a data registry.* Less machinery, but plays could
  not then be authored, diffed or generated as data.
- *Parameterised play templates.* Simplest to author; hides the dependency graph that
  §5 needs, and a new play shape means new code.
- *Raw coordinates with per-formation variants.* Trivial to debug, and the thing D-003
  exists to avoid.

**Backtrack trigger:** the anchor or trigger vocabulary stops being expressive enough and
plays start needing escape hatches into Python. Adding a kind to the registry is cheap;
needing arbitrary code is the signal that data-driven was the wrong call.

---

## D-023 · Every inferred value carries its own maturity
**Date:** 2026-09-11 · **Status:** `active`

`Estimate` wraps every inferred quantity with a decayed observation count and a maturity
threshold. `value` is always readable for inspection; `mature_value` returns `None` until
the threshold is crossed; `require_mature()` raises with the shortfall.

**Rationale:** §5's `mismatch_bonus` feeds opponent-model data straight into play
ranking. If the model is confidently wrong after one possession, plays get chosen on
noise — and because the chosen play then generates more observations of its own
choosing, the error is self-reinforcing. A bare point estimate makes that impossible to
guard against.

The API is shaped so the safe path is the obvious one: the natural
`if estimate.mature_value is not None` is correct by default, with no discipline required
from the caller.

Observations are **decayed, not counted**: a team that pressed in the first half and sat
deep in the second should not be described by the average of the two. A consequence worth
noting is that a stale estimate *stops* being mature, which is intended — old evidence
should not stay actionable.

**Alternatives considered viable:**
- *Bayesian posteriors per estimate.* Genuine uncertainty intervals, and they compose
  properly. Heavier, and the priors are themselves unknown (Q-008 asks what they should
  be). The better destination once there is data to set priors from.
- *Point estimates only.* Simplest; nothing then stops a one-possession sample driving a
  play choice.

**Backtrack trigger:** a consumer needs to weigh two estimates of differing confidence
against each other, rather than just gate on them. A count cannot express that
faithfully — move to posteriors.

---

## D-022 · Role fit is a raw `[0, 1]` quality reading, not a cost or a probability
**Date:** 2026-09-11 · **Status:** `active`

`role_fit` returns a weighted mean of normalised attributes. It is explicitly **not** a
cost, a utility, or `P(success)`.

**Rationale:** the weight algebra is unresolved (Q-001). Turning fit into an edge weight
now would pick a semantics by accident — the exact failure mode these documents exist to
prevent. A unitless quality reading is the most that can honestly be computed before
Q-001 closes, and mapping it onto whatever algebra wins is a later, explicit step.

**Alternatives considered viable:**
- *Emit a cost directly* (`1 - fit`, or `-log(fit)`). Convenient for the Hungarian solve,
  but each of those IS a choice of algebra.
- *Emit a calibrated success probability.* The right long-term answer if Q-001 lands on
  log-probabilities, but it needs outcome data to calibrate against.

**Backtrack trigger:** Q-001 closes. At that point add a conversion at the boundary
rather than changing what `role_fit` returns, so the fit score stays inspectable.

---

## D-021 · Only our own players have authored attributes
**Date:** 2026-09-11 · **Status:** `active`

`PlayerState.attributes` is `Attributes | None`. Home players get theirs from a roster
file; away players carry `None`, and `role_fit` raises an explanatory error rather than
scoring them. `parse_roster` refuses a roster whose `team` is `away`.

**Rationale:** we know our own squad's ratings because we wrote them down. An opponent's
have to be *inferred from observed play*, which is Q-008 and M2's job. Letting away
players default to 50s would make every opponent an identical average team while looking
like real data — worse than an explicit gap, because it silently succeeds.

**Alternatives considered viable:**
- *Default opponents to league-average attributes.* Simple, and arguably a reasonable
  prior. Rejected for now because an uninformative prior that reads as data is how
  modelling errors get laundered; revisit once M2 can say how confident the inference is.
- *Require attributes on every player.* Would force fabricating opponent data.

**Backtrack trigger:** M2 produces attribute estimates with usable uncertainty. Then
away players carry inferred attributes plus a confidence, and the `None` case disappears.

---

## D-020 · `min_role_coverage` gates on per-attribute minimums, not on a fit threshold
**Date:** 2026-09-11 · **Status:** `active`

Each `PlayRole` carries sparse `minimums` in native units (0–100 for attributes, SI for
physical). Coverage fails when no available player clears every one.

**Rationale:** a threshold on the fit score would need the score to mean something, which
drags Q-001 into a hard constraint that does not otherwise depend on it. Per-attribute
minimums are also far more interpretable — "a target forward needs heading ≥ 58" is a
statement you can argue with, where "fit ≥ 0.63" is not — and they produce an actionable
diagnostic: which attribute fell short, and by how much.

Comparison happens on the normalised scale, so attributes where lower is better
(`reaction_time`) invert automatically and "meets the minimum" always means "is at least
this good". Minimums are validated against their scale at construction, because a
physical minimum above the reference ceiling would clip to 1.0 and silently pass everyone.

**Alternatives considered viable:**
- *Threshold on the fit score.* One number per role instead of several. Rejected per above.
- *No hard coverage check; let bad fits be expensive.* This is what §5 explicitly rules
  out: coverage failure is infeasibility "regardless of assignment cost".

**Backtrack trigger:** minimums prove too blunt — e.g. a role genuinely needs "either
great pace or great positioning", which a conjunction of floors cannot express. Then the
gate becomes a small predicate rather than a dict.

---

## D-019 · Attributes are 0–100 and lean; physical capability stays SI
**Date:** 2026-09-11 · **Status:** `active`

Thirteen technical/mental attributes on a 0–100 scale in `domain/attributes.py`. Physical
capability stays in `CapabilityProfile` in SI units. `PHYSICAL_RANGES` projects the SI
values onto 0–1 so role matching can read both.

**Rationale:** the kinematics layer does real physics with speed and acceleration, so
those must stay in metres and seconds — converting a 0–100 "pace" rating into m/s would
mean inventing a mapping and then computing arrival times from a made-up number. The
0–100 attributes have no physical meaning and are only ever compared with each other, so
a conventional game-style scale is fine and is much easier to hand-author.

The set is lean on purpose, and a test enforces that **every attribute is read by at
least one role in the catalogue**. An attribute with no consumer is a number that invites
false precision and drifts out of date.

**Alternatives considered viable:**
- *~30 FM-style attributes.* More expressive; most would have no consumer.
- *~5 attributes.* Cannot distinguish a target forward from a poacher, which is the whole
  discrimination role matching exists to make.
- *One unified 0–100 scale including physical.* Loses real units where they matter.

**Backtrack trigger:** a play needs a distinction the current 13 cannot express. Add the
attribute *and* the role that reads it in the same change, so the invariant holds.

Also recorded: fatigue degrades **physical** inputs to fit (extending D-006 into role
matching, so a tired player is genuinely worse at a pace-dependent role) but not technical
ones. That asymmetry is a simplification, tracked as Q-021.

---

## D-018 · Positional slot and play role are separate concepts
**Date:** 2026-09-11 · **Status:** `active`

`PositionalRole` (GK, LB, RCM, …) is where a player lines up. `PlayRole`
("overlap_runner", "target_forward") is a job a play needs someone to do. They are
different fields with different types, and matching is by capability, not by label.

**Rationale:** this is what makes plays generalise. The Overlap play needs someone who can
overlap and cross; a right-back, right-midfielder or even a right centre-mid might be the
best answer on the day. Tying play roles to slots would mean authoring a variant of every
play per formation — the same trap D-003 avoids for waypoints.

A consequence worth stating plainly, because it looks like a bug and is not: a holding
midfielder can outscore both centre-backs at `ball_playing_defender`. That is the model
working.

One **hard** exception: `required_slots` gates a role to particular slots, used only where
exclusivity is a rule of the game rather than a preference. In practice that is the
goalkeeper alone. Without it an outfielder with good passing and positioning outranks the
actual keeper at `sweeper_keeper`, and no attribute minimum can prevent it because the
shortfall is not in any attribute. `affinities` remains purely advisory.

**Alternatives considered viable:**
- *One `role` field, as before.* Simplest, and what M0 shipped. Cannot express "who should
  make this run" at all.
- *Hand-tag each player with the roles they can fill.* Matches how a coach thinks, but
  needs a manual pass per new play and cannot rank two eligible players.
- *Derive fit purely from attributes, no familiarity tracking.* Then §5's
  `role_familiarity` soft constraint has nothing to read and cannot be implemented; hence
  the `practised_roles` set alongside derived fit.

**Backtrack trigger:** none expected. If the catalogue grows unmanageable, the fix is
composing roles from smaller requirement fragments, not recombining the two concepts.

---

## D-017 · Turn cost in `time_to_point` = perpendicular speed / max_accel
**Date:** 2026-09-10 · **Status:** `provisional` (see Q-015)

Arrival time charges `‖v − max(v·û, 0)·û‖ / max_accel` to redirect existing momentum, then
runs a trapezoidal profile from the target-aligned speed component. A player sprinting away
from the target pays the full cost of arresting their velocity.

**Rationale:** cheap, vectorises over a grid, continuous, and gets the sign of the effect
right (momentum away from a point costs time). That is enough for the qualitative "who owns
this space" question.

**Alternatives considered viable:**
- *Ignore velocity entirely (pure distance).* Rejected — makes transition moments, which is
  exactly where counter-attacking strategies live, indistinguishable from settled play.
- *Curved-path / bicycle model with speed loss in the turn.* More faithful, but needs a
  turn-radius parameter per player that we cannot yet estimate.
- *Fitted arrival-time model from tracking data.* The right long-term answer; needs SoccerNet
  ingest, which is M3.

**Backtrack trigger:** control fields visibly disagree with intuition on transition
snapshots, or arrival-time error against real tracking data exceeds ~0.3 s.

---

## D-016 · Passing lanes use constant ball speed
**Date:** 2026-09-10 · **Status:** `provisional` (see Q-007)

`assess_lane` compares defender arrival times against a ball travelling at a fixed speed
along a straight 2-D segment.

**Rationale:** the foundation layer needs *a* lane test to build the interface against, and
constant speed is the version with no unknown parameters.

**Alternatives considered viable:**
- *Per-pass-type models* (`ground` with rolling deceleration, `lofted` ballistic, `through`
  weighted into space) — matches §3's action vocabulary and is where this must end up.
- *Sampled pass-outcome probability* (Spearman-style), which would fold lane assessment and
  pitch control into one model.

**Backtrack trigger:** the first time a lofted or through ball needs evaluating — the 2-D
occlusion test is simply wrong for a ball travelling over a defender's head, not just
imprecise.

---

## D-015 · xT is an uncalibrated analytic prior
**Date:** 2026-09-10 · **Status:** `provisional` (see Q-006)

`AnalyticThreatSurface` returns `exp(−d/18) · 1/(1 + (|y|/16)²)` — monotone toward goal,
symmetric about the centre line, bounded in (0, 1]. Exposed behind a `ThreatSurface`
protocol so a fitted grid can replace it without touching callers.

**Rationale:** the shape is what downstream code needs to be written against; the magnitudes
are not needed until coefficients get tuned.

**Alternatives considered viable:**
- *Fitted from SoccerNet* — the real answer, blocked behind data ingest.
- *A published xT grid* (e.g. Karun Singh's) — quick, credible, but licence and
  pitch-convention mapping need checking.
- *Goal-angle-based analytic prior* (angle subtended by the posts) — more principled than the
  `|y|` term, but degenerate at the goal mouth.

**Backtrack trigger:** anyone proposes to tune soft-constraint coefficients (Q-014). Do not
tune against this surface.

---

## D-014 · `Waypoint` is the feasibility interface, defined ahead of `Play`
**Date:** 2026-09-10 · **Status:** `active`

Feasibility checks consume `Waypoint(player_id, target, deadline, action)` rather than a full
`Play`. Plays will later compose lists of waypoints.

**Rationale:** the hard kinematic constraints (§5) are testable against a single waypoint and
do not need the ranking design settled. Waiting for `Play` would block foundation work behind
Q-001 and Q-009, which are the two least-settled questions in the project.

**Alternatives considered viable:**
- *Wait for the `Play` type.* Rejected — couples M0 to unresolved M1 design.
- *Check against raw `(player, point, time)` tuples.* Same thing with less documentation.

**Known limitation:** `deadline` is an absolute offset in seconds. §3 requires
event-triggered waypoints (Q-009), so this field is a placeholder to be **replaced**, not
extended.

**Backtrack trigger:** none expected; this is subsumed when Q-009 closes and the trigger
representation lands.

---

## D-013 · Pitch control = sigmoid over time-to-intercept advantage
**Date:** 2026-09-10 · **Status:** `provisional` (see Q-005)

`control = σ(λ · (t_def_best − t_att_best))` where arrival times come from
`kinematics.time_to_point` and λ = 1.5 per second.

**Rationale:** captures velocity (unlike Voronoi), needs no calibration data (unlike
Spearman), vectorises cleanly over a grid, and reuses the same arrival-time function as the
kinematic hard constraint — so the space layer and the constraint layer cannot disagree about
whether a player can reach a point.

**Alternatives considered viable:**
- *Plain distance Voronoi.* Cheaper and fully parameter-free, but momentum-blind.
- *Full Spearman pitch control* with pass-outcome probability. The most faithful, but needs
  pass-completion data to calibrate.

**Backtrack trigger:** λ proves un-tunable, or the field disagrees with real tracking data in
a way a single sharpness constant cannot fix — then move up to Spearman rather than patching.

---

## D-012 · Coordinate system: metres, centre origin, attacking +x
**Date:** 2026-09-10 · **Status:** `active`

105 × 68 m pitch. `x ∈ [−52.5, 52.5]`, `y ∈ [−34, 34]`, origin at the centre mark. A team's
`attacking_direction` is `+1` or `−1` and multiplies `x`.

**Rationale:** signed `y` makes centrality and mirror-symmetry assertions trivial (`f(y) ==
f(−y)`), which is how most of the geometry tests are written. Signed attacking direction means
one code path handles both halves.

**Alternatives considered viable:**
- *Corner origin, `x ∈ [0, 105]`.* Matches most tracking-data providers, so ingest will need a
  conversion either way — but loses free symmetry tests.
- *Normalised `[0,1]²`.* Resolution-independent, but kinematics needs real metres and seconds,
  so it would mean converting on every call.

**Backtrack trigger:** none likely — conversion at the data-ingest boundary is a few lines.

---

## D-011 · Static snapshot rendering, no tick loop yet
**Date:** 2026-09-10 · **Status:** `active`

`viz/render.py` draws a single game state with optional pitch-control, lane, and threat
overlays. No time-stepping.

**Rationale:** the space layer's failure mode is subtly wrong geometry, which an image catches
and numeric assertions on synthetic cases do not. A tick loop would force movement-physics
decisions before there is any scoring function to drive movement.

**Alternatives considered viable:**
- *Tick loop + animation now.* Would validate the replanning cadence (Q-012) earlier.
- *Tests only.* Fastest, but spatial bugs stay invisible.

**Backtrack trigger:** M1's end-to-end play selection lands — at that point a loop is needed
to see whether abort-and-reselect (D-002) behaves.

---

## D-010 · First implementation slice = foundation layer only
**Date:** 2026-09-10 · **Status:** `active`

Domain model, space/geometry layer, and kinematic feasibility. No ranking graph, no plays, no
ML.

**Rationale:** directly follows the design doc's own build order (§6, "Suggested build
order"): everything downstream depends on a good "is this good for us right now" scoring
function, so building the ranking graph first would mean writing edge weights against
geometry that does not exist.

**Alternatives considered viable:**
- *Thin vertical slice through modules 1+2* — one full Objective→Play selection running
  end-to-end. More motivating, but most of it would be provisional pending Q-001.

**Backtrack trigger:** n/a — superseded naturally by M1.

---

## D-009 · Python 3.11 + numpy / scipy / matplotlib
**Date:** 2026-09-10 · **Status:** `active`

**Rationale:** the geometry layer is grid math (numpy), the assignment step is
`scipy.optimize.linear_sum_assignment`, and module 3 is entirely Python-ecosystem
(SoccerNet, torch, GNNs). One language end to end, no bridge.

**Alternatives considered viable:**
- *TypeScript / Node.* Better if the endpoint is a browser-rendered simulation, but forces a
  Python bridge or reimplementation for module 3.
- *Rust core + Python bindings.* Fastest per-epoch replanning, cleanest physics, but much
  slower to prototype while the design is still moving.

**Backtrack trigger:** per-epoch replanning misses the 0.5 s budget (Q-012) after the obvious
numpy vectorisation is already done. Then move the space layer to a Rust core and keep the
ranking and ML layers in Python.

---

## D-008 · Build order: space layer and critic before generator
**Date:** from design doc §6 · **Status:** `active`

**Rationale:** the doc's own reasoning — the ranking system's constraint checks, the
generator's candidate ranking, and even a naive rule-based module-3 fallback all depend on
having a good "is this good for us right now" scoring function.

**Alternatives considered viable:** *ranking graph first* (more visible progress, but weights
would be written against absent geometry); *generator first* (most novel, but nothing to
evaluate its output with).

**Backtrack trigger:** none — this is a sequencing decision, not a design one.

---

## D-007 · SoccerNet as the prototyping data source
**Date:** from design doc §6 · **Status:** `active`

SoccerNet-GSR for structured per-frame game states, SoccerNet-Tracking for raw trajectories,
Action Spotting for play-boundary segmentation.

**Rationale:** open and adequate for prototyping.

**Known limitation, from the doc:** broadcast-camera-derived tracking has calibration noise
and misses off-screen players. Treat as noisy-continuous, not ground truth.

**Alternatives considered viable:** *Skillcorner* or *StatsBomb 360* — professional-grade
full-pitch tracking.

**Backtrack trigger:** critic accuracy plateaus and error analysis points at tracking noise
or missing off-screen players rather than model capacity.

---

## D-006 · Fatigue degrades capability, it does not add a penalty
**Date:** from design doc §5 · **Status:** `active`

Fatigue reduces the effective capability score on the RoleRequirement→Player edge.
Implemented now as `PlayerState.effective_capability()`, which scales `max_speed` and
`max_accel` by stamina.

**Rationale:** this makes fatigue automatically penalise *high-sprint-demand roles for tired
players specifically*, rather than penalising tired players uniformly regardless of what is
being asked of them.

**Alternatives considered viable:** *flat additive soft penalty per unit of fatigue* — simpler
but role-blind, so it cannot express "this player is too tired to be the overlap runner but
fine as the holding midfielder."

**Backtrack trigger:** none expected. Note the degradation curve itself
(`FATIGUE_FLOOR = 0.75`) is a guess.

---

## D-005 · Hard/soft constraint split, hard constraints as a pre-filter
**Date:** from design doc §5 · **Status:** `active`

Hard constraints prune (binary), soft constraints penalise (feed the weight sum). Hard checks
run before path weights or the assignment solve.

**The classifying test, from the doc:** *is violating this ever acceptable if the alternative
is worse?* Yes → soft. No → hard.

**Rationale:** the assignment solve is the expensive step; pruning infeasible plays first
keeps it off the hot path.

**Alternatives considered viable:** *all-soft with very large penalties* — one uniform
mechanism, and it degrades gracefully when every option is bad. But it means paying full
scoring cost for plays that are physically impossible, and large penalties interact badly with
any probabilistic weight semantics (Q-001).

**Backtrack trigger:** situations arise where *every* play is hard-infeasible and the system
has nothing to return. A fallback ordering over infeasible plays would then be needed —
possibly by relaxing hard constraints into very large soft penalties as a last resort.

---

## D-004 · Two-stage scoring: path weight + assignment solve
**Date:** from design doc §4 · **Status:** `active`

Stage 1 sums Objective→Strategy→Play→Constraint path weights. Stage 2 solves the best
one-to-one mapping of available players onto role slots via bipartite matching
(Hungarian / Kuhn–Munkres).

**Rationale:** a play needs a *set* of players filling distinct role slots simultaneously.
That is an assignment problem, not a path problem — a single path through the graph cannot
express "these eleven players, each in a different slot, at once."

**Alternatives considered viable:** *single shortest path over the whole graph* — rejected on
the above; *greedy role filling* — much cheaper but demonstrably suboptimal, and Hungarian at
~11 roles is trivial anyway.

**Backtrack trigger:** none for the structure. If assignment ever needs to express constraints
*between* slots (e.g. "the overlap runner must be on the same flank as the winger"), plain
bipartite matching is insufficient and this becomes a constrained assignment problem.

---

## D-003 · Waypoints are defined against the pitch-control layer, not raw coordinates
**Date:** from design doc §3 · **Status:** `active`

Waypoints reference geometry — "point of maximum pitch-control gain along the flank",
"midpoint of the CB–fullback gap", "N metres behind the last defender's line", "edge of the
nearest defender's cover shadow" — rather than fixed pitch coordinates.

**Rationale:** plays then generalise across opponent formations automatically, since the
geometry is recomputed live each epoch.

**Alternatives considered viable:** *raw or opponent-relative coordinates* — trivial to author
and debug, but every play would need a variant per opponent shape.

**Backtrack trigger:** geometry recomputation dominates the per-epoch budget (Q-012). Mitigate
by caching the control field per epoch and sharing it across all candidate plays before
abandoning the approach.

---

## D-002 · Receding-horizon replanning; abort mid-play is allowed
**Date:** from design doc §1 · **Status:** `active`

Re-evaluate feasibility and ranking every ~0.5–1 s of simulated time, or on trigger events.
Plans are not one-shot.

**Rationale:** an opponent's response invalidates a plan faster than the plan completes.
Committing to a play that has stopped making sense is worse than switching.

**Alternatives considered viable:** *one-shot commit to a selected play* — simpler, no
hysteresis problems, and arguably more realistic for genuinely rehearsed set-piece routines.

**Backtrack trigger:** oscillation — the system thrashing between two plays on consecutive
epochs without executing either. The fix would be hysteresis or a commitment bonus rather
than abandoning replanning outright. Also see Q-013: aborting interacts badly with
`historical_success_rate` and that interaction is unresolved.

---

## D-001 · Three modules, one selection mechanism
**Date:** from design doc §1 · **Status:** `active`

Generated plays are inserted into the *same* ranking graph as new Play nodes and compete in
the same pass as pre-defined plays. "Is this novel play good" reduces to "does it outrank the
best pre-defined play."

**Rationale:** one selection mechanism, not two branches with a meta-rule arbitrating between
them.

**Alternatives considered viable:** *separate selection branch for generated plays*, with an
explicit policy for when to trust the generator. Less elegant, but it does not require the
critic and the hand-authored weights to share a scale.

**Backtrack trigger:** Q-003 proves intractable — i.e. critic scores cannot be calibrated
against hand-authored edge weights well enough for a fair comparison. Symptom: generated plays
either always win or never win, regardless of situation.

## D-048 · Goals and opponent shots are credited across play boundaries

A play record only collected events of its own team, and the scoring team's play usually ends
when the shot is struck, before the goal registers. In the first 6,159 pool-v3 Phase A games,
181 goals were recorded as `goal_conceded` on the defending play but only 5 as `goal` on a
scoring play, so attacks were never paid for their goals (only the 0.5 × xG shot credit), and
opponent shots never counted against the defending play. `credit_cross_team_events`
(`soccersim/selfplay/rewards.py`) now runs before rewards are assigned: each goal goes to the
scorer's play that took the shot (and so into its possession return), and each opponent shot to
the defending play running at the time. Check on 400 games: 18 goals, 18 credited, 18 conceded.
Rewards are computed when games are logged, so the pool-v3 Phase A data was discarded and is
being regenerated.

## D-049 · Player instincts: the ball carrier acts by value, off-ball players seek space (pool v4)

Plays direct 2–4 players for a few seconds. Outside them, a ball carrier stood still shielding
the ball and every other player held the team shape, which is more scripted than soccer.
`soccersim/executor/instincts.py` (settings: `configs/ranking.yaml: instincts`) adds two
instincts, used only by players the active play does not direct:

- **Ball carrier** outside the play: every 0.4 s it compares holding (with a tackle risk that
  grows as the nearest opponent closes in), passing to each onside teammate (pass success at
  least 0.55) and carrying 6 m in one of seven mostly forward directions, all valued with the
  same measure, `V(p) = control(p) x xT(p) - (1 - control(p)) x xT_them(p)`, and does the best
  one, with margins against dithering. A carrier the play holds on to (bound but idle in this
  step) still shields, as the play's author expects.
- **Off-ball players** in possession, outside the play, except the keeper and the two deepest
  outfield players (rest defence): every 0.5 s each moves to the spot within 9 m of its place in
  the shape with the best `control x (xT + 0.01)`, onside and spread out from teammates.

A team can play without them (policy spec `instincts: false`, team name suffix `_noinst` in
evaluation), so their effect can be measured team against team. Because they change how every
team plays, the opponent pool fingerprint now includes them: pool v4. Models trained before
(pool v3) still run but were trained on different behaviour.

## D-050 · Reliable team evaluation: paired, continuous games with standard errors

The validation round-robin (8 short games per pair, win/draw/loss mostly decided by a reward
tie-break) was only good to about ±0.06 in score, too coarse to tell improvements from luck.
`scripts/evaluate_teams.py` (`soccersim/selfplay/evaluate.py`) plays every team against every
opponent on the same fixed scenarios (situation, formations, capabilities, seed), once from each
side, in continuous 2-minute games that do not stop at a turnover or a goal, and reports per game
the xG difference (headline: less noisy than goals and still rewards making and denying chances),
goal difference and shot difference, each with its standard error, overall and per opponent,
plus each team's paired difference from a baseline team. The per-game xG difference has a
standard deviation of about 0.35, so a few hundred games per team resolve about 0.05 xG per game.

## D-051 · The look-ahead team: try every candidate play from the same moment

`soccersim/ranking/lookahead.py`. At each real decision (a play ended, possession changed, a
restart, the start; periodic re-checks use the plain ranking), the policy keeps the top 6
feasible plays by the hand-written score, and for each copies the game (`MatchEnv.fork`, made
possible by splitting `MatchEnv.run` into `begin` / `step` / `finish`), starts that play, and
plays 6 seconds forward with seeds shared by every candidate (common random
numbers), scoring EPV change + goals ± 1 + 0.5 × shot xG for minus against. It calls the play
with the best average and records every trial (`last_decision["lookahead"]`) as training data for
a critic. The opponent in the trials is a copy of the real opponent's policy, which a real team
could not know, so this team measures the headroom of better play selection rather than being a
fair competitor. Evaluation name: `lookahead`, or `lookahead_<trials>x<top_k>_<horizon>s`.

**How many trials per play.** Measured over 231 decisions with 16 trials per candidate: one
trial varies by about 0.012 while the best and second-best play differ by about 0.004, so one
trial picks the 16-trial best only 50% of the time (2: 57%, 4: 67%, 8: 80%). The policy
therefore screens every candidate with 2 trials and gives the 3 best 8 trials each (30 trials
per decision instead of 48).

## D-052 · Selection has reached a ceiling; work moves to the plays (pool v4 plan)

Evaluated on the same 20 scenarios against the 7 styles (`reports/evaluation/*_pool_v4`), every
strong team gains about +0.10 xG per 2-minute game over the plain library: the run 4 selector
(+0.106 ± 0.022), the main agent (+0.101), the look-ahead team that copies the real opponent in
its trials (+0.119), the fair look-ahead with a generic opponent (+0.106; only 0.014 ± 0.012
below the copying one) and a look-ahead built on the selector (+0.095; −0.011 ± 0.021 against
the selector itself). Trying every candidate play from the same moment does not choose better
than the selector, so a critic trained on those trials would at best match it. The limit is
now the plays: several attacking plays almost never complete (one-two 4%, third-man 3%, wide
overlap 0%, through ball 0%, four promoted plays 0–2%), and defence has only four plays.

Plan, approved by the user: (1) a 12-second look-ahead check that the ceiling is not
short-sightedness; (2) play variants tried per team (`plays/variants/`: `defensive_plus`,
`branchy` per Q-038, `prune_failing`), adopted into the library if they win; (3) retrain for
pool v4 with the instincts, the adopted plays, squared-error critic loss (`critic.quick.loss:
mse`, which beat the robust loss in the learning-curve experiment) and a longer league (30
updates instead of 6).

## D-053 · Pool v5: branchy rewrites adopted, four failing promoted plays dropped

Play variants were evaluated per team against the plain library (paired, 2-minute games):
the branchy rewrites of the five attacking plays that almost never completed gained
+0.025 ± 0.016 xG per game on 20 scenarios but −0.004 ± 0.011 on 40 fresh ones (pooled
+0.005 ± 0.009); pruning four failing promoted plays was +0.003 ± 0.014 alone and +0.029 ±
0.011 on top of the branchy plays; the four new defensive plays were −0.014 ± 0.018. No change
clearly helps a hand-ranked team, but the branchy plays complete far more often and the pruned
plays never worked, so the user adopted both for retraining, where the learned selector chooses
when to call them; the defensive plays stay a variant. Pool v5 = v4 (instincts) + version 2 of
`one_two_wall_pass`, `third_man_combination`, `wide_overlap_cross`,
`through_ball_behind_high_line` and `switch_of_play` + `configs/library.yaml: exclude_promoted`.
The 12-second fair look-ahead beat the plain library by +0.140 ± 0.020 xG and the selector by
+0.034 ± 0.022 (1.5 SE), a hint that the selection ceiling was partly short-sightedness, so the
pipeline now ends by training a critic on 12-second look-ahead trials and evaluating library,
selector, main and that critic on paired scenarios. Pool v3 models are archived in
`data/models_archive/pool_v3/`; `scripts/checkpoints.py restore` no longer restores models saved
for a different pool.

## D-054 · Pool v5 retraining did not improve the learned teams

Run 5 (pool v5: instincts, branchy plays, pruned promoted plays, squared-error critic loss, 30
league updates) evaluated on the same 20 scenarios as pool v4 (`reports/evaluation/run_5_teams`),
xG difference per game paired against the library: selector +0.078 ± 0.018, trial critic (12-second
look-ahead trials) +0.046 ± 0.017, main +0.020 ± 0.017. Against the run 4 teams (trained on pool
v3, played with instincts): selector −0.028 ± 0.024 xG (−0.071 ± 0.035 goals), main −0.081 ± 0.020
xG. The library itself is unchanged by the play changes (+0.000 ± 0.019). The trial critic barely
learned to rank plays (it picks the trials' best play 37–41% of the time against 37.5% by chance),
because trial values from 8 trials are themselves noisy. The main agent's drop goes with the longer
league (generated plays up to half of its calls; regression gate failed again against high_press
and chaotic). Best teams so far: the 12-second fair look-ahead (+0.140, slow) and run 4's selector
(+0.106, archived in `data/models_archive/pool_v3/`).

## D-055 · Models only work with the library they were trained on; best models per library

The critic, selector and generator identify library plays by their position in the sorted list
of play ids (`play_ids`), so removing plays from the library shifts the identities of every play
after them. In the pool v5 library (four promoted plays removed, D-053) run 4's selector scores
−0.018 ± 0.014 xG per game against the plain library, against +0.078 ± 0.018 for run 5's selector,
which was trained on that library; run 4's main agent drops from +0.101 to +0.046
(`reports/evaluation/best_models_pool_v5`). D-054's comparison of run 5 with run 4 therefore mixed
two libraries: within the current library, run 5's selector is the best selector. The teams
`selector` / `main` use `configs/best_models.yaml` (run 5's selector, run 4's main for now);
`selector_latest` / `main_latest` use the newest models. The league is back to 6 updates and the
generator is on hold. Follow-up: give models play identities that survive library changes
(e.g. map by play id, not position).

## D-056 · Fixed laws and gradual fatigue; pool v6

Diagnosis (docs/REALISM.md, `scripts/law_tests.py`) found three wrong or missing laws, fixed
together so that one retraining covers them all:

- **Pressure on the passer** now adds aim error for every passer, `pressure_deg x pressure`
  (pressure = exp(-d / 2) for the nearest opponent at d metres), not only through the skill term.
  A 20 m pass to a free receiver is completed 100 / 95 / 90 / 83–86% of the time with no defender
  / one at 4 / 2 / 1 m (was 100 / 95 / 96 / 96%).
- **Blocked shots**: an outfield defender near the line of a shot blocks it with up to 60% chance
  (falling off as a Gaussian of the distance from the line); the ball deflects loose. In games,
  25% of shots are now blocked (real: 20–30%).
- **Gradual fatigue** (soccersim/sim/fatigue.py): long-term fatigue grows with the square of
  speed and lowers top speed (up to 15%), acceleration (20%) and technique (5–15%). Scenarios start
  with the fatigue of their match minute. Capabilities can also change over time
  (`Scenario.cap_events`: a gradual change, or a substitution), the basis for testing adaptivity.

Mechanism tests that assume fresh players use `Scenario(fatigue=0.0)`; at fatigue 0 nothing extra
is drawn from the random stream. The pinned play fixtures were regenerated. Every team's games
change, so the opponent pool is now v6, and from v6 on the simulator config is part of the pool
fingerprint (`runs.pool_definition`, key `sim_laws`), so later law changes start a new lineage
automatically. Realism scorecards now use 28 games of 5 minutes: 7 games gave 62% and 84%
short-pass completion for the same team.

## D-057 · Objectives, objective-driven play and expert iteration (steps 2–4)

Success is achieving objectives named in advance, measured as success rates
(soccersim/selfplay/objectives.py, `scripts/objectives.py`): score within 30 s, create a chance
(xG ≥ 0.10) within 30 s, protect a 1-0 lead for 60 s, keep the ball for 30 s, win it back within
8 s. Each uses fixed situations played against every style, with 95% Wilson intervals; the
headline is the rate against the weakest style, and whether a team beats the library against every
style. Adaptivity is measured by conditions that change capabilities through
`Scenario.cap_events` (our forwards replaced by slow substitutes; their defenders tiring during
the situation). Results against different styles are correlated (they often choose the same plays
at first), so pooled intervals are too narrow; per-style rates are the measure.

Objective-driven play: a look-ahead team told the objective scores its trials by the objective's
own success (`objectives.trial_value`), e.g. `lookahead_fast@keep_30`; in the objective evaluation,
`lookahead_fast@objective` plays for whichever objective is measured.

Expert iteration (soccersim/selfplay/expert.py, `scripts/expert.py`): the objective-driven
look-ahead plays training situations (seeds distinct from the evaluation's, training styles only),
each decision is saved with the capabilities at that moment, and a network per objective learns to
rank the candidates as the trials did (`expert@<objective>`, no simulation at game time). The
next search is built on the network, and so on. Queued after the objective baselines (data/
objective_queue.sh, data/expert_queue.sh).

## D-058 · Run 6 results; blocked shots no longer earn reward

Run 6 (pool v6, the new laws), paired against the library over 280 games
(reports/evaluation/run_6_teams): selector_latest +0.049 ± 0.017 xG per game, main_latest
+0.050 ± 0.017, trial_critic +0.018 ± 0.019 (it again barely learned: it picks the trials' best
play 37.7% of the time against 36.4% by chance). Goal differences are within noise.

The realism scorecard of run 6's selector shows 116 shots per 90 (more than before) with 38%
blocked. Cause: the reward credits 0.5 x xG for every shot, and a blocked shot still carries
its xG, so shooting into defenders still paid. Blocked shots now earn no credit, in the play
reward (`rewards.shot_credit_xg`), in the look-ahead's trial values and in the objective trial
values. Models trained before this (run 6) learned under the old credit. The objective baseline
already running (reports/objectives/baseline_pool_v6) was started before the change. The
scorecard's top speed no longer counts players being moved to kick-off positions after a goal.

## D-059 · Objectives the user can expect high success rates on; pool v7

The first objective baselines (reports/objectives/baseline_pool_v6; against each team's weakest
style): the objective-driven look-ahead beat the library against every style on four of five
objectives (score within 30 s 6% v 4%, create a chance within 30 s 36% v 22%, keep the ball for
30 s 42% v 17%, win it back within 8 s 28% v 24%); protecting a lead for 60 s was too easy to tell
teams apart (93–95% for everyone).

The user rejected targets built on those objectives: success should be high (around 60%) on
objectives realistic enough to reach it. The current objectives are score within 2 minutes,
create an (unblocked) chance of xG ≥ 0.10 within 60 s, keep the ball for 30 s, win it back within
30 s, and protect a 1-0 lead for 3 minutes from minute 85 with them attacking in our final third
(`objectives.CURRENT`; the first set is kept for comparison). Targets are proposed after their
baseline. Keep and win-back games now end shortly after the first change of possession, which
decides them.

Interim adaptivity on the first set (matched situations, partly played, stopped to move to the
current objectives): slow substitute forwards cut chance creation from 19% to 7% for the library
and from 26% to 17% for the objective-driven look-ahead; tiring opposition defenders changed
rates by only about ±2 points, so the teams do not exploit them.

The selector is retrained with blocked shots earning no reward (D-058). Rewards are computed when
games are logged, so this is opponent pool v7, whose definition now includes the reward settings.
Only the critic and the selector are retrained (`STOP_AFTER=selector`). The fast look-ahead is now
built on the newest selector (`selector_latest`). Sequence: data/v7_queue.sh.

## D-060 · Skill-aware instincts: decisions depend on who the player is; pool v8

Before this, every ball carrier outside a play used the same rule whoever it was, so player
capabilities mattered only through the simulator's execution of actions, and a play generator
that sees capabilities had little individual strength to exploit. Now (configs/ranking.yaml
`instincts.*.skill_aware`, `shooting.skill_aware`):

- the carrier's pass chance is its own (`TeamView.pass_p_own`): the lane's chance averaged over
  the passer's own aim error (passing skill and pressure, the simulator's `aim_sigmas`), times
  the receiver's first-touch control under its nearest opponent; it has its own threshold
  (`min_pass_p_own` 0.45, as it is lower than the lane alone);
- losing the ball when holding or carrying scales with the duel between the carrier's dribbling
  and the nearest defender's tackling (the simulator's tackle law, `instincts.duel_factor`);
  carrying now carries a risk (`carry_risk` 0.2);
- pace scales how far a carrier carries the ball and how far an off-ball player looks for space;
- shooting judges xG scaled by the shooter's finishing (the simulator's goal probability), so
  good finishers shoot from further out.

Team suffix `_noskill` keeps the player-agnostic behaviour. Library v the player-agnostic
library, 280 paired games: −0.004 ± 0.017 xG, −0.039 ± 0.030 goals per game (a first setting
with `carry_risk` 0.4 and the old pass threshold made carriers too cautious: −0.021 xG). So
heterogeneity is neutral for a team that ignores who its players are; the benefit is for teams
that choose plays and players knowing them, the generator in particular.

Also fixed: a play replaced at a change of possession was recorded as "preempted" instead of
"possession_change" (the new play was chosen before the old play's own possession check ran).

Every team's behaviour changes, so this is pool v8, retrained in full including the generator
league (no trial critic: superseded by expert iteration), then compared on the objectives.
The v7 objective baseline was stopped unfinished.

## D-061 · With skill-aware instincts the generator beats the selector (run 7)

Run 7 (pool v8, skill-aware instincts; reports/evaluation/run_7_teams, 280 paired games each):
the main agent (the play generator) +0.101 ± 0.021 xG and +0.104 ± 0.030 goals per game over the
library; the selector +0.051 ± 0.019 xG, +0.036 ± 0.031 goals. Paired directly, the generator
beats the selector by +0.050 ± 0.023 xG and +0.068 ± 0.033 goals per game (about 2 standard
errors each), and it is ahead of the library against every style. Before (run 6, player-agnostic
instincts) the two were level (+0.050 v +0.049 xG over the library). Consistent with the
intent of D-060: once players act according to who they are, generating plays for the players
on the pitch pays off. Five plays were promoted (plays/generated_and_promoted/run_7; not in the
library unless listed in configs/library.yaml).

## D-062 · Run 7's plays join the library (pool v9); longer look-ahead trials; objectives recalibrated

- The five plays promoted by run 7 join the library (configs/library.yaml `promoted_runs`), at the
  user's request. Models identify plays by their position in the library (D-055), so this is
  pool v9 and needs a full retraining before the models use them.
- The objective-driven look-ahead's trials now last a fifth of the objective's time limit, between
  12 and 24 s (scoring within 2 minutes: 24 s), so long objectives can be seen within a trial.
- D-061 overstated the generator's lead: +0.068 ± 0.033 goals per 2-minute game over the selector
  is about 2 standard errors — evidence, not a clear win.
- The user rejected targets on the D-059 objectives and asked for objectives where high success is
  realistic. `scripts/objective_calibration.py` measures each kind of objective's success rate
  against the time allowed (one long game per situation gives every time limit at once):
  reports/objectives/calibration. Scoring stays rare at any horizon (generator 30% within 3
  minutes); an unblocked shot is very achievable (generator 89% within 60 s, library 51%);
  keeping the ball falls off quickly (library 75% for 10 s, 15% for 30 s); winning the ball back
  and protecting a lead are high for every team. Passes completed into the box are almost never
  recorded (0–7%): carriers enter the box by dribbling, so that kind is unsuitable.
- Training time is reported by `scripts/training_time_report.py` (reports/training_time): the
  generator's reinforcement learning so far is only 96 league games; nearly all of what it knows
  comes from imitating the library.

## D-063 · Agreed objectives and targets

From the calibration (D-062), the user agreed these objectives and targets (success rate against
the weakest style, and beating the library against every style; `objectives.CURRENT`, `TARGETS`):
take an unblocked shot within 60 s (90%), keep the ball for 15 s (75%), win it back within 20 s
(75%), protect a 1-0 lead for 5 minutes from minute 85 with them attacking in our final third
(90%), create an unblocked chance of xG ≥ 0.10 within 3 minutes (60%, a stretch). Scoring within 3
minutes is reported without a target: no definition of scoring reaches a high rate (best 30%).
Reports now show each target and whether it is met. Queue (data/v9_objectives_queue.sh): after
the pool v9 retraining, baselines (library, selector, generator, objective-driven look-ahead),
adaptivity, then expert iteration (step 4) per objective and its evaluation; the long objectives
use 50 situations and 200 search games because the look-ahead's 5-minute games are expensive.


## D-064 · Step 4 results: expert iteration (pool v9)

Expert iteration (`soccersim/selfplay/expert.py`) ran 2 iterations per objective: 300 search games
for shot_60, keep_15 and win_back_20, 100 for chance_180. It was evaluated on unseen situations
(reports/objectives/expert_pool_v9_short, expert_pool_v9_long, expert_adaptivity_pool_v9).
Rates are against the weakest style; targets as in D-063.

| Objective | Library | Selector | Generator | Look-ahead | Expert iter 0 | Expert iter 1 | Target |
|---|---|---|---|---|---|---|---|
| shot_60 | 63% | 80% | 77% | 79% | 73% | 64% | 90% |
| keep_15 | 26% | 34% | 32% | 72% | **79%** | **77%** | 75% (met) |
| win_back_20 | 68% | 60% | 68% | 73% | 69% | 69% | 75% |
| chance_180 | 26% | 34% | 40% | 65% (20 sit.) | 50% | 48% | 60% |

- keep_15 is the first agreed target met by a fast team. The expert matches or beats the slow
  look-ahead at about selector speed, and beats the library against every style, in both
  conditions.
- The second iteration did not help: equal on keep_15, win_back_20 and chance_180, and worse on
  shot_60. In each iteration-1 search, the previous network already agreed with the search's best
  choice about as often as the new network did, so the second round had little to learn.
- Finding: the scripted styles differ only by small score bonuses (0.02–0.06) on a few plays. For
  keep_15, 97 of 100 situations end the same way against all 7 styles. "Against every style" is
  therefore a weak test, above all when the opponent is defending.

## D-065 · Distinct opponent styles (pool v10); expert adopted for keep_15 and chance_180

With the user's approval, the iteration-0 expert became the play chooser for keep_15 and
chance_180 (team `best@<objective>`, `configs/best_models.yaml` `objective_teams`), and the
scripted styles were made genuinely different.

**Distinct styles.** Each style in `configs/league.yaml` now has a `behaviour`
(`soccersim/controllers/behaviour.py`) for when it is defending and on the ball: line height,
compactness and width, how many press and from where, tackle rate, the carrier's pass risk and
off-ball roaming. high_press pushes up 18 m with 3 pressers and tackles 1.8x as often;
low_block_counter drops 15 m and only presses in its own third. This changes the pool
fingerprint, so `pool_version` is 10 and the critic and selector were retrained (run 9). With the
library against all 7 styles (reports/objectives/styles_pool_v10), keep_15 situations that end the
same way against every style fell from 97 to 48 of 100, and the spread between styles rose from 1
to 22 points (high_press 19%, low_block_counter 41%). win_back_20 barely changed (42 → 45 same,
spread 0.17 → 0.16): the styles differ less when they have the ball.

**Experts rebuilt.** The pool v9 expert networks had not been saved and were lost with a
container. They were rebuilt under pool v10 (iteration 0; 300 search games for keep_15, 100 for
chance_180) and saved to `models_best/expert/` (tracked). Distillation: keep_15 picks the search's
best 51% of the time (base ranking 43%, chance 38%); chance_180 45% (base 45%, chance 40%), so the
chance_180 network learned nothing beyond the base ranking.

**Results under pool v10** (reports/objectives/pool_v10_short, pool_v10_long; 100 situations,
50 for chance_180; 95% Wilson intervals; against the weakest style; targets as in D-063):

| Objective | Library | selector_latest | best@objective | Target |
|---|---|---|---|---|
| keep_15 | 19% (13–28) | 40% (31–50) | **49% (39–59)**; overall 71% | 75% |
| chance_180 | 38% (26–52) | 20% (11–33) | 26% (16–40); overall 41% | 60% |
| shot_60 | 68% (58–76) | 68% (58–76) | = selector_latest | 90% |
| win_back_20 | 70% (60–78) | 59% (49–68) | = selector_latest | 75% |

- keep_15: the expert beats the library against every style and beats the selector, but misses
  the target against high_press (49%). Against the styles it was tuned near (mid_block,
  low_block_counter, possession) it is at 75–79%, about the pool v9 level. The harder, distinct
  high_press is what drops the headline, not a worse network.
- chance_180: the rebuilt expert is no better than the library and probably worse (overall 41%
  (36–46) v 47% (42–52)). The adoption stands as approved, but it should be reconsidered.
- The stored best selector (`models_best/selector`, pool v5) knows 33 of the library's 38 plays
  and can no longer run. Objectives without an adopted network now use `selector_latest`.
  Replacing the stored best selector awaits the user's decision.
- selector_latest is worse than the library on win_back_20 against possession (59% v 70%) and on
  chance_180 against high_press.
