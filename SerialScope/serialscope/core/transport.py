"""Non-blocking serial transport and safe, bounded line framing."""
from __future__ import annotations
import math
import random
import time

class LineFramer:
    def __init__(self, max_line=65536):
        self.max_line = max_line
        self.buffer = bytearray()
        self.dropping = False

    def feed(self, chunk: bytes) -> list[str]:
        lines = []
        for byte in chunk:
            if byte == 10:
                if not self.dropping:
                    lines.append(self.buffer.rstrip(b"\r").decode("utf-8", errors="replace"))
                self.buffer.clear()
                self.dropping = False
            elif not self.dropping:
                if len(self.buffer) >= self.max_line:
                    self.buffer.clear()
                    self.dropping = True
                else:
                    self.buffer.append(byte)
        return lines

def list_ports():
    from serial.tools.list_ports import comports
    return sorted(comports(), key=lambda p: p.device)

class SerialDevice:
    def __init__(self, port, baud):
        import serial
        self.port = port
        self.baud = baud
        self.handle = serial.Serial(port, baudrate=baud, timeout=0, write_timeout=0.15)
        self.framer = LineFramer()

    def poll(self):
        return self.framer.feed(self.handle.read(min(self.handle.in_waiting, 8192)))

    def send(self, payload, ending):
        data = (payload + ending).encode("utf-8")
        written = self.handle.write(data)
        if written != len(data):
            raise IOError(f"Partial transmission: {written}/{len(data)} bytes")

    def close(self):
        self.handle.close()

class DemoDevice:
    source = "environmental node"

    def __init__(self, seed=None):
        self.random = random.Random(seed)
        self.started = time.monotonic()
        self.due = 0

    def poll(self, now=None):
        import json
        now = time.monotonic() if now is None else now
        if now < self.due:
            return []
        self.due = now + 0.25
        t = now - self.started
        r = self.random
        return [json.dumps({
            "temperature": round(24 + 1.8*math.sin(t/5) + r.uniform(-0.12,0.12),2),
            "humidity": round(53 + 5*math.cos(t/6) + r.uniform(-0.3,0.3),2),
            "pressure": round(1013 + 2*math.sin(t/10) + r.uniform(-0.2,0.2),2),
            "light": round(480 + 95*math.sin(t/3) + r.uniform(-7,7),2)
        }, separators=(",", ":"))]
