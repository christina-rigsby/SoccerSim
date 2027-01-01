"""Policy specs: serialisable descriptions of who plays, built inside worker processes.

A spec is a plain dict so it can cross a ``multiprocessing`` boundary:

- ``{"id": "library", "kind": "library", "temperature": 0.05}`` — Modules 1+2, library plays only.
- ``{"id": "high_press", "kind": "style", "style": "high_press", "temperature": 0.01}`` — a
  scripted league opponent with fixed play preferences from ``configs/league.yaml`` (spec §11);
  build it with :func:`style_spec` so the style's own temperature is used.
- ``{"id": "lookahead", "kind": "lookahead", "top_k": 6, "rollouts": 8, "horizon_s": 6}`` — tries each
  candidate play in copies of the game before calling one (soccersim/ranking/lookahead.py).
- ``{"id": "main@12", "kind": "agent", "checkpoint": "<dir>", "generator": true, "critic": true}`` —
  the learning agent: critic in the ranking score, generated plays in the candidate set.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from ..config import load_config
from ..ranking.selector import RankingPolicy
from ..schema.models import Play

DEFAULT_STYLE_TEMPERATURE = 0.01


def style_bonus(style: str, league_cfg: dict | None = None) -> dict[str, float]:
    """Per-play score bonus of a scripted style (negative = the style avoids that play)."""
    cfg = league_cfg or load_config("league")
    return dict(cfg["scripted_styles"][style].get("favour") or {})


def style_temperature(style: str, league_cfg: dict | None = None) -> float:
    cfg = league_cfg or load_config("league")
    return float(cfg["scripted_styles"][style].get("temperature", DEFAULT_STYLE_TEMPERATURE))


def style_behaviour(style: str, league_cfg: dict | None = None) -> dict[str, Any]:
    """A scripted style's team behaviour (soccersim/controllers/behaviour.py); {} = the defaults."""
    cfg = league_cfg or load_config("league")
    return dict(cfg["scripted_styles"][style].get("behaviour") or {})


def style_spec(style: str, league_cfg: dict | None = None) -> dict[str, Any]:
    """Policy spec of a scripted style, with the style's own selection temperature."""
    return {"id": style, "kind": "style", "style": style, "temperature": style_temperature(style, league_cfg)}


def check_styles(league_cfg: dict, library: dict[str, Play]) -> None:
    """Every play a style favours or avoids must exist, and held-out styles must be styles."""
    styles = league_cfg["scripted_styles"]
    for name, st in styles.items():
        unknown = sorted(set(st.get("favour") or {}) - set(library))
        if unknown:
            raise ValueError(f"style {name!r} refers to unknown plays: {', '.join(unknown)}")
        from ..controllers.behaviour import DEFAULTS

        bad = sorted(set(st.get("behaviour") or {}) - set(DEFAULTS))
        if bad:
            raise ValueError(f"style {name!r} has unknown behaviour settings: {', '.join(bad)}")
    missing = sorted(set(league_cfg["held_out_styles"]) - set(styles))
    if missing:
        raise ValueError(f"held-out styles are not defined: {', '.join(missing)}")
    if not set(styles) - set(league_cfg["held_out_styles"]):
        raise ValueError("every scripted style is held out; nothing left to train against")


_VARIANTS: dict[str, dict[str, Play]] = {}


def make_policy(spec: dict[str, Any], library: dict[str, Play], rng: np.random.Generator) -> RankingPolicy:
    if spec.get("plays_variant"):
        # This team plays with a variant of the library (plays/variants/<name>/ added or replacing).
        from ..schema.loader import load_variant_library

        name = spec["plays_variant"]
        if name not in _VARIANTS:
            _VARIANTS[name] = load_variant_library(name, library)
        library = _VARIANTS[name]
    pol = _make_policy(spec, library, rng)
    if spec.get("skill_aware", True) is False:
        pol.skill_aware = False  # instincts and shooting ignore who the player is (D-060)
    if spec.get("instincts", True) is not True:
        # False: no player instincts; a list: only those (soccersim/executor/instincts.py)
        pol.instincts = spec["instincts"]
    return pol


def _make_policy(spec: dict[str, Any], library: dict[str, Play], rng: np.random.Generator) -> RankingPolicy:
    kind = spec.get("kind", "library")
    temp = spec.get("temperature")
    if kind == "library":
        return RankingPolicy(library, rng=rng, temperature=temp, name=spec.get("id", "library"))
    if kind == "style":
        pol = RankingPolicy(library, rng=rng, temperature=temp, style=style_bonus(spec["style"]),
                            name=spec.get("id", spec["style"]))
        pol.behaviour = style_behaviour(spec["style"])  # its own way of defending (controllers/behaviour.py)
        return pol
    if kind == "lookahead":
        from ..ranking.lookahead import LookaheadPolicy

        kw: dict[str, Any] = {}
        if spec.get("base"):
            # Built on another team: borrow its ranking configuration and critic (e.g. the learned selector).
            base = _make_policy(spec["base"], library, rng)
            kw = {"cfg": base.cfg, "critic": base.critic}
        return LookaheadPolicy(library, rng=rng, top_k=spec.get("top_k", 6), rollouts=spec.get("rollouts", 8),
                               horizon_s=spec.get("horizon_s", 6.0), temperature=temp if temp is not None else 0.01,
                               screen=spec.get("screen", 2), finalists=spec.get("finalists", 3),
                               opponent_model=spec.get("opponent_model", "copy"),
                               record_state=spec.get("record_state", False),
                               trial_continue=spec.get("trial_continue", "base"), key_x=spec.get("key_x"),
                               objective=spec.get("objective"), name=spec.get("id", "lookahead"), **kw)
    if kind == "agent":
        from ..generator.agent import make_agent_policy

        return make_agent_policy(spec, library, rng)
    raise ValueError(f"unknown policy kind {kind!r}")
