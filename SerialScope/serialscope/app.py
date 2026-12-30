from __future__ import annotations
import argparse
import sys

def main():
    parser=argparse.ArgumentParser(description="SerialScope desktop telemetry studio")
    parser.add_argument("--demo",action="store_true",help="Start clearly labelled simulation")
    parser.add_argument("--parser",action="append",default=[],help="Load a trusted parser plugin")
    args=parser.parse_args()
    from PySide6.QtWidgets import QApplication
    from .core.controller import Controller
    from .ui.window import MainWindow
    import pyqtgraph as pg
    pg.setConfigOptions(antialias=True)
    app=QApplication([sys.argv[0]])
    app.setApplicationName("SerialScope")
    app.setOrganizationName("SerialScope")
    controller=Controller()
    for filename in args.parser:
        controller.parser.load(filename)
    window=MainWindow(controller)
    window.show()
    if args.demo: window.start_demo()
    return app.exec()

if __name__=="__main__":
    sys.exit(main())
