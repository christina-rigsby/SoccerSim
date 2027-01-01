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


def spread_links(w: np.ndarray, k: int) -> list[int]:
    """Spread 11 k links over the players in proportion to ``w`` (largest remainder; each 1..10)."""
    n = len(w)
    total = k * n
    share = w / w.sum() * total
    out = np.clip(np.floor(share), 1, n - 1).astype(int)
    rem = share - out
    while out.sum() < total:
        i = int(np.argmax(np.where(out < n - 1, rem, -np.inf)))
        out[i] += 1
        rem[i] = -np.inf
    while out.sum() > total:
        i = int(np.argmin(np.where(out > 1, rem, np.inf)))
        out[i] -= 1
        rem[i] = np.inf
    return out.tolist()


class DecentralTeam:
    own_loop = True

    def __init__(self, library: dict, rng: np.random.Generator | None = None, cfg: dict | None = None,
                 name: str = "decentral", k: int | None = None, f: float | None = None,
                 perfect_view: bool = False, rank_cfg: dict | None = None, k_alloc: str | None = None,
                 perception_overrides: dict | None = None) -> None:
        self.library = library
        self.cfg = cfg or load_config("decentral")
        if perception_overrides:  # the information-quality extension: sight distance, noise
            self.cfg = {**self.cfg, "perception": {**self.cfg["perception"], **perception_overrides}}
        self.rng = rng or np.random.default_rng(0)
        self.name = name
        self.k = self.cfg["comms"]["k"] if k is None else k
        self.f = self.cfg["comms"]["f"] if f is None else f
        self.perfect_view = perfect_view
        # How the team's links are spread (design choice; the same total, 11 k, in every case):
        # uniform (k each), position (central players more, the keeper fewest), urgency (the most
        # urgent players now the most, re-spread every f seconds).
        self.k_alloc = k_alloc or self.cfg["comms"].get("k_alloc", "uniform")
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
                           c.get("loss", 0.0), self.k_of(),
                           k_fn=self._k_by_urgency if self.k_alloc == "urgency" and self.k > 0 else None)
        self._k_urg_t, self._k_urg = -1e9, {}
        self.perception = TeamPerception(team, seed + 1, self.cfg, env.ctx.formations, perfect=self.perfect_view)
        self.current: dict[int, PlayInstance | None] = {int(p): None for p in self.players}
        self.live: list[PlayInstance] = []
        self.records: list[dict[str, Any]] = []
        self.prev_poss = env.state.possession
        self.started = False

    POSITION_WEIGHT = {"GK": 0.25, "CB": 1.0, "FB": 0.75, "DM": 1.5, "CM": 1.5, "AM": 1.25, "W": 0.75, "ST": 0.75}

    def k_of(self) -> dict[int, int]:
        if self.k_alloc != "position" or self.k <= 0:
            return {}
        w = [self.POSITION_WEIGHT.get(self.env.state.kinds[p], 1.0) for p in self.players]
        return dict(zip(map(int, self.players), spread_links(np.array(w), self.k)))

    def _k_by_urgency(self, t: float) -> dict[int, int]:
        if t - self._k_urg_t >= self.f - 1e-9:
            from .urgency import compute as compute_urgency

            u = compute_urgency(TeamView(self.env.state, self.team, self.env.ctx)).urgency
            rank = np.argsort(np.argsort(-u))               # 0 = most urgent
            w = np.linspace(2.0, 0.25, len(u))[rank]
            self._k_urg = dict(zip(map(int, self.players), spread_links(w, self.k)))
            self._k_urg_t = t
        return self._k_urg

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
