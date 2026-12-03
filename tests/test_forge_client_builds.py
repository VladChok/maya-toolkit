import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'scripts'), str(ROOT/'tools')]
import forge_client_builds as profiles


class ClientPinTests(unittest.TestCase):
    def test_missing_and_changed_clients_never_start(self):
        with tempfile.TemporaryDirectory() as folder:
            binary = Path(folder)/'client.exe'
            pin = hashlib.sha256(b'approved').hexdigest()
            with patch.object(profiles, 'builds', return_value={'codex': (binary,pin)}), \
                 patch.object(profiles.subprocess, 'check_output') as launch:
                self.assertEqual(profiles.inspect_profile(profiles.BASELINE)['codex']['status'],'MISSING')
                binary.write_bytes(b'other')
                self.assertEqual(profiles.inspect_profile(profiles.CANDIDATE)['codex']['status'],'CHANGED')
                launch.assert_not_called()

    def test_profiles_keep_separate_immutable_pins(self):
        with patch.dict(profiles.os.environ, LOCALAPPDATA='local', APPDATA='roaming'):
            old = profiles.builds(profiles.BASELINE)
            new = profiles.builds(profiles.CANDIDATE)
            self.assertNotIn('claude',old)
            self.assertTrue(all(old[name][1]!=new[name][1] for name in old))
            self.assertEqual(old['codex'],(profiles.CODEX,profiles.CODEX_SHA))
            stable=profiles.builds(profiles.STABILITY)
            self.assertEqual(set(stable),set(new))
            self.assertEqual([name for name in new if new[name]!=stable[name]],['codex'])
            with self.assertRaises(KeyError):
                profiles.builds('auto')
