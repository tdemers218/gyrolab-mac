import unittest
from unittest.mock import patch

from controller_art import project
from dashboard import PAD, layout, readiness, reduced_motion


class ResponsiveTests(unittest.TestCase):
    info = dict(devices=[PAD], engine='26.3', module='Installed', bottle='Demo')

    def test_resize_and_art(self):
        for width, height in [(52,16), (80,24), (100,22), (180,45), (240,60)]:
            screen = layout(width,height,0,self.info)
            rows = [''.join(cell[0] for cell in line) for line in screen.lines]
            self.assertEqual(len(rows),height)
            self.assertTrue(all(len(line)==width-1 for line in rows))
            self.assertIn('ENTER  Launch Steam',''.join(rows))
            if width >= 100:
                self.assertTrue(any(0x2800 <= ord(c) < 0x2900
                                    for row in rows for c in row[width*3//4:]))

    def test_layout_shortcut(self):
        for w,h in [(52,16),(135,32)]:
            screen = layout(w,h,4,self.info)
            row = next(y for y,line in enumerate(screen.lines)
                       if 'Steam layout' in ''.join(c[0] for c in line))
            self.assertEqual(screen.mouse(0,w-5,row),'l')
            other = layout(w,h,4,dict(self.info,sika=True))
            self.assertNotEqual(other.mouse(0,w-5,row),'l')

    def test_rotation(self):
        self.assertNotEqual(project(48,20,0),project(48,20,16))
        with patch.dict('os.environ',GYROLAB_REDUCE_MOTION='1'):
            self.assertTrue(reduced_motion())

    def test_protect_copy_and_pilot(self):
        self.assertIn('overwrite',readiness(dict(self.info,copy=True),3))
        self.assertIn('rollback',readiness(dict(self.info,module='Pilot installed'),4))
        self.assertIn('Bluetooth',readiness(dict(self.info,sika=True,devices=[]),0))
