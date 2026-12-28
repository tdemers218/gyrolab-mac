"""A small orthographic point renderer. Coordinates are in controller space."""
from functools import lru_cache
from math import cos, sin, sqrt

# Braille is a 2×4 dot grid per cell.
DOT = ((1, 2, 4, 64), (8, 16, 32, 128))
MINT = '51f4dc'
PINK = 'ff7ab7'


MODELS = ('Ultimate 2C','Pro 3','SN30 Pro')
PALETTES = (
    ('466696','638ac0','88afe0','afd3fb','d9edff'),
    ('493989','7260c0','a08af5','cfbcff','f5edff'),
    ('495264','768397','a9b4c7','d2dce9','fbf8ee'),
)


def locations(model):
    classic = model != 0
    dx,dy = (-1.04,-.22) if classic else (-.50,-.04)
    fx,fy = (1.04,-.22) if classic else (1.03,-.52)
    buttons = {
        'L3':(-.55,.28) if classic else (-1.03,-.52),
        'R3':(.55,.28) if classic else (.50,-.04),
        '−':(-.17,-.18) if classic else (-.45,-.78),
        '+':(.17,-.18) if classic else (.45,-.78),
        'Home':(.79,.14) if classic else (0,-.78),
        'Capture':(-.79,.14) if classic else (-.23,-.52),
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


def blue_shell(res, loc):
    """Ultimate 2C. Front outline, rolled lip and ivory lower shell."""
    pts = []
    blue = PALETTES[0]
    for j in range(-res, int(1.23*res)+1):
        y = j/res
        for i in range(-2*res,2*res+1):
            x = i/res
            a = abs(x)
            # Broad face with rounded shoulders and a flat lower bridge.
            u,v = a-.93,abs(y+.30)-.17
            face = .54 - sqrt(max(0,u)**2+max(0,v)**2)-min(0,max(u,v))
            t = max(0,min(1,(y+.4)/1.21))
            mid = 1.01+.32*t
            handle = .488-.135*t-sqrt((a-mid)**2+(y+.4-1.21*t)**2)
            d = max(face,handle)+max(0,.25-abs(face-handle))**2
            if d < 0:
                continue
            bevel = sqrt(1-max(0,1-d/.265)**2)
            seam = -.065-.09*t*t
            z = seam+(.332+.035*t)*bevel
            edge = d < 1.1/res
            shade = min(4,max(0,int(1.15+2*bevel-.46*x-.56*y)))
            # The pale underside rolls round the outside and inner grip edges.
            if edge:
                for n in range(-5,6):
                    color = ('fff3df' if n<0 else blue[1]) if n else '243955'
                    if n==0 or n%2 or (i+j)%2:
                        pts.append((x,y,seam+n*.035,color,0))
            if d<.12 and (i+j)%3==0:
                pts.append((x,y,seam-.254*bevel,'bfc3d6',0))
            if ((x+1.03)**2+(y+.52)**2 < .285**2 or
                (x-.5)**2+(y+.04)**2 < .285**2 or
                (x+.5)**2+(y+.04)**2 < .345**2 or
                (x-1.03)**2+(y+.52)**2 < .375**2 or
                (a<.57 and -.94<y<-.45)):
                pts.append((x,y,z,None,1))
            elif edge or (i+2*j)%3==0:
                pts.append((x,y,z,blue[4 if edge else shade],1))

    def circle(x,y,z,r,ink,level=4):
        for k in range(max(16,int(8*r*res))):
            angle = 6.283185*k/max(16,int(8*r*res))
            pts.append((x+r*cos(angle),y+r*sin(angle),z,ink,level))

    for key in ('L3','R3'):
        x,y = loc[key]
        for r,z,c in ((.268,.30,blue[3]),(.232,.335,blue[1]),(.195,.30,'414b6c')):
            circle(x,y,z,r,c,2)
    for key in ('X','A','B','Y','−','+','Capture'):
        x,y = loc[key]
        r = .108 if key in 'XABY' else .076
        for scale,z,c in ((1,.305,'495478'),(.96,.346,'98a1c5'),(.75,.355,'c3cbee'),(.36,.36,'7889b8')):
            circle(x,y,z,r*scale,c)
    circle(.23,-.52,.33,.076,'a5b7e1')
    circle(0,-.52,.30,.015,'4c5b84')
    for r,c in ((.148,'4162f2'),(.113,'52dfff'),(.093,'bbfaff'),(.045,'3656ab')):
        circle(0,-.78,.33,r,c,8 if r==.113 else 6)
    # Beveled cross with a central thumb dimple.
    for i in range(-15,16):
        for j in range(-15,16):
            a,b = sorted((abs(i),abs(j)))
            if a>5:
                continue
            rim = b==15 or (a==5 and b>5)
            z = .382-.03*max(0,1-(a*a+b*b)/18)
            x,y = -.5+.02*i,-.04+.02*j
            if rim:
                pts.append((x,y,.316,'505a80',3))
            if rim or (i+j)%3==0:
                pts.append((x,y,z,'dde8ff' if rim else '8c9ec8',4))
    # USB-C recess and pair button on the shoulder edge.
    for i in range(-7,8):
        for j in range(-2,3):
            pts.append((i*.019,-1.024,j*.021-.037,'122039',7))
    for i in range(24):
        pts.append((.255+.04*cos(i*.262),-1.028,.04*sin(i*.262)-.04,blue[3],4))
    for n in range(4):
        for i in range(4):
            pts.append(((n-1.5)*.086+i*.01,.422,-.068,'82ff75' if n==0 else '536285',5))
    return pts


def blue_controls(sticks,pressed):
    for offset,sign,side in ((0,-1,'L'),(2,1,'R')):
        x,y = LOCATIONS[side+'3']
        dx,dy = sticks[offset:offset+2]
        clicked = side+'3' in pressed
        for r,t,c in ((.105,.1,'64769e'),(.09,.3,'bcbed5'),(.09,.5,'8890b4'),
                      (.184,.76,'747da0'),(.19,.88,'9faed2'),(.18,1,'e2eeff'),
                      (.14,1,'566697'),(.075,.93,'98a5cf')):
            for i in range(48):
                a = i*6.283185/48
                u,v = r*cos(a),r*sin(a)
                z = .29+(.225 if clicked else .28)*t-.27*(u*dx+v*dy)
                yield x+.165*dx*t+u,y+.165*dy*t+v,z,'fff44f' if clicked else c,9 if clicked else (6 if t==1 and r==.18 else 5)
        # Each shoulder is a stack of rounded blocks. The rear trigger curls down.
        for key,cx,width,top,bottom,ink in (
            (side,1.025,.374,.18,-.056,'c0d6f3'),
            ('Z'+side,1.165,.205,-.075,-.45,'8f9ec9'),
            ('',.785,.124,-.075,-.225,'e5e9f9')):
            down = key in pressed
            for i in range(-15,16):
                for j in range(13):
                    f,t = i/15,j/12
                    if abs(f)**5+abs(2*t-1)**5>1.4:
                        continue
                    x = sign*(cx+width*f)
                    y = -1.067+.09*f*f+.026*f+.065*down
                    if key.startswith('Z'):
                        y -= .085*t
                    if j in (0,12) or abs(i)==15:
                        shade = '384a70'
                    else:
                        shade = ink
                    yield x,y,top+(bottom-top)*t,'fff44f' if down else shade,9 if down else 3


@lru_cache(maxsize=9)
def mesh(res,model=0):
    loc = LAYOUTS[model]
    if model==0:
        return blue_shell(res,loc)
    palette = PALETTES[model]
    dx,dy = loc['↑'][0],loc['←'][1]
    fx,fy = loc['X'][0],loc['A'][1]
    pts = []
    for iy in range(-res, int(1.18*res) + 1):
        y = iy/res
        for ix in range(-2*res,2*res+1):
            x = ix/res
            a = abs(x)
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
    if model==1:
        ring(0,.075,.055,.43,MINT)
        for i in (-1,0,1):
            ring(.135*i,.31,.022,.41,MINT if i==0 else palette[3])
    return pts


def controls(sticks, pressed, model):
    if model==0:
        yield from blue_controls(sticks,pressed)
        return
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
                    yield x+i*.022,y+j*.022,.395 if not model else .60,'fff44f',9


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
    if model==0:
        # Bound the rotated silhouette, including combined pitch and yaw.
        span = (abs(sr*cy+cr*sp*sy)*1.7 + abs(cr*cp)*1.17
                + abs(sr*sy-cr*sp*cy)*.58)
        scale = min(scale,(2*rows-1)/(span+.04))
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
