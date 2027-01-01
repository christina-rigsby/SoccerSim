"""Each player's own, degraded picture of the pitch.

Under the central call every player sees the true state. Here each of our players keeps its own
estimate, updated every tick:

- players within ``sight_m`` are seen, with a position error that grows with distance (and drifts
  rather than jitters: AR(1) noise with correlation ``noise_rho``); the ball is always seen, with
  a smaller error;
- a player out of sight is remembered where last seen, assumed to keep its last velocity for
  ``extrapolate_s`` and then to stop;
- teammates' capabilities are known exactly; an opponent's are believed: the typical profile of
  its position, moving towards its true capabilities with time in view
  (``1 - exp(-seen_s / cap_learn_tau_s)``).

:meth:`TeamPerception.believed_state` builds a :class:`MatchState` from one player's estimate, so
everything that reads a state (the team view, the ranking, danger and urgency) runs unchanged on
that player's picture. Perception draws from its own random stream and never touches the game's.
"""

from __future__ import annotations

import copy

import numpy as np

from ..config import load_config
from ..schema.vocab import CAPABILITIES
from ..sim.state import N_PER_TEAM, MatchState


class TeamPerception:
    def __init__(self, team: int, seed: int, cfg: dict | None = None, form_cfg: dict | None = None,
                 perfect: bool = False) -> None:
        self.team = team
        self.cfg = dict((cfg or load_config("decentral"))["perception"])
        self.form = form_cfg or load_config("formations")
        self.rng = np.random.default_rng(seed)
        self.perfect = perfect
        self.us = np.arange(team * N_PER_TEAM, (team + 1) * N_PER_TEAM)
        self.them = np.arange((1 - team) * N_PER_TEAM, (2 - team) * N_PER_TEAM)
        self.ready = False

    def _init(self, state: MatchState) -> None:
        n = N_PER_TEAM
        self.est_pos = np.repeat(state.pos[None], n, 0).copy()
        self.est_vel = np.repeat(state.vel[None], n, 0).copy()
        self.noise = np.zeros((n, 22, 2))
        self.vnoise = np.zeros((n, 22, 2))
        self.bnoise = np.zeros((n, 2))
        self.age = np.zeros((n, 22))
        self.seen_s = np.zeros((n, 22))
        self.visible = np.ones((n, 22), dtype=bool)
        self.prior = np.array([[self.form["profiles"][state.kinds[j]][c] for c in CAPABILITIES]
                               for j in range(22)])
        self.ready = True

    def update(self, state: MatchState, dt: float) -> None:
        if not self.ready:
            self._init(state)
        if self.perfect:
            self.est_pos[:] = state.pos
            self.est_vel[:] = state.vel
            self.visible[:] = True
            self.seen_s += dt
            return
        c = self.cfg
        obs = state.pos[self.us]                                   # (11, 2)
        d = np.linalg.norm(state.pos[None, :, :] - obs[:, None, :], axis=2)  # (11, 22)
        vis = d <= c["sight_m"]
        rho = c["noise_rho"]
        s = np.sqrt(1 - rho ** 2)
        self.noise = rho * self.noise + s * self.rng.standard_normal(self.noise.shape)
        self.vnoise = rho * self.vnoise + s * self.rng.standard_normal(self.vnoise.shape)
        self.bnoise = rho * self.bnoise + s * self.rng.standard_normal(self.bnoise.shape)
        seen_pos = state.pos[None] + self.noise * (c["pos_noise_per_m"] * d)[..., None]
        seen_vel = state.vel[None] + self.vnoise * (c["vel_noise_per_m"] * d)[..., None]
        # Out of sight: carry on with the last velocity for a while, then stand still.
        moving = self.age < c["extrapolate_s"]
        self.est_pos = np.where(vis[..., None], seen_pos, self.est_pos + self.est_vel * dt * moving[..., None])
        self.est_vel = np.where(vis[..., None], seen_vel, np.where(moving[..., None], self.est_vel, 0.0))
        self.age = np.where(vis, 0.0, self.age + dt)
        self.seen_s += vis * dt
        for k, p in enumerate(self.us):  # every player knows exactly where it is itself
            self.est_pos[k, p] = state.pos[p]
            self.est_vel[k, p] = state.vel[p]
        self.visible = vis

    def ball_estimate(self, state: MatchState, k: int) -> np.ndarray:
        if self.perfect:
            return state.ball.pos.copy()
        d = float(np.hypot(*(state.ball.pos - state.pos[self.us[k]])))
        return np.clip(state.ball.pos + self.bnoise[k] * self.cfg["ball_noise_per_m"] * d, [-52.5, -34], [52.5, 34])

    def cap_belief(self, state: MatchState, k: int) -> np.ndarray:
        """Player k's believed capabilities of all 22 players (teammates exact)."""
        caps = state.caps.copy()
        if self.perfect:
            return caps
        w = 1.0 - np.exp(-self.seen_s[k, self.them] / self.cfg["cap_learn_tau_s"])
        caps[self.them] = self.prior[self.them] + w[:, None] * (state.caps[self.them] - self.prior[self.them])
        return caps

    def believed_state(self, state: MatchState, k: int) -> MatchState:
        """A state built from our player ``k``'s (index 0..10 within the team) picture."""
        if not self.ready:
            self._init(state)
        b = copy.copy(state)
        b.pos = self.est_pos[k].copy()
        b.vel = self.est_vel[k].copy()
        b.caps = self.cap_belief(state, k)
        ball = copy.copy(state.ball)
        if ball.owner >= 0:
            ball.pos = b.pos[ball.owner].copy()
        else:
            ball.pos = self.ball_estimate(state, k)
        b.ball = ball
        b.memo = {key: v for key, v in state.memo.items()
                  if isinstance(key, tuple) and key and key[0] in ("no_skill", "no_instincts", "behaviour")}
        return b

    def position_error(self, state: MatchState) -> np.ndarray:
        """(11, 22) distance between each player's estimate and the truth (for diagnostics)."""
        return np.linalg.norm(self.est_pos - state.pos[None], axis=2)
