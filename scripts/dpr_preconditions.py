"""Decentralized play recognition study: checks before step 1 (work plan, "Before step 1").

    python scripts/dpr_preconditions.py --games 60

1. **Danger, weakness and urgency** on recorded games (central team v the seven styles):
   - thresh_u: the urgency above which a player is in the top 30% of urgency values in the recorded
     games (per mode, defence and offence, since their scales differ);
   - self-assessment: each player's urgency computed from its own degraded picture against the one
     from the true state (correlation, error, and whether the most urgent player knows it);
   - the worked example: with a cross in the air towards an opponent in our box, is the defender
     nearest that opponent among the most urgent players?
2. **Calling and relay**: how long until every teammate has heard a call, for k and f.
3. **Repositioning plays**: at moments where a repositioning play is available (the play it sets up
   is out of reach), replay (a) repositioning and then carrying on with the ranking, against (b) the
   best play in reach; value as in the study (xG difference to the end of the possession,
   possession kept).

Writes reports/decentral/preconditions/README.md and preconditions.json.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

OUT = ROOT / "reports" / "decentral" / "preconditions"


def _urgency_game(spec):
    from soccersim.dashboard.team_state import TeamView
    from soccersim.decentral.moments import make_teams, scenario_of
    from soccersim.decentral.perception import TeamPerception
    from soccersim.decentral.urgency import compute
    from soccersim.sim.env import MatchEnv

    home, away, us = make_teams(spec)
    env = MatchEnv(randomise=True, record_frames=False)
    env.reset(spec["seed"], scenario_of(spec))
    env.begin(home, away, spec["length_s"], False, False)
    per = TeamPerception(us, spec["seed"] + 5)
    rows, cross = [], []
    k = 0
    while env.step():
        per.update(env.state, 0.1)
        k += 1
        if k % 5:
            continue
        st = env.state
        u = compute(TeamView(st, us, env.ctx))
        own = np.array([compute(TeamView(per.believed_state(st, i), us, env.ctx)).urgency[i] for i in range(11)])
        rows.append({"mode": u.mode, "true": u.urgency.tolist(), "self": own.tolist()})
        fl = st.ball.flight
        if fl is not None and fl.air and fl.team == 1 - us and fl.receiver >= 0:
            v = TeamView(st, us, env.ctx)
            r = fl.receiver
            if v.pos[r][0] < -36 and abs(v.pos[r][1]) < 20.16:  # receiver in our penalty area
                ds = np.linalg.norm(v.pos[v.us] - v.pos[r], axis=1)
                ds[[i for i, p in enumerate(v.us) if st.kinds[p] == "GK"]] = 1e9
                near = int(np.argmin(ds))
                rank = int(np.sum(u.urgency > u.urgency[near]))
                cross.append({"rank": rank, "kind": st.kinds[int(v.us[near])], "mode": u.mode})
    return rows, cross


def _relay_sample(args):
    k, f, seed = args
    from soccersim.decentral.comms import Relay
    from soccersim.decentral.moments import make_teams, recorded_games, scenario_of
    from soccersim.sim.env import MatchEnv

    spec = recorded_games(50)[seed % 50]
    home, away, us = make_teams(spec)
    env = MatchEnv(randomise=True, record_frames=False)
    env.reset(spec["seed"], scenario_of(spec))
    env.begin(home, away, 60, False, False)
    for _ in range(int(10 + seed % 200)):
        env.step()
    players = np.arange(us * 11, us * 11 + 11)
    relay = Relay(players, k, f, np.random.default_rng(seed))
    caller = int(players[5])
    m = relay.originate(caller, {}, env.state.pos, env.state.t)
    t0 = env.state.t
    while env.step() and env.state.t - t0 < 6.0:
        relay.step(env.state.pos, env.state.t, 0.1)
        if len(relay.received.get(m.id, {})) == 11:
            break
    got = relay.received.get(m.id, {})
    return k, f, (max(got.values()) - t0) if len(got) == 11 else None, len(got)


def _repo_game(spec):
    from soccersim.decentral.moments import play_game
    from soccersim.decentral.replay import replay, seeds_for
    from soccersim.ranking.selector import RankingPolicy
    from soccersim.schema.loader import load_variant_library

    lib = load_variant_library("repositioning")
    pol = RankingPolicy(lib, temperature=0.0)
    out = []

    def cb(env, team, inst, rec):
        cands = {c["play_id"]: c for c in rec["candidates"]}
        rep = [c for c in rec["candidates"] if c["play_id"].startswith("reposition") and c["feasible"]
               and sum(m["play"] == c["play_id"] for m in out) < 4]   # up to 4 moments per play per game
        if not rep:
            return
        rep = rep[int(env.state.t * 10) % len(rep):][:1]  # when several are available, take turns
        from soccersim.dashboard.team_state import TeamView
        from soccersim.executor.instance import PlayInstance

        obs = TeamView(env.state, team, env.ctx)
        side = obs.side_from_ball()
        rp = lib[rep[0]["play_id"]]
        c = pol.evaluate(rp, obs, side)
        if not c.feasible:
            return
        best_other = max((x for x in rec["candidates"] if x["feasible"] and not x["play_id"].startswith("reposition")),
                         key=lambda x: x["score"], default=None)
        if best_other is None:
            return
        bo = pol.evaluate(lib[best_other["play_id"]], obs, side)
        inst_r = PlayInstance(rp, team, side, c.assignment.binding, obs, c.score, c.components)
        inst_b = PlayInstance(bo.play, team, side, bo.assignment.binding, obs, bo.score, bo.components)
        seeds = seeds_for(int(env.state.t * 100) + spec["seed"] % 1000, 16)
        ra = [replay(env, team, inst_r, s) for s in seeds]
        rb = [replay(env, team, inst_b, s) for s in seeds]
        out.append({"play": rp.id, "sets_up": rp.sets_up, "best_in_reach": bo.play.id,
                    "score_r": c.score, "score_b": bo.score, "target_score": cands.get(rp.sets_up, {}).get("score"),
                    "xg_r": float(np.mean([r.xg_diff for r in ra])), "xg_b": float(np.mean([r.xg_diff for r in rb])),
                    "kept_r": float(np.mean([r.kept for r in ra])), "kept_b": float(np.mean([r.kept for r in rb])),
                    "setup_ran": float(np.mean([r.play_end == "success" for r in ra]))})

    play_game(spec, cb, us_policy=pol, lib=lib)
    return out


def main() -> int:
    from soccersim.config import load_config
    from soccersim.decentral.moments import recorded_games

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--games", type=int, default=60)
    ap.add_argument("--repo-games", type=int, default=200)
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args()
    cfg = load_config("decentral")
    games = recorded_games(a.games, seed=777)
    with mp.get_context("fork").Pool(a.workers) as pool:
        res = pool.map(_urgency_game, games)
        relay = pool.map(_relay_sample, [(k, f, s) for k in (1, 2, 3, 5, 10) for f in (0.1, 0.25, 0.5, 1.0)
                                         for s in range(40)])
        repo = [m for r in pool.map(_repo_game, recorded_games(a.repo_games, seed=778)) for m in r]
    rows = [r for g in res for r in g[0]]
    cross = [c for g in res for c in g[1]]
    q = cfg["urgency"]["thresh_u_quantile"]
    out: dict = {"thresh_u": {}, "self": {}, "cross": {}, "relay": {}, "repositioning": {}}
    lines = ["# Precondition checks (before step 1)\n",
             f"`python scripts/dpr_preconditions.py`: {a.games} recorded games (central team v the seven styles, "
             "120 s), sampled every 0.5 s; baseline perception (configs/decentral.yaml: sight "
             f"{cfg['perception']['sight_m']} m, position error {cfg['perception']['pos_noise_per_m']} m per m).\n",
             "## Urgency: thresh_u and self-assessment\n",
             "| Mode | Samples (player-ticks) | thresh_u (top 30%) | Share of players above | Corr. self v true | "
             "Mean abs error / mean | Most urgent player knows it is most urgent | Self-assessed above thresh_u, "
             "precision / recall |", "|---|---|---|---|---|---|---|---|"]
    for mode in ("defence", "offence"):
        rs = [r for r in rows if r["mode"] == mode]
        tr = np.array([r["true"] for r in rs])
        se = np.array([r["self"] for r in rs])
        th = float(np.quantile(tr, q))
        top_true = tr.argmax(1)
        knows = np.mean([se[i].argmax() == top_true[i] for i in range(len(rs))])
        above_t, above_s = tr > th, se > th
        prec = float((above_t & above_s).sum() / max(above_s.sum(), 1))
        rec = float((above_t & above_s).sum() / max(above_t.sum(), 1))
        corr = float(np.corrcoef(tr.ravel(), se.ravel())[0, 1])
        mae = float(np.abs(tr - se).mean() / max(tr.mean(), 1e-12))
        out["thresh_u"][mode] = th
        out["self"][mode] = {"corr": corr, "mae_rel": mae, "knows_top": float(knows), "precision": prec,
                             "recall": rec, "n": int(tr.size)}
        lines.append(f"| {mode} | {tr.size} | {th:.5f} | {np.mean(above_t):.0%} | {corr:.2f} | {mae:.2f} | "
                     f"{knows:.0%} | {prec:.0%} / {rec:.0%} |")
    ranks = np.array([c["rank"] for c in cross])
    out["cross"] = {"n": len(cross), "rank_hist": np.bincount(ranks, minlength=11).tolist() if len(cross) else []}
    lines += ["", "## Worked example: a cross towards an opponent in our box\n",
              f"{len(cross)} ticks with an opponent's cross in the air towards a receiver in our penalty area. "
              "Rank of the outfield defender nearest that receiver by urgency (0 = most urgent): "
              + (f"most urgent {np.mean(ranks == 0):.0%}, top two {np.mean(ranks <= 1):.0%}, "
                 f"top three {np.mean(ranks <= 2):.0%}." if len(cross) else "none in the sample.")]
    lines += ["", "## Calling and relay: time until all 11 have heard a call\n",
              "Median over 40 calls from a central midfielder (s; never = not all within 6 s).\n",
              "| k \\ f | " + " | ".join(str(f) for f in (0.1, 0.25, 0.5, 1.0)) + " |", "|---|---|---|---|---|"]
    for k in (1, 2, 3, 5, 10):
        cells = []
        for f in (0.1, 0.25, 0.5, 1.0):
            ts = [r[2] for r in relay if r[0] == k and r[1] == f]
            ok = [t for t in ts if t is not None]
            out["relay"][f"{k},{f}"] = {"median": float(np.median(ok)) if ok else None,
                                        "share_all": len(ok) / len(ts)}
            cells.append(f"{np.median(ok):.1f} ({len(ok) / len(ts):.0%} all)" if ok else "never")
        lines.append(f"| {k} | " + " | ".join(cells) + " |")
    lines += ["", "## Repositioning plays\n"]
    if repo:
        d_xg = np.array([m["xg_r"] - m["xg_b"] for m in repo])
        d_k = np.array([m["kept_r"] - m["kept_b"] for m in repo])
        out["repositioning"] = {"moments": repo}
        se_x = d_xg.std(ddof=1) / np.sqrt(len(d_xg)) if len(d_xg) > 1 else 0.0
        se_k = d_k.std(ddof=1) / np.sqrt(len(d_k)) if len(d_k) > 1 else 0.0
        lines.append(f"{len(repo)} moments where a repositioning play was available (16 replays each, common seeds). "
                     f"Repositioning and then carrying on, minus the best play in reach: xG difference "
                     f"{d_xg.mean():+.3f} ± {se_x:.3f}, P(kept) {d_k.mean():+.3f} ± {se_k:.3f} "
                     f"(± one standard error over moments). The repositioning completed (got in shape) in "
                     f"{np.mean([m['setup_ran'] for m in repo]):.0%} of replays.\n")
        lines += ["| Repositioning play | Moments | Best play in reach (most often) | xG: repositioning / best | "
                  "P(kept): repositioning / best |", "|---|---|---|---|---|"]
        for pid in sorted({m["play"] for m in repo}):
            ms = [m for m in repo if m["play"] == pid]
            common = max({m["best_in_reach"] for m in ms}, key=lambda b: sum(m["best_in_reach"] == b for m in ms))
            lines.append(f"| {pid} | {len(ms)} | {common} | {np.mean([m['xg_r'] for m in ms]):+.3f} / "
                         f"{np.mean([m['xg_b'] for m in ms]):+.3f} | {np.mean([m['kept_r'] for m in ms]):.2f} / "
                         f"{np.mean([m['kept_b'] for m in ms]):.2f} |")
    else:
        lines.append("No moment with a repositioning play available in the sample.")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "preconditions.json").write_text(json.dumps(out, indent=1))
    (OUT / "README.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
