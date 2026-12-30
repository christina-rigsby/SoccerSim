"""Recorded games under the central call, and their play-call moments.

A *recorded game* is a continuous game (it does not stop at a goal or a change of possession)
between the central library team ("us") and one of the seven scripted styles, from a sampled
scenario. Games are fully determined by their spec, so any moment of one can be reached again
exactly by replaying it (:func:`play_game` with a hook).

A *moment* is a decision at which our central system called a new play. The hook
(:class:`MomentHook`) wraps our policy and hands every such moment, before the play's first tick,
to a callback that may fork the game there (:mod:`.replay`).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np

from ..config import load_config
from ..schema import load_library
from ..sim.env import MatchEnv
from ..sim.scenarios import SCENARIO_TYPES, Scenario, sample_scenario

STUDY_SEED = 20261230


def recorded_games(n: int, seed: int = STUDY_SEED, length_s: float = 120.0,
                   styles: list[str] | None = None) -> list[dict[str, Any]]:
    """``n`` recorded-game specs: our side, the opponent style, scenario, seed, length."""
    league = load_config("league")
    styles = styles or list(league["scripted_styles"])
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        sc = sample_scenario(rng, SCENARIO_TYPES[:-2] + ("random_open_play",), tuple(league["formations"]))
        out.append({"game_id": f"G{i:05d}", "seed": int(rng.integers(1 << 31)), "scenario": sc.to_dict(),
                    "our_side": i % 2, "opponent": styles[i % len(styles)], "length_s": length_s})
    return out


def scenario_of(spec: dict) -> Scenario:
    sc = spec["scenario"]
    return Scenario(**{k: v for k, v in sc.items() if k != "score"}, score=tuple(sc.get("score", (0, 0))))


class MomentHook:
    """Wraps a policy; calls ``on_moment(env, team, inst, record)`` when it calls a new play."""

    def __init__(self, inner: Any, on_moment: Callable | None = None) -> None:
        self.inner = inner
        self.on_moment = on_moment
        self.env: MatchEnv | None = None
        self.team = 0

    def __getattr__(self, k: str) -> Any:  # everything else is the inner policy's
        return getattr(self.__dict__["inner"], k)

    def attach(self, env: MatchEnv, team: int) -> None:
        self.env, self.team = env, team
        if hasattr(self.inner, "attach"):
            self.inner.attach(env, team)

    def reset(self) -> None:
        if hasattr(self.inner, "reset"):
            self.inner.reset()

    def decide(self, obs, reason):
        inst = self.inner.decide(obs, reason)
        if inst is not None and self.on_moment is not None:
            self.on_moment(self.env, self.team, inst, self.inner.last_decision)
        return inst


def make_teams(spec: dict, us_spec: dict | None = None, lib=None):
    """(home, away, our team index) for a recorded game; our team is the central library team."""
    from ..selfplay.policies import make_policy, style_spec

    lib = lib or load_library()
    rng = np.random.default_rng(spec["seed"] + 7919)
    us = make_policy(us_spec or {"id": "central", "kind": "library", "temperature": 0.0}, lib,
                     np.random.default_rng(rng.integers(1 << 31)))
    them = make_policy(style_spec(spec["opponent"]), lib, np.random.default_rng(rng.integers(1 << 31)))
    side = spec["our_side"]
    return (us, them, 0) if side == 0 else (them, us, 1)


def play_game(spec: dict, on_moment: Callable | None = None, us_policy: Any = None, record_frames: bool = False,
              lib=None, sim_cfg: dict | None = None) -> tuple[MatchEnv, Any]:
    """Play a recorded game; ``on_moment`` sees each play our central system calls.

    ``us_policy`` replaces our team (e.g. a decentralized team) on the same game; the opponent and
    the scenario stay the same.
    """
    home, away, us = make_teams(spec, lib=lib)
    if us_policy is not None:
        home, away = (us_policy, away) if us == 0 else (home, us_policy)
    pols = [home, away]
    if on_moment is not None:
        pols[us] = MomentHook(pols[us], on_moment)
    env = MatchEnv(sim_cfg=sim_cfg, randomise=True, record_frames=record_frames)
    env.reset(spec["seed"], scenario_of(spec))
    res = env.run(pols[0], pols[1], max_time_s=spec["length_s"], stop_on_goal=False, stop_on_turnover=False)
    return env, res
