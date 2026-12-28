"""Stream full Switch reports from a temporary, non-exclusive IOKit reader."""
from collections import deque
import math
import os
import struct
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from aiming import Aim

BUTTONS = ('Y','X','B','A',None,None,'R','ZR',
           '−','+','R3','L3','Home','Capture',None,None,
           '↓','↑','→','←',None,None,'L','ZL')
ERROR = {3:'Connect one Switch gamepad via Bluetooth.',
         4:'Cannot open HID device. Check macOS Input Monitoring.',
         5:'Passive only on this model. Enable gyro in Steam first.',
         6:'The controller rejected motion mode. Reconnect and retry.'}


def decode_sticks(data):
    # Two packed 12-bit pairs. Terminal Y increases downwards.
    raw = int.from_bytes(data[6:12], 'little')
    axes = []
    for i in range(4):
        value = ((raw >> (12*i)) & 4095) - 2048
        v = max(0,abs(value)-80)/1968
        axes.append(round(-v if (value<0) != bool(i%2) else v, 2))
    return tuple(axes)



class Sensor(Aim):
    def __init__(self):
        super().__init__()
        self.auto = True
        self.show_aim = True
        self.gravity = self.center = None
        self.centering = False
        self.bias = [0.,0.,0.]
        self.window = deque()
        self.last = None
        self.buttons = []
        self.presses = deque(maxlen=16)
        self.sticks = (0,0,0,0)
        self.axes = (0,0,0)
        self.pose = [0.,0.,0.]
        self.accel = False
        self.lit = {}
        self.peak = [0.,0.,0.]

    def update(self, data, now, nav=False):
        if len(data)!=49 or data[0]!=0x30:
            return
        self.sticks = decode_sticks(data)
        mask = int.from_bytes(data[3:6],'little')
        previous = self.buttons
        self.buttons = [name for i,name in enumerate(BUTTONS) if name and mask & (1<<i)]
        self.presses.extend(b for b in self.buttons if b not in previous)
        if nav:
            self.last = now
            return
        self.lit.update({key: now+.10 for key in self.buttons})
        samples = list(struct.iter_unpack('<6h',data[13:]))
        self.accel = any(any(sample[:3]) for sample in samples)
        # Nominal Switch sensitivity. No factory calibration is applied.
        self.axes = tuple(sum(col)*.070/3 for col in list(zip(*samples))[3:])
        dt = 0 if self.last is None else min(.05,now-self.last)
        if self.last is None or now-self.last > .12:
            self.window.clear()
        self.last = now
        for i,v in enumerate(self.axes):
            self.peak[i] = max(self.peak[i],abs(v))
        ax,ay,az = (sum(col)/3 for col in list(zip(*samples))[:3])
        # Ignore large linear accelerations. Gravity gives two tilt angles,
        # but no heading. Keep heading relative to the last center.
        stable_g = 3600 < math.sqrt(ax*ax+ay*ay+az*az) < 4600 and az > 0
        self.gravity = (math.atan2(-ax,math.hypot(ay,az)), math.atan2(ay,az)) if stable_g else None
        if self.center is None and stable_g:
            self.center = self.gravity
        tilt = [a-b for a,b in zip(self.gravity,self.center)] if stable_g else None
        quiet = stable_g and max(map(abs,self.axes)) <= 3
        # Hand tremor alternates direction. Compare net rotation with total
        # movement over a rolling window instead of timing individual samples.
        self.window.append((now,self.axes))
        while len(self.window)>1 and self.window[1][0] <= now-.75:
            self.window.popleft()
        resting = False
        if stable_g and now-self.window[0][0] >= .75:
            columns = list(zip(*(axes for _,axes in self.window)))
            means = [sum(c)/len(c) for c in columns]
            travel = max(sum(map(abs,c))/len(c) for c in columns)
            net = max(abs(v-b) for v,b in zip(means,self.bias))
            resting = travel < 7 and net < 2.4 and max(map(abs,self.axes)) < 10
            if resting and travel < 1.5:
                for i,v in enumerate(means):
                    self.bias[i] += (v-self.bias[i]) * (1-math.exp(-3*dt))

        # Integrate without clipping. Only the renderer limits visible angles.
        x,y,z = (v-b for v,b in zip(self.axes,self.bias))
        # Relative mouse-style yaw and pitch, independent of model leveling.
        self.tick_aim(now,dt,[v if abs(v)>1.5 and not resting else 0. for v in (-z,y)])
        for i,v in enumerate((y,x,-z)):
            if abs(v)>1.5:
                self.pose[i] += math.radians(v)*dt

        self.centering = self.auto and resting
        if self.centering:
            decay = math.exp(-6*dt)
            self.center = tuple(g+(c-g)*decay for c,g in zip(self.center,self.gravity))
            self.pose = [v*decay if abs(v)>.005 else 0. for v in self.pose]
        elif tilt is not None:
            # Trust gravity most when still and the gyro during quick turns.
            gain = 1-math.exp(-(4 if quiet else .85)*dt)
            for i,target in enumerate(tilt):
                self.pose[i] += (target-self.pose[i])*gain

    def recenter(self):
        self.reset_aim()
        self.center = self.gravity
        self.pose = [0.,0.,0.]
        self.window.clear()
        self.centering = False

    def state(self, now):
        if self.last is None:
            return 'Waiting for reports'
        if now-self.last > .6:
            return 'Signal lost'
        if not self.accel and not any(self.axes):
            return 'No IMU data'
        if self.centering and any(self.pose):
            return 'Recentering'
        return 'Motion detected' if max(map(abs,self.axes))>3 else 'Ready · tilt to test'


@contextmanager
def reader(nav=False):
    with tempfile.TemporaryDirectory(prefix='gyrolab-') as folder:
        binary = str(Path(folder)/'motion')
        subprocess.run(['/usr/bin/clang',str(Path(__file__).with_suffix('.c')),
                        '-framework','IOKit','-framework','CoreFoundation','-o',binary],
                       check=True, capture_output=True, timeout=30)
        with subprocess.Popen([binary, "--nav"] if nav else [binary],stdout=subprocess.PIPE) as proc:
            try:
                fd = proc.stdout.fileno()
                os.set_blocking(fd,False)
                sensor = Sensor()
                pending = bytearray()
                start = time.clock_gettime(time.CLOCK_MONOTONIC)

                def poll():
                    if proc.poll() is not None:
                        raise ValueError(ERROR.get(proc.returncode,'Sensor reader stopped.'))
                    while True:
                        try:
                            part = os.read(fd,4096)
                        except BlockingIOError:
                            break
                        if not part:
                            break
                        pending.extend(part)
                    while len(pending)>=57:
                        timestamp = struct.unpack_from('=Q',pending)[0] / 1e9
                        sensor.update(pending[8:57],timestamp,nav)
                        del pending[:57]
                    if time.clock_gettime(time.CLOCK_MONOTONIC)-(sensor.last or start)>3:
                        raise ValueError('No full reports. Reconnect the controller and retry.')
                    return sensor
                yield poll
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    proc.kill()
