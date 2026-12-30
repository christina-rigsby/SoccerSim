"""Base of the decentralized teams: plays running side by side, who is on which, the logs.

A decentralized team runs its own loop every tick (``own_loop``; :class:`soccersim.sim.env.MatchEnv`
calls :meth:`tick` and :meth:`team_directives` instead of the central decide). Each player is on
at most one play at a time (``current``); a play directs only the players on it (the rest act on
their own defaults: instincts, shape), so a team whose players have heard different calls runs
several plays at once. A play no player is on any more is ended ("deserted").

Subclasses decide who calls what (:mod:`.caller`: a designated caller; :mod:`.sensing`: players
who catch on and the consensus rules) by overriding :meth:`coordinate`.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from ..config import load_config
from ..dashboard.team_state import TeamView
from ..executor.instance import PlayInstance
from ..executor.runner import team_directives
from ..ranking.selector import RankingPolicy
from ..sim.state import N_PER_TEAM
from .comms import Relay
from .perception import TeamPerception


class DecentralTeam:
    own_loop = True

    def __init__(self, library: dict, rng: np.random.Generator | None = None, cfg: dict | None = None,
                 name: str = "decentral", k: int | None = None, f: float | None = None,
                 perfect_view: bool = False, rank_cfg: dict | None = None) -> None:
        self.library = library
        self.cfg = cfg or load_config("decentral")
        self.rng = rng or np.random.default_rng(0)
        self.name = name
        self.k = self.cfg["comms"]["k"] if k is None else k
        self.f = self.cfg["comms"]["f"] if f is None else f
        self.perfect_view = perfect_view
        self.ranker = RankingPolicy(library, rng=np.random.default_rng(self.rng.integers(1 << 31)), cfg=rank_cfg,
                                    temperature=0.0, name=name)
        self.env = None
        self.team = 0
        self.last_decision = None

    # -- lifecycle -------------------------------------------------------------------------------

    def attach(self, env, team: int) -> None:
        self.env, self.team = env, team
        self.players = np.arange(team * N_PER_TEAM, (team + 1) * N_PER_TEAM)
        seed = int(self.rng.integers(1 << 31))
        c = self.cfg["comms"]
        self.relay = Relay(self.players, self.k, self.f, np.random.default_rng(seed), c.get("latency_s", 0.0),
                           c.get("loss", 0.0), self.k_of())
        self.perception = TeamPerception(team, seed + 1, self.cfg, env.ctx.formations, perfect=self.perfect_view)
        self.current: dict[int, PlayInstance | None] = {int(p): None for p in self.players}
        self.live: list[PlayInstance] = []
        self.records: list[dict[str, Any]] = []
        self.prev_poss = env.state.possession
        self.started = False

    def k_of(self) -> dict[int, int]:
        return {}

    def reset(self) -> None:
        self.ranker.reset()

    # -- the loop --------------------------------------------------------------------------------

    def tick(self, view: TeamView, restart_fired: bool) -> None:
        st = view.state
        dt = view.ctx.sim["tick_s"]
        self.perception.update(st, dt)
        self.relay.step(st.pos, st.t, dt)
        self._close_ended(view)
        self.coordinate(view, restart_fired)
        self.prev_poss = st.possession
        self._close_ended(view)

    def coordinate(self, view: TeamView, restart_fired: bool) -> None:
        """No coordination (the base team): nobody starts a play; every player on its own defaults."""

    def team_directives(self, view: TeamView):
        return team_directives(view, [p for p in self.live if not p.ended])

    def believed_view(self, view: TeamView, k: int, active: PlayInstance | None = None) -> TeamView:
        """Our player k's (0..10) own view of the game."""
        if self.perfect_view:
            b = view.state
        else:
            b = self.perception.believed_state(view.state, k)
        return TeamView(b, self.team, view.ctx, active_plays={self.team: active, 1 - self.team:
                                                              view.active_plays.get(1 - self.team)})

    # -- plays and players -----------------------------------------------------------------------

    def central_check(self, view: TeamView, play_id: str) -> dict[str, Any]:
        """The central system's pick on the true picture now, and the central value of ``play_id``."""
        true = TeamView(view.state, self.team, view.ctx)
        cands = [c for c in self.ranker.rank(true, list(self.library.values())) if c.feasible]
        if not cands:
            return {}
        best = max(cands, key=lambda c: c.score)
        mine = next((c.score for c in cands if c.play.id == play_id), None)
        out = {"central_pick": best.play.id, "central_value": round(float(best.score), 5)}
        if mine is not None:
            out["true_value"] = round(float(mine), 5)
        return out

    def start_play(self, inst: PlayInstance, view: TeamView, how: dict[str, Any]) -> PlayInstance:
        how = {**how, **self.central_check(view, inst.play.id)}
        inst.unaware = {int(p) for p in self.players}
        inst.t_call = view.t
        inst.call_info = how
        self.live.append(inst)
        return inst

    def put_on(self, p: int, inst: PlayInstance | None, t: float) -> None:
        """Player p is now on ``inst`` (or on no play)."""
        old = self.current.get(p)
        if old is inst:
            return
        if old is not None:
            old.unaware.add(p)
        self.current[p] = inst
        if inst is not None:
            inst.make_aware([p], t)
            inst.left = getattr(inst, "left", {})
        if old is not None and not old.ended:
            old.left = getattr(old, "left", {})
            old.left[p] = t
            if not any(c is old for c in self.current.values()):
                old.end("deserted", self.view_now())

    def view_now(self) -> TeamView:
        return TeamView(self.env.state, self.team, self.env.ctx)

    def _close_ended(self, view: TeamView) -> None:
        for inst in [p for p in self.live if p.ended]:
            self.live.remove(inst)
            for p, c in self.current.items():
                if c is inst:
                    self.current[p] = None
            self.ranker.notify_end(inst, view.t)
            self.records.append(self.record(inst))

    def record(self, inst: PlayInstance) -> dict[str, Any]:
        rec = inst.summary()
        rec["t_call"] = round(getattr(inst, "t_call", inst.t_start), 2)
        rec["aware_t"] = {int(p): round(t - rec["t_call"], 2) for p, t in inst.aware_t.items()}
        rec["left_t"] = {int(p): round(t - rec["t_call"], 2) for p, t in getattr(inst, "left", {}).items()}
        rec["call"] = getattr(inst, "call_info", {})
        rec["tasks"] = inst.task_log
        return rec

    def finish_episode(self, view: TeamView, result) -> None:
        for inst in self.live:
            if not inst.ended:
                inst.end("timeout", view)
        self._close_ended(view)
        result.decentral = {"records": self.records, "messages_sent": self.relay.sent}
