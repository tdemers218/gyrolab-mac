"""Full-screen terminal workspace. The renderer has no terminal side effects."""
import os
import select
import shutil
import subprocess
import sys
import tempfile
import termios
import textwrap
import time
import tty
import unicodedata
from functools import lru_cache
from pathlib import Path

from controller_art import DOT, project

ESC = '\033['
RESET = ESC + '0m'
BASE, PANEL, NAV, BAR = '10101d', '1c1c30', '161626', '24223c'
INK, MUTED, DIM = 'f6f4ff', 'bab8d5', '8885ab'
MINT, PURPLE, HOT, WARN = '5bf5d6', 'b7a1ff', 'ff86bd', 'ffd188'
PAD = ('057E:2009', 'Bluetooth', '5')
REPORT = 'https://github.com/tdemers218/gyrolab-mac/issues/new?template=controller.yml'
ITEMS = [
    ('Launch Steam', 'Open Steam with the gyro patch.', 'steam'),
    ('Controllers', 'Inspect connected gamepads and their HID usage.', 'doctor'),
    ('Build patch', 'Download verified sources and compile a local module.', 'build'),
    ('Set up copy', 'Create a separate Steam installation for testing.', 'setup'),
    ('Restore', 'Restore the original module and WineBus settings in the test copy.', 'restore'),
    ('Contribute', 'Open a controller report on GitHub. Nothing is sent automatically.', 'report'),
]
ICONS = ('▶', '◈', '◆', '✚', '↶', '↗')
ROOT = Path(__file__).resolve().parent
ERRORS = (ValueError, OSError, subprocess.SubprocessError)


@lru_cache(maxsize=512)
def style(fg, bg, bold):
    def color(code, value):
        return ESC + str(code) + ';2;' + ';'.join(map(str, bytes.fromhex(value))) + 'm'
    return RESET + color(38, fg) + color(48, bg) + (ESC + '1m' if bold else '')


def clean(value):
    return ''.join(c for c in str(value) if c.isprintable() and not unicodedata.combining(c))


class Screen:
    def __init__(self, width, height):
        self.targets = []
        self.wheel = False
        self.w = max(1, width - 1)
        self.h = max(1, height)
        self.lines = [[(' ', INK, BASE, False)] * self.w for _ in range(self.h)]

    def target(self,x,y,width,height,key):
        if key:
            self.targets.append((x,y,width,height,key))

    def mouse(self,button,x,y):
        if button in (64,65) and self.wheel:
            return 'up' if button==64 else 'down'
        if button==0:
            for a,b,w,h,key in reversed(self.targets):
                if a<=x<a+w and b<=y<b+h:
                    return key
        return ''

    def toolbar(self,top,entries):
        space = self.w-4-sum(len(label) for label,key in entries)
        x = 2
        y = top+(self.h-top-1)//2
        for i,(label,key) in enumerate(entries):
            if i:
                x += space*i//(len(entries)-1) - space*(i-1)//(len(entries)-1)
            self.put(x,y,label,MUTED,BAR)
            self.put(x,y,label[0],MINT,BAR,True)
            self.target(x,top,len(label),self.h-top,key)
            x += len(label)

    def put(self, x, y, text, fg=INK, bg=BASE, bold=False, limit=None):
        if not 0 <= y < self.h or x < 0:
            return
        end = min(self.w, x + limit) if limit is not None else self.w
        for c in clean(text):
            n = 2 if unicodedata.east_asian_width(c) in ('W', 'F') else 1
            if x+n > end:
                break
            self.lines[y][x] = (c, fg, bg, bold)
            if n == 2:
                self.lines[y][x+1] = ('', fg, bg, bold)
            x += n

    def fill(self, x, y, w, h, bg):
        for row in range(max(0,y), min(y+h,self.h)):
            self.lines[row][x:x+w] = [(' ', INK, bg, False)] * w

    def encode(self):
        plain = 'NO_COLOR' in os.environ
        lines = []
        for line in self.lines:
            parts, prev = [], None
            for c, fg, bg, bold in line:
                attr = (fg,bg,bold)
                if c == ' ' and prev and prev[1] == bg:
                    attr = prev
                if not plain and attr != prev:
                    parts.append(style(*attr))
                prev = attr
                parts.append(c)
            lines.append(''.join(parts) + ('' if plain else RESET))
        return '\n'.join(lines)


def readiness(info, selected):
    module = info['module']
    installed = module in ('Installed', 'Pilot installed')
    if selected in (1,5):
        return ''
    if module in ('Unsupported engine', 'No wrapper', 'Multiple wrappers', 'Check installation'):
        return info.get('reason') or 'Check the selected installation before continuing.'
    if selected == 0 and not installed:
        return 'Select 4 to set up a copy.' if module == 'Built locally' else 'Select 3 to build the patch first.'
    if selected == 3 and info.get('copy'):
        return 'A test copy already exists. Setup will never overwrite it.'
    if selected == 3 and not info.get('built', module == 'Built locally'):
        return 'Select 3 to build the patch first.'
    if selected == 4 and module == 'Pilot installed':
        return 'Use the original pilot rollback script for this installation.'
    if selected == 4 and not installed:
        return 'There is no installed test copy to restore.'
    if selected == 3 or (selected == 0 and info.get('sika')):
        if PAD not in info['devices']:
            return 'Connect a Switch controller over Bluetooth first.'
    return ''


def layout(width, height, selected, info, frame=0, paused=False, dialog=None):
    s = Screen(width,height)
    w,h = s.w,s.h
    if w < 51 or h < 16:
        s.put(0,0,'GyroLab   /   Resize to 52 × 16', MINT)
        s.put(0,1,'Q  Quit', MUTED)
        return s
    s.wheel = True
    tight = h < 22
    left = max(19, min(32, w//4))
    top = 2 if tight else 3
    foot = h - (1 if tight else 3)
    end = foot - 1
    sep = 2 if w < 75 else 3
    sika = info.get('sika',False)
    devices = info['devices']
    found = PAD in devices
    title, desc, action = ITEMS[selected]
    accent = HOT if selected == 4 else MINT
    s.fill(0,0,w,top,BAR)
    line = 0 if tight else 1
    s.put(2,line,'◈  GYROLAB', INK, BAR, True)
    if w >= 85:
        s.put(14,line,'/  MAC',PURPLE,BAR)
    x = left + 1
    for i,name in enumerate(('CrossOver','Sikarugir')):
        active = i == sika
        s.put(x,line,('▸ ' if active else '  ')+name+' ',BASE if active else MUTED,
              PURPLE if active else BAR,active)
        s.target(x,0,12,top,'tab' if not active else None)
        x += 13
    if w >= 74:
        status = '● Bluetooth' if found else ('● USB' if devices else '○ No device')
        if not found and devices:
            status = '● HID device'
        s.put(w-len(status)-3,line,status,MINT if found else WARN,BAR,True)
    s.fill(0,top,left,foot-top,NAV)
    roomy = h >= 28
    y = top + (1 if h >= 20 else 0)
    for idx,(label,_,_) in enumerate(ITEMS):
        if idx in (0,2,5):
            if idx and not tight:
                y += 1
            s.put(2,y,{0:'PLAY',2:'INSTALLATION',5:'COMMUNITY'}[idx],DIM,NAV,True)
            y += 1
        active = idx == selected
        bg = PURPLE if active else NAV
        s.fill(1,y,left-2,1,bg)
        s.put(1,y,'▸' if active else ' ',BASE,bg,True)
        s.put(2,y,str(idx+1),BASE if active else DIM,bg)
        if left >= 23:
            s.put(5,y,ICONS[idx],BASE if active else PURPLE,bg,True)
        s.put(7 if left >= 23 else 4,y,label,BASE if active else INK,bg,active)
        s.target(1,y,left-2,1,str(idx+1))
        y += 2 if roomy else 1
    if y <= end-3:
        s.put(2,end-3,'QUICK LAUNCH',DIM,NAV,True)
        s.put(2,end-2,'gyrolab steam',MUTED,NAV,limit=left-3)
        s.put(2,end-1,'  --sikarugir' if sika else '',PURPLE,NAV,limit=left-3)
    right = w-left
    # A separate hardware pane appears when both columns have enough space.
    split = right >= 74
    art_x = left + (right*47//100 if split else 0)
    aw = w-art_x
    ah = foot-top if split else max(5,foot-top-(8 if tight else 9))
    ah -= 2
    s.target(art_x,top,aw,ah+1,'g')
    if ah >= 5:
        for a,b,ch,c in project(aw,ah,frame):
            s.put(art_x+a,top+b,ch,c)
        if aw >= 52 and ah >= 10:
            for a,b,ch in [(2,1,'╭'),(aw-4,1,'╮'),(2,ah-2,'╰'),(aw-4,ah-2,'╯')]:
                s.put(art_x+a,top+b,ch,'514c78')
            if paused:
                s.put(art_x+5,top+1,'Ⅱ',MUTED)
    dev = PAD if found else (devices[0] if devices else None)
    detail = (dev[0]+'  ·  '+dev[1]+'  ·  HID 1/'+dev[2]) if dev else 'Connect a controller'
    dy = top+ah
    s.put(art_x+max(1,(aw-len(detail))//2),dy,detail,MINT if found else WARN,limit=aw-1)
    x = left+sep
    cw = (art_x if split else w) - x - sep
    row = top+1 if split else dy+1
    if split:
        s.put(x,row,'PROFILE    /    '+('EXPERIMENTAL' if sika else 'CROSSOVER'),PURPLE,BASE,True)
        row += 2
    warning = readiness(info, selected)
    if selected == 1:
        s.put(x,row,f'GAMEPADS    /    {len(devices):02}',PURPLE,BASE,True)
        row += 1
        offset = info.get('offset',0)
        for vid,bus,usage in devices[offset:offset+max(0,end-row-1)]:
            s.put(x,row,f'{vid}   {bus:<10}  1/{usage}',INK,limit=cw)
            row += 1
        if not devices:
            s.put(x,row,'Scan repeats automatically.',MUTED,limit=cw)
    else:
        if not tight or split:
            s.put(x,row,info['bottle'],INK,BASE,True,limit=cw)
            row += 1
        s.put(x,row,info['module']+'  ·  '+info['engine'],PURPLE,limit=cw)
        row += 1
        if split or (not tight and h>=24):
            row += 1
        if selected == 0:
            desc = 'Quit other Steam sessions before switching profiles.' if sika else 'Open Windows Steam with Bluetooth gyro support.'
        message = info.get('error') or warning or desc
        for part in textwrap.wrap(clean(message),cw)[:max(0,end-row-1)]:
            s.put(x,row,part,WARN if warning or info.get('error') else MUTED)
            row += 1
        if split and end-row >= 6:
            s.put(x,row+2,'CONTROLLER',DIM,BASE,True)
            s.put(x,row+3,'Switch HID detected' if found else 'Waiting for Switch HID',MINT if found else WARN)
            s.put(x,row+4,'G  Test gyro and buttons',MUTED)
            s.target(x,row+4,24,1,'g')
    s.target(x,end-1,cw,1,'enter')
    s.fill(x,end-1,cw,1,accent if not warning else BAR)
    s.put(x+1,end-1,'ENTER  '+title,BASE if not warning else WARN,accent if not warning else BAR,True,limit=cw-1)
    s.fill(0,foot,w,h-foot,BAR)
    entries = [('G Gyro','g'),('R Scan','r'),('P Play' if paused else 'P Pause','p'),
               ('? Help','?'),('Q Quit','q')]
    if w>=65:
        entries.insert(0,('Tab Profile','tab'))
    if w>=80:
        entries.insert(0,('↑↓ Move',None))
    s.toolbar(foot,entries)
    if dialog:
        overlay(s, dialog)
    return s


def render(width,height,selected,info,**kwargs):
    return layout(width,height,selected,info,**kwargs).encode()


def overlay(s, dialog):
    s.targets.clear()
    s.wheel = False
    title, body, hint, color = dialog
    width = min(s.w-4, max(48, s.w*2//3))
    lines = []
    for line in body.split('\n'):
        lines.extend(textwrap.wrap(clean(line), width-6) or [''])
    lines = lines[:s.h-8]
    height = len(lines)+6
    x,y = (s.w-width)//2,(s.h-height)//2
    s.fill(x-1,y-1,width+2,height+2,BASE)
    s.fill(x,y,width,height,PANEL)
    s.put(x,y,'━'*width,color,PANEL)
    s.put(x+3,y+1,title,color,PANEL,True,limit=width-6)
    for i,line in enumerate(lines):
        s.put(x+3,y+3+i,line,INK,PANEL,limit=width-6)
    col = x+3
    for label in hint.split('    '):
        key = {'Enter':'enter','Esc':'esc','Y':'y'}.get(label.split()[0])
        s.put(col,y+height-2,label,color,PANEL,True,limit=x+width-col-1)
        s.target(col,y+height-2,len(label),1,key)
        col += len(label)+4


def mouse_key(seq,view):
    if view is None or shutil.get_terminal_size() != (view.w+1,view.h):
        return ''
    if seq.startswith(b'\x1b[<') and seq.endswith(b'M'):
        try:
            button,col,row = map(int,seq[3:-1].split(b';'))
        except ValueError:
            return ''
        return view.mouse(button,col-1,row-1)
    if seq.startswith(b'\x1b[M') and len(seq)==6:
        return view.mouse(seq[3]-32,seq[4]-33,seq[5]-33)
    return ''


def read_key(timeout,view=None):
    fd = sys.stdin.fileno()
    if not select.select([fd], [], [], timeout)[0]:
        return ''
    ch = os.read(fd, 1)
    if not ch or ch == b'\x04':
        raise EOFError
    if ch == b'\x1b':
        if select.select([fd], [], [], .035)[0]:
            ch += os.read(fd, 1)
            if ch in (b'\x1b[', b'\x1bO'):
                while len(ch)<40 and select.select([fd], [], [], .035)[0]:
                    ch += os.read(fd, 1)
                    if ch.startswith(b'\x1b[M'):
                        if len(ch)==6:
                            break
                        continue
                    if 64 <= ch[-1] <= 126:
                        break
        if ch.startswith((b'\x1b[<', b'\x1b[M')):
            return mouse_key(ch,view)
        return {b'A':'up', b'B':'down', b'C':'right', b'D':'left'}.get(ch[-1:], 'esc')
    if ch in (b'\r', b'\n'):
        return 'enter'
    if ch in (b'\x7f', b'\x08'):
        return 'back'
    if ch == b'\t':
        return 'tab'
    return ch.decode('ascii','ignore')


def reduced_motion():
    if 'GYROLAB_REDUCE_MOTION' in os.environ:
        return os.environ['GYROLAB_REDUCE_MOTION'] != '0'
    if sys.platform == 'darwin':
        result = subprocess.run(['defaults','read','com.apple.universalaccess','reduceMotion'],
                                capture_output=True, text=True)
        return result.stdout.strip() == '1'
    return False


def draw(view, old, resized):
    lines = view.encode().split('\n')
    parts = [ESC+'2J'] if resized else []
    for i,line in enumerate(lines):
        if resized or i >= len(old) or line != old[i]:
            parts.extend((ESC+str(i+1)+';1H',line))
    if parts:
        sys.stdout.write(''.join(parts))
        sys.stdout.flush()
    return lines


def task_args(action, info, source):
    if action == 'report':
        return ['/usr/bin/open',REPORT]
    args = [sys.executable, str(ROOT / 'gyrolab'), action]
    if info.get('sika'):
        args += ['--wrapper', info['wrapper']]
    elif action == 'setup':
        args.append(source)
    return args


class Job:
    def __init__(self, args, action):
        self.action = action
        self.start = time.monotonic()
        self.log = tempfile.TemporaryFile()
        self.proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=self.log,
                                     stderr=subprocess.STDOUT, start_new_session=True)

    def status(self):
        elapsed = int(time.monotonic()-self.start)
        if self.proc.poll() is None:
            spin = '⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏'[int(time.monotonic()*10)%10]
            note = {'steam':'Starting Windows Steam', 'build':'Checking sources and compiling Wine',
                    'setup':'Copying Steam and configuring the test copy',
                    'restore':'Verifying backups and restoring settings', 'report':'Opening GitHub'}[self.action]
            return (spin+'  '+note, f'Elapsed  {elapsed//60:02d}:{elapsed%60:02d}', 'Please keep this window open.', PURPLE)
        try:
            if self.proc.returncode:
                size = os.fstat(self.log.fileno()).st_size
                text = os.pread(self.log.fileno(),4096,max(0,size-4096)).decode(errors='replace')
                msg = next((line for line in reversed(text.splitlines()) if line.strip()), 'Operation failed.')
                if 'timed out' in msg:
                    msg = 'Quit Steam and all apps in the test copy, then try again.'
                return ('Action stopped',msg,'Enter  Back',HOT)
            msg = {'steam':'Steam launch requested. Check the Steam window.',
                   'setup':'Your test copy is ready. Choose Launch Steam.',
                   'build':'Build complete. Choose Set up copy to install.',
                   'restore':'The original settings and module were restored.',
                   'report':'The controller report form opened in your browser.'}[self.action]
            return ('✓  Done',msg,'Enter  Back',MINT)
        finally:
            self.log.close()


def aim_panel(s,width,bottom,sensor,stale):
    """Draw at 2x4 dot resolution so small corrections are visible."""
    s.put(2,2,'GYRO AIM',PURPLE,BASE,True)
    s.put(width-20,2,f'−   {sensor.gain:.2f}×   +',MINT,BASE,True)
    s.target(width-21,2,3,1,'-')
    s.target(width-9,2,3,1,'+')
    x,y = 2,3
    w,h = width-4,bottom-y
    s.fill(x,y,w,h,PANEL)
    for j in range(1,h,2):
        for i in range(w//2%4,w,4):
            s.put(x+i,y+j,'·','494463',PANEL)
    for i,j,ch in [(0,0,'╭'),(w-1,0,'╮'),(0,h-1,'╰'),(w-1,h-1,'╯')]:
        s.put(x+i,y+j,ch,DIM,PANEL)
    cx,cy = w,h*2
    radius = min(7,cx-1,cy-1)
    dx,dy = sensor.aim
    u = cx+round(dx*(cx-radius-1))
    v = cy+round(dy*(cy-radius-1))
    points = {}
    def dot(a,b):
        pos = a//2,b//4
        points[pos] = points.get(pos,0) | DOT[a%2][b%4]
    for dist in range(3,radius+1):
        for sign in (-1,1):
            dot(u+sign*dist,v)
            dot(u,v+sign*dist)
    dot(u,v)
    s.put(x+w//2,y+h//2,'◎',DIM,PANEL)
    color = DIM if stale else ('fff44f' if 'ZR' in sensor.buttons else MINT)
    for (i,j),mask in points.items():
        s.put(x+i,y+j,chr(0x2800+mask),color,PANEL,True)


def live_screen(width,height,sensor,now,still=False):
    s = Screen(width,height)
    w,h = s.w,s.h
    if w<51 or h<16:
        s.put(0,0,'Resize to 52 × 16   Q Back',WARN)
        return s
    state = sensor.state(now)
    stale = sensor.last is None or now-sensor.last>.6
    s.fill(0,0,w,2,BAR)
    s.put(2,0,'◈  MOTION LAB',PURPLE,BAR,True)
    s.put(w-len(state)-2,0,state,WARN if stale or state=='No IMU data' else MINT,BAR,True)
    split = w>=86
    left = max(38,w*42//100) if split else w
    if sensor.show_aim:
        by = h-6 if split else max(7,h//2-1)
        aim_panel(s,left,by,sensor,stale)
    else:
        y = max(3,(h-10)//2) if split else 2
        s.put(2,y,'GYRO    /    approx °/s',DIM)
        s.put(left-10,y,'PEAK',DIM)
        for i,axis in enumerate('XYZ'):
            value = sensor.axes[i]
            row = y+1+i*(2 if split else 1)
            c = (MINT,PURPLE,HOT)[i]
            s.put(2,row,axis,c,BASE,True)
            s.put(5,row,'    —' if stale else f'{value:+7.1f}',INK)
            n = (left-27)//2
            count = 0 if stale else min(n,round(abs(value)*n/150))
            s.put(14,row,'─'*n+'│'+'─'*n,DIM)
            s.put(14+n+(-count if value<0 else 1),row,'━'*count,c)
            s.put(left-12,row,f'{sensor.peak[i]:6.1f}',c)
        by = y+(7 if split else 4)
    s.put(2,by,'INPUT   '+('—' if stale else ' '.join(sensor.buttons) or 'Press a button'),
          'fff44f' if sensor.buttons and not stale else MINT,limit=left-2)
    x,y = (left,2) if split else (0,by+1)
    pose = tuple(round(max(-1.15,min(1.15,v)),2) for v in sensor.pose) if not still else (0,0,0)
    pressed = () if stale else tuple(k for k,t in sensor.lit.items() if now<t)
    sticks = (0,0,0,0) if stale else sensor.sticks
    if split and by+3 < h-2:
        for i,key in enumerate(('ZL','ZR','L','R')):
            lit = key in pressed
            s.put(2+(i%2)*12,by+2+i//2,('● ' if lit else '○ ')+key,
                  'fff44f' if lit else (HOT if i<2 else MINT))
    for a,b,ch,color in project(w-x,h-y-2,pose=pose,pressed=pressed,sticks=sticks):
        s.put(x+a,y+b,ch,DIM if stale else color)
    s.fill(0,h-2,w,2,BAR)
    entries = [('C Center','c'),('A Auto '+('on' if sensor.auto else 'off'),'a'),
               ('T Axes' if sensor.show_aim else 'T Aim','t'),('R Peaks','r'),('P Model','p'),('Q Back','q')]
    if w<54:
        entries[0] = ('C Zero','c')
        entries[1] = ('A On' if sensor.auto else 'A Off','a')
    s.toolbar(h-2,entries)
    return s


def live():
    from motion import reader
    old,size = [],None
    still = reduced_motion()
    with reader() as poll:
        while True:
            sensor = poll()
            dims = shutil.get_terminal_size()
            view = live_screen(*dims,sensor,time.clock_gettime(time.CLOCK_MONOTONIC),still)
            old = draw(view,old,dims!=size)
            size = dims
            k = read_key(.032,view).lower()
            if k in ('esc','q','g'):
                return
            if k=='t':
                sensor.show_aim = not sensor.show_aim
            if k in ('+','=','-'):
                sensor.gain = max(.25,min(4.,sensor.gain+(-.25 if k=='-' else .25)))
            if k=='a':
                sensor.auto = not sensor.auto
                sensor.window.clear()
            if k=='c':
                sensor.recenter()
            if k=='r':
                sensor.peak = [0.,0.,0.]
            if k=='p':
                still = not still


def menu(snapshot, controllers, test=False):
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    index = frame = offset = 0
    paused = reduced_motion()
    info = snapshot(False)
    mode, dialog, job, source = 'main', None, None, ''
    size, old = None, []
    scan_due, paint_due = time.monotonic()+3, 0
    dirty = True
    try:
        tty.setcbreak(fd, termios.TCSANOW)
        print(ESC+'?1049h'+ESC+'?25l'+ESC+'?1006h'+ESC+'?1000h',end='',flush=True)
        if test:
            return live()
        while True:
            now = time.monotonic()
            dimensions = shutil.get_terminal_size()
            if now >= scan_due and mode == 'main':
                try:
                    devices = controllers()
                    if devices != info['devices']:
                        info.update(devices=devices)
                        offset, dirty = 0, True
                except ERRORS:
                    info.update(devices=[], error='Device scan failed. Press R to retry.')
                    dirty = True
                scan_due = now + 3
            if mode == 'busy' and now >= paint_due:
                dialog = job.status()
                if job.proc.returncode is not None:
                    mode = 'notice'
                    info = snapshot(info['sika'])
                dirty = True
            if mode == 'source':
                dialog = ('Source bottle','Enter a bottle name or leave blank for Steam.\n\n› '+(source or 'Steam')+'▏',
                          'Enter  Review    Esc  Cancel',PURPLE)
            animate = not paused and mode == 'main'
            if dirty or dimensions != size or (animate and now >= paint_due):
                info['offset'] = offset
                view = layout(*dimensions,index,info,frame,paused,dialog)
                old = draw(view,old,dimensions != size)
                size, dirty = dimensions,False
                if now >= paint_due:
                    if animate:
                        frame = (frame+1)%64
                    paint_due = now+.125
            k = read_key(max(0, paint_due-time.monotonic()) if animate or mode == 'busy' else .25,view)
            if not k or mode == 'busy':
                continue
            dirty = True
            if mode == 'notice':
                dialog, mode = None, 'main'
                continue
            if mode == 'source':
                if k == 'esc':
                    dialog, mode = None, 'main'
                    continue
                if k == 'back':
                    source = source[:-1]
                elif k == 'enter':
                    source = source.strip() or 'Steam'
                    mode = 'review'
                elif len(k)==1 and k.isprintable() and len(source)<70:
                    source += k
                if mode != 'review':
                    continue
            elif mode == 'confirm':
                if k == 'esc' or k.lower() in ('n','q'):
                    dialog,mode = None,'main'
                    continue
                if k.lower() != 'y':
                    continue
            else:
                k = k.lower()
                if k in ('q','esc'):
                    return
                if dimensions.columns < 52 or dimensions.lines < 16:
                    continue
                if k in ('up','k','down','j'):
                    index = (index + (-1 if k in ('up','k') else 1)) % len(ITEMS)
                elif k in ('left','right','tab','r'):
                    info = snapshot(info['sika'] if k=='r' else not info['sika'])
                    offset = 0
                elif k in ('1','2','3','4','5','6'):
                    index = int(k)-1
                elif k in ('p',' '):
                    paused = not paused
                elif k == 'g':
                    try:
                        live()
                    except ERRORS as error:
                        msg = 'Install Xcode Command Line Tools for the HID reader.' if isinstance(error,subprocess.CalledProcessError) else str(error)
                        mode,dialog = 'notice',('Motion Lab',msg,'Enter  Back',WARN)
                    size = None
                elif k == '?':
                    mode = 'notice'
                    dialog = ('Keyboard shortcuts','Click a row, then its action button.\n↑ ↓   Move between actions\n← →   Switch profile\n1–6   Select an action\nG     Test gyro and buttons\nR     Refresh devices and installation\nP     Pause or resume the model\nQ     Close GyroLab','Enter  Back',PURPLE)
                elif k == 'enter':
                    warning = readiness(info,index)
                    if warning:
                        mode,dialog = 'notice',('Before you continue',warning,'Enter  Back',WARN)
                    elif index == 1:
                        offset = (offset+1) % max(1,len(info['devices']))
                        if len(info['devices']) <= 1:
                            info = snapshot(info['sika'])
                    elif index == 3 and not info['sika']:
                        source,mode = '','source'
                    elif index in (2,3,4):
                        mode = 'review'
                    else:
                        mode = 'run'
                if mode not in ('review','run'):
                    continue
            title,desc,action = ITEMS[index]
            if mode == 'review':
                profile = 'Sikarugir' if info['sika'] else 'CrossOver'
                if action == 'setup':
                    desc = 'Quit Steam first. Copy '+(info['wrapper'].split('/')[-1] if info['sika'] else source)+' into a separate test installation. This uses space for a full copy.'
                if action == 'restore':
                    desc = 'Quit all test apps first. Restore the original DLL and WineBus settings in '+info['bottle']+'. The copy will remain.'
                dialog = (profile+'  /  '+title,desc,'Y  Continue    Esc  Cancel',HOT if index==4 else PURPLE)
                mode = 'confirm'
                continue
            try:
                job = Job(task_args(action,info,source),action)
                mode,paint_due = 'busy',0
            except ERRORS as error:
                mode,dialog = 'notice',('Action stopped',str(error),'Enter  Back',HOT)
    finally:
        termios.tcsetattr(fd,termios.TCSADRAIN,saved)
        print(ESC+'?1000l'+ESC+'?1006l'+RESET+ESC+'?25h'+ESC+'?1049l',end='',flush=True)
