"""Step 7 extensions of the recognizer (decentralized play recognition study).

Three recognizers with the step 4 architecture, each trained on the step 4 tracking games
(data/decentral/tracking/; degraded view, soft targets) and tested on its test games:

- ``heldout``: trained only on games against the five training styles; tested per style, so its
  accuracy against the two held-out styles (possession, wing play) shows whether recognition
  carries over to opponents it has never seen (beside the step 4 recognizer, trained on all seven).
- ``opponent``: the windows are seen by an opponent player, so it learns to read our plays from
  the other side. Per play, how readable a play is to teammates against how readable it is to
  opponents shows the trade-off between being recognizable and being predictable.
- ``unseen``: a stand-in for generated plays, which no recognizer trained on the library can name.
  Four library plays are left out of training entirely; instead of the play's name the network
  predicts what the observer needs: whether it has a role in the running play, and where it will be
  2 s later. Tested on the left-out plays against the same network on plays it has seen and against
  a constant-velocity guess.

    python scripts/dpr_recognizer_ext.py train --variant heldout
    python scripts/dpr_recognizer_ext.py report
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
OUT = ROOT / "reports" / "decentral" / "recognizer_extensions"
HELD_OUT = ("possession", "wing_play")
UNSEEN = ("one_two_wall_pass", "switch_of_play", "mid_block_compact", "counterpress_five_seconds")
AHEAD = 20  # ticks: where the observer will be 2 s later


def play_index(exclude=()) -> dict[str, int]:
    from soccersim.schema import load_library

    return {p: i for i, p in enumerate(sorted(set(load_library()) - set(exclude)))}


def _job(args):
    files, seed, variant, split = args
    from soccersim.config import load_config
    from soccersim.decentral.recognizer import N_PER_TEAM, OFFSETS, WINDOW, perceive_window, soft_target

    pcfg = load_config("decentral")["perception"]
    rng = np.random.default_rng(seed)
    full = play_index()
    pi = play_index(UNSEEN if variant == "unseen" else ())
    none = len(pi)
    side = "them" if variant == "opponent" else "us"
    X, Y, S, OFF, STY, ROLE, DXY, CV, SEEN = [], [], [], [], [], [], [], [], []
    for f in files:
        g = pickle.loads(Path(f).read_bytes())
        style = g["spec"]["opponent"]
        if variant == "heldout" and split == "train" and style in HELD_OUT:
            continue
        T = len(g["running"])
        us = g["us"]

        def add(ti, r, o):
            obs = int(rng.integers(N_PER_TEAM))
            X.append(perceive_window(g, ti, obs, rng, pcfg, side=side))
            OFF.append(o)
            STY.append(style)
            p = g["plays"][r] if r >= 0 else None
            pid = p["play"] if p is not None else None
            SEEN.append(pid not in UNSEEN if pid is not None else True)
            if pid is not None and pid in pi:
                Y.append(pi[pid])
                S.append(soft_target(p, pi))
            else:
                Y.append(none if pid is None or variant == "unseen" else full.get(pid, none))
                s = np.zeros(none + 1, np.float32)
                s[none if pid is None or pid not in pi else pi[pid]] = 1.0
                S.append(s)
            a = us * N_PER_TEAM + obs
            bound = p is not None and any(a in ps or str(a) in map(str, ps) for ps in p["binding"].values())
            ROLE.append(float(bound))
            t2 = min(ti + AHEAD, T - 1)
            d = 1.0 if us == 0 else -1.0
            DXY.append(d * (g["pos"][t2, a] - g["pos"][ti, a]))
            CV.append(d * g["vel"][ti, a] * (t2 - ti) * 0.1)

        for k, p in enumerate(g["plays"]):
            if variant == "unseen" and split == "train" and p["play"] in UNSEEN:
                continue
            for o in OFFSETS:
                ti = int(round((p["t0"] + o) / 0.1)) - 1
                if 0 <= ti < T and g["running"][ti] == k:
                    add(ti, k, o)
        for _ in range(30):
            ti = int(rng.integers(WINDOW, T))
            r = int(g["running"][ti])
            if variant == "unseen" and split == "train" and r >= 0 and g["plays"][r]["play"] in UNSEEN:
                continue
            add(ti, r, -1.0)
    if not X:
        return None
    return (np.stack(X), np.array(Y), np.stack(S), np.array(OFF), np.array(STY), np.array(ROLE, np.float32),
            np.array(DXY, np.float32), np.array(CV, np.float32), np.array(SEEN))


def dataset(split: str, variant: str, workers: int):
    files = [str(f) for f in sorted(TRACK.glob(f"{split}_*.pkl"))]
    chunks = [files[i::workers * 4] for i in range(workers * 4)]
    with mp.get_context("fork").Pool(workers) as pool:
        parts = [p for p in pool.map(_job, [(c, 7000 + i + (100 if split == "test" else 0), variant, split)
                                            for i, c in enumerate(chunks) if c]) if p is not None]
    return tuple(np.concatenate([p[k] for p in parts]) for k in range(9))


def build(n_out: int, variant: str):
    import torch

    from soccersim.decentral.recognizer import N_FEAT, build_model

    net = build_model(N_FEAT, n_out + (3 if variant == "unseen" else 0))  # + role logit, dx, dy
    return net, torch


def train(a) -> None:
    import torch

    torch.set_num_threads(a.threads)
    torch.manual_seed(0)
    final = MODELS / f"recognizer_ext_{a.variant}.pt"
    if final.exists():
        print("already trained", flush=True)
        return
    X, Y, S, OFF, STY, ROLE, DXY, CV, SEEN = dataset("train", a.variant, a.workers)
    n_out = S.shape[1]
    print(f"{a.variant}: {len(X)} training windows, {n_out} classes", flush=True)
    net, _ = build(n_out, a.variant)
    opt = torch.optim.Adam(net.parameters(), lr=1e-3)
    perm = np.random.default_rng(0).permutation(len(X))
    va, tr = perm[: len(X) // 10], perm[len(X) // 10:]
    best = (1e9, None)

    def loss_of(b):
        x = torch.from_numpy(X[b].astype(np.float32))
        out = net(x)
        lg = out[:, :n_out]
        loss = -(torch.from_numpy(S[b]) * torch.log_softmax(lg, -1)).sum(-1).mean()
        if a.variant == "unseen":
            role = torch.nn.functional.binary_cross_entropy_with_logits(out[:, n_out], torch.from_numpy(ROLE[b]))
            dxy = ((out[:, n_out + 1:] * 10.0 - torch.from_numpy(DXY[b])) ** 2).mean() / 25.0
            loss = loss + role + dxy
        return loss

    for ep in range(a.epochs):
        net.train()
        order = np.random.default_rng(ep).permutation(tr)
        t0 = time.time()
        for i in range(0, len(order), 256):
            loss = loss_of(order[i:i + 256])
            opt.zero_grad()
            loss.backward()
            opt.step()
        net.eval()
        with torch.no_grad():
            vl = float(np.mean([float(loss_of(va[i:i + 1024])) for i in range(0, len(va), 1024)]))
        print(f"{a.variant} epoch {ep}: val loss {vl:.3f}, {time.time() - t0:.0f}s", flush=True)
        if vl < best[0]:
            best = (vl, {k: v.clone() for k, v in net.state_dict().items()})
    MODELS.mkdir(exist_ok=True)
    torch.save({"state": best[1], "n_out": n_out, "variant": a.variant, "val_loss": best[0]}, final)


def _predict(path: Path, variant: str, X: np.ndarray):
    import torch

    ck = torch.load(path, weights_only=False)
    if "n_out" in ck:
        net, _ = build(ck["n_out"], variant)
        net.load_state_dict(ck["state"])
        n_out = ck["n_out"]
    else:  # the step 4 recognizer
        from soccersim.decentral.recognizer import build_model

        net = build_model(ck["n_feat"], len(ck["plays"]) + 1)
        net.load_state_dict(ck["state"])
        n_out = len(ck["plays"]) + 1
    net.eval()
    with torch.no_grad():
        out = np.concatenate([net(torch.from_numpy(X[i:i + 1024].astype(np.float32))).numpy()
                              for i in range(0, len(X), 1024)])
    return out[:, :n_out], out[:, n_out:]


def report(a) -> None:
    import torch

    torch.set_num_threads(a.threads)
    OUT.mkdir(parents=True, exist_ok=True)
    res: dict = {}
    names = sorted(play_index()) + ["none"]
    lines = ["# Step 7: recognizer extensions", "", "`python scripts/dpr_recognizer_ext.py`. Step 4's tracking games "
             "(degraded view); accuracy = the top belief names the running play, from 0.2 to 3 s after it starts.", ""]
    if (MODELS / "recognizer_ext_heldout.pt").exists():
        X, Y, S, OFF, STY, *_ = dataset("test", "heldout", a.workers)
        sel = OFF >= 0
        lines += ["## Held-out styles", "", "| Recognizer | Training styles | Held-out styles (possession, wing play) |",
                  "|---|---|---|"]
        res["heldout"] = {}
        for label, path in (("Step 4 (trained against all 7 styles)", MODELS / "recognizer_soft.pt"),
                            ("Trained against the 5 training styles only", MODELS / "recognizer_ext_heldout.pt")):
            lg, _ = _predict(path, "heldout", X)
            ok = lg.argmax(1) == Y
            ho = np.isin(STY, HELD_OUT)
            tr_acc, ho_acc = float(ok[sel & ~ho].mean()), float(ok[sel & ho].mean())
            n_tr, n_ho = int((sel & ~ho).sum()), int((sel & ho).sum())
            se = lambda p, n: np.sqrt(p * (1 - p) / n)  # noqa: E731
            lines.append(f"| {label} | {tr_acc:.1%} ± {se(tr_acc, n_tr):.1%} | {ho_acc:.1%} ± {se(ho_acc, n_ho):.1%} |")
            res["heldout"][label] = {"training": tr_acc, "held_out": ho_acc, "n": [n_tr, n_ho]}
        lines.append("")
    if (MODELS / "recognizer_ext_opponent.pt").exists():
        Xo, Yo, So, OFFo, *_ = dataset("test", "opponent", a.workers)
        Xu, Yu, Su, OFFu, *_ = dataset("test", "heldout", a.workers)  # teammates' view, all styles
        lg_o, _ = _predict(MODELS / "recognizer_ext_opponent.pt", "opponent", Xo)
        lg_u, _ = _predict(MODELS / "recognizer_soft.pt", "heldout", Xu)
        so, su = OFFo >= 0, OFFu >= 0
        ok_o, ok_u = lg_o.argmax(1) == Yo, lg_u.argmax(1) == Yu
        lines += ["## Opponents reading our plays", "",
                  "Accuracy after the start, teammates (step 4 recognizer, a teammate's view) against opponents (the "
                  "same architecture trained on an opponent's view of our plays).", "",
                  "| Seconds after the start | Teammates | Opponents |", "|---|---|---|"]
        from soccersim.decentral.recognizer import OFFSETS

        for o in OFFSETS:
            lines.append(f"| {o} | {ok_u[OFFu == o].mean():.0%} | {ok_o[OFFo == o].mean():.0%} |")
        per = []
        for y in sorted(set(Yu[su]) & set(Yo[so])):
            if y >= len(names) - 1:
                continue
            mu, mo = (Yu == y) & su, (Yo == y) & so
            if mu.sum() >= 10 and mo.sum() >= 10:
                per.append((names[y], float(ok_u[mu].mean()), float(ok_o[mo].mean()), int(mu.sum())))
        r = float(np.corrcoef([p[1] for p in per], [p[2] for p in per])[0, 1]) if len(per) > 2 else float("nan")
        lines += ["", f"Per play (at least 10 windows each): correlation between readability to teammates and to "
                  f"opponents **{r:.2f}** over {len(per)} plays.", "",
                  "| Play | Teammates | Opponents | Windows |", "|---|---|---|---|"]
        lines += [f"| {p} | {u:.0%} | {o_:.0%} | {n} |" for p, u, o_, n in sorted(per, key=lambda x: -x[1])]
        lines.append("")
        res["opponent"] = {"teammates": float(ok_u[su].mean()), "opponents": float(ok_o[so].mean()),
                           "per_play": per, "correlation": r}
    if (MODELS / "recognizer_ext_unseen.pt").exists():
        X, Y, S, OFF, STY, ROLE, DXY, CV, SEEN = dataset("test", "unseen", a.workers)
        _, extra = _predict(MODELS / "recognizer_ext_unseen.pt", "unseen", X)
        p_role = 1 / (1 + np.exp(-extra[:, 0]))
        pred = extra[:, 1:] * 10.0
        on = OFF >= 0
        lines += ["## Plays never seen (stand-in for generated plays)", "",
                  f"Left out of training: {', '.join(UNSEEN)}. The network predicts, for the observer, whether it has a "
                  "role in the running play and where it will be 2 s later.", "",
                  "| Windows after a play starts | Role: accuracy | Role: base rate | Position error in 2 s (m) | "
                  "Constant-velocity guess (m) | Standing still (m) |", "|---|---|---|---|---|---|"]
        res["unseen"] = {}
        for label, m in (("plays seen in training", on & SEEN), ("plays never seen", on & ~SEEN)):
            acc = float(((p_role[m] > 0.5) == (ROLE[m] > 0.5)).mean())
            base = float(max(ROLE[m].mean(), 1 - ROLE[m].mean()))
            err = float(np.linalg.norm(pred[m] - DXY[m], axis=1).mean())
            cv = float(np.linalg.norm(CV[m] - DXY[m], axis=1).mean())
            still = float(np.linalg.norm(DXY[m], axis=1).mean())
            lines.append(f"| {label} ({int(m.sum())}) | {acc:.0%} | {base:.0%} | {err:.2f} | {cv:.2f} | {still:.2f} |")
            res["unseen"][label] = {"role_acc": acc, "base": base, "err": err, "cv": cv, "still": still, "n": int(m.sum())}
        lines.append("")
    (OUT / "README.md").write_text("\n".join(lines) + "\n")
    (OUT / "extensions.json").write_text(json.dumps(res, indent=1))
    print("\n".join(lines))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["train", "report"])
    ap.add_argument("--variant", choices=["heldout", "opponent", "unseen"])
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--epochs", type=int, default=8)
    a = ap.parse_args()
    train(a) if a.cmd == "train" else report(a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
