"""Experimental Sikarugir 10.0 revision 2 profile. Never write into a wrapper."""
import hashlib
import os
import re
import subprocess
from pathlib import Path

STOCK = '07d1bc6b7c4dbaa85627a4e303562d4b05165df6b37e29819cf9ca3b8de2a622'
SETUP = '76c503420c561c16e296541f6e94aa8e0080bc4abd9ba50bd648b6db033edbad'
BUS = 'e0748a54cbf94c59fd716916f6f704df0e72bc3379c8aee33eeab56cfb556aba'
HERE = Path(__file__).resolve().parent
CACHE = HERE / '.cache/sikarugir'
STEAM = 'drive_c/Program Files (x86)/Steam/steam.exe'
KEY = r'HKLM\System\CurrentControlSet\Services\WineBus'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def supported(app):
    wine = app / 'Contents/SharedSupport/wine'
    pe = wine / 'lib/wine/x86_64-windows'
    try:
        return ((wine / 'version').read_text().strip() == 'wine sikarugir 10.0 (revision 2)'
                and digest(pe / 'cfgmgr32.dll') == STOCK and digest(pe / 'setupapi.dll') == SETUP
                and digest(pe / 'winebus.sys') == BUS
                and (wine.parent / 'prefix' / STEAM).is_file())
    except OSError:
        return False


def discover():
    roots = [Path.home() / 'Applications', Path('/Applications'), Path.home() / 'Games']
    roots += list(Path('/Volumes').glob('*/Sikarugir'))
    paths = set()
    for root in roots:
        for mask in ('*.app', '*/*.app'):
            for app in root.glob(mask):
                if (app / 'Contents/SharedSupport/wine/version').is_file():
                    paths.add(app.resolve())
    return sorted(paths)


def select(wrapper):
    if wrapper:
        path = Path(wrapper).expanduser().resolve()
        require(supported(path), 'Expected a supported Sikarugir Steam wrapper')
        return path
    hits = [p for p in discover() if supported(p)]
    require(len(hits) == 1, 'Specify one compatible Steam wrapper using --wrapper PATH')
    return hits[0]


def location(text):
    candidates = set()
    for line in text.splitlines():
        f = line.lower().split()
        if len(f) < 8 or f[3:5] != ['1', '5'] or f[6] != 'bluetooth' or f[7] == 'low':
            continue
        if not all(re.fullmatch('0x[0-9a-f]{1,8}', v) for v in f[:3]):
            continue
        if int(f[0], 16) == 0x57e and int(f[1], 16) == 0x2009:
            candidates.add((int(f[2], 16), f[5]))
    require(len(candidates) == 1, 'Connect just one 057E:2009 Switch Bluetooth controller first')
    value = next(iter(candidates))[0]
    require(value, 'Missing Bluetooth location')
    return format(value, 'x')


def run(action, wrapper, replace, dry=False):
    app = select(wrapper)
    contents = app / 'Contents'
    wine = contents / 'SharedSupport/wine'
    tools = wine / 'bin'
    base = wine.parent / 'prefix'
    lab = app.parent / 'GyroLab-Steam'
    state = lab / '.gyrolab'
    drive = lab / 'drive_c'
    dll = drive / 'windows/system32/cfgmgr32.dll'
    require(lab.resolve() == lab and dll.resolve() == dll and state.resolve() == state, 'Unsafe copy path')
    if action == 'build':
        stock = wine / 'lib/wine/x86_64-windows/cfgmgr32.dll'
        subprocess.run([str(HERE / 'build.sh'), str(stock), 'sikarugir'], check=True)
        return
    env = dict(os.environ, WINEPREFIX=str(lab), DYLD_LIBRARY_PATH=str(contents / 'Frameworks'),
               DYLD_FALLBACK_LIBRARY_PATH=str(contents / 'Frameworks') + ':/usr/lib', WINEDEBUG='-all')
    env.pop('WINEDLLOVERRIDES', None)
    if action in ('setup', 'steam'):
        env['GYROLAB_BT_LOCATION'] = location(subprocess.check_output(['/usr/bin/hidutil', 'list'], text=True))

    def sw(*args):
        subprocess.run([str(tools / 'wine'), *args], env=env, check=True)

    def wait():
        subprocess.run([str(tools / 'wineserver'), '-w'], env=env, check=True, timeout=45)

    def export(name):
        f = drive / ('GyroLab-' + name + '.reg')
        require(not f.exists() and not f.is_symlink(), 'Existing snapshot')
        sw('reg', 'export', KEY, 'C:\\' + f.name)
        return f.read_bytes()

    def validate():
        require((lab / STEAM).is_file(), 'Run gyrolab setup --sikarugir first')
        for f in (dll, lab / 'system.reg', lab / 'user.reg', lab / STEAM):
            require(f.resolve() == f and f.stat().st_nlink == 1, 'Expected an independent copy')
        require((lab / 'dosdevices/c:').resolve() == drive, 'Unexpected C: mapping')

    if action == 'setup':
        patch = CACHE / 'cfgmgr32.dll'
        require(not lab.exists(), 'GyroLab-Steam already exists. No changes made.')
        require(patch.is_file() and digest(patch) == (CACHE / 'build.sha256').read_text().split()[0],
                'Run gyrolab build --sikarugir first')
        require(base.resolve() == base and (base / 'dosdevices/c:').readlink() == Path('../drive_c'),
                'Wrapper needs an independent prefix and a relative C: mapping')
        lab.mkdir(mode=0o700)
        subprocess.run(['/bin/cp', '-R', str(base) + '/.', str(lab)], check=True)
        lab.chmod(0o700)
        validate()
        require(digest(dll) == STOCK, 'Unexpected stock DLL')
        state.mkdir(mode=0o700)
        (state / 'original.dll').write_bytes(dll.read_bytes())
        raw = export('before').decode('utf-16').lower()
        require('"disablehidraw"=dword:00000001' in raw and '"enablehidraw"' not in raw
                and '"hidraw"' not in raw, 'Unexpected WineBus policy. Copy unchanged.')
        sw('reg', 'add', KEY, '/v', 'EnableHidraw', '/t', 'REG_MULTI_SZ', '/d', '057E:2009', '/f')
        sw('reg', 'add', KEY, '/v', 'DisableHidraw', '/t', 'REG_DWORD', '/d', '0', '/f')
        export('after')
        wait()
        (state / 'hash').write_text(digest(patch))
        (state / 'wrapper').write_text(str(app))
        replace(patch, dll, STOCK)
        print('Ready. Run gyrolab steam --sikarugir')
        return
    validate()
    require((state / 'wrapper').read_text() == str(app), 'Wrapper does not match this copy')
    expected = (state / 'hash').read_text().strip()
    require(digest(dll) == expected and digest(state / 'original.dll') == STOCK, 'Copy changed or restored')
    if action == 'restore':
        wait()
        require(export('current') == (drive / 'GyroLab-after.reg').read_bytes(), 'WineBus changed')
        sw('reg', 'delete', KEY, '/v', 'EnableHidraw', '/f')
        sw('reg', 'add', KEY, '/v', 'DisableHidraw', '/t', 'REG_DWORD', '/d', '1', '/f')
        require(export('restored') == (drive / 'GyroLab-before.reg').read_bytes(), 'Check the snapshots')
        wait()
        replace(state / 'original.dll', dll, expected)
        print('Restored the Sikarugir copy. The original wrapper was never patched.')
        return
    require(action == 'steam', 'Unknown operation')
    env['WINEDLLOVERRIDES'] = 'cfgmgr32=n,b;dxgi,d3d11=b'
    if dry:
        print('Ready: Sikarugir / GyroLab-Steam')
        return
    subprocess.Popen([str(tools / 'wine'), r'C:\Program Files (x86)\Steam\steam.exe'],
                     env=env, cwd=str((lab / STEAM).parent), start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
