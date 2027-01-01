"""The recognizer: each player's belief about which play the team is running (work-plan step 4).

**Data** (:func:`record_game`). Recorded games of the central team with full tracking at 10 Hz
(every tick: all positions and velocities, the ball, who has it, what is in flight) and every play
our team ran (start, end, the play, its role binding, and the scores of every candidate at the
call). So that partly staffed starts look as they will with sensing, about half of the plays
start with a random set of roles unaware of the play for 0.2-2 s (they act on their own defaults
meanwhile), the rest start fully staffed.

**Samples** (:func:`windows`). At fixed times after a play starts (0.2, 0.5, 1, 2 and 3 s, while
it runs) and at random times, the last :data:`WINDOW` ticks as one of our players (chosen at
random) perceives them: its own degraded picture (:mod:`.perception`, re-run over the window
with a warm-up), encoded per tick as one token per player and the ball (position, velocity,
visible, team, ball, owner, observer, slot kind) plus the flight and possession. Label: the play
running (or "none" between plays).

**Value-aware targets.** Exact: the logged play. Soft: weight spread over the plays worth about
the same at the call, every candidate whose central score is within ``s_tol`` (10%) of the
called play's, in proportion to exp(score / 0.005), so naming an about-as-good play costs little.

**Model** (:class:`Recognizer`). Per tick, a transformer layer over the 23 tokens (attention plays
the graph's edges: who is near whom and moving how), pooled; a GRU over the ticks; a linear head
over the plays and "none".
"""

from __future__ import annotations

from typing import Any

import numpy as np

from ..sim.state import N_PER_TEAM

WINDOW = 20             # ticks (2 s)
WARMUP = 20             # ticks of perception before a window
OFFSETS = (0.2, 0.5, 1.0, 2.0, 3.0)
KINDS = ("GK", "CB", "FB", "DM", "CM", "AM", "W", "ST")
FLIGHT = {None: 0, "pass": 1, "shot": 2, "clear": 3}
SOFT_TEMP = 0.005
# Token features: x, y, vx, vy, visible, teammate, ball, owner, observer, slot kind (8),
# flight (pass, shot, clear), possession (us, them).
N_FEAT = 9 + len(KINDS) + 3 + 2


# -- data --------------------------------------------------------------------------------------


def record_game(spec: dict, aug: float = 0.5, lib=None) -> dict[str, Any]:
    """One recorded game with full tracking and our plays (see the module docstring)."""
    from ..decentral.moments import MomentHook, make_teams, scenario_of
    from ..sim.env import MatchEnv

    rng = np.random.default_rng(spec["seed"] + 101)
    home, away, us = make_teams(spec, lib=lib)
    env = MatchEnv(randomise=True, record_frames=False)
    env.reset(spec["seed"], scenario_of(spec))
    plays: list[dict] = []
    sched: list[tuple[float, Any, list[int]]] = []

    def on_moment(env_, team, inst, rec):
        info = {"t0": round(env_.state.t, 2), "play": inst.play.id, "binding": inst.binding,
                "cands": [(c["play_id"], c["score"]) for c in rec.get("candidates", []) if c["feasible"]],
                "score": inst.score, "unaware": {}}
        if rng.random() < aug:
            roles = [r.id for r in inst.play.roles]
            late = [r for r in roles if rng.random() < 0.5] or [roles[int(rng.integers(len(roles)))]]
            for r in late:
                d = float(rng.uniform(0.2, 2.0))
                ps = inst.binding.get(r, [])
                inst.unaware |= set(ps)
                sched.append((env_.state.t + d, inst, ps))
                for p in ps:
                    info["unaware"][int(p)] = round(d, 2)
        inst._rec_info = info
        plays.append(info)

    pols = [home, away]
    pols[us] = MomentHook(pols[us], on_moment)
    env.begin(pols[0], pols[1], spec["length_s"], False, False)
    T = int(round(spec["length_s"] / env.cfg["tick_s"]))
    pos = np.zeros((T, 22, 2), np.float32)
    vel = np.zeros((T, 22, 2), np.float32)
    ball = np.zeros((T, 2), np.float32)
    owner = np.full(T, -1, np.int8)
    flight = np.zeros(T, np.int8)
    poss = np.zeros(T, np.int8)
    running = np.full(T, -1, np.int32)   # index into plays of our running play
    i = 0
    while i < T and env.step():
        st = env.state
        for item in [x for x in sched if x[0] <= st.t + 1e-9]:
            item[1].make_aware(item[2], st.t)
            sched.remove(item)
        pos[i], vel[i], ball[i] = st.pos, st.vel, st.ball.pos
        owner[i] = st.ball.owner
        fl = st.ball.flight
        flight[i] = FLIGHT.get(fl.kind if fl is not None and st.t - fl.release_t < fl.duration else None, 0)
        poss[i] = -1 if st.possession is None else (1 if st.possession == us else 2)
        a = env.loop.active[us]
        if a is not None and not a.ended and hasattr(a, "_rec_info"):
            running[i] = plays.index(a._rec_info)
        i += 1
    for k, p in enumerate(plays):
        idx = np.where(running == k)[0]
        p["t1"] = round(float(idx.max() + 1) * env.cfg["tick_s"], 2) if len(idx) else p["t0"]
    return {"spec": spec, "us": us, "kinds": list(env.state.kinds), "pos": pos[:i], "vel": vel[:i],
            "ball": ball[:i], "owner": owner[:i], "flight": flight[:i], "poss": poss[:i],
            "running": running[:i], "plays": plays}


def soft_target(info: dict, play_index: dict[str, int], s_tol: float = 0.10) -> np.ndarray:
    """Weights over plays worth about the same as the called one at the call."""
    y = np.zeros(len(play_index) + 1, np.float32)
    s0 = info["score"]
    near = [(p, s) for p, s in info["cands"] if s is not None and abs(s - s0) <= s_tol * abs(s0) and p in play_index]
    if not near or info["play"] not in {p for p, _ in near}:
        near.append((info["play"], s0))
    w = np.exp((np.array([s for _, s in near]) - max(s for _, s in near)) / SOFT_TEMP)
    for (p, _), wi in zip(near, w):
        y[play_index[p]] += wi
    return y / y.sum()


def perceive_window(g: dict, t_end: int, observer: int, rng: np.random.Generator, pcfg: dict,
                    perfect: bool = False, side: str = "us") -> np.ndarray:
    """(WINDOW, 23, F) tokens of the window ending at tick ``t_end`` as ``observer`` sees it.

    ``side="them"``: the observer is the opponents' player ``observer`` (reading our plays); the
    tokens still put the team running the play first."""
    us = g["us"]
    t0 = max(0, t_end - WINDOW - WARMUP + 1)
    n = t_end - t0 + 1
    pos, vel = g["pos"][t0:t_end + 1], g["vel"][t0:t_end + 1]
    obs = (us if side == "us" else 1 - us) * N_PER_TEAM + observer
    est_p = pos[0].copy()
    est_v = vel[0].copy()
    noise = np.zeros((22, 2))
    vnoise = np.zeros((22, 2))
    age = np.zeros(22)
    rho = pcfg["noise_rho"]
    s = np.sqrt(1 - rho ** 2)
    out_p = np.zeros((n, 22, 2))
    out_v = np.zeros((n, 22, 2))
    out_vis = np.ones((n, 22))
    for k in range(n):
        if perfect:
            out_p[k], out_v[k] = pos[k], vel[k]
            continue
        d = np.linalg.norm(pos[k] - pos[k][obs], axis=1)
        vis = d <= pcfg["sight_m"]
        noise = rho * noise + s * rng.standard_normal((22, 2))
        vnoise = rho * vnoise + s * rng.standard_normal((22, 2))
        moving = age < pcfg["extrapolate_s"]
        sp = pos[k] + noise * (pcfg["pos_noise_per_m"] * d)[:, None]
        sv = vel[k] + vnoise * (pcfg["vel_noise_per_m"] * d)[:, None]
        est_p = np.where(vis[:, None], sp, est_p + est_v * 0.1 * moving[:, None])
        est_v = np.where(vis[:, None], sv, np.where(moving[:, None], est_v, 0.0))
        age = np.where(vis, 0.0, age + 0.1)
        est_p[obs], est_v[obs] = pos[k][obs], vel[k][obs]
        out_p[k], out_v[k], out_vis[k] = est_p, est_v, vis
    sl = slice(n - WINDOW, n) if n >= WINDOW else slice(0, n)
    ticks = np.arange(t0, t_end + 1)[sl]
    return encode(out_p[sl], out_v[sl], out_vis[sl], g["ball"][ticks], g["owner"][ticks], g["flight"][ticks],
                  g["poss"][ticks], g["kinds"], us, obs)


def encode(P: np.ndarray, V: np.ndarray, VIS: np.ndarray, B: np.ndarray, own: np.ndarray, fl: np.ndarray,
           ps: np.ndarray, kinds: list[str], us: int, obs: int) -> np.ndarray:
    """Tokens (WINDOW, 23, N_FEAT) from up to WINDOW ticks of one player's picture (absolute frame):
    positions P and velocities V (m, 22, 2), visibility VIS (m, 22), ball B (m, 2), owner, flight code
    and possession code (1 us, 2 them, else 0) per tick. Shorter windows are padded at the start."""
    d_sign = 1.0 if us == 0 else -1.0
    P, V, B = P * d_sign, V * d_sign, B * d_sign
    m = len(P)
    x = np.zeros((WINDOW, 23, N_FEAT), np.float16)
    order = list(range(us * N_PER_TEAM, us * N_PER_TEAM + N_PER_TEAM)) + \
        list(range((1 - us) * N_PER_TEAM, (2 - us) * N_PER_TEAM))
    off = WINDOW - m
    for j, pl in enumerate(order):
        x[off:, j, 0:2] = P[:, pl] / np.array([52.5, 34.0])
        x[off:, j, 2:4] = V[:, pl] / 8.0
        x[off:, j, 4] = VIS[:, pl]
        x[off:, j, 5] = 1.0 if j < N_PER_TEAM else 0.0
        x[off:, j, 7] = own == pl
        x[off:, j, 8] = 1.0 if pl == obs else 0.0
        x[off:, j, 9 + KINDS.index(kinds[pl])] = 1.0
    x[off:, 22, 0:2] = B / np.array([52.5, 34.0])
    x[off:, 22, 6] = 1.0
    base = 9 + len(KINDS)
    for k in range(m):
        if fl[k] > 0:                       # in flight: pass, shot, clear
            x[off + k, :, base + int(fl[k]) - 1] = 1.0
        if ps[k] > 0:                       # possession: us, them
            x[off + k, :, base + 3 + int(ps[k]) - 1] = 1.0
    return x


def windows(games: list[dict], play_index: dict[str, int], rng: np.random.Generator, pcfg: dict,
            random_per_game: int = 30, perfect: bool = False) -> tuple[np.ndarray, ...]:
    """Training/test samples: tokens, exact label, soft target, offset (s, or -1 random), observer."""
    X, Y, S, OFF = [], [], [], []
    none = len(play_index)
    for g in games:
        T = len(g["running"])
        for k, p in enumerate(g["plays"]):
            if p["play"] not in play_index:
                continue
            soft = soft_target(p, play_index)
            for o in OFFSETS:
                ti = int(round((p["t0"] + o) / 0.1)) - 1
                if ti >= T or ti < 0 or g["running"][ti] != k:
                    continue
                X.append(perceive_window(g, ti, int(rng.integers(N_PER_TEAM)), rng, pcfg, perfect))
                Y.append(play_index[p["play"]])
                S.append(soft)
                OFF.append(o)
        for _ in range(random_per_game):
            ti = int(rng.integers(WINDOW, T))
            r = g["running"][ti]
            X.append(perceive_window(g, ti, int(rng.integers(N_PER_TEAM)), rng, pcfg, perfect))
            if r >= 0 and g["plays"][r]["play"] in play_index:
                Y.append(play_index[g["plays"][r]["play"]])
                S.append(soft_target(g["plays"][r], play_index))
            else:
                Y.append(none)
                s = np.zeros(none + 1, np.float32)
                s[none] = 1.0
                S.append(s)
            OFF.append(-1.0)
    return np.stack(X), np.array(Y), np.stack(S), np.array(OFF)


# -- model ---------------------------------------------------------------------------------------


def _torch():
    import torch

    return torch


def build_model(n_feat: int, n_out: int, d: int = 64):
    torch = _torch()
    nn = torch.nn

    class Recognizer(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.embed = nn.Sequential(nn.Linear(n_feat, d), nn.ReLU(), nn.Linear(d, d))
            self.att = nn.TransformerEncoderLayer(d, 4, 2 * d, dropout=0.0, batch_first=True)
            self.gru = nn.GRU(2 * d, 2 * d, batch_first=True)
            self.head = nn.Linear(2 * d, n_out)

        def forward(self, x):  # x: (B, T, 23, F)
            B, T, N, F = x.shape
            h = self.att(self.embed(x.reshape(B * T, N, F)))          # (B*T, N, d)
            pooled = torch.cat([h.mean(1), h.max(1).values], -1).reshape(B, T, 2 * d)
            out, _ = self.gru(pooled)
            return self.head(out[:, -1])

    return Recognizer()


class RecognizerModel:
    """A trained recognizer for use in games: tokens -> belief over plays (and "none")."""

    def __init__(self, path) -> None:
        torch = _torch()
        ck = torch.load(path, map_location="cpu", weights_only=False)
        self.plays: list[str] = ck["plays"]
        self.index = {p: i for i, p in enumerate(self.plays)}
        self.net = build_model(ck["n_feat"], len(self.plays) + 1)
        self.net.load_state_dict(ck["state"])
        self.net.eval()
        self.meta = ck.get("meta", {})

    def belief(self, x: np.ndarray) -> np.ndarray:
        torch = _torch()
        with torch.no_grad():
            z = self.net(torch.from_numpy(np.asarray(x, np.float32)[None]))
            return torch.softmax(z, -1).numpy()[0]

    def beliefs(self, xs: np.ndarray) -> np.ndarray:
        torch = _torch()
        with torch.no_grad():
            z = self.net(torch.from_numpy(np.asarray(xs, np.float32)))
            return torch.softmax(z, -1).numpy()
