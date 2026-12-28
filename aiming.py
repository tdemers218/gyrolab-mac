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
RADIUS = 3.5
SCORES = Path.home()/'Library/Application Support/GyroLab/scores.json'
YAW = {'source': .022, 'quake3': .022}


def scores():
    try:
        data = json.loads(SCORES.read_text())
        return {k:v for k,v in data.items() if k in MODES and type(v) is int and v>=0}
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

    def start(self,now):
        self.reset_aim()
        self.shots = self.hits = 0
        self.deadline = now+DURATION
        self.target = (12.,-6.)
        self.result = ''

    def finish(self,now):
        if self.deadline is None or now<self.deadline:
            return
        self.target = self.deadline = None
        mode = MODES[self.mode]
        self.best[mode] = max(self.best.get(mode,0),self.hits)
        self.result = f'{self.hits}/{self.shots} hits · Best {self.best[mode]}'
        try:
            save_score(mode,self.hits)
        except OSError:
            self.result += ' (session)'

    def tick_aim(self,now,dt,rates):
        self.finish(now)
        pressed = 'ZR' in self.buttons
        fire = pressed and not self.trigger
        self.trigger = pressed
        idx = 0 if self.mode in (2,4) else 2
        x,y = self.sticks[idx:idx+2] if self.mode else (0.,0.)
        mag = math.hypot(x,y)
        self.held = min(1.,self.held+dt) if mag>.9 else 0.
        stick = self.speed*min(1.,mag)**self.curve*(1+self.boost*self.held)/(mag or 1.)
        for i,rate in enumerate(rates):
            self.physical[i] += rate*dt
            gyro = rate*self.gain if self.mode in (0,3,4) else 0.
            delta = dt*(gyro+(x,y)[i]*stick)
            self.turn[i] += delta
            self.degrees[i] = min(LIMIT[i],max(-LIMIT[i],self.degrees[i]+delta))
        if fire and self.target is not None:
            self.shots += 1
            if math.dist(self.degrees,self.target)<=RADIUS:
                self.hits += 1
                # Alternate sides to prevent repeated hits at one position.
                self.target = (random.uniform(6,22)*(-1 if self.target[0]>0 else 1),
                               random.uniform(-12,12))

    def preference(self):
        return {k:getattr(self,k) for k in ('gain','speed','curve','boost','mode','model',
            'auto','show_aim','peak','degrees','physical','turn','options','result','best','trigger','hits','shots','target')}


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
