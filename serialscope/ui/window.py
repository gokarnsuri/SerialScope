from __future__ import annotations
from pathlib import Path
from collections import deque
from PySide6.QtCore import Qt,QTimer,QSettings
from PySide6.QtGui import QFont,QTextCursor,QFontDatabase
from PySide6.QtWidgets import (
    QMainWindow,QWidget,QHBoxLayout,QVBoxLayout,QGridLayout,QFrame,QStackedWidget,
    QLabel,QComboBox,QPushButton,QListWidget,QListWidgetItem,QPlainTextEdit,QLineEdit,
    QCheckBox,QFileDialog,QMessageBox,QScrollArea,QProgressBar,QButtonGroup,QInputDialog
)
from .. import __version__
from ..core.controller import Controller
from ..core.transport import list_ports
from ..core.session import export_csv,Playback
from .theme import DARK,LIGHT,stylesheet
from .widgets import label,panel,button,section,Metric,ChartCard

class MainWindow(QMainWindow):
    def __init__(self,controller=None):
        super().__init__()
        self.controller = controller or Controller()
        self.controller.on_event = self.event_received
        self.controller.on_status = self.status
        self.settings = QSettings("SerialScope","SerialScope")
        self.tokens = DARK if self.settings.value("theme","dark") == "dark" else LIGHT
        self.cards = {}
        self.series_items = {}
        self.active_columns = 2
        self.chart_dirty = True
        self.terminal_pending = deque(maxlen=5000)
        self.last_device_state = None
        self._port_snapshot = None
        self._port_scan_error = None
        self.setWindowTitle(f"SerialScope {__version__}")
        self.resize(1440,900)
        self.setMinimumSize(930,650)
        self.build_ui()
        self.apply_theme("dark" if self.tokens is DARK else "light")
        self.refresh_ports()
        self.port_timer = QTimer(self)
        self.port_timer.setInterval(1000)
        self.port_timer.timeout.connect(self.poll_ports)
        self.port_timer.start()
        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.render_timer = QTimer(self)
        self.render_timer.setInterval(200)
        self.render_timer.timeout.connect(self.refresh)
        self.render_timer.start()
        self.status("Ready. Connect a device or start the simulator.")

    def build_ui(self):
        root=QWidget()
        self.setCentralWidget(root)
        h=QHBoxLayout(root)
        h.setContentsMargins(0,0,0,0)
        h.setSpacing(0)
        sidebar=QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(230)
        sl=QVBoxLayout(sidebar)
        sl.setContentsMargins(16,22,16,16)
        sl.setSpacing(9)
        sl.addWidget(label("▰  SerialScope","brand"))
        sl.addWidget(label("Serial telemetry studio","muted"))
        sl.addSpacing(17)
        self.nav=QButtonGroup(self)
        self.nav.setExclusive(True)
        self.stack=QStackedWidget()
        for i,name in enumerate(("Overview","Serial terminal","Session studio","Settings")):
            nav=button(name)
            nav.setObjectName("nav")
            nav.setCheckable(True)
            self.nav.addButton(nav,i)
            sl.addWidget(nav)
            if i==0:
                nav.setChecked(True)
        self.nav.idClicked.connect(self.stack.setCurrentIndex)
        sl.addSpacing(18)
        sl.addWidget(label("DEVICES","muted"))
        self.port=QComboBox()
        self.port.setToolTip("Available physical serial ports · refreshed automatically every second")
        sl.addWidget(self.port)
        row=QHBoxLayout()
        self.baud=QComboBox()
        self.baud.setEditable(True)
        self.baud.addItems(["9600","19200","38400","57600","115200","230400","460800","921600"])
        self.baud.setCurrentText("115200")
        row.addWidget(self.baud,1)
        row.addWidget(button("Scan",self.refresh_ports))
        sl.addLayout(row)
        self.connect_btn=button("Connect",self.connect_device,True)
        sl.addWidget(self.connect_btn)
        self.port.currentIndexChanged.connect(self.update_connect_button)
        self.connected=QListWidget()
        self.connected.setMaximumHeight(126)
        sl.addWidget(self.connected)
        self.disconnect_btn=button("Disconnect selected",self.disconnect_device)
        sl.addWidget(self.disconnect_btn)
        sl.addSpacing(10)
        self.demo_button=button("Start simulator",self.toggle_demo)
        sl.addWidget(self.demo_button)
        self.device_indicator=label("No active streams","muted")
        self.device_indicator.setWordWrap(True)
        sl.addWidget(self.device_indicator)
        sl.addStretch()
        sl.addWidget(label(f"VERSION {__version__}  /  OPEN SOURCE","muted"))
        h.addWidget(sidebar)
        h.addWidget(self.stack,1)
        self.dashboard_page()
        self.terminal_page()
        self.session_page()
        self.settings_page()
        self.statusBar().setSizeGripEnabled(False)

    def page_layout(self):
        page=QWidget()
        layout=QVBoxLayout(page)
        layout.setContentsMargins(24,22,24,20)
        layout.setSpacing(14)
        self.stack.addWidget(page)
        return layout

    def dashboard_page(self):
        lay=self.page_layout()
        header=QHBoxLayout()
        header.addWidget(section("Overview","Live signals, automatically discovered as data arrives."),1)
        header.addWidget(button("Export CSV",self.export))
        header.addWidget(button("Clear data",self.clear_data))
        lay.addLayout(header)
        metrics=QHBoxLayout()
        self.received=Metric("RECEIVED LINES")
        self.signals=Metric("SIGNALS")
        self.device_metric=Metric("LIVE DEVICES")
        self.mode_metric=Metric("STREAM MODE","Idle")
        for m in (self.received,self.signals,self.device_metric,self.mode_metric):
            metrics.addWidget(m,1)
        lay.addLayout(metrics)
        bar=QHBoxLayout()
        bar.addWidget(label("Signal dashboard","section"),1)
        self.window_seconds=QComboBox()
        self.window_seconds.addItems(["10 s","30 s","60 s","120 s","300 s"])
        self.window_seconds.setCurrentText("30 s")
        self.window_seconds.setToolTip("Visible time range")
        bar.addWidget(self.window_seconds)
        self.autorange=QCheckBox("Follow")
        self.autorange.setChecked(True)
        bar.addWidget(self.autorange)
        self.pause_plot=QCheckBox("Freeze")
        bar.addWidget(self.pause_plot)
        self.columns=QComboBox()
        self.columns.addItems(["2 columns","1 column","3 columns"])
        self.columns.currentTextChanged.connect(self.column_changed)
        bar.addWidget(self.columns)
        lay.addLayout(bar)
        content=QHBoxLayout()
        selector,sv=panel(margin=12)
        selector.setFixedWidth(205)
        sv.addWidget(label("Signals","section"))
        sv.addWidget(label("Select signals to plot.","muted"))
        self.signal_list=QListWidget()
        self.signal_list.setWordWrap(True)
        self.signal_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.signal_list.itemChanged.connect(self.signal_changed)
        sv.addWidget(self.signal_list,1)
        sv.addWidget(button("Show all",lambda:self.set_signal_checks(True)))
        sv.addWidget(button("Hide all",lambda:self.set_signal_checks(False)))
        content.addWidget(selector)
        self.scroll=QScrollArea()
        self.scroll.setWidgetResizable(True)
        chartbase=QWidget()
        self.chart_layout=QGridLayout(chartbase)
        self.chart_layout.setContentsMargins(0,0,0,0)
        self.chart_layout.setSpacing(12)
        self.chart_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.empty,_el=panel(margin=25)
        _el.addWidget(label("Waiting for your first signal","section"))
        message=label("Connect a serial device or start the simulator. JSON, key:value pairs and numeric streams become live charts automatically.","muted")
        message.setWordWrap(True)
        _el.addWidget(message)
        _el.addWidget(button("Try simulated data",self.start_demo,True))
        self.chart_layout.addWidget(self.empty,0,0,1,2)
        self.scroll.setWidget(chartbase)
        content.addWidget(self.scroll,1)
        lay.addLayout(content,1)
        self.limits_label=label("","muted")
        lay.addWidget(self.limits_label)

    def terminal_page(self):
        lay=self.page_layout()
        lay.addWidget(section("Serial terminal","Inspect raw traffic, filter logs and send commands to connected devices."))
        bar=QHBoxLayout()
        self.search=QLineEdit()
        self.search.setPlaceholderText("Search raw data, device or mode…")
        self.search.textChanged.connect(self.rebuild_terminal)
        bar.addWidget(self.search,1)
        self.direction=QComboBox()
        self.direction.addItems(["All traffic","RX","TX","INFO"])
        self.direction.currentTextChanged.connect(self.rebuild_terminal)
        bar.addWidget(self.direction)
        self.autoscroll=QCheckBox("Auto-scroll")
        self.autoscroll.setChecked(True)
        bar.addWidget(self.autoscroll)
        bar.addWidget(button("Copy all",self.copy_terminal))
        bar.addWidget(button("Export CSV",self.export))
        lay.addLayout(bar)
        self.terminal=QPlainTextEdit()
        self.terminal.setReadOnly(True)
        self.terminal.setObjectName("terminal")
        self.terminal.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.terminal.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.terminal.document().setMaximumBlockCount(5000)
        lay.addWidget(self.terminal,1)
        frame,send=panel()
        send.addWidget(label("Transmit","section"))
        r=QHBoxLayout()
        self.tx_port=QComboBox()
        r.addWidget(self.tx_port)
        self.tx_text=QLineEdit()
        self.tx_text.setPlaceholderText("Enter command…")
        self.tx_text.returnPressed.connect(self.send)
        r.addWidget(self.tx_text,1)
        self.line_ending=QComboBox()
        self.line_ending.addItems(["Newline (LF)","CRLF","CR","None"])
        r.addWidget(self.line_ending)
        self.send_btn=button("Send",self.send,True)
        r.addWidget(self.send_btn)
        send.addLayout(r)
        send.addWidget(label("TX is enabled only for connected physical serial ports.","muted"))
        lay.addWidget(frame)

    def session_page(self):
        lay=self.page_layout()
        lay.addWidget(section("Session studio","Capture raw events and measurements, then replay them without hardware."))
        capture,cl=panel(margin=20)
        cl.addWidget(label("Record a session","section"))
        self.rec_status=label("Not recording","muted")
        cl.addWidget(self.rec_status)
        r=QHBoxLayout()
        self.record_btn=button("Start recording",self.record,True)
        r.addWidget(self.record_btn)
        r.addWidget(button("Stop recording",self.stop_record))
        r.addStretch()
        cl.addLayout(r)
        cl.addWidget(label("JSONL stores timestamps, payloads, source and LIVE / SIMULATED / REPLAY provenance.","muted"))
        lay.addWidget(capture)
        play,pl=panel(margin=20)
        pl.addWidget(label("Replay a session","section"))
        self.play_path=label("No session loaded","muted")
        self.play_path.setWordWrap(True)
        pl.addWidget(self.play_path)
        r=QHBoxLayout()
        r.addWidget(button("Open session",self.open_session))
        r.addWidget(button("Play",self.play,True))
        r.addWidget(button("Pause",self.pause))
        r.addWidget(button("Restart",self.restart))
        self.speed=QComboBox()
        self.speed.addItems(["0.25×","0.5×","1×","2×","5×","10×"])
        self.speed.setCurrentText("1×")
        self.speed.currentTextChanged.connect(lambda s:setattr(self.controller,"speed",float(s[:-1])))
        r.addWidget(self.speed)
        r.addStretch()
        pl.addLayout(r)
        self.progress=QProgressBar()
        self.progress.setRange(0,100)
        self.progress.setValue(0)
        pl.addWidget(self.progress)
        self.play_status=label("Ready","muted")
        pl.addWidget(self.play_status)
        lay.addWidget(play)
        export,el=panel(margin=20)
        el.addWidget(label("Export current buffer","section"))
        el.addWidget(label("Long-format CSV includes one row per numeric field and retains original payloads.","muted"))
        e=QHBoxLayout()
        e.addWidget(button("Export CSV",self.export,True))
        e.addStretch()
        el.addLayout(e)
        lay.addWidget(export)
        lay.addStretch()

    def settings_page(self):
        lay=self.page_layout()
        lay.addWidget(section("Settings","Customize the workspace and extend SerialScope."))
        frame,fl=panel(margin=20)
        fl.addWidget(label("Appearance","section"))
        row=QHBoxLayout()
        row.addWidget(label("Theme"))
        self.theme=QComboBox()
        self.theme.addItems(["Dark","Light"])
        self.theme.setCurrentText("Dark" if self.tokens is DARK else "Light")
        self.theme.currentTextChanged.connect(lambda value:self.apply_theme(value.lower()))
        row.addWidget(self.theme)
        row.addStretch()
        fl.addLayout(row)
        lay.addWidget(frame)
        frame,fl=panel(margin=20)
        fl.addWidget(label("Parser extensions","section"))
        info=label("Load a trusted Python file defining parse(line). Plugins run locally with your permissions. Built-in parsing remains available.","muted")
        info.setWordWrap(True)
        fl.addWidget(info)
        r=QHBoxLayout()
        r.addWidget(button("Load trusted parser…",self.load_plugin))
        self.plugin_status=label(f"{len(self.controller.parser.plugins)} plugin(s)","muted")
        r.addWidget(self.plugin_status)
        r.addStretch()
        fl.addLayout(r)
        lay.addWidget(frame)
        frame,fl=panel(margin=20)
        fl.addWidget(label("Acquisition limits","section"))
        for text in ("10,000 recent events · 10,000 recent points per signal","128 named signals · 64 numeric fields per line","5,000 rendered terminal lines · up to 12 charts at once","Live streams expect UTF-8 newline-delimited data (LF or CRLF)."):
            fl.addWidget(label(text,"muted"))
        lay.addWidget(frame)
        lay.addStretch()

    def apply_theme(self,name):
        self.tokens=DARK if name=="dark" else LIGHT
        self.settings.setValue("theme",name)
        self.setStyleSheet(stylesheet(self.tokens))
        for card in self.cards.values():
            card.apply_theme(self.tokens)

    def status(self,message):
        self.statusBar().showMessage(str(message),8000)

    def error(self,message):
        self.status(str(message))
        QMessageBox.warning(self,"SerialScope",str(message))

    def poll_ports(self):
        # Avoid replacing the list while the user is choosing a device.
        if not self.port.view().isVisible():
            self.refresh_ports()

    def refresh_ports(self):
        # An unchanged list must not reset the user's selected port.
        try:
            snapshot=tuple((p.device,p.description or "") for p in list_ports())
        except Exception as exc:
            message=str(exc)
            if self._port_scan_error!=message:
                self.status(f"Port scan failed: {message}")
                self._port_scan_error=message
            return
        self._port_scan_error=None
        if snapshot==self._port_snapshot:
            self.update_connect_button()
            return
        prev=self.port.currentData()
        old_devices={port for port,_ in (self._port_snapshot or ())}
        self._port_snapshot=snapshot
        self.port.blockSignals(True)
        try:
            self.port.clear()
            for device,description in snapshot:
                self.port.addItem(device,device)
                self.port.setItemData(self.port.count()-1,description,Qt.ItemDataRole.ToolTipRole)
            if not snapshot:
                self.port.addItem("No ports found",None)
            index=self.port.findData(prev) if prev else -1
            if index>=0:
                self.port.setCurrentIndex(index)
            elif snapshot:
                # Prefer an available unconnected device when the previous selection disappears.
                for device,_ in snapshot:
                    if device not in self.controller.devices:
                        self.port.setCurrentIndex(self.port.findData(device))
                        break
        finally:
            self.port.blockSignals(False)
        self.update_connect_button()
        new_devices={port for port,_ in snapshot}
        added=sorted(new_devices-old_devices)
        removed=sorted(old_devices-new_devices)
        if added:
            self.status("Detected: " + ", ".join(added) + ". Select a port and click Connect.")
        elif removed:
            self.status("Port removed: " + ", ".join(removed))

    def update_connect_button(self,*args):
        port=self.port.currentData()
        connected=port in self.controller.devices
        self.connect_btn.setEnabled(bool(port) and not connected)
        self.connect_btn.setText("Connected" if connected else "Connect")

    def connect_device(self):
        port=self.port.currentData()
        if not port:
            self.error("No physical serial port detected. Plug in a device and wait for it to appear, or click Scan.")
            return
        try:
            baud=int(self.baud.currentText())
            if not 1<=baud<=10_000_000: raise ValueError("Enter a valid baud rate.")
            self.controller.connect(port,baud)
            self.sync_devices()
        except Exception as exc:
            self.error(exc)

    def disconnect_device(self):
        item=self.connected.currentItem()
        if item:
            try: self.controller.disconnect(item.data(Qt.ItemDataRole.UserRole))
            except Exception as exc: self.error(exc)
            self.sync_devices()

    def toggle_demo(self):
        self.controller.toggle_demo()
        self.sync_devices()

    def start_demo(self):
        if self.controller.demo is None:
            self.toggle_demo()

    def sync_devices(self):
        self.update_connect_button()
        state=(tuple(self.controller.devices),self.controller.demo is not None)
        if state!=self.last_device_state:
            self.last_device_state=state
            selected=self.tx_port.currentText()
            self.connected.clear()
            self.tx_port.clear()
            for port,dev in self.controller.devices.items():
                item=QListWidgetItem(f"{port} · {dev.baud}")
                item.setData(Qt.ItemDataRole.UserRole,port)
                self.connected.addItem(item)
                self.tx_port.addItem(port)
            if self.tx_port.findText(selected)>=0: self.tx_port.setCurrentText(selected)
            if not self.tx_port.count(): self.tx_port.addItem("No live device")
            self.send_btn.setEnabled(bool(self.controller.devices))
            self.disconnect_btn.setEnabled(bool(self.controller.devices))
            self.demo_button.setText("Stop simulator" if self.controller.demo else "Start simulator")
            self.device_indicator.setText(f"{len(self.controller.devices)} live device(s)" + (" · SIMULATOR ON" if self.controller.demo else ""))

    def event_received(self,event):
        self.terminal_pending.append(event)

    def tick(self):
        self.controller.tick()
        self.sync_devices()

    def refresh(self):
        c=self.controller
        store=c.store
        self.received.value.setText(f"{store.received:,}")
        self.signals.value.setText(str(len(store.series)))
        self.device_metric.value.setText(str(len(c.devices)))
        modes=[]
        if c.devices: modes.append("Live")
        if c.demo: modes.append("Sim")
        if c.playing: modes.append("Replay")
        self.mode_metric.value.setText("Mixed" if len(modes)>1 else ({"Sim":"Simulated"}.get(modes[0],modes[0]) if modes else "Idle"))
        self.signal_list.blockSignals(True)
        for key in store.series:
            if key not in self.series_items:
                item=QListWidgetItem(f"{key[2]}\n{key[0]} · {key[1]}")
                item.setToolTip(" / ".join(key))
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked if len(self.series_items)<12 else Qt.CheckState.Unchecked)
                self.signal_list.addItem(item)
                self.series_items[key]=item
                self.chart_dirty=True
        self.signal_list.blockSignals(False)
        if self.chart_dirty:
            self.sync_charts()
            self.chart_dirty=False
        if not self.pause_plot.isChecked() and self.stack.currentIndex()==0:
            seconds=int(self.window_seconds.currentText().split()[0])
            for key,card in self.cards.items():
                card.refresh(store.series[key],seconds,self.autorange.isChecked())
        if self.terminal_pending:
            lines=[self.format_event(e) for e in self.terminal_pending if self.matches(e)]
            self.terminal_pending.clear()
            if lines:
                scrollbar=self.terminal.verticalScrollBar()
                old=scrollbar.value()
                self.terminal.appendPlainText("\n".join(lines))
                if self.autoscroll.isChecked():
                    scrollbar.setValue(scrollbar.maximum())
                else:
                    scrollbar.setValue(old)
        self.rec_status.setText(f"RECORDING · {c.recorder.count:,} events · {c.recorder.path.name}" if c.recorder.active else f"Not recording · {c.recorder.count:,} events in last capture")
        self.record_btn.setEnabled(not c.recorder.active)
        if c.playback:
            playback=c.playback
            n=len(playback.events)
            self.progress.setValue(round(100*playback.index/max(n,1)))
            self.play_status.setText(f"{'Playing' if c.playing else ('Completed' if playback.finished else 'Paused')} · {playback.index:,} / {n:,} events")
        self.limits_label.setText(f"{len(store.events):,} retained events  ·  {len(self.cards)} plotted signals" + (f"  ·  {store.dropped_series:,} field updates skipped at signal limit" if store.dropped_series else ""))

    def sync_charts(self):
        eligible=[key for key,item in self.series_items.items() if item.checkState()==Qt.CheckState.Checked][:12]
        for key in list(self.cards):
            if key not in eligible:
                widget=self.cards.pop(key)
                self.chart_layout.removeWidget(widget)
                widget.deleteLater()
        for key in eligible:
            if key not in self.cards:
                self.cards[key]=ChartCard(key,list(self.series_items).index(key),self.tokens)
        self.relayout_charts(eligible)

    def relayout_charts(self,eligible=None):
        eligible=list(self.cards) if eligible is None else eligible
        self.chart_layout.removeWidget(self.empty)
        self.empty.setVisible(not eligible)
        if not eligible:
            self.chart_layout.addWidget(self.empty,0,0,1,self.active_columns)
        for card in self.cards.values():
            self.chart_layout.removeWidget(card)
        for i,key in enumerate(eligible):
            self.chart_layout.addWidget(self.cards[key],i//self.active_columns,i%self.active_columns)
        for i in range(3):
            self.chart_layout.setColumnStretch(i,1 if i<self.active_columns else 0)
        for row in range(self.chart_layout.rowCount()):
            self.chart_layout.setRowStretch(row,0)

    def column_changed(self,text):
        self.active_columns=int(text[0])
        self.relayout_charts()

    def signal_changed(self,item):
        if item.checkState()==Qt.CheckState.Checked:
            count=sum(i.checkState()==Qt.CheckState.Checked for i in self.series_items.values())
            if count>12:
                self.signal_list.blockSignals(True)
                item.setCheckState(Qt.CheckState.Unchecked)
                self.signal_list.blockSignals(False)
                self.status("Maximum 12 plots. Hide a signal before adding another.")
        self.chart_dirty=True

    def set_signal_checks(self,visible):
        self.signal_list.blockSignals(True)
        for i,item in enumerate(self.series_items.values()):
            item.setCheckState(Qt.CheckState.Checked if visible and i<12 else Qt.CheckState.Unchecked)
        self.signal_list.blockSignals(False)
        if visible and len(self.series_items)>12: self.status("Showing the first 12 signals.")
        self.chart_dirty=True

    def format_event(self,event):
        stamp=event.utc[11:23]
        return f"{stamp}  {event.direction:<4}  [{event.mode}] {event.source}  │  {event.raw}"

    def matches(self,event):
        direction=self.direction.currentText()
        return (direction=="All traffic" or direction==event.direction) and self.search.text().casefold() in self.format_event(event).casefold()

    def rebuild_terminal(self,*args):
        self.terminal_pending.clear()
        lines=[self.format_event(e) for e in self.controller.store.events if self.matches(e)]
        self.terminal.setPlainText("\n".join(lines[-5000:]))
        if self.autoscroll.isChecked():
            self.terminal.verticalScrollBar().setValue(self.terminal.verticalScrollBar().maximum())

    def copy_terminal(self):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.terminal.toPlainText())
        self.status("Copied visible terminal text.")

    def send(self):
        if not self.tx_text.text():
            return
        try:
            self.controller.send(self.tx_port.currentText(),self.tx_text.text(),["\n","\r\n","\r",""][self.line_ending.currentIndex()])
            self.tx_text.clear()
        except Exception as exc:
            self.error(exc)

    def clear_data(self):
        if QMessageBox.question(self,"Clear current data?","Clear all in-memory graphs and logs? Saved session files will not be changed.") != QMessageBox.StandardButton.Yes:
            return
        self.reset_views()

    def reset_views(self):
        self.controller.store.clear()
        self.terminal_pending.clear()
        self.terminal.clear()
        self.signal_list.blockSignals(True)
        self.signal_list.clear()
        self.signal_list.blockSignals(False)
        self.series_items.clear()
        self.sync_charts()

    def export(self):
        path,_=QFileDialog.getSaveFileName(self,"Export buffer","serialscope-readings.csv","CSV files (*.csv)")
        if path:
            if not path.lower().endswith(".csv"): path+=".csv"
            try:
                export_csv(path,list(self.controller.store.events))
                self.status(f"Exported {len(self.controller.store.events):,} events.")
            except Exception as exc: self.error(exc)

    def record(self):
        if self.controller.recorder.active: return
        path,_=QFileDialog.getSaveFileName(self,"Record session","serialscope-session.jsonl","Session (*.jsonl)")
        if path:
            if not path.lower().endswith(".jsonl"): path+=".jsonl"
            try:
                self.controller.recorder.start(path)
                self.status("Recording started.")
            except Exception as exc: self.error(exc)

    def stop_record(self):
        try:
            self.controller.recorder.stop()
            self.status("Recording saved.")
        except Exception as exc: self.error(exc)

    def open_session(self):
        path,_=QFileDialog.getOpenFileName(self,"Open session","","Session (*.jsonl);;All files (*)")
        if path:
            try:
                if self.controller.recorder.active and Path(path).resolve()==self.controller.recorder.path.resolve():
                    raise ValueError("Stop recording before opening the same file.")
                self.controller.load(path)
                self.clear_replay_views()
                self.play_path.setText(Path(path).name)
                self.status("Session loaded. Press Play to begin.")
            except Exception as exc: self.error(exc)

    def play(self):
        c=self.controller
        if not c.playback:
            self.status("Open a saved session first.")
            return
        if c.playback.finished:
            self.restart()
        c.playing=True

    def pause(self):
        self.controller.playing=False

    def restart(self):
        c=self.controller
        if c.playback:
            c.playback=Playback(c.playback.events)
            c.playing=False
            self.clear_replay_views()
            self.status("Playback rewound. Live and simulated streams are unchanged.")

    def clear_replay_views(self):
        self.controller.store.clear_replay()
        self.signal_list.blockSignals(True)
        for key in list(self.series_items):
            if key[0].startswith("REPLAY / "):
                item=self.series_items.pop(key)
                self.signal_list.takeItem(self.signal_list.row(item))
        self.signal_list.blockSignals(False)
        self.sync_charts()
        self.rebuild_terminal()

    def load_plugin(self):
        path,_=QFileDialog.getOpenFileName(self,"Load trusted parser","","Python source (*.py)")
        if not path: return
        if QMessageBox.question(self,"Trust this plugin?","This Python file runs code on your computer. Only load files you trust. Continue?") != QMessageBox.StandardButton.Yes:
            return
        try:
            self.controller.parser.load(path)
            self.plugin_status.setText(f"{len(self.controller.parser.plugins)} plugin(s)")
            self.status(f"Loaded {Path(path).name}")
        except Exception as exc: self.error(exc)

    def closeEvent(self,event):
        self.timer.stop()
        self.render_timer.stop()
        self.port_timer.stop()
        try: self.controller.close()
        except Exception as exc: self.status(str(exc))
        event.accept()
