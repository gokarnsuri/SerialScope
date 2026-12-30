"""UI-independent acquisition, capture, and playback coordinator."""
from __future__ import annotations
import time
from .model import Store, Event
from .parser import AutoParser
from .transport import SerialDevice, DemoDevice
from .session import Recorder, Playback, read_session

class Controller:
    def __init__(self):
        self.store = Store()
        self.parser = AutoParser()
        self.devices = {}
        self.demo = None
        self.recorder = Recorder()
        self.playback = None
        self.playing = False
        self.speed = 1.0
        self.last_tick = time.monotonic()
        self.on_event = lambda event: None
        self.on_status = lambda status: None

    def emit(self, event):
        self.store.add(event)
        try:
            self.recorder.write(event)
        except (OSError, ValueError) as exc:
            try:
                self.recorder.stop()
            except OSError:
                pass
            self.on_status(f"Recording stopped: {exc}")
        self.on_event(event)

    def info(self, source, message, mode="LIVE"):
        self.emit(Event(source, mode, "INFO", message))

    def connect(self, port, baud):
        if port in self.devices:
            raise ValueError("Port already connected.")
        self.devices[port] = SerialDevice(port, baud)
        self.info(port, f"Connected at {baud} baud.")

    def disconnect(self, port):
        device = self.devices.pop(port, None)
        if device is not None:
            try:
                device.close()
            finally:
                self.info(port, "Disconnected.")

    def toggle_demo(self):
        if self.demo:
            self.info(self.demo.source, "Simulation stopped.", "SIMULATED")
            self.demo = None
        else:
            self.demo = DemoDevice()
            self.info(self.demo.source, "Generated sample data started; no hardware.", "SIMULATED")

    def read_line(self, source, mode, line):
        self.emit(Event(source, mode, "RX", line, self.parser.parse(line)))

    def send(self, port, text, ending):
        if port not in self.devices:
            raise ValueError("Select a connected physical serial port.")
        self.devices[port].send(text, ending)
        self.emit(Event(port, "LIVE", "TX", text))

    def load(self, path):
        self.playback = Playback(read_session(path))
        self.playing = False

    def tick(self):
        now = time.monotonic()
        delta = now - self.last_tick
        self.last_tick = now
        for port, device in tuple(self.devices.items()):
            try:
                for line in device.poll():
                    self.read_line(port, "LIVE", line)
            except Exception as exc:
                self.info(port, f"Serial error: {exc}")
                try:
                    self.disconnect(port)
                except Exception:
                    pass
                self.on_status(f"{port} disconnected.")
        if self.demo:
            for line in self.demo.poll(now):
                self.read_line(self.demo.source, "SIMULATED", line)
        if self.playing and self.playback is not None:
            for event in self.playback.advance(delta, self.speed):
                self.emit(event)
            if self.playback.finished:
                self.playing = False
                self.on_status("Playback completed.")

    def close(self):
        for port in list(self.devices):
            try:
                self.disconnect(port)
            except Exception:
                pass
        self.recorder.stop()
