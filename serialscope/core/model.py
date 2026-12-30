"""Bounded in-memory event and series store."""
from __future__ import annotations
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
import time

@dataclass(frozen=True)
class Event:
    source: str
    mode: str
    direction: str
    raw: str
    values: dict[str, float] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)

    @property
    def utc(self):
        return datetime.fromtimestamp(self.timestamp, timezone.utc).isoformat(timespec="milliseconds")

@dataclass
class Series:
    key: tuple[str, str, str]
    points: deque
    latest: float = 0
    minimum: float = float("inf")
    maximum: float = -float("inf")
    count: int = 0

    def add(self, stamp, value):
        self.points.append((stamp, value))
        self.latest = value
        self.minimum = min(self.minimum, value)
        self.maximum = max(self.maximum, value)
        self.count += 1

class Store:
    def __init__(self, event_limit=10000, point_limit=10000, max_series=128):
        self.events = deque(maxlen=event_limit)
        self.point_limit = point_limit
        self.max_series = max_series
        self.series: dict[tuple[str, str, str], Series] = {}
        self.received = self.transmitted = self.dropped_series = 0

    def add(self, event: Event):
        self.events.append(event)
        if event.direction == "TX":
            self.transmitted += 1
        if event.direction != "RX":
            return
        self.received += 1
        for name, value in event.values.items():
            key = (event.mode, event.source, name)
            if key not in self.series:
                if len(self.series) >= self.max_series:
                    self.dropped_series += 1
                    continue
                self.series[key] = Series(key, deque(maxlen=self.point_limit))
            self.series[key].add(event.timestamp, value)

    def clear_replay(self):
        self.events = deque((e for e in self.events if not e.mode.startswith("REPLAY / ")), maxlen=self.events.maxlen)
        for key in list(self.series):
            if key[0].startswith("REPLAY / "):
                del self.series[key]

    def clear(self):
        self.events.clear()
        self.series.clear()
        self.received = self.transmitted = self.dropped_series = 0
