"""Stream full Switch reports from a temporary, non-exclusive IOKit reader."""
import math
import os
import struct
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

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


class Sensor:
    def __init__(self):
        self.auto = True
        self.quiet_since = None
        self.last = None
        self.buttons = []
        self.sticks = (0,0,0,0)
        self.axes = (0,0,0)
        self.pose = [0.,0.,0.]
        self.accel = False
        self.lit = {}
        self.peak = [0.,0.,0.]

    def update(self, data, now):
        if len(data)!=49 or data[0]!=0x30:
            return
        self.sticks = decode_sticks(data)
        mask = int.from_bytes(data[3:6],'little')
        self.buttons = [name for i,name in enumerate(BUTTONS) if name and mask & (1<<i)]
        self.lit.update({key: now+.10 for key in self.buttons})
        samples = list(struct.iter_unpack('<6h',data[13:]))
        self.accel = any(any(sample[:3]) for sample in samples)
        # Nominal Switch sensitivity. No factory calibration is applied.
        self.axes = tuple(sum(col)*.070/3 for col in list(zip(*samples))[3:])
        dt = 0 if self.last is None else min(.05,now-self.last)
        if self.last is None or now-self.last > .12:
            self.quiet_since = None
        self.last = now
        for i,v in enumerate(self.axes):
            self.peak[i] = max(self.peak[i],abs(v))
        if self.auto and self.accel and max(map(abs,self.axes)) <= 3:
            if self.quiet_since is None:
                self.quiet_since = now
            if now-self.quiet_since >= .75:
                decay = math.exp(-6*dt)
                self.pose = [v*decay if abs(v)>.005 else 0. for v in self.pose]
                return
        else:
            self.quiet_since = None
        x,y,z = self.axes
        for i,v in enumerate((y,x,-z)):
            if abs(v)>1.5:
                self.pose[i] = max(-1.15,min(1.15,self.pose[i]+v*dt*.0174533))

    def state(self, now):
        if self.last is None:
            return 'Waiting for reports'
        if now-self.last > .6:
            return 'Signal lost'
        if not self.accel and not any(self.axes):
            return 'No IMU data'
        if self.auto and self.quiet_since is not None and now-self.quiet_since >= .75 and any(self.pose):
            return 'Recentering'
        return 'Motion detected' if max(map(abs,self.axes))>3 else 'Ready · tilt to test'


@contextmanager
def reader():
    with tempfile.TemporaryDirectory(prefix='gyrolab-') as folder:
        binary = str(Path(folder)/'motion')
        subprocess.run(['/usr/bin/clang',str(Path(__file__).with_suffix('.c')),
                        '-framework','IOKit','-framework','CoreFoundation','-o',binary],
                       check=True, capture_output=True, timeout=30)
        with subprocess.Popen([binary],stdout=subprocess.PIPE) as proc:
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
                        sensor.update(pending[8:57],timestamp)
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
