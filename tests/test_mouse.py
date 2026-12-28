import unittest
from unittest.mock import patch

from dashboard import layout, live_screen, mouse_key
from motion import Sensor


class MouseTests(unittest.TestCase):
    info = dict(devices=[],engine='26.3',module='Installed',bottle='Demo')

    def test_targets(self):
        for w,h in [(52,16),(80,24),(140,40),(280,65)]:
            view = layout(w,h,2,self.info)
            keys = set()
            for x,y,width,height,key in view.targets:
                self.assertLessEqual(x+width,view.w)
                self.assertLessEqual(y+height,h)
                self.assertEqual(view.mouse(0,x,y),key)
                keys.add(key)
            self.assertTrue(set('123456grp?q')|{'enter','tab'} <= keys)
            self.assertEqual(view.mouse(65,0,0),'down')
            live = live_screen(w,h,Sensor(),1)
            self.assertEqual({t[-1] for t in live.targets},set('cartpq+-misbd'))

    def test_modal(self):
        v = layout(80,24,4,self.info,dialog=('Restore','Confirm','Y  Continue    Esc  Cancel','ffffff'))
        self.assertEqual([t[-1] for t in v.targets],['y','esc'])
        self.assertFalse(v.mouse(0,2,5))
        self.assertFalse(v.mouse(64,2,5))

    @patch('dashboard.shutil.get_terminal_size',return_value=(80,24))
    def test_protocol(self,size):
        view = layout(80,24,0,self.info)
        self.assertEqual(mouse_key(b'\x1b[<0;3;6M',view),'1')
        self.assertEqual(mouse_key(b'\x1b[M #&',view),'1')
        for seq in (b'\x1b[<0;3;6m',b'\x1b[<2;3;6M',b'\x1b[<;M'):
            self.assertFalse(mouse_key(seq,view))
        size.return_value = (90,24)
        self.assertFalse(mouse_key(b'\x1b[<0;3;6M',view))
