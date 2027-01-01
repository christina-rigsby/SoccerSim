"""Team behaviour: a team's own way of defending and of moving the ball (opponent styles).

Without these settings every team defends the same way outside its plays: it holds the common
shape, the nearest free player presses the carrier, and every defender tackles at the same rate.
A team's ``behaviour`` (``configs/league.yaml`` ``scripted_styles.<style>.behaviour``) changes that:

Out of possession
- ``line_m``: metres the outfield shape sits higher (+) or deeper (-) than the formation's.
- ``follow_x``: how far the block follows the ball up and down the pitch (shape ``shift_x_out``).
- ``width``: lateral compactness (shape ``width_out``; smaller = narrower, more compact).
- ``max_ahead_m``: nobody stays more than this far ahead of the ball.
- ``pressers``: how many free players press the ball carrier at once.
- ``press_from_x``: press only when the opponent's carrier is at least this far up our half...
  in our frame the ball's x must be at most this (52.5 = anywhere; -15 = only near our box);
  elsewhere the nearest defender jockeys (delays) instead of pressing.
- ``tackle_rate``: multiplier on the chance that a defender in range attempts a tackle.

In possession
- ``min_pass_p``: the carrier's lowest acceptable pass success chance (lower = riskier, more direct).
- ``roam_m``: how far players may roam from the shape to find space.

The settings live in ``state.memo[("behaviour", team)]`` (set when a policy with ``behaviour`` is
attached), so forks of the game (the look-ahead's trials) keep them.
"""

from __future__ import annotations

from typing import Any

KEY = "behaviour"

DEFAULTS: dict[str, Any] = {"line_m": 0.0, "follow_x": None, "width": None, "max_ahead_m": None, "pressers": 1,
                            "press_from_x": 52.5, "tackle_rate": 1.0, "min_pass_p": None, "roam_m": None}


def of(state, team: int) -> dict[str, Any]:
    b = state.memo.get((KEY, team))
    return {**DEFAULTS, **b} if b else DEFAULTS


def shape_cfg_for(shape_cfg: dict, b: dict[str, Any]) -> dict:
    if b is DEFAULTS:
        return shape_cfg
    out = dict(shape_cfg)
    if b["follow_x"] is not None:
        out["shift_x_out"] = float(b["follow_x"])
    if b["width"] is not None:
        out["width_out"] = float(b["width"])
    if b["max_ahead_m"] is not None:
        out["max_depth_ahead_of_ball_out"] = float(b["max_ahead_m"])
    out["line_out_m"] = float(b["line_m"])
    return out
