"""Play calling without sensing: a designated caller, its call relayed through the team.

The caller decides when the central system would (its play ended, possession changed, a
restart, every 2 s with the ranking's switching margin) and calls a play together with its role
assignment. The call starts at the caller and spreads through the relay (:mod:`.comms`: k nearest
teammates, every f seconds); a player is available for the play (acts in it) only once it has
heard the call, and a player always follows the newest call it has heard. Until then it carries
on with what it was doing (an older call) or acts on its own defaults.

- **Variant a, perfect-view caller** (``variant="a"``): the caller is given the central system's
  call (the ranking on the true state), so only communication delay separates the team from the
  central call.
- **Variant b, degraded-view caller** (``variant="b"``): the caller runs the same ranking on its own
  degraded picture (:mod:`.perception`), the same quality of information as with sensing.

Who calls (``caller.designated``): the most central player of a slot kind (default CM, falling back
to DM, AM), fixed for the game, or ``ball_holder`` (whoever has the ball, else the player nearest it).
The hold-down (``caller.hold_down_s``, a design choice) stops a new call from replacing a recent one.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from ..dashboard.team_state import TeamView
from .team import DecentralTeam

FALLBACK_KINDS = ("CM", "DM", "AM", "CB")


class CallerTeam(DecentralTeam):
    def __init__(self, library: dict, variant: str = "a", designated: str | None = None,
                 hold_down_s: float | None = None, **kw: Any) -> None:
        super().__init__(library, perfect_view=False, **kw)
        self.variant = variant
        self.designated = designated or self.cfg["caller"]["designated"]
        self.hold_down = self.cfg["caller"].get("hold_down_s", 0.0) if hold_down_s is None else hold_down_s
        self.calls: list[dict[str, Any]] = []

    def attach(self, env, team: int) -> None:
        super().attach(env, team)
        self.call_inst = None
        self.last_decide = -1e9
        self.last_call_t = -1e9
        self.fixed_caller = self._central_player(env.state) if self.designated != "ball_holder" else -1

    def _central_player(self, state) -> int:
        kinds = [self.designated] + [k for k in FALLBACK_KINDS if k != self.designated]
        for kind in kinds:
            ps = [int(p) for p in self.players if state.kinds[p] == kind]
            if ps:
                centre = state.pos[self.players].mean(0)
                return min(ps, key=lambda p: float(np.hypot(*(state.pos[p] - centre))))
        return int(self.players[5])

    def caller(self, view: TeamView) -> int:
        if self.fixed_caller >= 0:
            return self.fixed_caller
        if view.holder >= 0:
            return int(view.holder)
        return int(self.players[np.argmin(np.linalg.norm(view.pos[self.players] - view.ball, axis=1))])

    def _reason(self, view: TeamView, restart_fired: bool) -> str:
        st = view.state
        inst = self.call_inst
        reason = ""
        if not self.started:
            reason = "start"
        elif inst is None or inst.ended:
            reason = "play_end"
        if st.possession != self.prev_poss and st.possession is not None:
            reason = "possession_change"
        if restart_fired:
            reason = "restart"
        if not reason and st.t - self.last_decide >= self.env.rerank_interval - 1e-9:
            reason = "interrupt"
        if st.restart is not None:
            return ""
        return reason

    def coordinate(self, view: TeamView, restart_fired: bool) -> None:
        st = view.state
        # Follow the newest call each player has heard.
        for p in self.players:
            p = int(p)
            msgs = [m for m in self.relay.heard(p) if not m.payload["inst"].ended]
            if msgs:
                newest = max(msgs, key=lambda m: m.t)
                self.put_on(p, newest.payload["inst"], st.t)
        reason = self._reason(view, restart_fired)
        if not reason:
            return
        if reason in ("start", "play_end") and st.t < getattr(self, "next_try", 0.0):
            return
        self.started = True
        if reason != "restart" and st.t - self.last_call_t < self.hold_down and self.call_inst is not None \
                and not self.call_inst.ended:
            return
        c = self.caller(view)
        k = int(c - self.players[0])
        active = self.call_inst if self.call_inst is not None and not self.call_inst.ended else None
        if self.variant == "a":
            obs = TeamView(st, self.team, view.ctx, active_plays={self.team: active,
                                                                  1 - self.team: view.active_plays.get(1 - self.team)})
        else:
            obs = self.believed_view(view, k, active)
        new = self.ranker.decide(obs, reason)
        self.last_decide = st.t
        self.last_decision = self.ranker.last_decision
        if new is None:
            if active is None:
                self.next_try = st.t + 0.5
            return
        self.start_play(new, view, {"caller": c, "variant": self.variant, "reason": reason})
        self.call_inst = new
        self.last_call_t = st.t
        self.calls.append({"t": round(st.t, 2), "play": new.play.id, "caller": c, "reason": reason})
        self.relay.originate(c, {"inst": new}, st.pos, st.t)
        self.put_on(c, new, st.t)
