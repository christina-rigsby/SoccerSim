"""Decentralized play recognition study, step 2: consensus rules and removal tables.

    python scripts/dpr_consensus_tables.py --games 40

At moments where the central system calls a play in recorded games (central team v the seven
styles), every one of our players applies consensus rules 1-4 (soccersim/decentral/consensus.py) to
its own degraded picture (baseline perception, kept up to date through the game): for each play,
the rule that removed it, or its place in the player's ranked list. Players whose urgency is above
thresh_u then call their lists (all calls heard: the best case for communication) and every player
applies rules 5-7. "Green" plays: the play the central system executed, and plays within s_tol
(10%) of its central score ("similarly good").

Measures, for the baseline parameters and one-at-a-time changes (thresh_d, delta, thresh_g, tau,
s_tol, and the urgency threshold):
- how often each rule removes the executed play, per player position;
- how often all 11 players end on one play, on a green play, and on the executed play;
- which rule breaks consensus: the agreement with each of rules 2-4 switched off in turn (rule 1's removals
  would all fall to rule 3).

Writes reports/decentral/consensus/README.md, consensus.json, and tables.html (per player x play
tables for example moments, green cells for the green plays).
"""

from __future__ import annotations

import argparse
import copy
import html
import json
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

OUT = ROOT / "reports" / "decentral" / "consensus"
SEED = 7701

VARIANTS = {
    "baseline": {},
    "thresh_d 0.1": {"thresh_d": 0.1}, "thresh_d 0.4": {"thresh_d": 0.4},
    "delta 0.01": {"delta": 0.01}, "delta 0.05": {"delta": 0.05},
    "thresh_g 0.1": {"thresh_g": 0.1}, "thresh_g 0.4": {"thresh_g": 0.4},
    "tau 5%": {"tau": 0.05}, "tau 20%": {"tau": 0.20},
    "s_tol 5%": {"s_tol": 0.05}, "s_tol 20%": {"s_tol": 0.20},
    "thresh_u top 15%": {"u_quantile": 0.85}, "thresh_u top 50%": {"u_quantile": 0.50},
}
# Rule 1 is not switched off on its own: a play it drops has a gate at probability 0, so rule 3
# (product of gate probabilities <= thresh_g) would drop it too.
ABLATE = {"without rule 2": 2, "without rule 3": 3, "without rule 4": 4}


def _apply(evals, off: int | None):
    """Undo one rule's removals (a removed play rejoins; later rules are not re-run for it)."""
    if off is None:
        return evals
    out = []
    for e in evals:
        e2 = copy.copy(e)
        if e2.removed_by == off:
            e2.removed_by = None
        out.append(e2)
    return sorted(out, key=lambda e: (e.removed_by is not None, -(e.value if np.isfinite(e.value) else -1e9)))


def _moments(spec):
    from soccersim.config import load_config
    from soccersim.dashboard.team_state import TeamView
    from soccersim.decentral import consensus as cons
    from soccersim.decentral.delay import load_D
    from soccersim.decentral.moments import MomentHook, make_teams, scenario_of
    from soccersim.decentral.perception import TeamPerception
    from soccersim.decentral.urgency import compute as urgency
    from soccersim.sim.env import MatchEnv

    cfg = load_config("decentral")
    D = load_D() if (ROOT / "reports/decentral/delay_tolerance/D.json").exists() else {}
    pp = ROOT / "reports/decentral/preconditions/preconditions.json"
    pre = json.loads(pp.read_text()) if pp.exists() else {"thresh_u": {"defence": 0.002, "offence": 0.002}}
    rng = np.random.default_rng(spec["seed"] + 3)
    home, away, us = make_teams(spec)
    per = TeamPerception(us, spec["seed"] + 9)
    out = []
    pol = [home, away][us]

    def on_moment(env, team, inst, rec):
        if rng.random() > 0.35:
            return
        st = env.state
        players = list(range(us * 11, us * 11 + 11))
        cands = {c["play_id"]: c["score"] for c in rec["candidates"] if c["feasible"]}
        s0 = inst.score
        rows = []
        for k, p in enumerate(players):
            bv = TeamView(per.believed_state(st, k), us, env.ctx)
            u = urgency(bv)
            samples = cons.sample_states(bv, per, k, int(cfg["consensus"]["gate_samples"]), rng)
            rows.append({"p": p, "kind": st.kinds[p], "u": float(u.urgency[k]), "mode": u.mode, "bv": bv,
                         "samples": samples})
        m = {"t": round(st.t, 2), "executed": inst.play.id, "score": s0, "cands": cands, "rows": rows,
             "ranker": pol, "D": D, "pre": pre}
        _rules14(m, cfg)  # now, while the ranker's cooldowns and the state are those of the moment
        for r in rows:
            r.pop("bv"), r.pop("samples")
        m.pop("ranker")
        out.append(m)

    pols = [home, away]
    pols[us] = MomentHook(pols[us], on_moment)
    env = MatchEnv(randomise=True, record_frames=False)
    env.reset(spec["seed"], scenario_of(spec))
    env.begin(pols[0], pols[1], spec["length_s"], False, False)
    results = []
    pending = []
    while env.step():
        per.update(env.state, 0.1)
        pending += out
        out.clear()
        if len(pending) >= 6:
            break
    pool: dict[str, list[float]] = {}
    for m in pending:
        for r in m["rows"]:
            pool.setdefault(r["mode"], []).append(r["u"])
    for m in pending:
        m["u_pool"] = pool
        results.append(_evaluate(m, cfg, env.state.kinds))
    return results


def _cc(base, over):
    return {**base, **{k: v for k, v in over.items() if k != "u_quantile"}}


def _rules14(m, cfg) -> None:
    """Rules 1-4 for every player and setting (settings that only change rules 5-7 share the baseline's)."""
    from soccersim.decentral import consensus as cons

    base = cfg["consensus"]
    m["evs"] = {}
    for vname, over in {**VARIANTS, **{a: {} for a in ABLATE}}.items():
        key = json.dumps({k: v for k, v in over.items() if k in ("thresh_d", "delta", "thresh_g")}, sort_keys=True)
        if key not in m["evs"]:
            cc = _cc(base, over)
            m["evs"][key] = [cons.evaluate_player(row["p"] % 11, row["p"], row["bv"], row["samples"],
                                                  m["ranker"].library, m["ranker"], m["D"], cc, {}, {}, 0.3, {})
                             for row in m["rows"]]
        m.setdefault("evkey", {})[vname] = key


def _evaluate(m, cfg, kinds):
    from soccersim.decentral import consensus as cons

    base = cfg["consensus"]
    res = {"t": m["t"], "executed": m["executed"], "variants": {}, "table": None}
    for vname, over in {**VARIANTS, **{a: {} for a in ABLATE}}.items():
        cc = _cc(base, over)
        q = over.get("u_quantile")
        thr = m["pre"]["thresh_u"]
        if q is not None:  # the quantile over our players' urgency at the moments sampled in this game
            thr = {md: float(np.quantile(m["u_pool"][md], q)) if m["u_pool"].get(md) else thr[md] for md in thr}
        green = {p for p, s in m["cands"].items() if s is not None and s >= m["score"] - cc["s_tol"] * abs(m["score"])}
        green.add(m["executed"])
        evs = [_apply(ev, ABLATE.get(vname)) for ev in m["evs"][m["evkey"][vname]]]
        calls = [cons.Call(row["p"], row["u"], cons.ranked(ev), m["t"]) for row, ev in zip(m["rows"], evs)
                 if row["u"] > thr[row["mode"]]]
        picks, rules = [], []
        for row, ev in zip(m["rows"], evs):
            pick, rule, _ = cons.choose(row["p"], ev, calls, {}, None, cc, {})
            picks.append(pick)
            rules.append(rule)
        removed = {}
        for row, ev in zip(m["rows"], evs):
            e = next((x for x in ev if x.play == m["executed"]), None)
            removed[row["kind"] + str(row["p"] % 11)] = None if e is None else e.removed_by
        uniq = {p for p in picks if p is not None}
        res["variants"][vname] = {
            "all_same": len(uniq) == 1 and None not in picks, "n_plays": len(uniq),
            "majority": max((picks.count(p) for p in uniq), default=0) / 11,
            "on_green": float(np.mean([p in green for p in picks])),
            "all_green": all(p in green for p in picks), "on_executed": float(np.mean([p == m["executed"] for p in picks])),
            "removed_executed": removed, "callers": len(calls), "rules": rules,
            "removal_counts": {str(r): int(sum(e.removed_by == r for ev in evs for e in ev)) for r in (1, 2, 3, 4)},
            "n_evals": int(sum(len(ev) for ev in evs)), "green": sorted(green)}
        if vname == "baseline":
            plays = sorted({e.play for ev in evs for e in ev if e.removed_by is None or e.play in green}
                           | green, key=lambda p: -(m["cands"].get(p) or -1))
            tab = []
            for row, ev, pick in zip(m["rows"], evs, picks):
                by = {e.play: e for e in ev}
                rk = cons.ranked(ev)
                cells = {}
                for p in plays:
                    e = by.get(p)
                    if e is None:
                        cells[p] = "phase"
                    elif e.removed_by is not None:
                        cells[p] = f"r{e.removed_by}"
                    else:
                        cells[p] = f"#{rk.index(p) + 1} {e.value:+.3f}"
                tab.append({"player": f"{row['kind']} {row['p'] % 11}", "u": row["u"],
                            "caller": row["u"] > thr[row["mode"]], "cells": cells, "pick": pick})
            res["table"] = {"plays": plays, "rows": tab, "green": sorted(green)}
    return res


def main() -> int:
    from soccersim.decentral.moments import recorded_games

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--games", type=int, default=40)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    with mp.get_context("fork").Pool(a.workers) as pool:
        ms = [m for r in pool.map(_moments, recorded_games(a.games, SEED)) for m in r]
    OUT.mkdir(parents=True, exist_ok=True)
    lines = ["# Step 2: consensus rules and removal tables\n",
             f"`python scripts/dpr_consensus_tables.py`: {len(ms)} moments where the central system called a play "
             f"({a.games} recorded games). Every player applies rules 1-4 to its own degraded picture; players "
             "above thresh_u call their lists, all calls are heard, every player applies rules 5-7. Green plays: "
             "the executed play and those within s_tol of its central score.\n",
             "## Agreement, per parameter setting\n",
             "| Setting | All 11 on one play | Largest group (share of players) | Players on a green play | "
             "All on green | Players on the executed play | Callers per moment |", "|---|---|---|---|---|---|---|"]
    summary = {}
    for v in list(VARIANTS) + list(ABLATE):
        rs = [m["variants"][v] for m in ms]
        s = {"all_same": np.mean([r["all_same"] for r in rs]), "majority": np.mean([r["majority"] for r in rs]),
             "on_green": np.mean([r["on_green"] for r in rs]), "all_green": np.mean([r["all_green"] for r in rs]),
             "on_executed": np.mean([r["on_executed"] for r in rs]), "callers": np.mean([r["callers"] for r in rs])}
        tot = sum(r["n_evals"] for r in rs)
        s["removal"] = {k: sum(r["removal_counts"][k] for r in rs) / tot for k in ("1", "2", "3", "4")}
        summary[v] = {k: (float(x) if not isinstance(x, dict) else x) for k, x in s.items()}
        if v == "without rule 2":
            lines += ["", "## Which rule breaks consensus (baseline with one of rules 2-4 switched off; rule 1's removals would all fall to rule 3)\n",
                      "| Setting | All 11 on one play | Largest group | Players on a green play | All on green | "
                      "Players on the executed play | Callers |", "|---|---|---|---|---|---|---|"]
        lines.append(f"| {v} | {s['all_same']:.0%} | {s['majority']:.0%} | {s['on_green']:.0%} | {s['all_green']:.0%} | "
                     f"{s['on_executed']:.0%} | {s['callers']:.1f} |")
    lines += ["", "## Removals (baseline): share of (player, play) evaluations removed by each rule\n",
              "| Rule 1 hard gates | Rule 2 value guard | Rule 3 gate sanity | Rule 4 deadline sanity |", "|---|---|---|---|",
              "| " + " | ".join(f"{summary['baseline']['removal'][k]:.0%}" for k in ("1", "2", "3", "4")) + " |", "",
              "## The executed play: which rule removed it, per position (baseline)\n",
              "| Position | Moments | Kept | Rule 1 | Rule 2 | Rule 3 | Rule 4 | Not in phase |", "|---|---|---|---|---|---|---|---|"]
    by_kind: dict = {}
    for m in ms:
        for who, r in m["variants"]["baseline"]["removed_executed"].items():
            kind = who.rstrip("0123456789")
            by_kind.setdefault(kind, []).append(r)
    for kind, rs in sorted(by_kind.items()):
        n = len(rs)
        lines.append(f"| {kind} | {n} | {sum(r is None for r in rs) / n:.0%} | " +
                     " | ".join(f"{sum(r == i for r in rs) / n:.0%}" for i in (1, 2, 3, 4)) + " | 0% |")
    rule_hist = np.bincount([r for m in ms for r in m["variants"]["baseline"]["rules"]], minlength=8)[5:]
    lines += ["", f"Deciding rule over all players and moments (baseline): rule 5 {rule_hist[0] / rule_hist.sum():.0%}, "
              f"rule 6 {rule_hist[1] / rule_hist.sum():.0%}, rule 7 {rule_hist[2] / rule_hist.sum():.0%}.\n",
              "Example tables (per player x play: `r<n>` = removed by rule n, `#<i> <value>` = place in its ranked "
              "list and value at the expected delay; green = the executed or a similarly good play; the last column "
              "is the play it chooses): tables.html."]
    (OUT / "README.md").write_text("\n".join(lines) + "\n")
    (OUT / "consensus.json").write_text(json.dumps({"summary": summary, "moments": [
        {"t": m["t"], "executed": m["executed"], "variants": {k: {kk: vv for kk, vv in v.items() if kk != "rules"}
                                                             for k, v in m["variants"].items()}} for m in ms]}, indent=1))
    _html(ms[:12])
    print("\n".join(lines))
    return 0


def _html(ms) -> None:
    parts = ["<html><head><meta charset='utf-8'><style>td,th{border:1px solid #ccc;padding:2px 4px;font:11px sans-serif}"
             "table{border-collapse:collapse;margin-bottom:18px}.g{background:#bfe8bf}.x{color:#999}</style></head><body>",
             "<h2>Step 2: per player x play removal tables (baseline parameters)</h2>"]
    for m in ms:
        t = m["table"]
        parts.append(f"<h3>t = {m['t']} s: executed <b>{html.escape(m['executed'])}</b></h3><table><tr><th>Player</th>"
                     "<th>Urgency</th><th>Calls</th>" + "".join(f"<th class='{'g' if p in t['green'] else ''}'>"
                                                               f"{html.escape(p)}</th>" for p in t["plays"]) +
                     "<th>Chooses</th></tr>")
        for r in t["rows"]:
            parts.append(f"<tr><td>{r['player']}</td><td>{r['u']:.4f}</td><td>{'yes' if r['caller'] else ''}</td>" +
                         "".join(f"<td class='{'g' if p in t['green'] else ''} {'x' if r['cells'][p].startswith(('r', 'p')) else ''}'>"
                                 f"{r['cells'][p]}</td>" for p in t["plays"]) +
                         f"<td class='{'g' if r['pick'] in t['green'] else ''}'>{html.escape(str(r['pick']))}</td></tr>")
        parts.append("</table>")
    (OUT / "tables.html").write_text("".join(parts) + "</body></html>")


if __name__ == "__main__":
    raise SystemExit(main())
