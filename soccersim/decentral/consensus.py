"""The seven consensus rules, applied by every player to its own picture (work-plan step 2).

Every player applies the same ordered rules, so players with the same information reach the
same answer; differences come from differing pictures. :func:`evaluate_player` applies rules 1-4
to one player's view and returns its ranked list (and, for the step 2 tables, which rule removed
which play); :func:`choose` applies rules 5-7 to the calls the player has heard.

1. **Hard gates.** For each play, the probability of each gate being met (phase, cooldown and
   staffing on the player's own estimate; triggers and each hard constraint, with that staffing),
   estimated over ``gate_samples`` samples of the player's
   uncertain picture (its estimate plus noise as large as its own position error: a seen player's
   error grows with distance, an unseen one's with the time since it was seen). A play with any
   gate at probability zero is dropped.
2. **Value guard.** Value at the delay the team would actually achieve:
   ``r x (path value + w_critic x critic) - soft penalties - lambda x assignment cost``, where r is
   the smallest over the play's roles of the delay-tolerance ratio (step 1, D.json) at that role's
   expected start: 0 for the player itself and for a teammate it believes is already on the play
   (the recognizer's belief in the play is at least ``confidence``), otherwise the sooner of its
   expected catch-on time for that play and, when this player will call (its urgency is above
   thresh_u), the relay's expected delivery time. Plays more than delta below the best are dropped.
3. **Gate sanity.** Drop plays whose product of gate probabilities is at most thresh_g.
4. **Deadline sanity.** Drop plays whose chance of meeting every role deadline is below thresh_d
   (keep the most likely one if none clears it). A role's chance: for the player itself or a
   teammate on the play, its travel time to the role's start against the deadline; otherwise the
   chance it catches on (or hears) before the deadline.
5. **Highest urgency leads.** Follow the highest-urgency call heard (the player's own list counts as
   a call if its urgency is above thresh_u): execute the highest-ranked play on that caller's list
   that is feasible for this player (not ruled out for it by rule 1, reachable in time under rule 4).
   If none is, the next call; with no call, its own top play.
6. **First step taken breaks ties.** If the highest urgencies are within tau (relative), choose among
   the tied callers' plays the one whose first step the player believes has already happened (its
   recognizer belief in it is at least ``confidence``); if none or several, rule 7.
7. **Stay put.** Keep the play the player is on, if among the tied ones; else the one most believed
   to be in progress. The switching margin applies to switches made on the player's own judgment.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from ..dashboard.evaluator import Evaluator
from ..dashboard.team_state import TeamView
from ..ranking.assignment import assign, role_start
from ..ranking.constraints import in_cooldown, phases_for
from ..ranking.scorer import score_play
from .delay import deadline_of, ratio_at

RULES = ("1 hard gates", "2 value guard", "3 gate sanity", "4 deadline sanity", "5 urgency leads",
         "6 first step", "7 stay put")


@dataclass
class PlayEval:
    play: str
    gates: dict[str, float]
    p_gates: float
    binding: dict[str, list[int]] = field(default_factory=dict)
    my_role: str | None = None
    full_value: float = float("nan")
    value: float = float("nan")      # at the expected delay
    r: float = 1.0
    delays: dict[str, float] = field(default_factory=dict)
    p_deadline: float = 1.0
    my_reachable: bool = True
    removed_by: int | None = None    # 1..4, or None if it survives rules 1-4
    side: float = 1.0
    components: dict[str, float] = field(default_factory=dict)


@dataclass
class Call:
    origin: int
    urgency: float
    ranked: list[str]
    t: float


def sample_states(view: TeamView, perception, k: int, n: int, rng: np.random.Generator) -> list[TeamView]:
    """The player's picture and n-1 samples of it, with noise as large as its own errors."""
    out = [view]
    if n <= 1 or perception is None or perception.perfect:
        return out
    st = view.state
    c = perception.cfg
    me = st.pos[perception.us[k]]
    d = np.linalg.norm(st.pos - me, axis=1)
    sd = c["pos_noise_per_m"] * d + 0.5 * perception.age[k]
    for _ in range(n - 1):
        s = copy.copy(st)
        s.pos = st.pos + rng.standard_normal(st.pos.shape) * sd[:, None]
        s.ball = copy.copy(st.ball)
        if st.ball.owner >= 0:
            s.ball.pos = s.pos[st.ball.owner].copy()
        out.append(TeamView(s, view.team, view.ctx, active_plays=view.active_plays))
    return out


def gate_probs(play, views: list[TeamView], cooldowns: dict, cfg: dict, running: bool = False
               ) -> tuple[dict[str, float], Any]:
    """P(each gate met) over the sampled pictures; the assignment on the first (the estimate).

    For a play already running (``running``) only phase and staffing are gates: its triggers and hard
    constraints were start conditions, met when it started (the central system does not re-check
    them either), and its cooldown starts when it ends."""
    v0 = views[0]
    side = v0.side_from_ball()
    phase_ok = play.phase in phases_for(v0)            # possession: the same in every sample
    cool_ok = running or not in_cooldown(play, cooldowns, v0.t)
    if not (phase_ok and cool_ok):
        return {"phase": float(phase_ok), "cooldown": float(cool_ok)}, (None, side)
    # Staffing on the player's own estimate; the assignment found there is used on every sample
    # (the samples test whether the conditions hold with those players, not a fresh assignment).
    asg = assign(play, v0, side, cfg)
    if asg is None or not asg.feasible:
        return {"phase": 1.0, "cooldown": 1.0, "staffing": 0.0}, (asg, side)
    hits: dict[str, float] = {"phase": 1.0, "cooldown": 1.0, "staffing": 1.0}
    if running:
        return hits, (asg, side)
    n = len(views)
    for v in views:
        ev = Evaluator(v, asg.binding, side, event_default_tick=v.tick, play_start_t=v.t, step_start_t=v.t)
        hits["triggers"] = hits.get("triggers", 0.0) + float(bool(ev.pred(play.triggers))) / n
        for j, hc in enumerate(play.hard_constraints):
            hits[f"hard{j}"] = hits.get(f"hard{j}", 0.0) + float(bool(ev.pred(hc))) / n
    return hits, (asg, side)


def _p_reach(travel: float, deadline: float, sd: float = 0.3) -> float:
    return float(1.0 / (1.0 + np.exp(-(deadline - travel) / sd)))


def evaluate_player(k: int, me: int, view: TeamView, samples: list[TeamView], library: dict, ranker,
                    D: dict, ccfg: dict, beliefs: dict[str, float], catch_on: dict[str, float],
                    call_delay: float | None, on_play: dict[int, str]) -> list[PlayEval]:
    """Rules 1-4 for our player ``me`` (team index k): its evaluated plays, ranked by value at delay.

    ``beliefs``: its recognizer belief per play; ``catch_on``: expected catch-on time per play;
    ``call_delay``: expected relay delay to a teammate if it calls (None if it will not call);
    ``on_play``: teammates it knows to be on a play (they told it, or it is itself on one).
    """
    cfg = ranker.cfg
    evals: list[PlayEval] = []
    running = {p for p in on_play.values()} | {p for p, b in beliefs.items() if b >= ccfg["confidence"]}
    for play in library.values():
        gates, (asg, side) = gate_probs(play, samples, ranker.cooldowns, cfg, play.id in running)
        pg = float(np.prod(list(gates.values())))
        pe = PlayEval(play.id, gates, pg, side=side)
        if min(gates.values()) <= 0.0:
            pe.removed_by = 1
            evals.append(pe)
            continue
        setup = ranker.setup_value(play, view, side) if play.sets_up else None
        score, comp = score_play(play, view, asg, cfg, ranker.critic, ranker.style.get(play.id, 0.0), setup)
        pe.binding = asg.binding
        pe.components = comp
        pe.full_value = score
        benefit = comp.get("graph", 0.0) + comp.get("setup", 0.0) + comp.get("critic", 0.0)
        believed_on = beliefs.get(play.id, 0.0) >= ccfg["confidence"]
        rs, p_dl = [], 1.0
        for r in play.roles:
            ps = asg.binding.get(r.id, [])
            if me in ps:
                pe.my_role = r.id
            dl = deadline_of(D, play.id, r.id)
            d_role = 0.0
            p_role = 1.0
            start = role_start(view, r, side)
            for q in ps:
                travel = 0.0 if start is None else float(np.hypot(*(view.pos[q] - start)) / max(view.vmax[q], 1e-6))
                if q == me or on_play.get(q) == play.id or believed_on:
                    d_q, p_q = 0.0, _p_reach(travel, dl + 1.0)
                else:
                    t_catch = catch_on.get(play.id, 1.0)
                    d_q = min(t_catch, call_delay) if call_delay is not None else t_catch
                    p_q = 1.0 / (1.0 + np.exp(-(dl - d_q) / 0.3))
                d_role = max(d_role, d_q)
                p_role *= p_q
                if q == me:
                    pe.my_reachable = _p_reach(travel, dl + 1.0) >= ccfg["thresh_d"]
            pe.delays[r.id] = round(d_role, 2)
            rs.append(ratio_at(D, play.id, r.id, d_role))
            p_dl *= p_role
        pe.r = float(min(rs)) if rs else 1.0
        pe.p_deadline = p_dl
        pe.value = pe.r * benefit + (score - benefit)
        evals.append(pe)
    alive = [e for e in evals if e.removed_by is None]
    if alive:
        best = max(e.value for e in alive)
        for e in alive:
            if e.value < best - ccfg["delta"]:
                e.removed_by = 2
    for e in [e for e in evals if e.removed_by is None]:
        if e.p_gates <= ccfg["thresh_g"]:
            e.removed_by = 3
    alive = [e for e in evals if e.removed_by is None]
    ok = [e for e in alive if e.p_deadline >= ccfg["thresh_d"]]
    if alive and not ok:
        keep = max(alive, key=lambda e: e.p_deadline)
        ok = [keep]
    for e in alive:
        if e not in ok:
            e.removed_by = 4
    return sorted(evals, key=lambda e: (e.removed_by is not None, -(e.value if np.isfinite(e.value) else -1e9)))


def ranked(evals: list[PlayEval]) -> list[str]:
    return [e.play for e in evals if e.removed_by is None]


def feasible_for_me(play: str, evals: dict[str, PlayEval]) -> bool:
    """Rule 5's check: not ruled out for this player by rule 1, reachable in time under rule 4."""
    e = evals.get(play)
    return e is not None and e.removed_by != 1 and e.my_reachable


def choose(me: int, my_evals: list[PlayEval], calls: list[Call], beliefs: dict[str, float], current: str | None,
           ccfg: dict, committed_counts: dict[str, int]) -> tuple[str | None, int, int | None]:
    """Rules 5-7: (chosen play, deciding rule, the caller followed or None)."""
    by = {e.play: e for e in my_evals}
    mine = ranked(my_evals)
    calls = sorted(calls, key=lambda c: -c.urgency)
    if calls:
        top_u = calls[0].urgency
        tied = [c for c in calls if c.urgency >= top_u * (1.0 - ccfg["tau"])]
        options = []
        for c in tied:
            pick = next((p for p in c.ranked if feasible_for_me(p, by)), None)
            if pick is not None:
                options.append((pick, c))
        if len(tied) > 1 and len({p for p, _ in options}) > 1:
            started = [(p, c) for p, c in options if beliefs.get(p, 0.0) >= ccfg["confidence"]]
            if len({p for p, _ in started}) == 1:
                return started[0][0], 6, started[0][1].origin
            pool = started or options
            if current in {p for p, _ in pool}:
                return current, 7, next(c.origin for p, c in pool if p == current)
            p, c = max(pool, key=lambda x: (committed_counts.get(x[0], 0), beliefs.get(x[0], 0.0)))
            return p, 7, c.origin
        if options:
            return options[0][0], 5, options[0][1].origin
        for c in calls[len(tied):]:
            pick = next((p for p in c.ranked if feasible_for_me(p, by)), None)
            if pick is not None:
                return pick, 5, c.origin
    if not mine:
        return None, 5, None
    top = mine[0]
    # Own judgment: the switching margin protects the play it is on.
    if current is not None and current != top and current in mine:
        if by[top].value - by[current].value <= ccfg["switch_margin"]:
            return current, 7, None
    return top, 5, None
