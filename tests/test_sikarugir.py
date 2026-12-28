import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sikarugir as sk


class WrapperTests(unittest.TestCase):
    pad = '0x57e 0x2009 0x0001234 1 5 0x23 Bluetooth IOHIDUserDevice Test'

    def test_matching_location(self):
        self.assertEqual(sk.location(self.pad + '\n' + self.pad), '1234')

    def test_wrong_transport_and_usage(self):
        for row in [self.pad.replace('Bluetooth', 'USB'),
                    self.pad.replace('Bluetooth', 'Bluetooth Low Energy'),
                    self.pad.replace('1 5', '1 6'),
                    self.pad.replace('0x57e', '0x0'),
                    self.pad.replace('0x0001234', '0x0')]:
            with self.assertRaises(ValueError):
                sk.location(row)

    def test_ambiguous_device(self):
        with self.assertRaises(ValueError):
            sk.location(self.pad + '\n' + self.pad.replace('0x23', '0x45'))

    def test_requires_explicit_choice(self):
        with patch.object(sk, 'discover', return_value=[Path('a'), Path('b')]), \
                patch.object(sk, 'supported', return_value=True):
            with self.assertRaises(ValueError):
                sk.select(None)

    def test_revision_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wine = root / 'Contents/SharedSupport/wine'
            wine.mkdir(parents=True)
            (wine / 'version').write_text('wine sikarugir 10.0 (revision 1)')
            self.assertFalse(sk.supported(root))
            (wine / 'version').write_text('wine sikarugir 10.0 (revision 2)')
            self.assertFalse(sk.supported(root))
