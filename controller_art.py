"""A small orthographic point renderer. Coordinates are in controller space."""
from functools import lru_cache
from math import cos, sin, sqrt

# Braille is a 2×4 dot grid per cell.
DOT = ((1, 2, 4, 64), (8, 16, 32, 128))
MINT = '51f4dc'
PINK = 'ff7ab7'


MODELS = ('Ultimate 2C','Pro 3','SN30 Pro')
PALETTES = (
    ('214d76','357bad','57b5ed','8edcff','d8f6ff'),
    ('493989','7260c0','a08af5','cfbcff','f5edff'),
    ('495264','768397','a9b4c7','d2dce9','fbf8ee'),
)


def locations(model):
    classic = model != 0
    dx,dy = (-1.04,-.22) if classic else (-.52,.075)
    fx,fy = (1.04,-.22) if classic else (1.06,-.31)
    buttons = {
        'L3':(-.55,.28) if classic else (-1.06,-.31),
        'R3':(.55,.28) if classic else (.52,.075),
        '−':(-.17,-.18) if classic else (-.43,-.49),
        '+':(.17,-.18) if classic else (.43,-.49),
        'Home':(.79,.14) if classic else (0,-.55),
        'Capture':(-.79,.14) if classic else (-.23,-.22),
    }
    for arrow,face,x,y in [('←','Y',-1,0),('→','A',1,0),('↑','X',0,-1),('↓','B',0,1)]:
        buttons[arrow] = dx+.18*x,dy+.18*y
        buttons[face] = fx+.23*x,fy+.22*y
    for side,sign in [('L',-1),('R',1)]:
        buttons[side] = sign*1.05,-.885
        buttons['Z'+side] = sign*1.05,-1.045
    return buttons


LAYOUTS = tuple(locations(i) for i in range(len(MODELS)))
LOCATIONS = LAYOUTS[0]


@lru_cache(maxsize=9)
def mesh(res,model=0):
    loc = LAYOUTS[model]
    palette = PALETTES[model]
    dx,dy = loc['↑'][0],loc['←'][1]
    fx,fy = loc['X'][0],loc['A'][1]
    pts = []
    for iy in range(-res, int(1.18*res) + 1):
        y = iy/res
        for ix in range(-2*res,2*res+1):
            x = ix/res
            a = abs(x)
            if model == 0:
                # A sloping top bridge flowing into splayed, tapered handles.
                t = max(0,min(1,(y+.31)/.93))
                bridge = 1-(a/1.46)**4-((y+.285)/.54)**4
                grip = 1-((a-1.04-.32*t)/(.54-.19*t))**2-((y+.31-.93*t)/(.55-.21*t))**2
                d = max(bridge,grip)
                seam = abs(a-(.86+.51*(y+.01)))<.018 and y>.03
            else:
                # Stadium-shaped fascia and two projecting stick wells.
                fascia = 1-(max(0,a-1.02)/.64)**2-((y+.21)/.61)**2
                well = 1-((a-.55)/.34)**2-((y-.28)/.34)**2
                d = max(fascia,well)
                if model == 1:
                    t = max(0,min(1,(y+.16)/.93))
                    grip = 1-((a-1.12-.205*t)/(.51-.15*t))**2-((y+.16-.93*t)/(.52-.16*t))**2
                    d = max(d,grip)
                seam = abs(fascia)<.07 and well<0
            if d<=0:
                continue
            h = .34*sqrt(d)
            edge = d<2.6/res
            shade = min(4,max(0,int(2.8-1.6*y-.48*x)))
            if edge or seam or (ix+2*iy)%(4 if y>.35 else 3)==0:
                pts.append((x,y,h,palette[3 if edge or seam else shade],0))
            if edge:
                for k in range(1,5):
                    pts.append((x,y,h-k*.09,palette[2 if k==4 else 0],0))
            if ((x-dx)**2+(y-dy)**2 < .32**2 or (x-fx)**2+(y-fy)**2 < .36**2
                    or any((x-u)**2+(y-v)**2<.27**2 for u,v in (loc['L3'],loc['R3']))
                    or (a<.38 and -.49<y<-.035)):
                pts.append((x,y,.355,None,1))
            if ((abs(x-dx)<.078 and abs(y-dy)<.25) or
                    (abs(x-dx)<.25 and abs(y-dy)<.078)):
                pts.append((x,y,.445,MINT if not model else palette[4],3))

    def ring(x,y,r,z,color,importance=4):
        n = max(12,int(8*r*res))
        for i in range(n):
            u = 6.283185*i/n
            pts.append((x+r*cos(u),y+r*sin(u),z,color,importance))

    for key in ('L3','R3'):
        ring(*loc[key],.26,.37,palette[2])
        ring(*loc[key],.23,.38,palette[0])
    if model:
        ring(dx,dy,.32,.36,palette[1])
        ring(fx,fy,.37,.36,palette[1])
    for key,color in zip('XAYB',('ffe293',PINK,'68cfff',MINT)):
        for radius in (.095,.056,.018):
            ring(*loc[key],radius,.46,color)
    for key in ('−','+','Capture','Home'):
        x,y=loc[key]
        if model and key in ('−','+'):
            for i in range(-6,7):
                ring(x+i*.012,y-i*.009,.033,.43,palette[4])
        else:
            ring(x,y,.06,.42,palette[4])
    if model!=2:
        # Inner remappable shoulder buttons, decorative in Switch HID mode.
        for sign in (-1,1):
            for i in range(-6,7):
                for j in range(4):
                    pts.append((sign*(.56+i*.019),-.89+j*.018,.15,palette[4],4))
    if model==0:
        ring(0,-.55,.105,.43,MINT)
        ring(.23,-.22,.06,.42,palette[4])
        ring(0,-.22,.05,.42,palette[3])
    if model==1:
        ring(0,.075,.055,.43,MINT)
        for i in (-1,0,1):
            ring(.135*i,.31,.022,.41,MINT if i==0 else palette[3])
    return pts


def controls(sticks, pressed, model):
    palette = PALETTES[model]
    for side, offset in (('L',0),('R',2)):
        x,y = LAYOUTS[model][side+'3']
        dx,dy = sticks[offset:offset+2]
        clicked = side+'3' in pressed
        height = .54 if clicked else .60
        # Pivot above the stationary socket. Move the cap and click light together.
        for radius,t,color in ((.08,.35,palette[1]),(.16,.82,palette[2]),
                               (.18,1,palette[4]),(.12,1,MINT),(.045,1,MINT)):
            for i in range(48):
                a = i*6.283185/48
                u,v = radius*cos(a),radius*sin(a)
                z = .38+(height-.38)*t-.26*(u*dx+v*dy)
                yield (x+.18*dx*t+u,y+.18*dy*t+v,z,
                       'fff44f' if clicked else color,9 if clicked else 5)

        # Front bumper and rear trigger share a shoulder, at different depths.
        for trigger in (True,False):
            name = ('Z' if trigger else '')+side
            cx,cy = LAYOUTS[model][name]
            down = name in pressed
            ink = 'fff44f' if down else (PINK if trigger else MINT)
            width = .23 if trigger else .32
            for i in range(-16,17):
                f = i/16
                for j in range(6):
                    x = cx+width*f
                    y = cy+.055*f*f+j*.018
                    z = (-.20 if trigger else .15)+j*.018
                    yield x,y+(.04 if down else 0),z,ink,9 if down else 4


def highlights(pressed,model):
    for key in pressed:
        if key in ('L','R','ZL','ZR','L3','R3'):
            continue
        x,y = LAYOUTS[model][key]
        for i in range(-5,6):
            for j in range(-5,6):
                if i*i+j*j <= 25:
                    yield x+i*.022,y+j*.022,.60,'fff44f',9


@lru_cache(maxsize=48)
def project(cols, rows, frame=0, pose=None, pressed=(), sticks=(0,0,0,0), model=0):
    """Rotate the mesh, keep the nearest sample per dot, then pack cells."""
    scale = min((cols*2-2)/3.72, (rows*4-1)/2.54)
    if scale < 2:
        return ()
    phase = frame * .09817477
    yaw = -.18 + .38*sin(phase)
    pitch = -.38 + .14*cos(phase)
    roll = -.085 + .055*sin(phase)
    if pose is not None:
        pitch, yaw, roll = pose
    else:
        sticks = (.8*sin(phase),.8*cos(phase),.65*cos(phase*2),.55*sin(phase*2))
    if pose is not None:
        scale = min(scale, (rows*4-2)/(2.54+2.7*abs(sin(roll))))
    cy, sy, cp, sp, cr, sr = cos(yaw), sin(yaw), cos(pitch), sin(pitch), cos(roll), sin(roll)
    dots = {}
    from itertools import chain
    body = mesh(max(12, min(68, round(scale*1.05))),model)
    for x,y,z,color,priority in chain(body,controls(sticks,pressed,model),highlights(pressed,model)):
        x,z = x*cy+z*sy, z*cy-x*sy
        y,z = y*cp-z*sp, y*sp+z*cp
        u = int(cols + scale*(x*cr-y*sr))
        v = int(rows*2 + scale*(x*sr+y*cr+.04))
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
