"""Danger, weakness and urgency, over a horizon of t_h seconds, from any team view.

Run on a player's believed state (:mod:`.perception`) they are that player's self-assessment; on
the true state, the reference. All three use positions and velocities in view, teammates' known
capabilities and the believed capabilities of opponents.

**Who receives the ball.** The side in possession passes within t_h with probability
``P_pass = 1 - exp(-t_h / pass_tau_s)``, else the holder keeps it. A pass goes to teammate j in
proportion to how attractive j will be (``0.2 + xT`` where j will be in t_h s), and arrives with
the lane's success probability; the rest of the pass share is stolen. So the receiving chances of
the side's players, the holder keeping it, and the other side stealing it add up to one.

**Who engages whom.** For a target, each player of the other side engages it with probability
softmax(-time to reach the target's position in t_h s / ``engage_sigma_s``).

- **Danger of opponent j** (they have the ball): P(j receives or keeps it) x xT for them where j
  will be x j's chance to turn it into a goal: (finishing + dribbling) / 2, reduced by our
  defenders' tackling weighted by each one's chance of being the one to engage j.
- **Weakness of opponent j** (we have the ball): P(j has to defend: one of our receivers is j's to
  engage) x xT for us of the space j protects (where j will be) x P(j's skills fail to stop the
  attacker), weighted over our likely receivers near j: sigmoid(4 (attack - defence)) with attack
  = (dribbling + pace) / 2 and defence = (tackling + pace + positioning) / 3.
- **Urgency of our player i**: on defence, the danger of each opponent times i's chance of
  being the one to engage it; on offence (where urgency means opportunity), the weakness of each
  opponent times i's share of the receivers that opponent has to deal with.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..config import load_config
from ..dashboard.team_state import TeamView
from ..sim.state import CAP_INDEX

PITCH = np.array([52.5, 34.0])


@dataclass
class Urgency:
    mode: str                 # "defence" | "offence"
    danger: np.ndarray        # (11,) per opponent (zero on offence)
    weakness: np.ndarray      # (11,) per opponent (zero on defence)
    urgency: np.ndarray       # (11,) per teammate
    receive: np.ndarray       # (11,) P(each player of the side in possession has the ball in t_h)


def _engage(pos: np.ndarray, vmax: np.ndarray, targets: np.ndarray, sigma: float) -> np.ndarray:
    """(n, m): chance that player k (of n) is the one to engage target j (of m)."""
    t = np.linalg.norm(pos[:, None, :] - targets[None, :, :], axis=2) / np.maximum(vmax[:, None], 1e-6)
    z = -t / sigma
    z -= z.max(0, keepdims=True)
    e = np.exp(z)
    return e / e.sum(0, keepdims=True)


def _receive(v: TeamView, side: np.ndarray, holder: int, fut: np.ndarray, xt_side, cfg: dict) -> np.ndarray:
    th = cfg["horizon_s"]
    p_pass = 1.0 - np.exp(-th / cfg["pass_tau_s"])
    out = np.zeros(len(side))
    others = [k for k, p in enumerate(side) if p != holder]
    if holder >= 0:
        out[list(side).index(holder)] = 1.0 - p_pass
    else:
        p_pass = 1.0
    a = np.array([0.2 + float(xt_side(fut[k])) for k in others])
    src = holder if holder >= 0 else -1
    lanes = np.array([v.pass_p(src, v.pos[side[k]], "ground", int(side[k])) if src >= 0 else 0.5 for k in others])
    out[others] = p_pass * a / a.sum() * lanes
    return out


def compute(v: TeamView, cfg: dict | None = None) -> Urgency:
    cfg = cfg or load_config("decentral")["urgency"]
    th, sig = cfg["horizon_s"], cfg["engage_sigma_s"]
    us, them = v.us, v.them
    caps = v.state.caps
    ci = CAP_INDEX
    fut = np.clip(v.pos + v.vel * th, -PITCH, PITCH)
    vmax = v.vmax

    def xt_us(p):
        return v.xt(np.atleast_2d(p))[0] if np.ndim(p) == 1 else v.xt(p)

    def xt_them(p):
        return xt_us(-np.asarray(p))

    poss = v.possession
    if poss == "loose":
        last = v.state.last_control_team
        poss = "us" if last == v.team else "them"
    n = len(us)
    if poss == "them":
        holder = v.opp_holder
        if holder < 0:
            holder = int(them[np.argmin(np.linalg.norm(v.pos[them] - v.ball, axis=1))])
        rec = _receive(v, them, holder, fut[them], xt_them, cfg)
        e = _engage(v.pos[us], vmax[us], fut[them], sig)             # (our k, their j)
        conv = 0.5 * caps[them, ci["finishing"]] + 0.5 * caps[them, ci["dribbling"]]
        conv = conv * (1.0 - 0.6 * (e * caps[us, ci["tackling"]][:, None]).sum(0))
        danger = rec * np.array([float(xt_them(fut[j])) for j in them]) * np.clip(conv, 0, 1)
        urg = (e * danger[None, :]).sum(1)
        return Urgency("defence", danger, np.zeros(n), urg, rec)
    holder = v.holder
    if holder < 0:
        holder = int(us[np.argmin(np.linalg.norm(v.pos[us] - v.ball, axis=1))])
    rec = _receive(v, us, holder, fut[us], xt_us, cfg)
    e = _engage(v.pos[them], vmax[them], fut[us], sig)               # (their j, our i)
    att = (caps[us, ci["dribbling"]] + caps[us, ci["pace"]]) / 2
    dfn = (caps[them, ci["tackling"]] + caps[them, ci["pace"]] + caps[them, ci["positioning"]]) / 3
    fail = 1.0 / (1.0 + np.exp(-4.0 * (att[None, :] - dfn[:, None])))  # (j, i)
    load = e * rec[None, :]                                          # (j, i)
    p_def = load.sum(1)
    w = load / np.maximum(p_def[:, None], 1e-12)
    weakness = p_def * np.array([float(xt_us(fut[j])) for j in them]) * (w * fail).sum(1)
    urg = (weakness[:, None] * w).sum(0)
    return Urgency("offence", np.zeros(n), weakness, urg, rec)
