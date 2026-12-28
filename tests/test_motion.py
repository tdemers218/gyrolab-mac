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

    def test_stick_ranges_and_return(self):
        sensor = Sensor()
        for raw,expected in [
            ((2048,2047,2048,2048),(0,0,0,0)),
            ((0,4095,2048,2048),(-1,-1,0,0)),
            ((2048,2048,4095,0),(0,0,1,1)),
            ((2050,2048,2048,2034),(0,0,0,0)),
        ]:
            packet = report()
            packet[6:12] = sum(v<<(12*i) for i,v in enumerate(raw)).to_bytes(6,'little')
            sensor.update(packet,1)
            self.assertEqual(sensor.sticks,expected)

    def test_cap_moves_with_click(self):
        def highlight(dx):
            cells = project(64,28,pose=(0,0,0),pressed=('L3',),sticks=(dx,0,0,0))
            return min(x for x,y,ch,color in cells if color=='fff44f')
        self.assertLess(highlight(-1),highlight(1))

    def test_auto_center(self):
        s = Sensor()
        s.pose = [0,0,.8]
        for i in range(35):
            s.update(report(),i*.02)
        self.assertEqual(s.pose,[0,0,.8])
        for i in range(35,48):
            s.update(report(),i*.02)
        self.assertEqual(s.state(.94),'Recentering')
        angle = s.pose[2]
        self.assertTrue(0 < angle < .8)
        s.update(report(0,(0,0,-150)),.96)
        self.assertGreater(s.pose[2],angle)
        for i in range(49,150):
            s.update(report(),i*.02)
        self.assertEqual(s.pose,[0,0,0])

    def test_auto_off_and_signal_gap(self):
        s = Sensor()
        s.pose = [0,0,.5]
        s.update(report(),0)
        s.update(report(),2)
        self.assertEqual(s.pose[2],.5)
        s.auto = False
        for i in range(150):
            s.update(report(),2.02+i*.02)
        self.assertEqual(s.pose[2],.5)

    def test_held_tilt_and_manual_reference(self):
        s = Sensor()
        s.update(report(),0)
        s.auto = False
        tilted = report()
        tilted[13:] = struct.pack('<6h',-2048,0,3547,0,0,0)*3
        for i in range(1,151):
            s.update(tilted,i*.02)
        self.assertAlmostEqual(s.pose[0],.524,places=2)
        self.assertFalse(s.centering)
        s.recenter()
        for i in range(151,251):
            s.update(tilted,i*.02)
        self.assertEqual(s.pose,[0,0,0])

    def test_turn_past_display_limit_and_back(self):
        s = Sensor()
        s.update(report(),0)
        for i in range(1,101):
            s.update(report(0,(0,0,-1000)),i*.02)
        self.assertGreater(s.pose[2],1.15)
        for i in range(101,201):
            s.update(report(0,(0,0,1000)),i*.02)
        self.assertAlmostEqual(s.pose[2],0)

    def test_handheld_tremor_at_new_angle(self):
        s = Sensor()
        s.update(report(),0)
        for i in range(1,151):
            packet = report()
            rate = 70 if i%2 else -70
            packet[13:] = struct.pack('<6h',-2048,0,3547,rate,0,0)*3
            s.update(packet,i*.02)
        self.assertTrue(s.centering)
        self.assertEqual(s.pose,[0,0,0])
        self.assertAlmostEqual(s.center[0],.524,places=2)

    def test_sustained_slow_turn(self):
        s = Sensor()
        for i in range(150):
            s.update(report(0,(0,0,50)),i*.02)
        self.assertFalse(s.centering)
        self.assertGreater(abs(s.pose[2]),.15)

    def test_aim_stays_put_while_model_centers(self):
        s = Sensor()
        s.update(report(),0)
        s.update(report(0,(0,300,-400)),.04)
        self.assertTrue(all(v>0 for v in s.aim))
        position = s.aim.copy()
        for i in range(3,120):
            s.update(report(),i*.02)
        self.assertTrue(s.centering)
        self.assertEqual(s.aim,position)
        s.recenter()
        self.assertEqual(s.aim,[0,0])

    def test_aim_edges_and_layout(self):
        s = Sensor()
        for i in range(50):
            s.update(report(0,(0,-2000,-2000)),i*.02)
        self.assertEqual(s.aim,[1,-1])
        for w,h in [(52,16),(80,24),(87,16),(140,42)]:
            v = live_screen(w,h,s,1)
            self.assertTrue(all(x+width <= v.w for x,y,width,height,key in v.targets))
            self.assertTrue(any(c[1]=='5bf5d6' and 0x2800<=ord(c[0])<0x2900
                                for row in v.lines for c in row if c[0]))
        s.update(report(0,(0,500,500)),1)
        self.assertLess(s.aim[0],1)
        self.assertGreater(s.aim[1],-1)
