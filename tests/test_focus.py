import unittest
from unittest.mock import patch
from contextlib import contextmanager

import dashboard
from motion import Sensor


class FocusTests(unittest.TestCase):
    def test_reader_closes_and_reopens(self):
        events = []
        @contextmanager
        def reader():
            s = Sensor()
            events.append('open')
            try:
                yield lambda: s
            finally:
                events.append('close')

        keys = iter(['+', 'blur', '', 'focus', 'q'])
        def key(*args):
            k = next(keys)
            if k in ('', 'focus'):
                self.assertEqual(events[-1], 'close')
            return k

        with patch('motion.reader',reader), patch.object(dashboard,'read_key',key), \
             patch.object(dashboard,'draw'), patch.object(dashboard,'reduced_motion',return_value=False), \
             patch.object(dashboard,'live_screen') as screen:
            dashboard.live()
        self.assertEqual(events,['open','close','open','close'])
        self.assertEqual(screen.call_args.args[2].gain,1.25)
