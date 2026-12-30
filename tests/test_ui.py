import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from serialscope.ui.window import MainWindow
from serialscope.core.model import Event

class DesktopSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
        cls.app.setOrganizationName("SerialScopeTest")

    def test_port_hotplug_while_open(self):
        ports=[]
        with patch("serialscope.ui.window.list_ports", side_effect=lambda: list(ports)):
            w=MainWindow()
            w.show()
            try:
                self.assertIsNone(w.port.currentData())
                self.assertFalse(w.connect_btn.isEnabled())
                ports.append(SimpleNamespace(device="COM7",description="ESP8266"))
                QTest.qWait(1300)
                self.assertEqual(w.port.currentData(),"COM7")
                self.assertTrue(w.connect_btn.isEnabled())
                ports.append(SimpleNamespace(device="COM9",description="Second board"))
                w.refresh_ports()
                w.port.setCurrentIndex(w.port.findData("COM9"))
                w.refresh_ports()
                self.assertEqual(w.port.currentData(),"COM9")
                ports.pop()
                w.refresh_ports()
                self.assertEqual(w.port.currentData(),"COM7")
                ports.clear()
                QTest.qWait(1300)
                self.assertIsNone(w.port.currentData())
                self.assertFalse(w.connect_btn.isEnabled())
            finally:
                w.close()

    def test_ui_workflow(self):
        w=MainWindow()
        w.show()
        try:
            w.start_demo()
            w.tick()
            w.refresh()
            self.app.processEvents()
            self.assertEqual(len(w.cards),4)
            self.assertEqual(w.mode_metric.value.text(),"Simulated")
            self.assertIn("SIMULATED",w.terminal.toPlainText())
            w.search.setText("not_present_anywhere")
            self.assertEqual(w.terminal.toPlainText(),"")
            w.search.clear()
            self.assertIn("SIMULATED",w.terminal.toPlainText())
            w.set_signal_checks(False)
            w.refresh()
            self.assertEqual(len(w.cards),0)
            w.set_signal_checks(True)
            w.refresh()
            self.assertEqual(len(w.cards),4)
            w.apply_theme("light")
            w.apply_theme("dark")
            w.controller.emit(Event("saved","REPLAY / LIVE","RX","x:2",{"x":2}))
            w.refresh()
            self.assertEqual(len(w.cards),5)
            w.clear_replay_views()
            self.assertEqual(len(w.cards),4)
            w.reset_views()
            self.assertEqual(len(w.cards),0)
        finally:
            w.close()
