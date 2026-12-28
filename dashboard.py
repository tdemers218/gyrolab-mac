"""Dependency-free terminal UI for GyroLab for Mac."""
import os
import select
import shutil
import sys
import termios
import tty
import unicodedata

ESC = '\033['
RESET = ESC + '0m'
BASE, PANEL, NAV = '151924', '202636', '10141e'
INK, MUTED, TEAL, LIME, CORAL = 'f3f5ff', 'adb8d0', '59e2df', 'c1fa72', 'ff957d'
ITEMS = [
    ('Launch Steam', 'Start Windows Steam with Bluetooth support.', 'launch'),
    ('Controllers', 'Scan connected gamepads and show their public IDs.', 'doctor'),
    ('Build patch', 'Download verified sources and compile the Windows DLL.', 'build'),
    ('Set up copy', 'Copy a stopped Steam bottle. Only the new copy changes.', 'setup'),
    ('Restore', 'Restore the DLL and WineBus settings in GyroLab-CLI.', 'restore'),
    ('Contribute', 'Get the project URL and controller report instructions.', 'report'),
]


def rgb(code, value):
    return ESC + str(code) + ';2;' + ';'.join(str(i) for i in bytes.fromhex(value)) + 'm'


def block(text, width, fg=INK, bg=BASE, bold=False):
    # Only render trusted strings. Clamp wide characters by terminal cells.
    out = ''
    remaining = width
    for c in text:
        if not c.isprintable():
            continue
        n = 2 if unicodedata.east_asian_width(c) in ('W', 'F') else 1
        if n > remaining:
            break
        out += c
        remaining -= n
    plain = out + ' ' * remaining
    if 'NO_COLOR' in os.environ:
        return plain
    return rgb(48, bg) + rgb(38, fg) + (ESC + '1m' if bold else '') + plain + RESET


def render(width, height, selected, info):
    if width < 64 or height < 18:
        return 'GyroLab • Enlarge to 64 × 18 or press Q to quit.'
    w = min(width - 1, 102)
    left = 21
    right = w - left
    rows = []
    def row(s):
        rows.append(s)
    def pair(a, b='', color=MUTED):
        row(block(a, left, MUTED, NAV) + block('   ' + b, right, color))
    row(block('  ▄██████▄   G Y R O L A B', w-16, TEAL, NAV, True)
        + block('MAC  /  v0.1   ', 16, MUTED, NAV))
    row(block('  ▀╋▀▀▀••▀   CrossOver controller manager', w, MUTED, NAV))
    row(block('', w))
    pair('  WORKSPACE', 'BLUETOOTH   /   SWITCH INPUT', TEAL)
    devices = info['devices']
    target = ('057E:2009', 'Bluetooth', '5') in devices
    summary = [
        ('', MUTED),
        ('●  Switch HID detected' if target else '○  Waiting for Switch HID', LIME if target else CORAL),
        ('', MUTED),
        ('CrossOver    ' + info['engine'], INK),
        ('Module       ' + info['module'], INK),
        ('Bottle       ' + info['bottle'], INK),
    ]
    for i, (title, _, _) in enumerate(ITEMS):
        active = i == selected
        label = (' ▸ ' if active else '   ') + str(i+1) + '  ' + title
        text, color = summary[i]
        row(block(label, left, NAV if active else INK, TEAL if active else NAV, active)
            + block('   ' + text, right, color, BASE, i == 1))
    pair('', '')
    pair('  DEVICES  /  %02d' % len(devices), 'VID:PID      TRANSPORT     USAGE', TEAL)
    capacity = max(1, min(5, height - 17))
    for vid, bus, usage in devices[:capacity]:
        pair('', f'{vid}    {bus:<14}1/{usage}', INK)
    if not devices:
        pair('', 'Connect a controller to begin.')
    if height >= 22:
        row(block('', w))
    title, description, _ = ITEMS[selected]
    row(block('  ENTER  ' + title, w, LIME, PANEL, True))
    if len(description) + 2 > w:
        description = description[:w-4] + '…'
    row(block('  ' + description, w, INK, PANEL))
    row(block('  ↑↓ Move    1–6 Select    R Refresh    Q Quit', w, MUTED, NAV))
    return '\n'.join(rows)


def key():
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd, termios.TCSANOW)
        ch = os.read(fd, 1)
        if ch == b'\x1b' and select.select([fd], [], [], 0.1)[0]:
            ch += os.read(fd, 2)
        return ch
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def menu(snapshot, run):
    index = 0
    while True:
        info = snapshot()
        print(ESC + '?1049h' + ESC + '?25l', end='', flush=True)
        try:
            while True:
                w, h = shutil.get_terminal_size()
                print(ESC + 'H' + ESC + '2J' + render(w, h, index, info), end='', flush=True)
                k = key()
                if k in (b'q', b'Q', b'\x04', b'\x1b'):
                    return
                if k in (b'r', b'R'):
                    info = snapshot()
                elif k in (b'j', b'\x1b[B', b'\t'):
                    index = (index + 1) % len(ITEMS)
                elif k in (b'k', b'\x1b[A'):
                    index = (index - 1) % len(ITEMS)
                elif k in [bytes([n]) for n in range(49, 55)]:
                    index = int(k) - 1
                elif k in (b'\r', b'\n') and w >= 64 and h >= 18:
                    break
        finally:
            print(RESET + ESC + '?25h' + ESC + '?1049l', end='', flush=True)
        title, description, action = ITEMS[index]
        print('\nGyroLab  /  ' + title + '\n' + description)
        if action == 'report':
            print('https://github.com/tdemers218/gyrolab-mac/issues/new?template=controller.yml')
            print('Include model, mode, firmware and the Controllers output. Omit raw logs.')
        else:
            source = None
            if action == 'setup':
                source = input('Source bottle [Steam]  ').strip() or 'Steam'
            if action == 'restore':
                if input('Quit all test apps. Type RESTORE to continue  ') != 'RESTORE':
                    continue
            run(action, source)
        input('\nPress Enter to return  ')
