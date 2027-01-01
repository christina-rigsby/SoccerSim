"""Why does the no-coordination team (instincts only) beat the central system on xG? (study follow-up)

Plays the study's comparison games (the same 70 recorded games as step 6) with the central system
and with the no-coordination team, and breaks each side's xG down: shots, xG per shot, share of
shots blocked, where the shots come from, passes, possession losses and the opponent's shots.

    python scripts/dpr_xg_gap.py run --styles v9      # the styles as in the study (no team behaviour)
    python scripts/dpr_xg_gap.py run --styles v10     # the distinct styles (D-065)
    python scripts/dpr_xg_gap.py report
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
DATA = ROOT / "data" / "decentral" / "xg_gap"
OUT = ROOT / "reports" / "decentral" / "xg_gap"
SEED = 6601  # the study's recorded games (scripts/dpr_frontier.py SEED)


def _game(args):
    team, spec, styles = args
    import torch

    torch.set_num_threads(1)
    if styles == "v9":
        from soccersim.selfplay import policies

        policies.style_behaviour = lambda *a, **k: {}  # styles differ only by play preferences, as in pool v9
    sys.path.insert(0, str(ROOT / "scripts"))
    from dpr_frontier import make_team
    from soccersim.decentral.moments import play_game
    from soccersim.selfplay.rewards import shot_credit_xg

    pol = make_team(team, 0, 1.0, spec["seed"] + 17, {})
    _, res = play_game(spec, us_policy=pol)
    us = spec["our_side"]
    out = {"team": team, "styles": styles, "game_id": spec["game_id"], "opponent": spec.get("opponent")}
    for side, key in ((us, "us"), (1 - us, "them")):
        ev = [e for e in res.events if e["team"] == side]
        shots = [e for e in ev if e["type"] == "shot_taken"]
        fp = [((e.get("data") or {}).get("frame_pos") or [np.nan, np.nan]) for e in shots]
        out[key] = {
            "shots": len(shots),
            "xg": round(sum(shot_credit_xg(e) for e in shots), 4),
            "xg_raw": round(sum(float((e.get("data") or {}).get("xg") or 0) for e in shots), 4),
            "blocked": sum((e.get("data") or {}).get("outcome") == "blocked" for e in shots),
            "dist": [round(float(np.hypot(52.5 - p[0], p[1])), 1) for p in fp],
            "goals": int(res.score[side]),
            "passes": sum(e["type"] == "pass_completed" for e in ev),
            "lost": sum(e["type"] == "possession_lost" for e in ev),
            "intercepted": sum(e["type"] == "pass_intercepted" for e in ev),
        }
    return out


def run(a) -> None:
    from soccersim.decentral.moments import recorded_games

    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / f"{a.styles}.jsonl"
    done = set()
    if path.exists():
        done = {(r["team"], r["game_id"]) for r in map(json.loads, path.read_text().splitlines())}
    games = recorded_games(a.games, SEED)
    jobs = [(t, g, a.styles) for t in ("central", "none") for g in games if (t, g["game_id"]) not in done]
    print(f"{a.styles}: {len(jobs)} games", flush=True)
    with mp.get_context("fork").Pool(a.workers) as pool, path.open("a") as fh:
        for r in pool.imap_unordered(_game, jobs, chunksize=1):
            fh.write(json.dumps(r) + "\n")
            fh.flush()


def _paired(rows: list[dict], f) -> tuple[float, float, float, float]:
    by = {}
    for r in rows:
        by.setdefault(r["game_id"], {})[r["team"]] = r
    pairs = [(f(v["central"]), f(v["none"])) for v in by.values() if len(v) == 2]
    c, n = np.array(pairs, float).T
    d = n - c
    return float(np.nanmean(c)), float(np.nanmean(n)), float(np.nanmean(d)), float(np.nanstd(d) / np.sqrt(len(d)))


MEASURES = [
    ("our xG (blocked shots count 0)", lambda r: r["us"]["xg"]),
    ("our shots", lambda r: r["us"]["shots"]),
    ("our xG per shot", lambda r: r["us"]["xg"] / r["us"]["shots"] if r["us"]["shots"] else np.nan),
    ("our shots blocked", lambda r: r["us"]["blocked"]),
    ("our mean shot distance (m)", lambda r: np.mean(r["us"]["dist"]) if r["us"]["dist"] else np.nan),
    ("our goals", lambda r: r["us"]["goals"]),
    ("our passes completed", lambda r: r["us"]["passes"]),
    ("our possession losses", lambda r: r["us"]["lost"]),
    ("their xG", lambda r: r["them"]["xg"]),
    ("their shots", lambda r: r["them"]["shots"]),
    ("their goals", lambda r: r["them"]["goals"]),
    ("net xG", lambda r: r["us"]["xg"] - r["them"]["xg"]),
]


def report(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    lines = ["# Why instincts alone beat the central system on xG", "",
             "The study's 70 comparison games, played by the central system and by the no-coordination",
             "team (every player on instincts, no plays). Paired means per game; difference = "
             "no coordination − central, ± one standard error.", ""]
    summary = {}
    for styles in ("v9", "v10"):
        path = DATA / f"{styles}.jsonl"
        if not path.exists():
            continue
        rows = [json.loads(x) for x in path.read_text().splitlines()]
        label = {"v9": "Styles as in the study (pool v9: play preferences only)",
                 "v10": "Distinct styles (pool v10: also how they defend, D-065)"}[styles]
        lines += [f"## {label}", "", "| per game | central | no coordination | difference |", "|---|---|---|---|"]
        summary[styles] = {}
        for name, f in MEASURES:
            c, n, d, se = _paired(rows, f)
            summary[styles][name] = {"central": c, "none": n, "diff": d, "se": se}
            lines.append(f"| {name} | {c:.3f} | {n:.3f} | {d:+.3f} ± {se:.3f} |")
        lines.append("")
    (OUT / "README.md").write_text("\n".join(lines) + "\n")
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))
    print("\n".join(lines))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--styles", choices=["v9", "v10"], required=True)
    r.add_argument("--games", type=int, default=70)
    r.add_argument("--workers", type=int, default=2)
    sub.add_parser("report")
    a = ap.parse_args()
    run(a) if a.cmd == "run" else report(a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
