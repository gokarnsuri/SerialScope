import os
import unittest
import time

@unittest.skipUnless(os.name=="posix","PTY requires a POSIX system")
class SerialIntegration(unittest.TestCase):
    def test_two_devices_and_tx(self):
        import pty
        import select
        from serialscope.core.controller import Controller
        c=Controller()
        m1,s1=pty.openpty()
        m2,s2=pty.openpty()
        p1,p2=os.ttyname(s1),os.ttyname(s2)
        try:
            c.connect(p1,115200)
            c.connect(p2,9600)
            os.write(m1,b'temp:2.5\n')
            os.write(m2,b'{"temp":3.5}\n')
            for _ in range(20):
                c.tick()
                if c.store.received >= 2: break
                time.sleep(.02)
            self.assertEqual(c.store.series[("LIVE",p1,"temp")].latest,2.5)
            self.assertEqual(c.store.series[("LIVE",p2,"temp")].latest,3.5)
            c.send(p1,"hello","\n")
            self.assertTrue(select.select([m1],[],[],1)[0])
            self.assertEqual(os.read(m1,1024),b"hello\n")
            c.disconnect(p1)
            self.assertNotIn(p1,c.devices)
        finally:
            c.close()
            for fd in (m1,s1,m2,s2): os.close(fd)
