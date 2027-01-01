"""Re-test the repositioning plays alone (the precondition check's last part), e.g. after changing them.

    python scripts/dpr_repositioning.py --games 200 --workers 2   # -> reports/decentral/repositioning/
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
sys.path.insert(0, str(ROOT / "scripts"))
OUT = ROOT / "reports" / "decentral" / "repositioning"


def main() -> int:
    from dpr_preconditions import _repo_game
    from soccersim.decentral.moments import recorded_games

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--games", type=int, default=200)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    with mp.get_context("fork").Pool(a.workers) as pool:
        repo = [m for r in pool.map(_repo_game, recorded_games(a.games, seed=778)) for m in r]
    lines = ["# Repositioning plays (re-test)", "",
             f"`python scripts/dpr_repositioning.py`: {a.games} recorded games (the precondition check's games), up to 4 "
             "moments per play per game where a repositioning play was available; 16 replays each with common seeds. "
             "Repositioning and then carrying on, against the best other play in reach (± one standard error over "
             "moments).", "",
             "| Repositioning play | Moments | xG difference | P(kept) difference | Got in shape | Best play in reach (most often) |",
             "|---|---|---|---|---|---|"]
    for pid in sorted({m["play"] for m in repo}):
        ms = [m for m in repo if m["play"] == pid]
        dx = np.array([m["xg_r"] - m["xg_b"] for m in ms])
        dk = np.array([m["kept_r"] - m["kept_b"] for m in ms])
        se = lambda d: d.std(ddof=1) / np.sqrt(len(d)) if len(d) > 1 else float("nan")  # noqa: E731
        common = max({m["best_in_reach"] for m in ms}, key=lambda b: sum(m["best_in_reach"] == b for m in ms))
        lines.append(f"| {pid} | {len(ms)} | {dx.mean():+.3f} ± {se(dx):.3f} | {dk.mean():+.3f} ± {se(dk):.3f} | "
                     f"{np.mean([m['setup_ran'] for m in ms]):.0%} | {common} |")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "README.md").write_text("\n".join(lines) + "\n")
    (OUT / "moments.json").write_text(json.dumps(repo, indent=1))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
