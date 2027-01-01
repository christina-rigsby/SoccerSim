"""Decentralized play recognition study: building blocks."""

import numpy as np

from soccersim.decentral.comms import Relay
from soccersim.decentral.delay import DELAYS, deadline_from
from soccersim.decentral.moments import play_game, recorded_games


def _line_positions():
    pos = np.zeros((22, 2))
    pos[:11, 0] = np.arange(11) * 5.0
    return pos


def test_relay_reaches_everyone_and_k0_reaches_noone():
    pos = _line_positions()
    players = np.arange(11)
    r = Relay(players, 2, 0.1, np.random.default_rng(0))
    m = r.originate(0, {"x": 1}, pos, 0.0)
    t = 0.0
    for _ in range(60):
        t += 0.1
        r.step(pos, t, 0.1)
    assert len(r.received[m.id]) == 11
    r0 = Relay(players, 0, 0.1, np.random.default_rng(0))
    m0 = r0.originate(0, {"x": 1}, pos, 0.0)
    for _ in range(30):
        r0.step(pos, 1.0, 0.1)
    assert set(r0.received[m0.id]) == {0}


def test_relay_slower_with_lower_frequency():
    pos = _line_positions()
    out = []
    for f in (0.1, 1.0):
        r = Relay(np.arange(11), 2, f, np.random.default_rng(1))
        m = r.originate(0, {}, pos, 0.0)
        t = 0.0
        while len(r.received[m.id]) < 11 and t < 30:
            t += 0.1
            r.step(pos, t, 0.1)
        out.append(max(r.received[m.id].values()))
    assert out[0] < out[1]


def test_deadline_is_largest_delay_within_tolerance():
    # DELAYS = 0, .3, .6, ...: xG drops more than 10% from 0.6 s, so the deadline is 0.3 s.
    n = len(DELAYS)
    xg = np.array([0.10, 0.095, 0.08] + [0.05] * (n - 3))
    kept = np.full(n, 0.8)
    assert deadline_from(xg, kept) == (0.3, "xG")
    assert deadline_from(np.full(n, 0.1), np.full(n, 0.8))[0] == DELAYS[-1]


def test_recorded_games_deterministic():
    a = recorded_games(3)
    b = recorded_games(3)
    assert a == b
    _, r1 = play_game({**a[0], "length_s": 10})
    _, r2 = play_game({**a[0], "length_s": 10})
    assert r1.score == r2.score and len(r1.events) == len(r2.events)


def test_caller_team_runs_and_records():
    from soccersim.decentral.caller import CallerTeam
    from soccersim.schema import load_library

    g = {**recorded_games(1)[0], "length_s": 20}
    pol = CallerTeam(load_library(), variant="a", k=3, f=0.5, rng=np.random.default_rng(0))
    _, res = play_game(g, us_policy=pol)
    recs = res.decentral["records"]
    assert recs and all("aware_t" in r for r in recs)


def test_style_behaviour_changes_how_a_team_defends():
    """A high-pressing style defends higher and presses with more players than a low block (D-065)."""
    from soccersim.dashboard.team_state import TeamView
    from soccersim.executor.runner import team_directives
    from soccersim.selfplay.policies import style_behaviour
    from soccersim.sim.env import MatchEnv
    from soccersim.decentral.moments import recorded_games, scenario_of

    g = recorded_games(1)[0]
    env = MatchEnv(randomise=True, record_frames=False)
    out = {}
    for style in ("high_press", "low_block_counter"):
        env.reset(g["seed"], scenario_of(g))
        st = env.state
        team = 1 - st.possession if st.possession is not None else 1
        st.memo[("behaviour", team)] = style_behaviour(style)
        view = TeamView(st, team, env.ctx)
        dirs = team_directives(view, None)
        shape_x = np.mean([d.target[0] for p, d in dirs.items() if d.label == "shape"])
        pressers = sum(d.label == "press" for d in dirs.values())
        out[style] = (shape_x, pressers)
    assert out["high_press"][0] > out["low_block_counter"][0] + 5
    assert out["high_press"][1] >= out["low_block_counter"][1]
