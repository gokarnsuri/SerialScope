import json
import math
import tempfile
import time
import unittest
from pathlib import Path
from serialscope.core.parser import AutoParser,parse_builtin
from serialscope.core.transport import LineFramer,DemoDevice
from serialscope.core.model import Event,Store
from serialscope.core.session import Recorder,read_session,Playback,export_csv
from serialscope.core.controller import Controller

class ParserTests(unittest.TestCase):
    def test_json(self):
        self.assertEqual(parse_builtin('{"a":4,"s":{"t":2.3},"ok":true,"nan":NaN,"label":"x"}'),{"a":4,"s.t":2.3})
        self.assertEqual(parse_builtin('[1,2,3]'),{"ch1":1,"ch2":2,"ch3":3})

    def test_pairs(self):
        self.assertEqual(parse_builtin("x:-2.3, y=4e-2"),{"x":-2.3,"y":.04})
        self.assertEqual(parse_builtin("boot:2 failed"),{})
        self.assertEqual(parse_builtin("t:NaN"),{})

    def test_numbers(self):
        self.assertEqual(parse_builtin("1  -2.5;3e2"),{"ch1":1,"ch2":-2.5,"ch3":300})
        self.assertEqual(parse_builtin(" 42 "),{"value":42})
        self.assertEqual(parse_builtin("1e999"),{})

    def test_invalid(self):
        for raw in ("","booted","[","{bad","hello 1","1,none","1,"):
            self.assertEqual(parse_builtin(raw),{},raw)

    def test_plugins(self):
        parser=AutoParser()
        parser.load(Path(__file__).parent.parent/"plugins"/"pipe_format.py")
        self.assertEqual(parser.parse("SENSOR|voltage|3.3"),{"voltage":3.3})
        self.assertEqual(parser.parse('{"voltage":2}'),{"voltage":2})

    def test_limits(self):
        data={f"x{i}":i for i in range(100)}
        self.assertEqual(len(parse_builtin(json.dumps(data))),64)

class TransportTests(unittest.TestCase):
    def test_framing(self):
        framer=LineFramer(8)
        self.assertEqual(framer.feed(b"A:1\r"),[])
        self.assertEqual(framer.feed(b"\nB:2\nC"),["A:1","B:2"])
        self.assertEqual(framer.feed(b":3\n"),["C:3"])

    def test_oversized(self):
        framer=LineFramer(4)
        self.assertEqual(framer.feed(b"123456\n1\n"),["1"])
        self.assertEqual(framer.feed(b"\xff\n"),["\ufffd"])

    def test_demo(self):
        demo=DemoDevice(seed=1)
        result=demo.poll(demo.started)
        self.assertEqual(len(parse_builtin(result[0])),4)
        self.assertEqual(demo.poll(demo.started+0.1),[])

class StoreTests(unittest.TestCase):
    def test_bounded_and_provenance(self):
        store=Store(event_limit=2,point_limit=2,max_series=2)
        for i in range(3):
            store.add(Event("port","LIVE","RX","",{"x":i},i))
        store.add(Event("port","SIMULATED","RX","",{"x":9,"y":7},3))
        self.assertEqual(len(store.events),2)
        self.assertEqual(len(store.series),2)
        self.assertEqual(store.dropped_series,1)
        series=store.series[("LIVE","port","x")]
        self.assertEqual(list(series.points),[(1,1),(2,2)])
        self.assertEqual(series.minimum,0)
        self.assertEqual(series.maximum,2)

    def test_replay_clear(self):
        store=Store()
        store.add(Event("node","LIVE","RX","",{"x":1},1))
        store.add(Event("node","REPLAY / LIVE","RX","",{"x":2},2))
        store.clear_replay()
        self.assertEqual(len(store.events),1)
        self.assertEqual(len(store.series),1)

class SessionTests(unittest.TestCase):
    def test_record_and_replay(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"session.jsonl"
            r=Recorder()
            r.start(p)
            r.write(Event("port","LIVE","RX","x:1",{"x":1},10))
            r.write(Event("port","LIVE","TX","hello",{},12))
            r.stop()
            events=read_session(p)
            self.assertEqual(len(events),2)
            playback=Playback(events)
            self.assertEqual(playback.advance(0)[0].mode,"REPLAY / LIVE")
            self.assertEqual(playback.advance(.25),[])
            self.assertEqual(playback.advance(1,2)[0].direction,"TX")
            self.assertTrue(playback.finished)

    def test_csv(self):
        import csv
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"test.csv"
            export_csv(path,[Event("=evil","LIVE","RX","=X",{"a":-1,"b":2},1)])
            with path.open(encoding="utf-8-sig") as f:
                rows=list(csv.DictReader(f))
            self.assertEqual(len(rows),2)
            self.assertEqual(rows[0]["source"],"'=evil")
            self.assertEqual(rows[0]["value"],"-1")
            self.assertEqual(rows[0]["raw"],"'=X")

    def test_reject_bad_session(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"bad.jsonl"
            p.write_text('{"format":"other"}\n')
            with self.assertRaises(ValueError): read_session(p)

class ControllerTests(unittest.TestCase):
    def test_demo_pipeline(self):
        c=Controller()
        c.toggle_demo()
        c.tick()
        self.assertEqual(len(c.store.series),4)
        self.assertTrue(all(k[0]=="SIMULATED" for k in c.store.series))
        with self.assertRaises(ValueError):
            c.send("fake","test","\n")
        c.toggle_demo()

if __name__=="__main__": unittest.main()
