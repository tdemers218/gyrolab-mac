import runpy
import tempfile
import unittest
from pathlib import Path

cli = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'gyrolab'))


class SafetyTests(unittest.TestCase):
    def test_redaction_and_deduplication(self):
        line = '0x57e 0x2009 0xabcdef 1 5 0x123 Bluetooth IOHIDDevice My Name'
        self.assertEqual(cli['pads'](line + '\n' + line), [('057E:2009', 'Bluetooth', '5')])

    def test_keyboard_and_usb(self):
        rows = '0x111 0x222 0 1 6 0 USB keyboard\n0x57e 0x2009 0 1 4 0 USB pad'
        self.assertEqual(cli['pads'](rows), [('057E:2009', 'USB', '4')])

    def test_existing_registry_policy(self):
        key = '[HKEY_LOCAL_MACHINE\\System\\CurrentControlSet\\Services\\WineBus]\n'
        cli['clean_registry'](key.encode('utf-16'))
        for name in ['EnableHidraw', 'DisableHidraw', 'Hidraw']:
            with self.assertRaises(ValueError):
                cli['clean_registry']((key + '"' + name + '"=dword:0').encode('utf-16'))

    def test_unknown_file_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            stock, patch, link = [Path(tmp) / x for x in ['stock', 'patch', 'link']]
            stock.write_bytes(b'original')
            patch.write_bytes(b'patched')
            link.symlink_to(stock)
            checksum = cli['digest'](stock)
            with self.assertRaises(ValueError):
                cli['replace'](patch, link, checksum)
            with self.assertRaises(ValueError):
                cli['replace'](patch, stock, 'wrong')
            self.assertEqual(stock.read_bytes(), b'original')
            cli['replace'](patch, stock, checksum)
            self.assertEqual(stock.read_bytes(), b'patched')

    def test_never_reuse_existing_lab(self):
        with tempfile.TemporaryDirectory() as tmp:
            lab = cli['Lab'](Path(tmp), Path(tmp))
            lab.lab.mkdir()
            with self.assertRaises(ValueError):
                lab.setup('Steam')
            with self.assertRaises(ValueError):
                lab.setup('../Steam')


class DashboardTests(unittest.TestCase):
    def test_compact_and_full_layout(self):
        import dashboard
        from unittest.mock import patch
        status = dict(devices=[('057E:2009', 'Bluetooth', '5')] * 5,
                      engine='26.3.0.39832', bottle='GyroLab-CLI', module='Installed')
        with patch.dict('os.environ', {'NO_COLOR': '1'}):
            for w, h in [(64, 18), (80, 24), (110, 40)]:
                for i in range(6):
                    text = dashboard.render(w, h, i, status)
                    self.assertIn('057E:2009', text)
                    self.assertIn('ENTER  ' + dashboard.ITEMS[i][0], text)
                    self.assertNotIn('\033', text)
                    self.assertLessEqual(len(text.splitlines()), h)
                    self.assertTrue(all(len(line) < w for line in text.splitlines()))

    def test_no_devices(self):
        import dashboard
        info = dict(devices=[], engine='Unknown', bottle='None', module='Missing')
        self.assertIn('Connect a controller', dashboard.render(80, 24, 1, info))
