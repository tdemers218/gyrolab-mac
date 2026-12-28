import struct
import unittest

from controller_art import LOCATIONS, project
from dashboard import live_screen
from motion import BUTTONS, Sensor


def report(mask=0, gyro=(0,0,0)):
    packet = bytearray(49)
    packet[0] = 0x30
    packet[3:6] = mask.to_bytes(3,'little')
    packet[13:] = struct.pack('<6h',0,0,4096,*gyro)*3
    return packet


class PreviewTests(unittest.TestCase):
    def test_pressed_and_released(self):
        s = Sensor()
        for i, key in enumerate(BUTTONS):
            if not key:
                continue
            s.update(report(1<<i),1)
            self.assertEqual(s.buttons,[key])
            cells = project(54,22,pose=(0,0,0),pressed=(key,))
            self.assertIn('fff44f',{c[-1] for c in cells})
        s.update(report(),2)
        self.assertEqual(s.buttons,[])
        self.assertEqual(set(LOCATIONS),set(filter(None,BUTTONS)))

    def test_pose_and_timeout(self):
        s = Sensor()
        s.update(report(),1)
        s.update(report(8,(500,-1000,2000)),1.04)
        self.assertEqual(s.buttons,['A'])
        self.assertEqual(s.state(1.05),'Motion detected')
        self.assertTrue(all(s.pose))
        self.assertNotEqual(project(52,20,pose=tuple(s.pose)),project(52,20,pose=(0,0,0)))
        self.assertEqual(s.state(2),'Signal lost')
        view = live_screen(80,24,s,2)
        self.assertNotIn('fff44f',{cell[1] for row in view.lines for cell in row})

    def test_noise_and_invalid_packets(self):
        s = Sensor()
        s.update(bytes(49),1)
        self.assertIsNone(s.last)
        for t in range(10):
            s.update(report(0,(5,-10,12)),t*.015)
        self.assertEqual(s.pose,[0,0,0])
