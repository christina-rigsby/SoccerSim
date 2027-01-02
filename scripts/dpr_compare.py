"""Paired comparisons of the study's teams and design choices (step 6 and its follow-ups).

Every row pairs one team's games with a baseline's on the same recorded games (k 3, f 0.5 unless
the name says otherwise). Files are data/decentral/frontier/<name>.jsonl (scripts/dpr_frontier.py).

    python scripts/dpr_compare.py      # writes reports/decentral/comparison/README.md and .json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "decentral" / "frontier"
OUT = ROOT / "reports" / "decentral" / "comparison"
HELD_OUT = ("possession", "wing_play")

SECTIONS = [
    ("Design choices not tested before (styles as in step 6: play preferences only)", [
        ("Caller (b): acknowledgements", "caller-b_dc_acks", "caller-b_cmp"),
        ("Caller (b): k by position (same total links)", "caller-b_dc_kpos", "caller-b_cmp"),
        ("Caller (b): k by urgency (same total links)", "caller-b_dc_kurg", "caller-b_cmp"),
        ("Sensing: k by position", "sensing_dc_kpos", "sensing_cmp"),
        ("Sensing: k by urgency", "sensing_dc_kurg", "sensing_cmp"),
        ("Sensing: weight on committing actions 0.3", "sensing_dc_commit03", "sensing_cmp"),
        ("Sensing: weight on committing actions 0.6", "sensing_dc_commit06", "sensing_cmp"),
    ]),
    ("Step 6 again against the distinct styles (pool v10, D-065)", [
        ("No coordination (instincts only)", "none_cmp_v10", "central_cmp_v10"),
        ("Without sensing (a) perfect-view caller", "caller-a_cmp_v10", "central_cmp_v10"),
        ("Without sensing (b) degraded-view caller", "caller-b_cmp_v10", "central_cmp_v10"),
        ("With sensing", "sensing_cmp_v10", "central_cmp_v10"),
        ("Sensing only (k = 0)", "sensing_cmp_k0_v10", "central_cmp_v10"),
    ]),
    ("Extension: information quality (distinct styles; against the same team at sight 30 m)", [
        ("Caller (b): sight 10 m", "caller-b_iq_sight10", "caller-b_cmp_v10"),
        ("Caller (b): sight 20 m", "caller-b_iq_sight20", "caller-b_cmp_v10"),
        ("Caller (b): sight 50 m", "caller-b_iq_sight50", "caller-b_cmp_v10"),
        ("Caller (b): whole pitch in sight", "caller-b_iq_sight120", "caller-b_cmp_v10"),
        ("Caller (b): no noise", "caller-b_iq_noise0", "caller-b_cmp_v10"),
        ("Caller (b): twice the noise", "caller-b_iq_noise2", "caller-b_cmp_v10"),
        ("Sensing: sight 10 m", "sensing_iq_sight10", "sensing_cmp_v10"),
        ("Sensing: sight 20 m", "sensing_iq_sight20", "sensing_cmp_v10"),
        ("Sensing: sight 50 m", "sensing_iq_sight50", "sensing_cmp_v10"),
        ("Sensing: whole pitch in sight", "sensing_iq_sight120", "sensing_cmp_v10"),
        ("Sensing: no noise", "sensing_iq_noise0", "sensing_cmp_v10"),
        ("Sensing: twice the noise", "sensing_iq_noise2", "sensing_cmp_v10"),
    ]),
]


_OPP: dict[str, str] = {}


def opponent_of(game_id: str) -> str:
    """The recorded game's opponent style (the game records keep only the game id)."""
    if not _OPP:
        sys.path.insert(0, str(ROOT))
        from soccersim.decentral.moments import recorded_games

        _OPP.update({g["game_id"]: g["opponent"] for g in recorded_games(70, 6601)})  # dpr_frontier SEED
    return _OPP.get(game_id, "")


def load(name: str) -> dict[str, dict]:
    path = DATA / f"{name}.jsonl"
    if not path.exists():
        return {}
    rows = {r["game_id"]: r for r in map(json.loads, path.read_text().splitlines())}
    for r in rows.values():
        r["style"] = r.get("style") or opponent_of(r["game_id"])
    return rows


def agreed(r: dict) -> float:
    calls = r.get("calls") or []
    return float(np.mean([c["class"] == "agreed in time" for c in calls])) if calls else np.nan


def paired(a: dict, b: dict, f) -> tuple[float, float, int]:
    ids = sorted(set(a) & set(b))
    d = np.array([f(a[i]) - f(b[i]) for i in ids], float)
    d = d[np.isfinite(d)]
    return (float(d.mean()), float(d.std(ddof=1) / np.sqrt(len(d))), len(d)) if len(d) > 1 else (np.nan, np.nan, 0)


def row(label: str, name: str, base: str) -> tuple[str, dict] | None:
    a, b = load(name), load(base)
    if not a or not b:
        return None
    x, xs, n = paired(a, b, lambda r: r["xg"])
    g, gs, _ = paired(a, b, lambda r: r["gd"])
    ag = float(np.nanmean([agreed(r) for r in a.values()]))
    msg = float(np.mean([r.get("messages", 0) for r in a.values()]))
    held = [agreed(r) for r in a.values() if r.get("style") in HELD_OUT]
    train = [agreed(r) for r in a.values() if r.get("style") not in HELD_OUT]
    out = {"games": n, "xg": x, "xg_se": xs, "gd": g, "gd_se": gs, "agreed": ag, "messages": msg,
           "agreed_held_out": float(np.nanmean(held)) if held else None,
           "agreed_training_styles": float(np.nanmean(train)) if train else None}
    flag = " **" if abs(x) > 2 * xs or abs(g) > 2 * gs else ""
    return (f"| {label}{flag} | {n} | {x:+.3f} ± {xs:.3f} | {g:+.2f} ± {gs:.2f} | {ag:.0%} | {msg:,.0f} |", out)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    lines = ["# Paired comparisons (step 6 follow-ups and step 7)", "",
             "`python scripts/dpr_compare.py`. Each row: the team's games minus the baseline's on the same recorded "
             "games (120 s each), ± one standard error. ** marks a difference of more than two standard errors. "
             "Agreed in time: share of the team's calls whose every role player knew the call by the role's deadline.",
             ""]
    res = {}
    for title, rows in SECTIONS:
        body = [r for r in (row(*x) for x in rows) if r is not None]
        if not body:
            continue
        base = {x[2] for x in rows}
        lines += [f"## {title}", "", f"Baseline: {', '.join(sorted(base))}.", "",
                  "| Team or change | Games | Paired xG | Paired goals | Agreed in time | Messages/game |",
                  "|---|---|---|---|---|---|"] + [b[0] for b in body] + [""]
        res[title] = {x[0]: r[1] for x, r in zip([x for x in rows if row(*x) is not None], body)}
    # Held-out styles: agreement against the two styles no model trained against.
    lines += ["## Extension: held-out styles", "",
              "Share of calls agreed in time, against the training styles and against the two held-out styles "
              "(possession, wing play).", "", "| Team | Training styles | Held-out styles |", "|---|---|---|"]
    for name in ("caller-a_cmp", "caller-b_cmp", "sensing_cmp", "caller-a_cmp_v10", "caller-b_cmp_v10",
                 "sensing_cmp_v10"):
        a = load(name)
        if a:
            tr = np.nanmean([agreed(r) for r in a.values() if r.get("style") not in HELD_OUT])
            ho = np.nanmean([agreed(r) for r in a.values() if r.get("style") in HELD_OUT])
            lines.append(f"| {name} | {tr:.0%} | {ho:.0%} |")
    (OUT / "README.md").write_text("\n".join(lines) + "\n")
    (OUT / "comparison.json").write_text(json.dumps(res, indent=1))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
