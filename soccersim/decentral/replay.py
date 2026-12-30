"""Replay one play-call moment exactly, with chosen players unaware or chosen tasks held back.

:func:`replay` forks the recorded game at the moment a play was called (before its first tick),
starts a copy of that play with some players *unaware* of it until given times (they act on
their own defaults meanwhile: instincts or shape) and some tasks delayed, and plays on with both
teams' normal policies until the end of the possession, a goal, or a cut-off.

**Value** (the study's measure, as for regret): the xG difference (our unblocked shots' xG minus
theirs) from the start of the play to the end of the possession, and whether possession is kept:

- an attacking play (we have the ball): kept = we still have it at the end (a goal of ours, or the
  cut-off), lost = they gained control;
- a defending play (they have the ball): "kept" is read as *won back*: we gained control by the
  cut-off (the defending counterpart of keeping it; a goal against is a failure).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

import numpy as np

from ..ranking.lookahead import fork_policy
from ..selfplay.rewards import shot_credit_xg
from ..sim.env import MatchEnv

CUTOFF_S = 20.0


@dataclass
class ReplayResult:
    xg_diff: float
    kept: bool
    duration: float
    goal_for: int
    goal_against: int
    end: str           # "possession_end", "goal", "cutoff"
    play_end: str      # how the replayed play itself ended
    aware_t: dict      # player -> time it became aware
    tasks: list        # the play's task log (key, planned start, issued)

    def to_dict(self) -> dict[str, Any]:
        return {"xg": round(self.xg_diff, 4), "kept": self.kept, "dur": round(self.duration, 2),
                "gf": self.goal_for, "ga": self.goal_against, "end": self.end, "play_end": self.play_end}


def _unwrap(p: Any) -> Any:
    return getattr(p, "inner", p)


def fork_at(env: MatchEnv, team: int, inst: Any, seed: int, horizon: float, our_policy: Any = None,
            their_policy: Any = None):
    """A copy of the game at this moment, with a fresh copy of ``inst`` as our team's play."""
    pols = [fork_policy(_unwrap(p), seed + 11 * k) for k, p in enumerate(env.loop.policies)]
    if our_policy is not None:
        pols[team] = our_policy
    if their_policy is not None:
        pols[1 - team] = their_policy
    f = env.fork(pols[0], pols[1], seed, horizon, stop_on_goal=False)
    mine = None
    if inst is not None:
        mine = copy.deepcopy(inst, {id(inst.play): inst.play})
        f.loop.active[team] = mine
    f.loop.prev_poss = f.state.possession   # the decision this tick has been taken already
    f.loop.last_decide[team] = f.state.t
    f.loop.start_poss = f.state.possession
    return f, mine


def replay(env: MatchEnv, team: int, inst: Any, seed: int, unaware_until: dict[int, float] | None = None,
           task_delay: dict[str, float] | None = None, cutoff: float = CUTOFF_S, our_policy: Any = None,
           step_hook=None) -> ReplayResult:
    """Play the moment forward; ``unaware_until``: player -> seconds after the call it learns of it."""
    t0 = env.state.t
    f, mine = fork_at(env, team, inst, seed, cutoff, our_policy)
    unaware_until = unaware_until or {}
    if mine is not None:
        mine.unaware = {p for p, d in unaware_until.items() if d > 0}
        mine.task_delay = dict(task_delay or {})
    attacking = env.state.possession == team
    n0 = len(f.state.events)
    end = "cutoff"
    while f.step():
        t = f.state.t - t0
        if mine is not None and mine.unaware:
            mine.make_aware([p for p in list(mine.unaware) if unaware_until.get(p, 0.0) <= t + 1e-9], f.state.t)
        if step_hook is not None:
            step_hook(f, t)
        poss = f.state.possession
        goals = [e for e in f.state.events.events[n0:] if e.type == "goal"]
        if goals:
            end = "goal"
            break
        if attacking and poss == 1 - team:
            end = "possession_end"
            break
        if not attacking and poss == team and f.state.ball.owner >= 0:
            end = "possession_end"
            break
    xg = 0.0
    gf = ga = 0
    for e in f.state.events.events[n0:]:
        d = e.to_dict()
        if e.type == "shot_taken":
            xg += shot_credit_xg(d) * (1 if d.get("team") == team else -1)
        if e.type == "goal":
            gf += d.get("team") == team
            ga += d.get("team") != team
    poss = f.state.possession
    if attacking:
        kept = (gf > 0) or (end == "cutoff" and poss != 1 - team)
    else:
        kept = ga == 0 and end == "possession_end"
    return ReplayResult(xg, bool(kept), f.state.t - t0, gf, ga, end,
                        (mine.end_reason or "running") if mine is not None else "-",
                        dict(mine.aware_t) if mine is not None else {},
                        list(mine.task_log) if mine is not None else [])


def seeds_for(moment_seed: int, n: int) -> list[int]:
    """Common random numbers: every variant of a moment is replayed with the same seeds."""
    rng = np.random.default_rng(moment_seed)
    return [int(x) for x in rng.integers(1 << 31, size=n)]
