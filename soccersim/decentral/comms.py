"""The relay network: calls reach the k nearest teammates, who relay them every f seconds.

A message (:class:`Message`) is created by one player and sent at once to its ``k`` nearest
teammates. Every player holding a message relays it to its own ``k`` nearest teammates at each
of its send times, every ``f`` seconds (each player's clock has its own phase, drawn once). A
delivery arrives ``latency_s`` later and is lost with probability ``loss``. A message stops being
relayed once its origin sends a newer one (it is superseded). With ``k = 0`` nothing is sent.

Distances are true distances (communication is physical); who is nearest changes as players
move. Receipt times are kept for the metrics (per-role slack, time to agreement).
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Any

import numpy as np

_ids = itertools.count()


@dataclass
class Message:
    origin: int
    t: float
    payload: dict[str, Any]
    id: int = field(default_factory=lambda: next(_ids))
    superseded: bool = False
    channel: str = "call"  # "call" or "ack": a newer message supersedes only one on the same channel


class Relay:
    def __init__(self, players: np.ndarray, k: int, f: float, rng: np.random.Generator, latency: float = 0.0,
                 loss: float = 0.0, k_of: dict[int, int] | None = None, k_fn=None) -> None:
        self.players = [int(p) for p in players]
        self.k = int(k)
        self.k_of = k_of or {}  # per-player k (design choice: different k by position)
        self.k_fn = k_fn        # k_fn(t) -> {player: k} at send time t (design choice: k by urgency)
        self._k_now: dict[int, int] = {}
        self.f = float(f)
        self.latency = float(latency)
        self.loss = float(loss)
        self.rng = rng
        self.phase = {p: float(rng.uniform(0, max(self.f, 1e-9))) for p in self.players}
        self.held: dict[int, dict[int, Message]] = {p: {} for p in self.players}   # player -> id -> msg
        self.received: dict[int, dict[int, float]] = {}                            # msg id -> player -> t
        self.in_flight: list[tuple[float, int, Message]] = []
        self.latest: dict[int, Message] = {}                                       # origin -> newest
        self.sent = 0
        self.t_last = None

    def k_for(self, p: int) -> int:
        if p in self._k_now:
            return int(self._k_now[p])
        return int(self.k_of.get(p, self.k))

    def _nearest(self, p: int, pos: np.ndarray, k: int) -> list[int]:
        others = [q for q in self.players if q != p]
        if k <= 0 or not others:
            return []
        d = np.linalg.norm(pos[others] - pos[p], axis=1)
        return [others[i] for i in np.argsort(d)[:k]]

    def _send(self, p: int, m: Message, pos: np.ndarray, t: float) -> None:
        for q in self._nearest(p, pos, self.k_for(p)):
            self.sent += 1
            if self.loss > 0 and self.rng.random() < self.loss:
                continue
            self.in_flight.append((t + self.latency, q, m))

    def _deliver(self, q: int, m: Message, t: float) -> None:
        if m.id in self.held[q]:
            return
        self.held[q][m.id] = m
        self.received.setdefault(m.id, {})[q] = t

    def originate(self, p: int, payload: dict[str, Any], pos: np.ndarray, t: float,
                  channel: str = "call") -> Message:
        old = self.latest.get((p, channel))
        if old is not None:
            old.superseded = True
        m = Message(p, t, payload, channel=channel)
        self.latest[(p, channel)] = m
        self._deliver(p, m, t)
        self._send(p, m, pos, t)
        return m

    def step(self, pos: np.ndarray, t: float, dt: float) -> None:
        if self.in_flight:
            due = [x for x in self.in_flight if x[0] <= t + 1e-9]
            self.in_flight = [x for x in self.in_flight if x[0] > t + 1e-9]
            for _, q, m in due:
                self._deliver(q, m, t)
        if self.k <= 0 and not self.k_of and self.k_fn is None:
            return
        if self.k_fn is not None:
            self._k_now = self.k_fn(t)
        for p in self.players:
            ph = self.phase[p]
            # A send time in (t - dt, t]?
            if self.f <= 0 or np.floor((t - ph) / self.f) != np.floor((t - dt - ph) / self.f):
                for m in list(self.held[p].values()):
                    if not m.superseded:
                        self._send(p, m, pos, t)

    def heard(self, p: int) -> list[Message]:
        """Live (not superseded) calls player p holds."""
        return [m for m in self.held[p].values() if not m.superseded and m.channel == "call"]

    def acks(self, p: int) -> list[Message]:
        """Acknowledgements player p holds."""
        return [m for m in self.held[p].values() if m.channel == "ack"]
