"""Physical Switch controls for the terminal only. Never inject system input."""
import subprocess
import time
from contextlib import ExitStack

from motion import reader

ARROWS = {'↑':'up','↓':'down','←':'left','→':'right'}
MAIN = {'B':'enter','A':'esc','X':'g','Y':'m','L':'tab','R':'tab',
        '−':'?', '+':'l','L3':'r','R3':'p', **ARROWS}
LAB = {'−':'esc','+':'b','X':'s','Y':'i','R':'c','↑':'d','↓':'t',
       '←':'a','→':'m','L':'r','R3':'p'}
TUNE = ('-+', '[]', ',.', ";'")


class Navigation:
    def __init__(self):
        self.direction = ''
        self.repeat = 0.
        self.ready = False
        self.row = 0

    def key(self, sensor, context, now):
        # Discard input accumulated during a redraw, job or reader restart.
        pressed = set(sensor.presses)
        sensor.presses.clear()
        if sensor.last is None or now-sensor.last > .25:
            self.ready = False
            return ''
        x,y = sensor.sticks[:2]
        if not self.ready:
            self.ready = not sensor.buttons and max(abs(x),abs(y)) < .45
            return ''
        direction = next((b for b in ARROWS if b in sensor.buttons), '')
        if not direction and context in ('main','tune') and max(abs(x),abs(y)) > .55:
            direction = ('←' if x<0 else '→') if abs(x)>abs(y) else ('↑' if y<0 else '↓')
        if direction != self.direction:
            self.direction = direction
            self.repeat = now+.4
            if direction:
                pressed.add(direction)
        elif direction and now>=self.repeat and context in ('main','tune'):
            if context=='tune' or direction in ('↑','↓'):
                pressed.add(direction)
            self.repeat = now+.12
        if context == 'tune':
            if '↑' in pressed or '↓' in pressed:
                self.row = (self.row + (1 if '↓' in pressed else -1)) % len(TUNE)
            sensor.tune_row = self.row
            if '←' in pressed or '→' in pressed:
                return TUNE[self.row][int('→' in pressed)]
            mapping = {'A':'esc','B':'enter','X':'s','Y':'i','R':'c','−':'esc'}
        elif context == 'train':
            mapping = {'+':'b','−':'b','R':'c'}
        elif context == 'lab':
            mapping = LAB
        elif context == 'main':
            mapping = MAIN
        elif context == 'confirm':
            # A separate, deliberate press is required for installation actions.
            mapping = {'A':'esc','+':'y'}
        elif context in ('source','notice'):
            mapping = {'A':'esc','B':'enter'}
        else:
            return ''
        return next((key for button,key in mapping.items() if button in pressed), '')


class MenuPad:
    def __init__(self):
        self.stack = ExitStack()
        self.poll = None
        self.retry = 0.

    def close(self):
        self.stack.close()
        self.poll = None

    def read(self, enabled, mode):
        if not enabled:
            self.close()
            return ''
        now = time.clock_gettime(time.CLOCK_MONOTONIC)
        if not self.poll and now < self.retry:
            return ''
        try:
            if not self.poll:
                self.keys = Navigation()
                self.poll = self.stack.enter_context(reader(nav=True))
            return self.keys.key(self.poll(),mode,now)
        except (ValueError, OSError, subprocess.SubprocessError):
            self.close()
            self.retry = now+5
            return ''
