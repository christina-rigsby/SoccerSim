"""Metrics of the decentralized play recognition study (per play called, and per game).

For a play called (or started by a player, with sensing), from its record (:meth:`DecentralTeam.record`):

- **availability** of a role: when its first bound player became aware of the play (heard the call,
  caught on, or chose it), seconds after the call; ``inf`` if never while the play ran;
- **slack** of a role: its deadline D (step 1) minus its availability; negative = late;
- **time to agreement**: the latest availability over the play's roles;
- **outcome class**: ``agreed in time`` (every role available by its deadline), ``agreed too late``
  (every role available, some after the deadline), ``role never filled`` (some role never available
  while the play ran). With sensing, team-level classes come from the per-rescore trace
  (:func:`trace_classes`): ``agrees on the central play``, ``agrees on another play``, ``splits`` (two
  plays live with players on each), ``keeps switching`` (a player changes play 3 or more times
  within 3 s), ``no play``.
- **regret** (with sensing): the central value of the central system's pick at the moment minus that
  of the play started, both on the true picture (``call_info``).
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .delay import deadline_of


def play_metrics(rec: dict[str, Any], D: dict) -> dict[str, Any]:
    aware = {int(p): t for p, t in rec.get("aware_t", {}).items()}
    roles = {}
    for r, ps in rec["binding"].items():
        av = [aware[p] for p in ps if p in aware]
        a = min(av) if av else float("inf")
        if np.isinf(a) and rec.get("end_reason") in ("success", "completed"):
            continue  # the play succeeded before this role was needed
        dl = deadline_of(D, rec["play_id"], r)
        roles[r] = {"avail": a, "deadline": dl, "slack": dl - a}
    if not roles:
        return {"class": "no roles", "roles": {}, "t_agree": 0.0}
    if any(np.isinf(v["avail"]) for v in roles.values()):
        cls = "role never filled"
    elif all(v["slack"] >= -1e-9 for v in roles.values()):
        cls = "agreed in time"
    else:
        cls = "agreed too late"
    t_agree = max(v["avail"] for v in roles.values())
    return {"class": cls, "roles": roles, "t_agree": t_agree}


CLASSES = ("agreed in time", "agreed too late", "role never filled")


def summarise_calls(recs: list[dict[str, Any]], D: dict) -> dict[str, Any]:
    ms = [play_metrics(r, D) for r in recs]
    ms = [m for m in ms if m["class"] != "no roles"]
    n = len(ms)
    if not n:
        return {"n": 0}
    slack = [v["slack"] for m in ms for v in m["roles"].values() if np.isfinite(v["slack"])]
    ta = [m["t_agree"] for m in ms if np.isfinite(m["t_agree"])]
    out = {"n": n, **{c: sum(m["class"] == c for m in ms) / n for c in CLASSES}}
    out["t_agree_median"] = float(np.median(ta)) if ta else None
    out["slack_median"] = float(np.median(slack)) if slack else None
    out["slack_p10"] = float(np.quantile(slack, 0.1)) if slack else None
    return out


TRACE_CLASSES = ("agrees on the central play", "agrees on another play", "splits", "keeps switching", "no play")


def trace_classes(trace: list[dict[str, Any]], records: list[dict[str, Any]]) -> dict[str, float]:
    """Share of rescores in each team-level class (sensing teams)."""
    hist: dict[int, list[tuple[float, Any]]] = {}
    counts = dict.fromkeys(TRACE_CLASSES, 0)
    for s in trace:
        t = s["t"]
        picks = {int(p): x["play"] for p, x in s["players"].items()}
        for p, play in picks.items():
            h = hist.setdefault(p, [])
            if not h or h[-1][1] != play:
                h.append((t, play))
        switching = any(sum(1 for (tt, _) in h if t - tt <= 3.0) >= 4 for h in hist.values())
        plays = {v for v in picks.values() if v is not None}
        central = s.get("central")
        if switching:
            counts["keeps switching"] += 1
        elif not plays:
            counts["no play"] += 1
        elif len(plays) > 1:
            counts["splits"] += 1
        elif central is not None and next(iter(plays)) == central:
            counts["agrees on the central play"] += 1
        else:
            counts["agrees on another play"] += 1
    n = max(len(trace), 1)
    return {k: v / n for k, v in counts.items()}


def regret(records: list[dict[str, Any]]) -> list[float]:
    out = []
    for r in records:
        c = r.get("call", {})
        if "central_value" in c and "true_value" in c:
            out.append(float(c["central_value"] - c["true_value"]))
    return out
