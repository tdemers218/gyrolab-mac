import unittest
from unittest.mock import patch
from contextlib import contextmanager

from motion import Sensor
from navigation import Navigation, MenuPad


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.sensor = Sensor()
        self.nav = Navigation()
        self.sensor.last = 1
        self.nav.key(self.sensor,'main',1)

    def press(self,button,context):
        self.sensor.presses.append(button)
        return self.nav.key(self.sensor,context,1)

    def test_context(self):
        for button,context,expected in [('B','main','enter'),('A','main','esc'),
                ('X','main','g'),('B','confirm',''),('+','confirm','y'),
                ('A','source','esc'),('B','source','enter'),('↑','lab','d'),
                ('+','lab','b'),('−','lab','esc'),('ZR','train',''),
                ('X','train',''),('+','train','b'),('−','train','b')]:
            self.assertEqual(self.press(button,context),expected)

    def test_stick_hold_and_release(self):
        a = self.sensor
        a.sticks = (0,.8,0,0)
        self.assertEqual(self.nav.key(a,'main',1),'down')
        self.assertEqual(self.nav.key(a,'main',1.1),'')
        a.last = 1.5
        self.assertEqual(self.nav.key(a,'main',1.5),'down')
        self.assertEqual(self.nav.key(a,'main',2),'')
        self.assertFalse(self.nav.ready)

    def test_short_tap_and_no_repeated_confirm(self):
        data = bytearray(49)
        data[0] = 0x30
        data[6:12] = bytes.fromhex('000880000880')
        data[3] = 4
        self.sensor.update(data,1,True)
        data[3] = 0
        self.sensor.update(data,1.01,True)
        self.assertEqual(self.nav.key(self.sensor,'main',1.02),'enter')
        self.assertEqual(self.nav.key(self.sensor,'confirm',1.03),'')

    def test_tuning(self):
        self.assertEqual(self.press('↓','tune'),'')
        self.assertEqual(self.press('→','tune'),']')
        self.assertEqual(self.press('B','tune'),'enter')

    def test_reader_lifecycle(self):
        events = []
        @contextmanager
        def source(nav):
            events.append(nav)
            try:
                yield lambda:self.sensor
            finally:
                events.append('closed')
        with patch('navigation.reader',source), patch('navigation.time.clock_gettime',return_value=1):
            pad = MenuPad()
            pad.read(True,'main')
            self.sensor.presses.append('X')
            self.assertEqual(pad.read(True,'main'),'g')
            pad.read(False,'main')
            self.assertEqual(events,[True,'closed'])
