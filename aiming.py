"""Angular aim simulation, timed target practice and sensitivity matching."""
import json
import math
import os
from pathlib import Path
import random
import tempfile

MODES = ('Gyro', 'Right', 'Left', 'Gyro+R', 'Gyro+L')
LIMIT = (28.,18.)
DURATION = 30
LEVELS = ('Easy', 'Normal', 'Hard')
RADII = (5., 3.5, 2.)
SCORE_KEYS = set(MODES) | {f'{level}/{mode}' for level in LEVELS for mode in MODES}
SCORES = Path.home()/'Library/Application Support/GyroLab/scores.json'
YAW = {'source': .022, 'quake3': .022}


def scores():
    try:
        data = json.loads(SCORES.read_text())
        return {k:v for k,v in data.items() if k in SCORE_KEYS and type(v) is int and v>=0}
    except (OSError, ValueError, AttributeError):
        return {}


def save_score(mode, hits):
    table = scores()
    if hits <= table.get(mode,0):
        return
    table[mode] = hits
    SCORES.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w', dir=SCORES.parent, delete=False) as f:
        json.dump(table,f)
    os.replace(f.name,SCORES)


class Aim:
    def __init__(self):
        self.gain = 1.
        self.speed = 90.
        self.curve = 1.
        self.boost = 0.
        self.held = 0.
        self.mode = 0
        self.level = 1
        self.position = [0., 0.]
        self.phase = 0.
        self.model = 0
        self.options = False
        self.reset_aim()
        self.trigger = False
        self.deadline = None
        self.target = None
        self.hits = self.shots = 0
        self.result = ''
        self.best = scores()

    def reset_aim(self):
        self.degrees = [0.,0.]
        self.turn = [0.,0.]
        self.physical = [0.,0.]
        self.held = 0.

    @property
    def aim(self):
        return [v/r for v,r in zip(self.degrees,LIMIT)]

    @property
    def training_mode(self):
        # Add right-stick aiming to the default gyro preview during practice.
        return self.mode or 3

    @property
    def score_key(self):
        return f'{LEVELS[self.level]}/{MODES[self.training_mode]}'

    @property
    def radius(self):
        return RADII[self.level]

    @property
    def ring(self):
        x,y = self.target
        sway = 3*math.sin(self.phase) if self.level == 2 else 0.
        return x-self.position[0], y-self.position[1]+sway

    def walk(self,dt):
        offset = 2 if self.training_mode in (2,4) else 0
        axes = self.sticks[offset:offset+2]
        length = math.hypot(*axes)
        if length > .08:
            for i,limit in enumerate((6.,4.)):
                step = axes[i]*dt*18/max(1.,length)
                self.position[i] = max(-limit,min(limit,self.position[i]+step))
        self.phase += dt*2.6

    def start(self,now):
        self.position = [0.,0.]
        self.phase = 0.
        self.reset_aim()
        self.shots = self.hits = 0
        self.deadline = now+DURATION
        self.target = (12.,-6.)
        self.result = ''

    def finish(self,now):
        if self.deadline is None or now<self.deadline:
            return
        self.target = self.deadline = None
        mode = self.score_key
        self.best[mode] = max(self.best.get(mode,0),self.hits)
        self.result = f'{LEVELS[self.level]} · {self.hits}/{self.shots} hits · Best {self.best[mode]}'
        try:
            save_score(mode,self.hits)
        except OSError:
            self.result += ' (session)'

    def tick_aim(self,now,dt,rates):
        self.finish(now)
        pressed = 'ZR' in self.buttons
        fire = pressed and not self.trigger
        self.trigger = pressed
        mode = self.mode
        if self.target is not None:
            mode = self.training_mode
            self.walk(dt)
        idx = 0 if mode in (2,4) else 2
        x,y = self.sticks[idx:idx+2] if mode else (0.,0.)
        mag = math.hypot(x,y)
        self.held = min(1.,self.held+dt) if mag>.9 else 0.
        stick = self.speed*min(1.,mag)**self.curve*(1+self.boost*self.held)/(mag or 1.)
        for i,rate in enumerate(rates):
            self.physical[i] += rate*dt
            gyro = rate*self.gain if mode in (0,3,4) else 0.
            delta = dt*(gyro+(x,y)[i]*stick)
            self.turn[i] += delta
            self.degrees[i] = min(LIMIT[i],max(-LIMIT[i],self.degrees[i]+delta))
        if fire and self.target is not None:
            self.shots += 1
            if math.dist(self.degrees,self.ring)<=self.radius:
                self.hits += 1
                # Alternate sides to prevent repeated hits at one position.
                self.target = (random.uniform(7,17)*(-1 if self.target[0]>0 else 1),
                               random.uniform(-9,9))

    def preference(self):
        return {k:getattr(self,k) for k in ('gain','speed','curve','boost','mode','model',
            'auto','show_aim','peak','degrees','physical','turn','options','result','best','trigger','hits','shots','target','level','position','phase')}


def match(args):
    """Estimate a single linear setting using a measured turn or mouse counts."""
    def positive(value):
        if value is None or not math.isfinite(value) or value<=0:
            raise ValueError('Use positive finite measurements.')
        return value
    target = positive(args.target)
    if args.fov:
        if not all(0 < f < 180 for f in args.fov):
            raise ValueError('Use horizontal fields of view between 0 and 180 degrees.')
        a,b = (math.tan(math.radians(f)/2) for f in args.fov)
        target *= b/a
        print('Approximate screen-center match using effective FOV, including zoom.')
    setting = positive(args.setting)
    if args.game not in YAW and args.zoom != 1:
        raise ValueError('For measured matches use the observed turn at the desired zoom. Omit --zoom.')
    if args.game in YAW:
        if args.counts is None:
            raise ValueError('Provide --counts with the number of mouse counts for the reference turn.')
        counts = positive(args.counts)
        yaw = YAW[args.game]
        new = target/(counts*yaw*positive(args.zoom))
        print(f'{args.game} · default mouse yaw {yaw}°/count at sensitivity 1')
        print(f'Current turn {setting*counts*yaw*args.zoom:.2f}° · Suggested sensitivity {new:.5g}')
        print(f'Steam Input gyro as mouse · {360/(yaw*new*args.zoom):.1f} dots per 360° at this setting')
    else:
        if args.observed is None:
            raise ValueError('Provide --observed with the turn measured in the destination game.')
        observed = positive(args.observed)
        new = setting*target/observed
        print(f'{args.game} · Estimated setting {new:.5g} for {target:.2f}°')
        if args.game=='stick':
            print(f'Full-stick average {target/positive(args.seconds):.2f}°/s over {args.seconds:g}s')
        else:
            print(f'Gyro scale {target/positive(args.physical):.3f}× for a {args.physical:g}° physical turn')
    print('Repeat the test at the same speed and zoom. Curves, acceleration and turn caps can change the result.')
