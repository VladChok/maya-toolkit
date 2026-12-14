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
    @unittest.skipUnless(sys.platform=='win32','Windows account folders')
    def test_stdio_environment_resolves_the_same_pinned_clients(self):
        expected = profiles.builds(profiles.STABILITY)
        with patch.dict(profiles.os.environ):
            for name in ('APPDATA','LOCALAPPDATA'):
                profiles.os.environ.pop(name,None)
            self.assertEqual(profiles.builds(profiles.STABILITY),expected)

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
            operator = profiles.builds(profiles.OPERATOR)
            self.assertEqual(set(operator), set(stable))
            self.assertEqual([name for name in stable if stable[name] != operator[name]], ['codex'])
            self.assertEqual(operator['codex'][0].parent.name, '0c5c13f43ecf19fd')
            self.assertEqual(profiles.OLLAMA_VERSIONS[profiles.OPERATOR],
                             profiles.OLLAMA_VERSIONS[profiles.STABILITY])
            with self.assertRaises(KeyError):
                profiles.builds('auto')
