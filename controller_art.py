"""A small orthographic point renderer. Coordinates are in controller space."""
from functools import lru_cache
from math import cos, sin, sqrt

# Braille is a 2×4 dot grid per cell.
DOT = ((1, 2, 4, 64), (8, 16, 32, 128))
SHELL = ('57479c', '7865e1', 'a990ff', 'c7baff', 'f2ebff')
MINT = '51f4dc'
PINK = 'ff7ab7'


@lru_cache(maxsize=5)
def mesh(res, live=False):
    dx, dy = (-.54,.10) if live else (-1.07,-.32)
    pts = []
    # A convex central case blends into two angled, tapered grips.
    for iy in range(-res, res + 1):
        y = iy / res
        for ix in range(-2 * res, 2 * res + 1):
            x = ix / res
            a = abs(x)
            shell = 1 - (a / 1.54)**4 - ((y + .22) / .61)**4
            t = max(0, min(1, (y + .31) / .95))
            grip = 1 - ((a - 1.07 - .32*t) / (.55 - .20*t))**2 - ((y + .31 - .95*t) / (.58 - .23*t))**2
            d = max(shell, grip)
            if d <= 0:
                continue
            h = .34 * sqrt(d)
            shade = min(4, max(0, int(2.7 - y*1.8 - x*.5)))
            edge = d < 5 / res
            if edge or (ix + 2*iy) % (4 if y > .35 else 3) == 0:
                pts.append((x, y, h, SHELL[3 if edge else shade], 0))
            if edge:
                for k in range(1, 5):
                    pts.append((x, y, h - k*.10, SHELL[2 if k == 4 else 0], 0))
            # Recess the sticks and directional pad into the shell.
            if (min((a-.54)**2 + (y-.10)**2, (a-1.07)**2 + (y+.32)**2) < .29**2
                    or (a < .42 and -.55 < y < -.12)):
                pts.append((x, y, .355, None, 1))
            if ((abs(x-dx) < .075 and abs(y-dy) < .24) or
                    (abs(x-dx) < .24 and abs(y-dy) < .075)):
                pts.append((x, y, .445, MINT, 3))
            if .7 < a < 1.33 and -.94 < y < -.81:
                pts.append((x, y, .06, SHELL[2], 1))
            if a < .34 and abs(y+.36) < .035:
                pts.append((x, y, .39, MINT, 3))

    def ring(x, y, r, z, color, importance=4):
        n = max(12, int(8 * r * res))
        for i in range(n):
            u = 6.283185 * i / n
            pts.append((x+r*cos(u), y+r*sin(u), z, color, importance))
    for sign in (-1, 1):
        x, y = (-1.07,-.32) if live and sign < 0 else (sign*.54,.10)
        ring(x, y, .25, .37, SHELL[2])
        for k in range(4):
            ring(x, y, .18, .40+k*.04, SHELL[1], 2)
        ring(x, y, .18, .57, SHELL[4])
        ring(x, y, .12, .57, SHELL[3])
    for dx, dy, color in [(0,-1,'ffe293'), (1,0,PINK), (-1,0,'68cfff'), (0,1,MINT)]:
        for radius in (.095, .055, .02):
            ring(1.07+.20*dx, -.32+.20*dy, radius, .46, color)
    if live:
        for x,y in ((-.37,-.56),(.37,-.56),(-.17,-.14),(.17,-.14)):
            ring(x,y,.055,.42,SHELL[4])
    return pts


# Switch legends. The live view has the staggered sticks of the 2C.
LOCATIONS = {
    'A':(1.27,-.32), 'B':(1.07,-.12), 'X':(1.07,-.52), 'Y':(.87,-.32),
    '←':(-.71,.10), '→':(-.37,.10), '↑':(-.54,-.07), '↓':(-.54,.27),
    'L3':(-1.07,-.32), 'R3':(.54,.10), '−':(-.37,-.56), '+':(.37,-.56),
    'Home':(.17,-.14), 'Capture':(-.17,-.14),
    'L':(-.87,-.78), 'R':(.87,-.78), 'ZL':(-1.21,-.78), 'ZR':(1.21,-.78),
}


def highlights(pressed):
    for key in pressed:
        x,y = LOCATIONS[key]
        for i in range(-5,6):
            for j in range(-5,6):
                if i*i+j*j <= 25:
                    yield x+i*.022,y+j*.022,.60,'fff44f',9


@lru_cache(maxsize=48)
def project(cols, rows, frame=0, pose=None, pressed=()):
    """Rotate the mesh, keep the nearest sample per dot, then pack cells."""
    scale = min((cols*2-2)/3.72, (rows*4-1)/2.38)
    if scale < 2:
        return ()
    phase = frame * .09817477
    yaw = -.18 + .38*sin(phase)
    pitch = -.38 + .14*cos(phase)
    roll = -.085 + .055*sin(phase)
    if pose is not None:
        pitch, yaw, roll = pose
    if pose is not None:
        scale = min(scale, (rows*4-2)/(2.38+2.7*abs(sin(roll))))
    cy, sy, cp, sp, cr, sr = cos(yaw), sin(yaw), cos(pitch), sin(pitch), cos(roll), sin(roll)
    dots = {}
    from itertools import chain
    body = mesh(max(12, min(68, round(scale*1.05))), pose is not None)
    for x,y,z,color,priority in chain(body,highlights(pressed)):
        x,z = x*cy+z*sy, z*cy-x*sy
        y,z = y*cp-z*sp, y*sp+z*cp
        u = int(cols + scale*(x*cr-y*sr))
        v = int(rows*2 + scale*(x*sr+y*cr-.04))
        if not (0 <= u < cols*2 and 0 <= v < rows*4):
            continue
        old = dots.get((u,v))
        if not old or z > old[0]:
            dots[u,v] = z, color, priority
    cells = {}
    for (u,v), (_,color,priority) in dots.items():
        if not color:
            continue
        pos = (u//2, v//4)
        mask, ink, level = cells.get(pos, (0, None, -1))
        cells[pos] = mask | DOT[u%2][v%4], color if priority >= level else ink, max(priority,level)
    return tuple((x,y,chr(0x2800+mask),color) for (x,y),(mask,color,_) in cells.items())
