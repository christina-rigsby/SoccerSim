"""Delay tolerance (subquestion 1; work-plan step 1): value-against-delay surfaces and deadlines D.

Under the central call, play assignment is instant. Here every logged moment where a play was
called is replayed several times (common random numbers) with one role's players unaware of the
play for ``d`` seconds (they act on their own defaults meanwhile), everything else unchanged, for
``d`` in :data:`DELAYS`; and, task by task, with one task (one step's action of one role) started
``d`` seconds late. Each replay is valued as in :mod:`.replay` (xG difference to the end of the
possession; possession kept, or for a defending play won back).

From the curves of many moments:

- the **value-against-delay surfaces** of each task: for each delay, the distribution of xG
  difference over replays, and of the per-moment probability of keeping possession;
- the **deadline** of each task: the largest delay at which both the expected xG difference and
  the probability of keeping possession stay within ``X`` (10%) of their values with no delay
  (a measure whose no-delay value is too close to zero to be reliable is ignored); the deadline of
  a role is that of its first task, here measured directly by the role-delay replays;
- the **ratio** used by consensus rule 2: r(d) = min(E[xG](d) / E[xG](0), P(d) / P(0)), each
  clamped to [0, 1], a ratio with an unreliable denominator set to 1.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from .replay import replay, seeds_for

DELAYS = (0.0, 0.3, 0.6, 0.9, 1.2, 1.5, 2.0, 3.0)  # the study's grid, plus 2 and 3 s to see past 1.5
X_TOL = 0.10
Z_SIG = 2.0      # a drop must also exceed this many standard errors (paired over moments)
EPS_XG = 0.01      # |E xG| below this at no delay: the xG limit is not reliable, ignored
EPS_KEPT = 0.05    # P(kept) below this at no delay: ignored


def play_tasks(play) -> list[tuple[str, str]]:
    """(task key, role or actor) for every task of a play, in step order."""
    from ..executor.instance import PlayInstance

    out, seen = [], set()
    for s in play.steps:
        acts = list(s.actions or [])
        for o in s.choose or []:
            acts += list(o.actions)
        for a in acts:
            k = PlayInstance.task_key(s.id, a)
            if k not in seen:
                seen.add(k)
                out.append((k, a.role or (a.actor if isinstance(a.actor, str) else "nearest")))
    return out


def moment_info(env, team: int, inst, rec: dict) -> dict[str, Any]:
    """What a moment was: the play, who filled which role, how far each had to go, the scores."""
    from ..dashboard.team_state import TeamView
    from ..ranking.assignment import role_start
    from ..sim.state import CAP_INDEX

    v = TeamView(env.state, team, env.ctx)
    roles = {}
    for r in inst.play.roles:
        ps = inst.binding.get(r.id, [])
        start = role_start(v, r, inst.side)
        travel = [0.0 if start is None else float(np.hypot(*(v.pos[p] - start)) / max(v.vmax[p], 1e-6)) for p in ps]
        roles[r.id] = {"players": [int(p) for p in ps], "travel_s": [round(x, 2) for x in travel],
                       "pace": [round(float(env.state.caps[p, CAP_INDEX["pace"]]), 3) for p in ps]}
    cands = [{"play": c["play_id"], "score": c["score"], "feasible": c["feasible"], "reason": c["reason"]}
             for c in (rec or {}).get("candidates", [])]
    return {"t": round(env.state.t, 2), "team": team, "play": inst.play.id, "phase": inst.play.phase,
            "attacking": env.state.possession == team, "score": round(inst.score, 5), "roles": roles,
            "candidates": cands, "ball": [round(float(x), 1) for x in v.ball]}


def run_moment(env, team: int, inst, rec: dict, moment_seed: int, n_role: int, n_task: int,
               delays=DELAYS, tasks: bool = True) -> dict[str, Any]:
    """All replays of one moment: no delay, each role delayed, each task delayed."""
    seeds = seeds_for(moment_seed, max(n_role, n_task))
    out = moment_info(env, team, inst, rec)

    def pack(rs):
        return [[round(r.xg_diff, 4), int(r.kept)] for r in rs]

    out["base"] = pack([replay(env, team, inst, s) for s in seeds[:n_role]])
    out["role"] = {}
    for r in inst.play.roles:
        ps = inst.binding.get(r.id, [])
        out["role"][r.id] = {str(d): pack([replay(env, team, inst, s, unaware_until={p: d for p in ps})
                                           for s in seeds[:n_role]]) for d in delays if d > 0}
    out["task"] = {}
    if tasks and n_task > 0:
        for key, _ in play_tasks(inst.play):
            out["task"][key] = {str(d): pack([replay(env, team, inst, s, task_delay={key: d})
                                              for s in seeds[:n_task]]) for d in delays if d > 0}
    return out


# -- analysis --------------------------------------------------------------------------------------


def _curves(moments: list[dict], kind: str, key: str, n: int | None = None):
    """Per-moment mean xG and P(kept) at each delay (delay 0 from the moment's own replays)."""
    xs, ks, raw_x = [], [], {d: [] for d in DELAYS}
    for m in moments:
        tab = m[kind].get(key)
        if not tab:
            continue
        base = np.array(m["base"][:n] if n else m["base"], dtype=float)
        row_x, row_k = [], []
        for d in DELAYS:
            a = base if d == 0 else np.array(tab[str(d)], dtype=float)
            row_x.append(a[:, 0].mean())
            row_k.append(a[:, 1].mean())
            raw_x[d].extend(a[:, 0].tolist())
        xs.append(row_x)
        ks.append(row_k)
    return np.array(xs), np.array(ks), raw_x


def deadline_from(mx: np.ndarray, mk: np.ndarray, x_tol: float = X_TOL, xs: np.ndarray | None = None,
                  ks: np.ndarray | None = None, z: float = Z_SIG) -> tuple[float, str]:
    """Largest delay with both means within x_tol of no delay (all smaller delays too).

    With the per-moment curves ``xs``/``ks`` (moments x delays), a drop counts only if it is also
    larger than ``z`` standard errors of the paired (same moment, same seeds) difference, so that
    noise in small values (a P(kept) of 0.10 falling to 0.09) does not set a deadline.
    """
    lim_x = abs(mx[0]) >= EPS_XG
    lim_k = mk[0] >= EPS_KEPT

    def sig(a, i):
        if a is None or len(a) < 2:
            return True
        d = a[:, 0] - a[:, i]
        se = d.std(ddof=1) / np.sqrt(len(d))
        return d.mean() > z * se

    dl, why = 0.0, ""
    for i, d in enumerate(DELAYS):
        if i == 0:
            continue
        bad_x = lim_x and mx[i] < mx[0] - x_tol * abs(mx[0]) and sig(xs, i)
        bad_k = lim_k and mk[i] < mk[0] - x_tol * mk[0] and sig(ks, i)
        if bad_x or bad_k:
            why = "xG" if bad_x and not bad_k else "possession" if bad_k and not bad_x else "both"
            return dl, why
        dl = d
    return dl, "none within grid"


def ratio_curve(mx: np.ndarray, mk: np.ndarray) -> list[float]:
    rx = np.ones_like(mx) if abs(mx[0]) < EPS_XG else np.clip(mx / mx[0], 0, 1)
    rk = np.ones_like(mk) if mk[0] < EPS_KEPT else np.clip(mk / mk[0], 0, 1)
    return [round(float(v), 4) for v in np.minimum(rx, rk)]


def summarise(moments: list[dict], n_task: int) -> dict[str, Any]:
    """Deadlines D, ratio curves and per-moment deadline spread, per play, role and task."""
    by_play: dict[str, list[dict]] = {}
    for m in moments:
        by_play.setdefault(m["play"], []).append(m)
    out: dict[str, Any] = {}
    for pid, ms in sorted(by_play.items()):
        roles, tasks = {}, {}
        for r in ms[0]["roles"]:
            xs, ks, _ = _curves(ms, "role", r)
            if len(xs) == 0:
                continue
            mx, mk = xs.mean(0), ks.mean(0)
            dl, why = deadline_from(mx, mk, xs=xs, ks=ks)
            per = [deadline_from(x, k)[0] for x, k in zip(xs, ks)]
            travel = [float(np.mean(m["roles"][r]["travel_s"] or [0])) for m in ms if m["role"].get(r)]
            sx = xs.std(0, ddof=1) / np.sqrt(len(xs)) if len(xs) > 1 else np.zeros(len(DELAYS))
            sk = ks.std(0, ddof=1) / np.sqrt(len(ks)) if len(ks) > 1 else np.zeros(len(DELAYS))
            roles[r] = {"deadline_s": dl, "limited_by": why, "n_moments": len(xs),
                        "xg": [round(float(v), 4) for v in mx], "xg_se": [round(float(v), 4) for v in sx],
                        "kept": [round(float(v), 4) for v in mk], "kept_se": [round(float(v), 4) for v in sk],
                        "ratio": ratio_curve(mx, mk),
                        "per_moment_deadline": {"median": float(np.median(per)),
                                                "q25": float(np.percentile(per, 25)),
                                                "q75": float(np.percentile(per, 75))},
                        "travel_corr": (round(float(np.corrcoef(travel, per)[0, 1]), 3)
                                        if len(set(per)) > 1 and len(set(np.round(travel, 3))) > 1 else None)}
        task_keys = sorted({k for m in ms for k in m["task"]}, key=lambda k: list(ms[0]["task"]).index(k)
                           if k in ms[0]["task"] else 99)
        for k in task_keys:
            xs, ks, _ = _curves(ms, "task", k, n_task)
            if len(xs) == 0:
                continue
            mx, mk = xs.mean(0), ks.mean(0)
            dl, why = deadline_from(mx, mk, xs=xs, ks=ks)
            tasks[k] = {"deadline_s": dl, "limited_by": why, "n_moments": len(xs),
                        "xg": [round(float(v), 4) for v in mx], "kept": [round(float(v), 4) for v in mk],
                        "ratio": ratio_curve(mx, mk)}
        out[pid] = {"n_moments": len(ms), "phase": ms[0]["phase"], "roles": roles, "tasks": tasks}
    return {"delays": list(DELAYS), "x_tol": X_TOL, "plays": out}


def load_D(path: str | Path = "reports/decentral/delay_tolerance/D.json") -> dict[str, Any]:
    return json.loads(Path(path).read_text())


def ratio_at(D: dict, play: str, role: str, delay: float) -> float:
    """Consensus rule 2's r for one role at a delay (linear between grid points; 1 if unknown)."""
    rec = D.get("plays", {}).get(play, {}).get("roles", {}).get(role)
    if rec is None:
        return 1.0
    return float(np.interp(delay, D["delays"], rec["ratio"]))


def deadline_of(D: dict, play: str, role: str, default: float = 1.5) -> float:
    rec = D.get("plays", {}).get(play, {}).get("roles", {}).get(role)
    return default if rec is None else float(rec["deadline_s"])
