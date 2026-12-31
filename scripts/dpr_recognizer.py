"""Decentralized play recognition study, step 4: full tracking and the offline recognizer.

    python scripts/dpr_recognizer.py record --train-games 600 --test-games 120
    python scripts/dpr_recognizer.py train
    python scripts/dpr_recognizer.py report

``record`` plays recorded games of the central team with full 10 Hz tracking (some plays start
partly staffed; soccersim/decentral/recognizer.py) into data/decentral/tracking/ (resumable).
``train`` fits two recognizers on the training games' windows as our players perceive them (the
baseline degraded view): one on exact play names, one on value-aware soft targets; saved to
models_decentral/recognizer_{exact,soft}.pt. ``report`` measures, on the test games, accuracy and
confidence at 0.2, 0.5, 1, 2 and 3 s after a play starts (degraded and perfect view), accuracy
"within the group" (naming a play the soft target counts as about as good), and the plays most
often confused, in reports/decentral/recognizer/.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import pickle
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TRACK = ROOT / "data" / "decentral" / "tracking"
MODELS = ROOT / "models_decentral"
OUT = ROOT / "reports" / "decentral" / "recognizer"
TRAIN_SEED, TEST_SEED = 4401, 4402


def _rec(spec):
    from soccersim.decentral.recognizer import record_game

    path = TRACK / f"{spec['split']}_{spec['game_id']}.pkl"
    if path.exists():
        return
    g = record_game(spec)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(pickle.dumps(g))
    tmp.rename(path)


def record(a) -> None:
    from soccersim.decentral.moments import recorded_games

    TRACK.mkdir(parents=True, exist_ok=True)
    specs = [{**g, "split": "train"} for g in recorded_games(a.train_games, TRAIN_SEED)] + \
            [{**g, "split": "test"} for g in recorded_games(a.test_games, TEST_SEED)]
    t0 = time.time()
    with mp.get_context("fork").Pool(a.workers) as pool:
        for i, _ in enumerate(pool.imap_unordered(_rec, specs)):
            if i % 100 == 0:
                print(f"{i}/{len(specs)} games, {time.time() - t0:.0f}s", flush=True)
    print("record done", flush=True)


def _load(split: str, n: int | None = None) -> list[dict]:
    files = sorted(TRACK.glob(f"{split}_*.pkl"))[:n]
    return [pickle.loads(f.read_bytes()) for f in files]


def play_index() -> dict[str, int]:
    from soccersim.schema import load_library

    return {p: i for i, p in enumerate(sorted(load_library()))}


def _windows_job(args):
    split, files, seed, perfect = args
    from soccersim.config import load_config
    from soccersim.decentral.recognizer import windows

    games = [pickle.loads(Path(f).read_bytes()) for f in files]
    return windows(games, play_index(), np.random.default_rng(seed), load_config("decentral")["perception"],
                   perfect=perfect)


def dataset(split: str, workers: int, perfect: bool = False, n: int | None = None):
    files = [str(f) for f in sorted(TRACK.glob(f"{split}_*.pkl"))[:n]]
    chunks = [files[i::workers * 4] for i in range(workers * 4)]
    with mp.get_context("fork").Pool(workers) as pool:
        parts = pool.map(_windows_job, [(split, c, 1000 + i + (500 if perfect else 0), perfect)
                                        for i, c in enumerate(chunks) if c])
    return tuple(np.concatenate([p[k] for p in parts]) for k in range(4))


def train(a) -> None:
    import torch

    from soccersim.decentral.recognizer import N_FEAT, build_model

    torch.set_num_threads(a.threads)
    torch.manual_seed(0)
    pi = play_index()
    X, Y, S, _ = dataset("train", a.workers)
    print(f"train windows {len(X)}", flush=True)
    n_val = len(X) // 10
    perm = np.random.default_rng(0).permutation(len(X))
    va, tr = perm[:n_val], perm[n_val:]
    MODELS.mkdir(exist_ok=True)
    for target in ("exact", "soft"):
        final = MODELS / f"recognizer_{target}.pt"
        if final.exists():
            continue
        net = build_model(N_FEAT, len(pi) + 1)
        opt = torch.optim.Adam(net.parameters(), lr=1e-3)
        best = (1e9, None)
        ckpt = MODELS / f"recognizer_{target}.ckpt"
        start = 0
        if ckpt.exists():  # resume after a restart
            ck = torch.load(ckpt, weights_only=False)
            net.load_state_dict(ck["net"])
            opt.load_state_dict(ck["opt"])
            best, start = ck["best"], ck["epoch"] + 1
        for ep in range(start, a.epochs):
            net.train()
            rng = np.random.default_rng(ep)
            order = rng.permutation(tr)
            t0 = time.time()
            for i in range(0, len(order), a.batch):
                b = order[i:i + a.batch]
                x = torch.from_numpy(X[b].astype(np.float32))
                logits = net(x)
                if target == "exact":
                    loss = torch.nn.functional.cross_entropy(logits, torch.from_numpy(Y[b]).long())
                else:
                    loss = -(torch.from_numpy(S[b]) * torch.log_softmax(logits, -1)).sum(-1).mean()
                opt.zero_grad()
                loss.backward()
                opt.step()
            net.eval()
            with torch.no_grad():
                vl, acc = 0.0, 0.0
                for i in range(0, len(va), 1024):
                    b = va[i:i + 1024]
                    lg = net(torch.from_numpy(X[b].astype(np.float32)))
                    vl += float(torch.nn.functional.cross_entropy(lg, torch.from_numpy(Y[b]).long(),
                                                                  reduction="sum"))
                    acc += float((lg.argmax(-1).numpy() == Y[b]).sum())
            vl /= len(va)
            print(f"{target} epoch {ep}: val loss {vl:.3f}, val acc {acc / len(va):.3f}, {time.time() - t0:.0f}s",
                  flush=True)
            if vl < best[0]:
                best = (vl, {k: v.clone() for k, v in net.state_dict().items()})
            torch.save({"net": net.state_dict(), "opt": opt.state_dict(), "best": best, "epoch": ep}, ckpt)
        torch.save({"state": best[1], "plays": sorted(pi, key=pi.get), "n_feat": N_FEAT,
                    "meta": {"target": target, "val_loss": best[0], "windows": len(tr)}},
                   MODELS / f"recognizer_{target}.pt")
    print("train done", flush=True)


def report(a) -> None:
    import torch

    from soccersim.decentral.recognizer import OFFSETS, RecognizerModel

    torch.set_num_threads(a.threads)
    pi = play_index()
    names = sorted(pi, key=pi.get) + ["none"]
    res: dict = {}
    lines = ["# Step 4: the offline recognizer\n",
             "`python scripts/dpr_recognizer.py`. Trained on windows (the last 2 s, as one of our players "
             "perceives it) from recorded central games with full 10 Hz tracking, about half of whose plays start "
             "partly staffed; tested on separate games. Accuracy: the top belief names the running play; "
             "within group: it names a play the soft target counts as about as good (within 10% of the called "
             "play's central score). Confidence: the top belief's probability.\n"]
    for view in ("degraded", "perfect"):
        X, Y, S, OFF = dataset("test", a.workers, perfect=(view == "perfect"))
        for target in ("exact", "soft"):
            m = RecognizerModel(MODELS / f"recognizer_{target}.pt")
            P = np.concatenate([m.beliefs(X[i:i + 1024].astype(np.float32)) for i in range(0, len(X), 1024)])
            top = P.argmax(1)
            rows = {}
            for o in list(OFFSETS) + [-1.0]:
                sel = OFF == o
                if not sel.any():
                    continue
                acc = float(np.mean(top[sel] == Y[sel]))
                grp = float(np.mean(S[sel][np.arange(sel.sum()), top[sel]] > 0))
                conf = float(np.mean(P[sel].max(1)))
                rows[str(o)] = {"n": int(sel.sum()), "acc": acc, "group": grp, "conf": conf}
            res[f"{view}/{target}"] = rows
            if view == "degraded" and target == "soft":
                # Catch-on time per play (used by the sensing team's rules 2 and 4): the first offset at
                # which the mean belief in the running play reaches the confidence threshold.
                from soccersim.config import load_config

                conf_t = load_config("decentral")["consensus"]["confidence"]
                catch = {}
                for y in np.unique(Y[OFF >= 0]):
                    if y >= len(pi):
                        continue
                    t_c = None
                    for o in OFFSETS:
                        sel = (OFF == o) & (Y == y)
                        if sel.sum() >= 3 and float(P[sel, y].mean()) >= conf_t:
                            t_c = o
                            break
                    catch[names[y]] = t_c if t_c is not None else 4.0
                res["catch_on_s"] = catch
            if view == "degraded" and target == "exact":
                sel = OFF >= 0
                conf_pairs: dict = {}
                for y, t in zip(Y[sel], top[sel]):
                    if y != t:
                        k = (names[y], names[t])
                        conf_pairs[k] = conf_pairs.get(k, 0) + 1
                res["confused"] = sorted(([a_, b_, c] for (a_, b_), c in conf_pairs.items()), key=lambda r: -r[2])[:20]
                res["per_play_acc_1s"] = {
                    names[y]: float(np.mean(top[(OFF == 1.0) & (Y == y)] == y))
                    for y in np.unique(Y[OFF == 1.0])}
    lines += ["| View | Target | " + " | ".join(f"{o} s" for o in OFFSETS) + " | Random times |",
              "|---|---|" + "---|" * (len(OFFSETS) + 1)]
    for key, rows in res.items():
        if "/" not in key or not isinstance(rows, dict) or key == "catch_on_s":
            continue
        view, target = key.split("/")
        cells = [f"{rows[str(o)]['acc']:.0%} / {rows[str(o)]['group']:.0%} / {rows[str(o)]['conf']:.2f}"
                 if str(o) in rows else "—" for o in list(OFFSETS) + [-1.0]]
        lines.append(f"| {view} | {target} | " + " | ".join(cells) + " |")
    lines += ["", "Cells: accuracy / within group / mean confidence.\n", "## Plays most often confused "
              "(degraded view, exact target, after the start)\n", "| Running play | Taken for | Count |",
              "|---|---|---|"] + [f"| {a_} | {b_} | {c} |" for a_, b_, c in res["confused"]]
    lines += ["", "## Per play: accuracy 1 s after the start (degraded, exact) and catch-on time (degraded, soft: first "
              "offset at which the mean belief in the running play reaches the confidence threshold; 4 = never "
              "within 3 s)\n", "| Play | Accuracy at 1 s | Catch-on (s) |", "|---|---|---|"]
    lines += [f"| {p} | {v:.0%} | {res['catch_on_s'].get(p, '—')} |"
              for p, v in sorted(res["per_play_acc_1s"].items(), key=lambda x: -x[1])]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "recognizer.json").write_text(json.dumps(res, indent=1))
    (OUT / "README.md").write_text("\n".join(lines) + "\n")
    _figure(res)
    print("\n".join(lines[:14]))


def _figure(res: dict) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from soccersim.decentral.recognizer import OFFSETS

    fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
    for key, rows in res.items():
        if "/" not in key:
            continue
        ls = "-" if key.startswith("degraded") else ":"
        ax[0].plot(OFFSETS, [rows[str(o)]["acc"] for o in OFFSETS], ls, marker="o", label=key)
        ax[1].plot(OFFSETS, [rows[str(o)]["conf"] for o in OFFSETS], ls, marker="o", label=key)
    ax[0].set_ylabel("accuracy")
    ax[1].set_ylabel("mean confidence")
    for a_ in ax:
        a_.set_xlabel("seconds after the play starts")
        a_.set_ylim(0, 1)
    ax[0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(OUT / "recognition_curves.png", dpi=90)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["record", "train", "report"])
    ap.add_argument("--train-games", type=int, default=600)
    ap.add_argument("--test-games", type=int, default=120)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--epochs", type=int, default=10)
    ap.add_argument("--batch", type=int, default=256)
    a = ap.parse_args()
    {"record": record, "train": train, "report": report}[a.cmd](a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
