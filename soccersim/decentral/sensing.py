"""Play calling with sensing: no designated caller; players catch on and follow the consensus rules.

Every tick every player updates its own picture (:mod:`.perception`) and its recognizer buffer.
Every ``rescore_s`` (and at once when possession changes, after a restart, or when the play it is
on ends) every player, at the same time:

1. computes its own urgency, and its recognizer belief about which play the team is running;
2. re-scores the plays on its own picture with consensus rules 1-4 (:mod:`.consensus`);
3. if its urgency is above thresh_u, calls out its ranked list and urgency (relayed through the
   team: k nearest teammates, every f seconds);
4. follows rules 5-7 over the calls it has heard, and acts: on the chosen play, in the role its own
   assignment gives it. If the play is not running, it starts it (it is then the play's initiator);
   if it is, it joins it in that role. A player its own assignment does not need for the play acts
   on its own defaults but counts as agreeing. If no play survives, it falls back on its own
   defaults (instincts: passing to keep the ball, holding shape).

There is at most one running instance per play: two players who start the same play are running
the same play. Each player's choice and the rule that decided it are traced for the metrics.

``k = 0`` is the sensing-only team (no messages). ``recognizer=None`` turns recognition off (beliefs
are empty), so players coordinate only through calls and their own rankings.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from ..dashboard.team_state import TeamView
from ..executor.instance import PlayInstance
from ..sim.state import N_PER_TEAM
from . import consensus as cons
from .recognizer import FLIGHT, WINDOW, encode
from .team import DecentralTeam
from .urgency import compute as compute_urgency

ROOT = Path(__file__).resolve().parents[2]
D_PATH = ROOT / "reports" / "decentral" / "delay_tolerance" / "D.json"
PRE_PATH = ROOT / "reports" / "decentral" / "preconditions" / "preconditions.json"
REC_PATH = ROOT / "models_decentral" / "recognizer_soft.pt"
CURVES_PATH = ROOT / "reports" / "decentral" / "recognizer" / "recognizer.json"

_CACHE: dict[str, Any] = {}


def _load_json(path: Path) -> dict:
    if str(path) not in _CACHE:
        _CACHE[str(path)] = json.loads(path.read_text()) if path.exists() else {}
    return _CACHE[str(path)]


def _recognizer(path: Path | None):
    if path is None or not Path(path).exists():
        return None
    key = f"rec:{path}"
    if key not in _CACHE:
        from .recognizer import RecognizerModel

        _CACHE[key] = RecognizerModel(path)
    return _CACHE[key]


def claim(inst: PlayInstance, p: int, role: str) -> None:
    """Player p acts in ``role`` of ``inst`` from now on (first in that role's list)."""
    for r, ps in inst.binding.items():
        if p in ps and r != role:
            ps.remove(p)
    ps = inst.binding.setdefault(role, [])
    if p in ps:
        ps.remove(p)
    ps.insert(0, p)
    inst.labels[p] = role
    aa = inst.actions.get(role)
    if aa is not None and p not in aa.players:
        aa.players.insert(0, p)


class SensingTeam(DecentralTeam):
    def __init__(self, library: dict, recognizer: str | Path | None = REC_PATH, d_path: Path = D_PATH,
                 consensus_overrides: dict | None = None, list_len: int = 6, delay_aware: bool = True,
                 **kw: Any) -> None:
        super().__init__(library, perfect_view=False, **kw)
        self.ccfg = {**self.cfg["consensus"], **(consensus_overrides or {})}
        # Design choices: how many plays a call carries; whether rules 2 and 4 use the delay tolerances
        # (without them every role is taken to tolerate any delay: r = 1, deadline 1.5 s).
        self.list_len = int(list_len)
        self.D = _load_json(d_path) if delay_aware else {}
        self.rec = _recognizer(recognizer)
        pre = _load_json(PRE_PATH)
        self.thresh_u = pre.get("thresh_u", {"defence": 0.002, "offence": 0.002})
        if "thresh_u" in self.ccfg:
            self.thresh_u = {"defence": self.ccfg["thresh_u"], "offence": self.ccfg["thresh_u"]}
        curves = _load_json(CURVES_PATH)
        self.catch_on = curves.get("catch_on_s", {})
        self.trace: list[dict[str, Any]] = []

    def attach(self, env, team: int) -> None:
        super().attach(env, team)
        self.next_rescore = 0.0
        self.choice: dict[int, str | None] = {int(p): None for p in self.players}
        self.buf: list[tuple] = []
        self.call_hist: dict[int, tuple] = {}
        self.grng = np.random.default_rng(int(self.rng.integers(1 << 31)))

    # -- buffers ------------------------------------------------------------------------------

    def _buffer(self, view: TeamView) -> None:
        st = view.state
        per = self.perception
        fl = st.ball.flight
        code = FLIGHT.get(fl.kind if fl is not None and st.t - fl.release_t < fl.duration else None, 0)
        poss = 0 if st.possession is None else (1 if st.possession == self.team else 2)
        balls = np.array([per.ball_estimate(st, k) for k in range(N_PER_TEAM)])
        self.buf.append((per.est_pos.copy(), per.est_vel.copy(), per.visible.copy(), balls, int(st.ball.owner),
                         code, poss))
        if len(self.buf) > WINDOW:
            self.buf.pop(0)

    def beliefs(self) -> list[dict[str, float]]:
        if self.rec is None or not self.buf:
            return [{} for _ in range(N_PER_TEAM)]
        xs = []
        kinds = list(self.env.state.kinds)
        for k in range(N_PER_TEAM):
            P = np.stack([b[0][k] for b in self.buf])
            V = np.stack([b[1][k] for b in self.buf])
            VIS = np.stack([b[2][k] for b in self.buf]).astype(float)
            B = np.stack([b[3][k] for b in self.buf])
            own = np.array([b[4] for b in self.buf])
            fl = np.array([b[5] for b in self.buf])
            ps = np.array([b[6] for b in self.buf])
            xs.append(encode(P, V, VIS, B, own, fl, ps, kinds, self.team, int(self.players[k])))
        probs = self.rec.beliefs(np.stack(xs).astype(np.float32))
        out = [{p: float(probs[k, i]) for i, p in enumerate(self.rec.plays)} for k in range(N_PER_TEAM)]
        w = float(self.ccfg.get("commit_weight", 0.0))
        return [self._with_commits(k, b, w) for k, b in enumerate(out)] if w > 0 else out

    def _with_commits(self, k: int, belief: dict[str, float], w: float) -> dict[str, float]:
        """Design choice, the weight on committing actions: mix the recognizer's belief (gradual
        movement) with what player k sees directly, the share of the teammates in view already acting
        in each play (a visible first step). ``w`` = 0 is the recognizer alone."""
        seen = [int(q) for j, q in enumerate(self.players) if j != k and self.perception.visible[k, int(q)]]
        on = [self.current[q].play.id for q in seen
              if self.current.get(q) is not None and not self.current[q].ended and q in self.current[q].bound_players]
        if not on:
            return belief
        e = {pid: on.count(pid) / len(on) for pid in set(on)}
        keys = set(belief) | set(e)
        return {pid: (1 - w) * belief.get(pid, 0.0) + w * e.get(pid, 0.0) for pid in keys}

    # -- the loop -----------------------------------------------------------------------------

    def call_delay(self) -> float | None:
        if self.k <= 0:
            return None
        hops = max(1.0, np.ceil(np.log(10) / np.log(max(self.k, 1) + 1)))
        return 0.1 + (hops - 1) * self.f * 0.5

    def coordinate(self, view: TeamView, restart_fired: bool) -> None:
        st = view.state
        self._buffer(view)
        if st.restart is not None:
            return
        poss_change = st.possession != self.prev_poss and st.possession is not None
        if not (st.t >= self.next_rescore - 1e-9 or poss_change or restart_fired or not self.started):
            return
        self.started = True
        self.next_rescore = st.t + self.ccfg["rescore_s"]
        self.rescore(view)

    def rescore(self, view: TeamView) -> None:
        st = view.state
        bel = self.beliefs()
        out: dict[int, dict[str, Any]] = {}
        per_player = {}
        lib = self.library
        for k, p in enumerate(self.players):
            p = int(p)
            cur = self.current[p]
            bv = self.believed_view(view, k, cur)
            u = compute_urgency(bv)
            samples = cons.sample_states(bv, self.perception, k, int(self.ccfg["gate_samples"]), self.grng)
            on_play = {p: cur.play.id} if cur is not None else {}
            evals = cons.evaluate_player(k, p, bv, samples, lib, self.ranker, self.D, self.ccfg, bel[k],
                                         self.catch_on, self.call_delay() if u.urgency[k] > self.thresh_u[u.mode]
                                         else None, on_play)
            per_player[p] = (evals, float(u.urgency[k]), u.mode)
        # Calls go out (synchronously, before anyone chooses).
        for p, (evals, urg, mode) in per_player.items():
            if urg > self.thresh_u[mode]:
                lst = cons.ranked(evals)[:self.list_len]
                prev = self.call_hist.get(p)
                if prev is None or prev[0] != lst[:3] or st.t - prev[1] > 2.0:
                    self.relay.originate(p, {"call": cons.Call(p, urg, lst, st.t)}, st.pos, st.t)
                    self.call_hist[p] = (lst[:3], st.t)
        counts: dict[str, int] = {}
        for c in self.current.values():
            if c is not None:
                counts[c.play.id] = counts.get(c.play.id, 0) + 1
        for k, p in enumerate(self.players):
            p = int(p)
            evals, urg, mode = per_player[p]
            calls = [m.payload["call"] for m in self.relay.heard(p) if "call" in m.payload
                     and st.t - m.payload["call"].t <= 2.0]
            cur = self.current[p]
            pick, rule, leader = cons.choose(p, evals, calls, bel[k], cur.play.id if cur is not None else None,
                                             self.ccfg, counts)
            out[p] = {"play": pick, "rule": rule, "leader": leader, "u": round(urg, 5),
                      "belief": max(bel[k].items(), key=lambda x: x[1])[0] if bel[k] else None}
            self.act(p, pick, {e.play: e for e in evals}, view)
        cc = self.central_check(view, "")
        self.trace.append({"t": round(st.t, 2), "players": out, "central": cc.get("central_pick")})

    def act(self, p: int, pick: str | None, evals: dict[str, cons.PlayEval], view: TeamView) -> None:
        self.choice[p] = pick
        if pick is None:
            self.put_on(p, None, view.t)
            return
        e = evals[pick]
        live = next((i for i in self.live if not i.ended and i.play.id == pick), None)
        if live is None:
            if e.my_role is None or not e.binding:
                self.put_on(p, None, view.t)  # agrees, but its own assignment does not need it
                return
            play = self.library[pick]
            inst = PlayInstance(play, self.team, e.side, {r: list(ps) for r, ps in e.binding.items()}, view,
                                e.full_value, e.components)
            self.start_play(inst, view, {"initiator": p, "value": e.value})
            live = inst
        role = e.my_role
        if role is None:
            self.put_on(p, None, view.t)
            return
        r = live.play.role(role)
        if r.starts_with_ball and view.holder != p:
            self.put_on(p, None, view.t)
            return
        claim(live, p, role)
        self.put_on(p, live, view.t)

    def finish_episode(self, view: TeamView, result) -> None:
        super().finish_episode(view, result)
        result.decentral["trace"] = self.trace
