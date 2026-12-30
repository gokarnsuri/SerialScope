"""JSONL session capture, playback, and long-format CSV export."""
from __future__ import annotations
import csv
import json
import math
from dataclasses import asdict
from pathlib import Path
from .model import Event
from .parser import normalize

FORMAT = "serialscope-session"
VERSION = 1

class Recorder:
    def __init__(self):
        self.handle = None
        self.count = 0
        self.path = None

    @property
    def active(self):
        return self.handle is not None

    def start(self, path):
        if self.active:
            raise RuntimeError("Already recording.")
        self.path = Path(path)
        self.handle = self.path.open("w", encoding="utf-8", newline="\n")
        self.count = 0
        try:
            self.handle.write(json.dumps({"format": FORMAT, "version": VERSION}) + "\n")
            self.handle.flush()
        except Exception:
            self.stop()
            raise

    def write(self, event):
        if self.handle is not None:
            self.handle.write(json.dumps(asdict(event), ensure_ascii=False, allow_nan=False) + "\n")
            self.count += 1
            if self.count % 25 == 0:
                self.handle.flush()

    def stop(self):
        if self.handle is not None:
            handle, self.handle = self.handle, None
            handle.close()

def read_session(path, max_events=100000):
    results = []
    with open(path, encoding="utf-8") as f:
        header = json.loads(f.readline(65537))
        if not isinstance(header, dict) or header.get("format") != FORMAT or header.get("version") != VERSION:
            raise ValueError("Unsupported SerialScope session.")
        for line in f:
            if len(line) > 1_000_000:
                raise ValueError("Session contains an oversized event.")
            if not line.strip():
                continue
            if len(results) >= max_events:
                raise ValueError(f"Session exceeds playback limit ({max_events:,} events).")
            item = json.loads(line)
            if not isinstance(item, dict):
                raise ValueError("Invalid session event.")
            direction = item["direction"]
            if direction not in {"RX", "TX", "INFO"}:
                raise ValueError("Invalid direction.")
            stamp = float(item["timestamp"])
            if not math.isfinite(stamp) or not 0 <= stamp <= 253402300799:
                raise ValueError("Invalid timestamp.")
            vals = item.get("values", {})
            if not isinstance(vals, dict):
                raise ValueError("Invalid values.")
            results.append(Event(str(item["source"]), str(item["mode"]), direction, str(item["raw"]), normalize(vals), stamp))
    return results

class Playback:
    def __init__(self, events):
        self.events = events
        self.index = 0
        self.elapsed = 0.0
        self.origin = events[0].timestamp if events else 0
        self.offsets = []
        last = 0.0
        for event in events:
            last = max(last, event.timestamp - self.origin)
            self.offsets.append(last)

    @property
    def finished(self):
        return self.index >= len(self.events)

    def advance(self, seconds, speed=1.0, max_batch=1000):
        self.elapsed += max(seconds, 0) * speed
        ready = []
        while not self.finished and len(ready) < max_batch:
            event = self.events[self.index]
            if self.offsets[self.index] > self.elapsed:
                break
            ready.append(Event(event.source, f"REPLAY / {event.mode}", event.direction, event.raw, event.values, event.timestamp))
            self.index += 1
        return ready

def csv_safe(value):
    # Protect text columns from spreadsheet formula execution.
    value = str(value)
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value

def export_csv(path, events):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["timestamp_utc", "source", "mode", "direction", "field", "value", "raw"])
        for event in events:
            fields = event.values.items() if event.values and event.direction == "RX" else [("", "")]
            for name, val in fields:
                writer.writerow([event.utc, csv_safe(event.source), csv_safe(event.mode), event.direction,
                                 csv_safe(name), val, csv_safe(event.raw)])
