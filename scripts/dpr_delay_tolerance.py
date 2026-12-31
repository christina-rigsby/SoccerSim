"""Decentralized play recognition study, step 1: delay tolerance and deadlines D.

    python scripts/dpr_delay_tolerance.py collect --moments 20 --role-replays 16 --task-replays 8
    python scripts/dpr_delay_tolerance.py report

``collect`` plays recorded games (central library team v the seven styles, 120 s continuous) and,
at play-call moments, replays each moment with each role's players unaware of the play for each
delay, and each task held back for each delay (soccersim/decentral/delay.py). It stops once every
play has ``--moments`` moments, or after ``--max-games``. Resumable: moments are appended to
data/decentral/delay_moments.jsonl and finished games are skipped.

``report`` writes reports/decentral/delay_tolerance/: D.json (deadlines, curves and ratios per
play, role and task), README.md and one figure per play.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DATA = ROOT / "data" / "decentral" / "delay_moments.jsonl"
DONE = ROOT / "data" / "decentral" / "delay_games_done.txt"
PARTS = ROOT / "data" / "decentral" / "delay_parts"   # one file per moment, written as soon as it is done


def _key(gid: str, t: float, pid: str) -> str:
    return f"{gid}_{t:.1f}_{pid}"


def load_moments() -> list[dict]:
    """All finished moments: the per-moment files (and any from the older single file)."""
    ms, seen = [], set()
    for f in sorted(PARTS.glob("*.json")) if PARTS.exists() else []:
        m = json.loads(f.read_text())
        ms.append(m)
        seen.add(_key(m["game_id"], m["t"], m["play"]))
    if DATA.exists():
        for line in DATA.read_text().splitlines():
            m = json.loads(line)
            if _key(m["game_id"], m["t"], m["play"]) not in seen:
                ms.append(m)
    return ms
OUT = ROOT / "reports" / "decentral" / "delay_tolerance"


def _game(args):
    spec, need, task_need, per_game, n_role, n_task = args
    from soccersim.decentral.delay import run_moment
    from soccersim.decentral.moments import play_game

    got: dict[str, int] = {}
    out = []

    def cb(env, team, inst, rec):
        pid = inst.play.id
        if got.get(pid, 0) >= min(per_game, need.get(pid, 0)):
            return
        k = got.get(pid, 0)
        got[pid] = k + 1
        path = PARTS / (_key(spec["game_id"], env.state.t, pid) + ".json")
        if path.exists():  # done before a restart
            out.append(json.loads(path.read_text()))
            return
        m = run_moment(env, team, inst, rec, (spec["seed"] * 31 + len(out)) & 0x7FFFFFFF, n_role, n_task,
                       tasks=k < task_need.get(pid, 0))
        m["game_id"] = spec["game_id"]
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(m))
        tmp.rename(path)
        out.append(m)

    play_game(spec, cb)
    return spec["game_id"], out


def collect(a) -> None:
    from soccersim.decentral.moments import recorded_games
    from soccersim.schema import load_library

    lib = load_library()
    DATA.parent.mkdir(parents=True, exist_ok=True)
    PARTS.mkdir(parents=True, exist_ok=True)
    for m in load_moments():  # move the older single file's moments into per-moment files
        path = PARTS / (_key(m["game_id"], m["t"], m["play"]) + ".json")
        if not path.exists():
            path.write_text(json.dumps(m))

    def recount():
        c, tc = {p: 0 for p in lib}, {p: 0 for p in lib}
        for m in load_moments():
            c[m["play"]] += 1
            tc[m["play"]] += bool(m["task"])
        return c, tc

    counts, tcounts = recount()
    done = set(DONE.read_text().split()) if DONE.exists() else set()
    games = [g for g in recorded_games(a.max_games) if g["game_id"] not in done]
    t0 = time.time()
    # Keep every worker busy: start a new game as soon as one finishes. Each game is given what is
    # still needed of each play (at most per_game) minus what games in progress already hold.
    with mp.get_context("fork").Pool(a.workers) as pool, open(DONE, "a") as dfh:
        inflight: dict = {}
        i = 0
        while i < len(games) or inflight:
            while i < len(games) and len(inflight) < a.workers:
                held = {p: sum(q[0].get(p, 0) for q in inflight.values()) for p in counts}
                theld = {p: sum(q[1].get(p, 0) for q in inflight.values()) for p in counts}
                need = {p: max(0, min(a.per_game, a.moments - counts[p] - held[p])) for p in counts}
                if not any(need.values()) and not inflight:
                    i = len(games)
                    break
                if not any(need.values()):
                    break
                tneed = {p: max(0, min(a.per_game, a.task_moments - tcounts[p] - theld[p])) for p in counts}
                g = games[i]
                i += 1
                job = (g, need, tneed, a.per_game, a.role_replays, a.task_replays)
                inflight[pool.apply_async(_game, (job,))] = (need, tneed)
            if not inflight:
                break
            time.sleep(1.0)
            for r in [r for r in inflight if r.ready()]:
                gid, _ms = r.get()
                del inflight[r]
                dfh.write(gid + "\n")
                dfh.flush()
                counts, tcounts = recount()
                short = {p: c for p, c in counts.items() if c < a.moments}
                print(f"{i} games, {sum(counts.values())} moments, {time.time() - t0:.0f}s; "
                      f"{len(short)} plays short: {dict(sorted(short.items(), key=lambda x: x[1])[:6])}", flush=True)
    print("collect done", flush=True)


def report(a) -> None:
    import numpy as np

    from soccersim.decentral.delay import DELAYS, summarise

    ms = load_moments()
    by: dict[str, list] = {}
    for m in ms:
        by.setdefault(m["play"], []).append(m)
    ms = [m for v in by.values() for m in v[:a.moments]]
    D = summarise(ms, a.task_replays)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "D.json").write_text(json.dumps(D, indent=1))
    figs = OUT / "figures"
    figs.mkdir(exist_ok=True)
    _figures(ms, D, figs)
    lines = ["# Step 1: delay tolerance and deadlines D\n",
             "Decentralized play recognition study, subquestion 1 (`python scripts/dpr_delay_tolerance.py`). "
             f"{len(ms)} play-call moments of the central system in recorded games (library team v the seven "
             "styles). Each moment is replayed with one role's players unaware of the play for "
             f"{', '.join(str(d) for d in DELAYS[1:])} s (they act on their own defaults meanwhile), and with "
             "one task held back by the same delays, everything else unchanged and common random numbers "
             "across delays. Value: xG difference from the call to the end of the possession, and possession "
             "kept (for a defending play: won back) at the end of the possession or the 20 s cut-off.\n",
             f"**Deadline** = the largest delay at which both the mean xG difference and P(kept) stay within "
             f"{int(100 * D['x_tol'])}% of no delay (a measure near zero at no delay is ignored), where a drop counts only if it "
             "is also more than two standard errors of the paired difference (same moment and seeds, over "
             "moments), so noise in small values does not set a deadline; `3.0` means no "
             "loss within the grid. The role deadline is that of its first task (measured by the role-delay "
             "replays). Per-moment deadlines vary: their median and interquartile range are shown, and the "
             "correlation of the per-moment deadline with the role's travel time to its start.\n",
             "| Play | Moments | Role | Deadline (s) | Limited by | Per-moment median (IQR) | Corr. with travel | "
             "P(kept) at 0 / 1.5 / 3 s | xG at 0 / 1.5 / 3 s |", "|---|---|---|---|---|---|---|---|---|"]
    i15, i3 = DELAYS.index(1.5), DELAYS.index(3.0)
    for pid, rec in D["plays"].items():
        for r, x in rec["roles"].items():
            pm = x["per_moment_deadline"]
            lines.append(f"| {pid} | {x['n_moments']} | {r} | {x['deadline_s']} | {x['limited_by']} | "
                         f"{pm['median']} ({pm['q25']}–{pm['q75']}) | {x['travel_corr']} | "
                         f"{x['kept'][0]:.2f} / {x['kept'][i15]:.2f} / {x['kept'][i3]:.2f} | "
                         f"{x['xg'][0]:+.3f} / {x['xg'][i15]:+.3f} / {x['xg'][i3]:+.3f} |")
    lines += ["", "## Task deadlines\n", "| Play | Task (step:actor) | Deadline (s) | Limited by | Moments |",
              "|---|---|---|---|---|"]
    for pid, rec in D["plays"].items():
        for k, x in rec["tasks"].items():
            lines.append(f"| {pid} | {k} | {x['deadline_s']} | {x['limited_by']} | {x['n_moments']} |")
    dl = [x["deadline_s"] for rec in D["plays"].values() for x in rec["roles"].values()]
    lines.insert(4, f"Roles: {len(dl)}; deadline under 0.3 s: {sum(d == 0 for d in dl)}, 0.3–1.5 s: "
                    f"{sum(0 < d <= 1.5 for d in dl)}, 2 s: {sum(d == 2.0 for d in dl)}, no loss within 3 s: "
                    f"{sum(d >= 3.0 for d in dl)}. Median {np.median(dl):.1f} s. Figures: `figures/<play>.png`.\n")
    (OUT / "README.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:12]))


def _figures(ms, D, figs: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    from soccersim.decentral.delay import DELAYS, _curves

    by: dict[str, list] = {}
    for m in ms:
        by.setdefault(m["play"], []).append(m)
    for pid, rec in D["plays"].items():
        roles = list(rec["roles"])
        if not roles:
            continue
        fig, axes = plt.subplots(len(roles), 4, figsize=(15, 2.6 * len(roles)), squeeze=False)
        for i, r in enumerate(roles):
            xs, ks, raw = _curves(by[pid], "role", r)
            ax = axes[i]
            for row in xs:
                ax[0].plot(DELAYS, row, color="0.75", lw=0.6)
            ax[0].plot(DELAYS, rec["roles"][r]["xg"], color="C0", lw=2)
            for row in ks:
                ax[1].plot(DELAYS, row, color="0.75", lw=0.6)
            ax[1].plot(DELAYS, rec["roles"][r]["kept"], color="C1", lw=2)
            for a_ in ax[:2]:
                a_.axvline(rec["roles"][r]["deadline_s"], color="k", ls="--", lw=1)
            ax[0].set_ylabel(f"{r}\nxG diff")
            ax[1].set_ylabel("P(kept)")
            # Surfaces: z = P(value >= y) at each delay.
            ys = np.linspace(-0.2, 0.4, 25)
            z = np.array([[np.mean(np.array(raw[d]) >= y) if raw[d] else np.nan for d in DELAYS] for y in ys])
            ax[2].imshow(z, origin="lower", aspect="auto", extent=[0, len(DELAYS), ys[0], ys[-1]], vmin=0, vmax=1)
            ax[2].set_xticks(np.arange(len(DELAYS)) + 0.5, [str(d) for d in DELAYS], fontsize=7)
            ax[2].set_ylabel("xG ≥ y")
            yk = np.linspace(0, 1, 21)
            zk = np.array([[np.mean(ks[:, j] >= y) for j in range(len(DELAYS))] for y in yk])
            ax[3].imshow(zk, origin="lower", aspect="auto", extent=[0, len(DELAYS), 0, 1], vmin=0, vmax=1)
            ax[3].set_xticks(np.arange(len(DELAYS)) + 0.5, [str(d) for d in DELAYS], fontsize=7)
            ax[3].set_ylabel("P(kept | moment) ≥ y")
        for a_ in axes[-1]:
            a_.set_xlabel("delay (s)")
        axes[0][0].set_title("xG difference: per moment (grey), mean")
        axes[0][1].set_title("P(kept): per moment, mean; deadline --")
        axes[0][2].set_title("surface: share of replays with xG ≥ y")
        axes[0][3].set_title("surface: share of moments with P(kept) ≥ y")
        fig.suptitle(f"{pid} ({rec['n_moments']} moments)")
        fig.tight_layout()
        fig.savefig(figs / f"{pid}.png", dpi=80)
        plt.close(fig)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["collect", "report"])
    ap.add_argument("--moments", type=int, default=20, help="moments per play")
    ap.add_argument("--task-moments", type=int, default=12, help="moments per play with task delays")
    ap.add_argument("--per-game", type=int, default=2, help="moments per play per game at most")
    ap.add_argument("--role-replays", type=int, default=16)
    ap.add_argument("--task-replays", type=int, default=8)
    ap.add_argument("--max-games", type=int, default=1500)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    collect(a) if a.cmd == "collect" else report(a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
