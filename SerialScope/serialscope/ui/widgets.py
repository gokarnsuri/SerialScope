from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QFrame, QVBoxLayout, QPushButton, QHBoxLayout, QWidget
import pyqtgraph as pg
from .theme import COLORS

def label(text="", name=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    if name:
        widget.setObjectName(name)
    return widget

def panel(name="panel", margin=15):
    frame = QFrame()
    frame.setObjectName(name)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(10)
    return frame, layout

def button(text, callback=None, primary=False):
    result = QPushButton(text)
    if callback:
        result.clicked.connect(callback)
    if primary:
        result.setObjectName("primary")
    return result

def section(text, subtitle=None):
    w = QWidget()
    layout = QVBoxLayout(w)
    layout.setContentsMargins(0,0,0,0)
    layout.setSpacing(3)
    layout.addWidget(label(text,"title"))
    if subtitle:
        layout.addWidget(label(subtitle,"muted"))
    return w

class Metric(QFrame):
    def __init__(self, caption, value="0"):
        super().__init__()
        self.setObjectName("metric")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15,12,15,12)
        layout.addWidget(label(caption,"muted"))
        self.value = label(value,"metricValue")
        layout.addWidget(self.value)

class ChartCard(QFrame):
    def __init__(self, key, color_index, tokens):
        super().__init__()
        self.key = key
        self.setObjectName("panel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(13,11,13,10)
        layout.setSpacing(6)
        head = QHBoxLayout()
        name = label(key[2],"section")
        name.setWordWrap(True)
        head.addWidget(name,1)
        self.value = label("—","metricValue")
        head.addWidget(self.value)
        layout.addLayout(head)
        source = label(f"{key[0]}  ·  {key[1]}","muted")
        source.setWordWrap(True)
        layout.addWidget(source)
        self.graph = pg.PlotWidget()
        self.graph.setMinimumHeight(138)
        self.graph.setMouseEnabled(x=True,y=True)
        self.graph.showGrid(x=True,y=True,alpha=.16)
        self.graph.setLabel("bottom","Relative time",units="s")
        self.curve = self.graph.plot(pen=pg.mkPen(COLORS[color_index % len(COLORS)],width=2))
        self.graph.setDownsampling(auto=True, mode="peak")
        self.graph.setClipToView(True)
        layout.addWidget(self.graph,1)
        self.stats = label("Min —   ·   Max —","muted")
        layout.addWidget(self.stats)
        self.apply_theme(tokens)
        self.setFixedHeight(286)

    def apply_theme(self,t):
        self.graph.setBackground(t["plot"])
        for axis in ("left","bottom"):
            a=self.graph.getAxis(axis)
            a.setTextPen(t["muted"])
            a.setPen(t["grid"])
            a.label.setDefaultTextColor(t["muted"])

    def refresh(self,series,seconds,auto_range):
        points = list(series.points)
        if not points:
            return
        end = points[-1][0]
        # Use the latest sample timestamp so replay and live have identical axes.
        recent = [(stamp-end,value) for stamp,value in points if stamp >= end-seconds]
        self.curve.setData([p[0] for p in recent],[p[1] for p in recent])
        if auto_range:
            span = min(seconds, max(5.0, end - points[0][0]))
            self.graph.setXRange(-span,0,padding=0)
            self.graph.enableAutoRange(axis="y",enable=True)
        self.value.setText(f"{series.latest:.5g}")
        self.stats.setText(f"Min {series.minimum:.5g}   ·   Max {series.maximum:.5g}   ·   {series.count:,} samples")
