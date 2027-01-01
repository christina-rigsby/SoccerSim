"""Decentralized play recognition study, steps 3 and 5: the k-f frontier.

    python scripts/dpr_frontier.py run --team caller-a --games 40
    python scripts/dpr_frontier.py run --team caller-b --games 40
    python scripts/dpr_frontier.py run --team sensing --games 30 --k 0,1,2,3 --f 0.25,0.5,1.0
    python scripts/dpr_frontier.py run --team central --games 40
    python scripts/dpr_frontier.py report

Plays whole recorded games (120 s, the central team's v the seven styles, the same games and seeds
in every cell: common random numbers) with our side replaced by the team under test, for every
(k, f) in the grid. Per play called: when each role's player became aware, against its deadline D
(step 1), giving the outcome class (agreed in time / too late / role never filled), time to
agreement and slack; the value of the call (xG difference from the call to the end of the
possession or 20 s, and possession kept), and regret where the call was made on a degraded
picture. Per game: xG difference and goal difference. Results are appended to
data/decentral/frontier/<team>.jsonl (resumable). ``report`` writes reports/decentral/frontier/.

The frontier for a value of f is the smallest k at which at least CONVERGE (90%) of the calls
agree in time; the value frontier is the smallest k whose per-call value is within X (10%) of
k = 10 at f = 0.1 (an almost instant relay).
"""

from __future__ import annotations

import argparse
import json
import os
import multiprocessing as mp
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DATA = ROOT / "data" / "decentral" / "frontier"
OUT = ROOT / "reports" / "decentral" / "frontier"
SEED = 6601
K_GRID = (0, 1, 2, 3, 4, 5, 6, 8, 10)
F_GRID = (0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5, 2.0)
CONVERGE = 0.90
CUTOFF = 20.0


ATTACK = ("in_possession", "transition_attack", "set_piece")


def call_value(events: list[dict], t0: float, us: int, attacking: bool) -> tuple[float, bool]:
    """xG difference from t0 to the end of the possession (or a goal, or 20 s), and possession kept
    (attacking: still ours; defending: won back with no goal against). ``attacking`` from the play's phase."""
    from soccersim.selfplay.rewards import shot_credit_xg

    xg = 0.0
    end_t, kept = t0 + CUTOFF, attacking
    for e in events:
        if e["t"] <= t0 + 1e-9:
            continue
        if e["t"] > t0 + CUTOFF:
            break
        if e["type"] == "shot_taken":
            xg += shot_credit_xg(e) * (1 if e["team"] == us else -1)
        if e["type"] == "goal":
            kept = e["team"] == us
            break
        if e["type"] == "possession_won":
            if attacking and e["team"] != us:
                kept = False
                break
            if not attacking and e["team"] == us:
                kept = True
                break
    return xg, kept


if os.environ.get("DPR_STYLES") == "v9":
    # The styles as the study first used them (pool v9: play preferences only, no team behaviour),
    # so new design choices pair with the step 6 games already played.
    from soccersim.selfplay import policies as _policies

    _policies.style_behaviour = lambda *a, **k: {}


def make_team(team: str, k: int, f: float, seed: int, extra: dict):
    from soccersim.schema import load_library

    lib = load_library()
    rng = np.random.default_rng(seed)
    if team == "central":
        return None
    if team == "none":  # no coordination: every player on its own defaults (instincts) throughout
        from soccersim.decentral.team import DecentralTeam

        return DecentralTeam(lib, k=0, f=1.0, rng=rng)
    if team.startswith("caller"):
        from soccersim.decentral.caller import CallerTeam

        return CallerTeam(lib, variant=team.split("-")[1], k=k, f=f, rng=rng, **extra)
    from soccersim.decentral.sensing import SensingTeam

    return SensingTeam(lib, k=k, f=f, rng=rng, **extra)


def _game(args):
    team, k, f, spec, extra, cell = args
    import torch

    torch.set_num_threads(1)  # one thread per worker: the pool already uses every core
    from soccersim.decentral.delay import load_D
    from soccersim.decentral.metrics import play_metrics, trace_classes
    from soccersim.decentral.moments import play_game
    from soccersim.selfplay.rewards import shot_credit_xg

    from soccersim.schema import load_library

    phase = {pid: p.phase for pid, p in load_library().items()}
    D = load_D() if (ROOT / "reports/decentral/delay_tolerance/D.json").exists() else {}
    pol = make_team(team, k, f, spec["seed"] + 17, extra)
    t0 = time.time()
    _, res = play_game(spec, us_policy=pol)
    us = spec["our_side"]
    xg = sum(shot_credit_xg(e) * (1 if e["team"] == us else -1) for e in res.events if e["type"] == "shot_taken")
    out = {"cell": cell, "game_id": spec["game_id"], "style": spec.get("style"), "xg": round(xg, 4),
           "gd": int(res.score[us] - res.score[1 - us]), "secs": round(time.time() - t0, 1)}
    calls = []
    if pol is not None:
        dec = res.decentral
        for r in dec["records"]:
            m = play_metrics(r, D)
            v, kept = call_value(res.events, r["t_call"], us, phase[r["play_id"]] in ATTACK)
            c = r.get("call", {})
            calls.append({"play": r["play_id"], "class": m["class"], "t_agree": m["t_agree"] if np.isfinite(m["t_agree"])
                          else None, "slack": [round(x["slack"], 2) for x in m["roles"].values()
                                               if np.isfinite(x["slack"])],
                          "end": r["end_reason"], "xg": round(v, 4), "kept": kept,
                          "regret": round(c["central_value"] - c["true_value"], 5)
                          if "central_value" in c and "true_value" in c else None,
                          "same_as_central": c.get("central_pick") == r["play_id"] if "central_pick" in c else None})
        out["messages"] = dec["messages_sent"]
        if "trace" in dec:
            out["trace"] = trace_classes(dec["trace"], dec["records"])
    else:
        for p in res.plays:
            if p.get("team") != us:
                continue
            v, kept = call_value(res.events, p["t_start"], us, phase[p["play_id"]] in ATTACK)
            calls.append({"play": p["play_id"], "class": "agreed in time", "t_agree": 0.0, "slack": [],
                          "end": p["end_reason"], "xg": round(v, 4), "kept": kept, "regret": 0.0,
                          "same_as_central": True})
    out["calls"] = calls
    return out


def run(a) -> None:
    from soccersim.decentral.moments import recorded_games

    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / f"{a.team}{a.tag}.jsonl"
    done = set()
    if path.exists():
        for line in path.read_text().splitlines():
            r = json.loads(line)
            done.add((r["cell"], r["game_id"]))
    games = recorded_games(a.games, SEED)
    ks = [int(x) for x in a.k.split(",")] if a.k else list(K_GRID)
    fs = [float(x) for x in a.f.split(",")] if a.f else list(F_GRID)
    extra = json.loads(a.extra) if a.extra else {}
    cells = [(0, 0.0)] if a.team in ("central", "none") else [(k, f) for f in fs for k in ks if not (k == 0 and f != fs[0])]
    jobs = []
    for k, f in cells:
        cell = f"{k},{f}"
        jobs += [(a.team, k, f, g, extra, cell) for g in games if (cell, g["game_id"]) not in done]
    print(f"{a.team}{a.tag}: {len(jobs)} games to play ({len(cells)} cells)", flush=True)
    t0 = time.time()
    with mp.get_context("fork").Pool(a.workers) as pool, path.open("a") as fh:
        for i, r in enumerate(pool.imap_unordered(_game, jobs, chunksize=1)):
            fh.write(json.dumps(r) + "\n")
            fh.flush()
            if i % 50 == 0:
                print(f"  {i}/{len(jobs)} {time.time() - t0:.0f}s", flush=True)
    print(f"{a.team}{a.tag} done", flush=True)


def _load(name: str) -> list[dict]:
    p = DATA / f"{name}.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def _cells(rows: list[dict]) -> dict:
    from soccersim.decentral.metrics import CLASSES

    by: dict[str, list[dict]] = {}
    for r in rows:
        by.setdefault(r["cell"], []).append(r)
    out = {}
    for cell, rs in by.items():
        calls = [c for r in rs for c in r["calls"]]
        n = len(calls)
        xg_g = np.array([r["xg"] for r in rs])
        gd = np.array([r["gd"] for r in rs])
        vx = np.array([c["xg"] for c in calls]) if calls else np.zeros(1)
        vk = np.array([c["kept"] for c in calls], float) if calls else np.zeros(1)
        ta = [c["t_agree"] for c in calls if c["t_agree"] is not None]
        sl = [s for c in calls for s in c["slack"]]
        reg = [c["regret"] for c in calls if c["regret"] is not None]
        same = [c["same_as_central"] for c in calls if c["same_as_central"] is not None]
        rec = {"games": len(rs), "calls": n, "calls_per_game": n / max(len(rs), 1),
               **{c: (sum(x["class"] == c for x in calls) / n if n else 0.0) for c in CLASSES},
               "t_agree_median": float(np.median(ta)) if ta else None,
               "slack_p10": float(np.quantile(sl, 0.1)) if sl else None,
               "slack_median": float(np.median(sl)) if sl else None,
               "call_xg": float(vx.mean()), "call_xg_se": float(vx.std(ddof=1) / np.sqrt(len(vx))) if len(vx) > 1 else 0,
               "call_kept": float(vk.mean()), "call_kept_se": float(vk.std(ddof=1) / np.sqrt(len(vk))) if len(vk) > 1 else 0,
               "game_xg": float(xg_g.mean()), "game_xg_se": float(xg_g.std(ddof=1) / np.sqrt(len(xg_g))) if len(xg_g) > 1 else 0,
               "gd": float(gd.mean()), "gd_se": float(gd.std(ddof=1) / np.sqrt(len(gd))) if len(gd) > 1 else 0,
               "regret": float(np.mean(reg)) if reg else None,
               "same_as_central": float(np.mean(same)) if same else None,
               "messages_per_game": float(np.mean([r.get("messages", 0) for r in rs]))}
        traces = [r["trace"] for r in rs if "trace" in r]
        if traces:
            rec["trace"] = {k: float(np.mean([t[k] for t in traces])) for k in traces[0]}
        out[cell] = rec
    return out


def frontier(cells: dict) -> dict:
    ks = sorted({int(c.split(",")[0]) for c in cells})
    fs = sorted({float(c.split(",")[1]) for c in cells if not c.startswith("0,")})
    ref = cells.get(f"{max(ks)},{min(fs)}") if fs else None
    out = {}
    for f in fs:
        conv = None
        val = None
        for k in ks:
            c = cells.get(f"{k},{f}") or (cells.get(f"0,{fs[0]}") if k == 0 else None)
            if c is None:
                continue
            if conv is None and c["agreed in time"] >= CONVERGE:
                conv = k
            if val is None and ref is not None:
                okx = c["call_xg"] >= ref["call_xg"] - 0.10 * abs(ref["call_xg"]) - c["call_xg_se"]
                okk = c["call_kept"] >= ref["call_kept"] * 0.90
                if okx and okk:
                    val = k
        out[str(f)] = {"converge_k": conv, "value_k": val}
    return out


def _heat(cells: dict, key: str, title: str, path: Path, fmt: str = "{:.0%}") -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ks = sorted({int(c.split(",")[0]) for c in cells})
    fs = sorted({float(c.split(",")[1]) for c in cells if not c.startswith("0,")})
    if not fs:
        return
    M = np.full((len(ks), len(fs)), np.nan)
    for i, k in enumerate(ks):
        for j, f in enumerate(fs):
            c = cells.get(f"{k},{f}") or (cells.get(f"0,{fs[0]}") if k == 0 else None)
            if c is not None and c.get(key) is not None:
                M[i, j] = c[key]
    fig, ax = plt.subplots(figsize=(1.0 + 0.8 * len(fs), 0.8 + 0.45 * len(ks)))
    im = ax.imshow(M, origin="lower", aspect="auto", cmap="viridis")
    ax.set_xticks(range(len(fs)), [str(f) for f in fs])
    ax.set_yticks(range(len(ks)), [str(k) for k in ks])
    ax.set_xlabel("f: seconds between relays")
    ax.set_ylabel("k: teammates told")
    for i in range(len(ks)):
        for j in range(len(fs)):
            if np.isfinite(M[i, j]):
                ax.text(j, i, fmt.format(M[i, j]), ha="center", va="center", fontsize=7, color="w")
    ax.set_title(title, fontsize=9)
    fig.colorbar(im, ax=ax)
    fig.tight_layout()
    fig.savefig(path, dpi=90)
    plt.close(fig)


def report(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "figures").mkdir(exist_ok=True)
    allres: dict = {}
    lines = ["# Steps 3 and 5: the k-f frontier\n",
             "`python scripts/dpr_frontier.py`. Whole recorded games (120 s, against the seven styles; the same "
             "games and seeds in every cell). A call agrees in time when every role's player was aware of it by "
             "the role's deadline D (step 1). Per-call value: xG difference from the call to the end of the "
             "possession (or 20 s) and P(possession kept). ± one standard error.\n"]
    central = _cells(_load("central")).get("0,0.0")
    if central:
        allres["central"] = central
        lines.append(f"**Central system** ({central['games']} games, {central['calls']} calls): per-call xG "
                     f"{central['call_xg']:+.4f} ± {central['call_xg_se']:.4f}, P(kept) {central['call_kept']:.3f}; "
                     f"per game xG difference {central['game_xg']:+.3f} ± {central['game_xg_se']:.3f}, goal "
                     f"difference {central['gd']:+.2f} ± {central['gd_se']:.2f}.\n")
    for name in sorted(p.stem for p in DATA.glob("*.jsonl")):
        if name == "central":
            continue
        cells = _cells(_load(name))
        fr = frontier(cells)
        allres[name] = {"cells": cells, "frontier": fr}
        lines += [f"## {name}\n", "| f (s) | Smallest k: 90% of calls agree in time | Smallest k: per-call value within "
                  "10% of an instant relay |", "|---|---|---|"]
        lines += [f"| {f} | {v['converge_k'] if v['converge_k'] is not None else 'none in grid'} | "
                  f"{v['value_k'] if v['value_k'] is not None else 'none in grid'} |" for f, v in fr.items()]
        lines += ["", "| k, f | Games | Calls/game | Agreed in time | Too late | Role never filled | Median time to "
                  "agreement (s) | Slack, 10th pct (s) | Per-call xG | P(kept) | Game xG diff | Goal diff | Regret | "
                  "Same play as central | Messages/game |", "|---" * 15 + "|"]
        for cell in sorted(cells, key=lambda c: (float(c.split(",")[1]), int(c.split(",")[0]))):
            c = cells[cell]
            fmt = lambda v, s="{:.2f}": "—" if v is None else s.format(v)  # noqa: E731
            lines.append(f"| {cell} | {c['games']} | {c['calls_per_game']:.1f} | {c['agreed in time']:.0%} | "
                         f"{c['agreed too late']:.0%} | {c['role never filled']:.0%} | {fmt(c['t_agree_median'])} | "
                         f"{fmt(c['slack_p10'])} | {c['call_xg']:+.4f} ± {c['call_xg_se']:.4f} | {c['call_kept']:.3f} | "
                         f"{c['game_xg']:+.3f} ± {c['game_xg_se']:.3f} | {c['gd']:+.2f} ± {c['gd_se']:.2f} | "
                         f"{fmt(c['regret'], '{:.4f}')} | {fmt(c['same_as_central'], '{:.0%}')} | "
                         f"{c['messages_per_game']:.0f} |")
        if any("trace" in c for c in cells.values()):
            keys = next(c["trace"] for c in cells.values() if "trace" in c).keys()
            lines += ["", "Team-level classes (share of rescores):\n", "| k, f | " + " | ".join(keys) + " |",
                      "|---" * (len(keys) + 1) + "|"]
            for cell, c in sorted(cells.items()):
                if "trace" in c:
                    lines.append(f"| {cell} | " + " | ".join(f"{c['trace'][k]:.0%}" for k in keys) + " |")
        lines.append("")
        _heat(cells, "agreed in time", f"{name}: share of calls agreed in time", OUT / "figures" / f"{name}_agreed.png")
        _heat(cells, "call_kept", f"{name}: P(kept) per call", OUT / "figures" / f"{name}_kept.png", "{:.2f}")
    (OUT / "frontier.json").write_text(json.dumps(allres, indent=1))
    (OUT / "README.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:40]))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["run", "report"])
    ap.add_argument("--team", default="caller-a")
    ap.add_argument("--tag", default="")
    ap.add_argument("--games", type=int, default=40)
    ap.add_argument("--k", default="")
    ap.add_argument("--f", default="")
    ap.add_argument("--extra", default="")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    {"run": run, "report": report}[a.cmd](a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
