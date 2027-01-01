"""Per-team directive assembly: active play + shape controller + automatic behaviours.

Priority, highest first:

1. Restart setup — the taker walks to the ball; everyone else takes shape.
2. Ball-in-flight reflexes — the intended receiver meets the ball, the sampled
   interceptor attacks the interception point.
3. Loose ball — each team's quickest player chases it.
4. The active play's directives for bound players.
5. Shoot when on: a carrier with a good, clear chance shoots (:mod:`.shooting`).
6. Defaults: the keeper covers the goal, the nearest free defender engages the carrier,
   a ball carrier outside the play passes, carries or holds by value, players outside the
   play look for space while we have the ball (:mod:`.instincts`), and everyone else holds
   shape (spec §7.4).
"""

from __future__ import annotations

import numpy as np

from ..controllers import Directive
from ..controllers import behaviour as team_behaviour
from ..controllers.base import FrameBallCommand
from ..controllers.shape import shape_targets
from ..dashboard.team_state import TeamView
from .instance import PlayInstance
from .instincts import carrier_instinct, off_ball_targets
from .shooting import shot_is_on


def team_directives(view: TeamView, active: PlayInstance | list[PlayInstance] | None) -> dict[int, Directive]:
    """``active``: the team's play, or several plays running at once (a decentralized team whose
    players have not all heard the same call: each play directs only the players aware of it)."""
    state = view.state
    plays = [p for p in (active if isinstance(active, list) else [active]) if p is not None]
    team = view.team
    beh = team_behaviour.of(state, team)
    shape_cfg = team_behaviour.shape_cfg_for(view.ctx.formations["shape"], beh)
    out: dict[int, Directive] = {}

    rs = state.restart
    in_poss = view.possession == "us"
    shape = shape_targets(state, team, in_poss, view.ball, shape_cfg)
    for k, p in enumerate(view.us):
        dist = float(np.hypot(*(shape[k] - view.pos[p])))
        out[int(p)] = Directive(shape[k], 0.55 if dist < 8 else 0.8, label="shape")

    if rs is not None:
        if rs.team == team and rs.taker >= 0:
            out[rs.taker] = Directive(view.d * rs.pos, 1.0, label="restart")
        return out

    play_dirs: dict[int, Directive] = {}
    bound: set[int] = set()
    for inst in plays:
        if not inst.ended:
            d_inst = inst.tick(view)
            play_dirs.update({p: d for p, d in d_inst.items() if p not in play_dirs})
            if not inst.ended:
                bound |= inst.bound_players
    out.update(play_dirs)

    # Defaults for unbound players.
    gk = state.gk(team)
    if gk >= 0 and gk not in bound and view.possession != "us":
        to_ball = view.ball - np.array([-52.5, 0.0])
        dist = float(np.hypot(*to_ball))
        pt = np.array([-52.5, 0.0]) + to_ball / max(dist, 1e-6) * min(5.0, max(dist * 0.25, 1.0))
        out[gk] = Directive(pt, 0.8, label="set_position")
    # Off-ball players outside the play look for space while we have the ball.
    for p, pt in off_ball_targets(view, {int(q): shape[k] for k, q in enumerate(view.us)}, set(bound)).items():
        far = float(np.hypot(*(pt - view.pos[p]))) > 6.0
        out[p] = Directive(pt, 0.8 if far else 0.6, label="find_space")
    if view.holder >= 0 and view.holder not in play_dirs:
        # A carrier outside the play passes, carries or holds by value (instinct). A carrier the
        # play holds on to (bound, but idle in this step) shields, as the play's author expects.
        inst = carrier_instinct(view) if view.holder not in bound else None
        out[view.holder] = inst or Directive(view.pos[view.holder].copy(), 0.0, protect=True, label="shield")
    # Shoot when on: a good, clear chance overrides whatever the carrier was doing.
    if shot_is_on(view):
        h = view.holder
        out[h] = Directive(view.pos[h].copy(), 0.0, FrameBallCommand("shoot", np.array([52.5, 0.0]), "placed"),
                           label="shoot_on")
    if view.opp_holder >= 0:
        carrier = view.pos[view.opp_holder]
        free = [int(p) for p in view.outfield(view.us) if p not in bound]
        if free:
            t_all = np.linalg.norm(view.pos[view.us] - carrier, axis=1) / view.vmax[view.us]
            t_free = np.linalg.norm(view.pos[free] - carrier, axis=1) / view.vmax[free]
            engaged_by_play = any(
                out[int(p)].mode in ("press", "tackle", "jockey") for p in view.us if int(p) in bound
            )
            if not engaged_by_play and t_free.min() <= t_all.min() + 1e-9:
                # The team's behaviour: how many press, and where (elsewhere the nearest delays).
                order = np.argsort(t_free)
                if carrier[0] <= float(beh["press_from_x"]):
                    for i in order[: max(1, int(beh["pressers"]))]:
                        out[free[int(i)]] = Directive(carrier.copy(), 0.85, mode="press", label="press")
                else:
                    goal = np.array([-52.5, 0.0])
                    gap = goal - carrier
                    spot = carrier + gap / max(float(np.hypot(*gap)), 1e-6) * 3.0
                    out[free[int(order[0])]] = Directive(spot, 0.7, mode="jockey", label="delay")

    _reflexes(view, out)
    return out


def _reflexes(view: TeamView, out: dict[int, Directive]) -> None:
    state = view.state
    ball = state.ball
    fl = ball.flight
    team = view.team
    if ball.owner >= 0:
        return
    if fl is not None and state.t - fl.release_t < fl.duration and fl.kind != "shot":
        if fl.team == team and fl.receiver >= 0:
            out[fl.receiver] = Directive(view.d * fl.target, 1.0, label="receive")
        if fl.team != team and fl.intercept_player >= 0 and fl.intercept_point is not None:
            out[fl.intercept_player] = Directive(view.d * fl.intercept_point, 1.0, label="intercept")
        if fl.air and fl.team != team:
            # Defend the landing spot with the nearest defender.
            land = view.d * fl.target
            of = view.outfield(view.us)
            p = int(of[np.argmin(np.linalg.norm(view.pos[of] - land, axis=1))])
            out[p] = Directive(land, 1.0, label="contest")
        return
    if fl is not None and fl.kind == "shot":
        return
    # Loose ball: the quickest player of this team chases a short projection of it.
    aim = view.ball + view.ball_vel * 0.4
    pool = [int(p) for p in view.us if state.kinds[p] != "GK" or view.ball[0] < -36.0]
    t = np.linalg.norm(view.pos[pool] - aim, axis=1) / view.vmax[pool]
    p = pool[int(np.argmin(t))]
    out[p] = Directive(np.clip(aim, [-52.5, -34], [52.5, 34]), 1.0, label="chase")
