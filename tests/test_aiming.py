import contextlib
import io
import math
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from aiming import MODES, match
from controller_art import LAYOUTS, project
from dashboard import live_screen
from motion import Sensor


class AimTests(unittest.TestCase):
    def test_input_modes_and_resize(self):
        for mode,expected in enumerate([10,-45,90,-35,100]):
            a = Sensor()
            a.mode = mode
            a.sticks = (1,0,-.5,0)
            for i in range(50):
                a.tick_aim(i/50,.02,(10,0))
                if i%10==0:
                    live_screen(52+i*4,16+i,a,i/50)
            self.assertAlmostEqual(a.turn[0],expected,msg=MODES[mode])
            self.assertAlmostEqual(a.physical[0],10)
            self.assertLessEqual(abs(a.degrees[0]),28)

    def test_curve_and_acceleration(self):
        a = Sensor()
        a.mode = 1
        a.sticks = (0,0,.5,0)
        a.curve = 2
        a.tick_aim(1,.1,(0,0))
        self.assertAlmostEqual(a.turn[0],2.25)
        a.sticks = (0,0,1,0)
        a.boost = 1
        for i in range(20):
            a.tick_aim(1+i*.05,.05,(0,0))
        self.assertAlmostEqual(a.held,1)
        self.assertGreater(a.turn[0],135)

    def test_round_clicks_and_persistence(self):
        with tempfile.TemporaryDirectory() as tmp, patch('aiming.SCORES',Path(tmp)/'scores.json'):
            a = Sensor()
            a.start(10)
            a.degrees = list(a.target)
            a.buttons = ['ZR']
            a.tick_aim(11,0,(0,0))
            a.tick_aim(12,0,(0,0))
            self.assertEqual((a.hits,a.shots),(1,1))
            a.buttons = []
            a.tick_aim(13,0,(0,0))
            a.buttons = ['ZR']
            a.tick_aim(14,0,(0,0))
            self.assertEqual((a.hits,a.shots),(1,2))
            a.finish(40)
            self.assertIsNone(a.target)
            self.assertEqual(Sensor().best['Normal/Gyro+R'],1)
            a.level = 2
            self.assertNotIn(a.score_key,Sensor().best)

    def test_training_sticks_and_gyro(self):
        for mode in range(5):
            a = Sensor()
            a.mode = mode
            a.start(0)
            a.sticks = (0,1,1,0) if mode in (2,4) else (1,0,0,1)
            a.tick_aim(.1,.1,(10,0))
            self.assertAlmostEqual(a.position[0],1.8)
            self.assertAlmostEqual(a.ring[0],10.2)
            self.assertEqual(a.degrees,[0 if mode in (1,2) else 1,9])
            self.assertEqual(a.mode,mode)

    def test_difficulty_and_moving_hitbox(self):
        a = Sensor()
        for level,radius in enumerate((5,3.5,2)):
            a.level = level
            a.start(0)
            self.assertEqual(a.radius,radius)
            a.sticks = (1,0,0,0)
            a.tick_aim(.6,.6,(0,0))
            self.assertEqual(a.position,[6,0])
            self.assertEqual(a.ring[1]!=a.target[1],level==2)
            a.degrees = list(a.ring)
            a.buttons = ['ZR']
            a.tick_aim(.61,0,(0,0))
            self.assertEqual(a.hits,1)
            a.buttons = []
            for w,h in [(52,16),(120,36)]:
                self.assertNotIn('d',[t[-1] for t in live_screen(w,h,a,1).targets])

    def test_layouts(self):
        self.assertEqual(len(set(project(70,30,model=i) for i in range(3))),3)
        self.assertLess(LAYOUTS[0]['L3'][1],LAYOUTS[0]['R3'][1])
        for i in range(3):
            a = Sensor()
            a.model = i
            for key in LAYOUTS[i]:
                self.assertTrue(any(c=='fff44f' for x,y,ch,c in project(60,24,model=i,pose=(0,0,0),pressed=(key,))),key)

    def test_conversions(self):
        args = SimpleNamespace(game='source',target=110,setting=1,counts=5000,
                               zoom=.5,fov=None,physical=90,observed=55)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            match(args)
            args.game = 'ror2'
            args.zoom = 1
            args.fov = [90,90]
            match(args)
        self.assertIn('Suggested sensitivity 2',out.getvalue())
        self.assertIn('Estimated setting 2',out.getvalue())
        for invalid in (0,-1,math.inf,math.nan):
            args.target = invalid
            with self.assertRaises(ValueError):
                match(args)
