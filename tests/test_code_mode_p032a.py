"""Offline environment and launch isolation regression. No licensing API calls."""
import importlib.util
from pathlib import Path
import sys
import unittest

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from code_mode_p032a_launch import environment,env_report
sys.path.insert(0,str(root/'scripts'))
from maya_toolkit.code_mode.p032a.privacy import sanitize


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.source=dict(PATH='vendor-bin;system-bin',MAYA_MODULE_PATH='module-root',PYTHONPATH='python-root',
                         LOCALAPPDATA='os-local',APPDATA='os-roaming',ADSK_TEST='sensitive-value',
                         MAYA_LICENSE_METHOD='network',AUTODESK_TEST='preserve-me')
        self.out=Path('fresh-output')

    def test_preserves_vendor_and_search_path_values(self):
        child=environment(self.source,self.out)
        for name in self.source: self.assertEqual(self.source[name],child[name])

    def test_no_mutation_of_parent_environment(self):
        old=dict(self.source); environment(self.source,self.out)
        self.assertEqual(old,self.source)

    def test_profile_and_hooks_are_isolated(self):
        child=environment(self.source,self.out)
        self.assertEqual(str(self.out/'profile'),child['MAYA_APP_DIR'])
        self.assertEqual('1',child['MAYA_SKIP_USERSETUP_PY'])
        self.assertEqual(str(self.out/'temp'),child['TEMP'])

    def test_report_never_contains_environment_values(self):
        report=env_report(self.source,environment(self.source,self.out))
        import json
        text=json.dumps(report)
        for value in self.source.values(): self.assertNotIn(value,text)
        self.assertFalse(report['PATH']['changed'])

    def test_report_distinguishes_old_blanket_filter(self):
        report=env_report(self.source,environment(self.source,self.out))
        self.assertTrue(report['MAYA_MODULE_PATH']['removed_by_old_p032'])
        self.assertFalse(report['ADSK_TEST']['removed_by_old_p032'])

    def test_privacy_scrubs_tokens_email_and_user_paths(self):
        raw='Bearer abc.secret user@example.invalid C:/Users/Person/qa access_token: privatevalue'
        clean=sanitize(raw)
        for secret in ('abc.secret','user@example.invalid','Person','privatevalue'):
            self.assertNotIn(secret,clean)

    def test_privacy_preserves_technical_error_and_install_path(self):
        raw='ADLSDK_STATUS_LICENSE_CHECKOUT_ERROR E:/apps/Maya_2026/Maya2026/bin/maya.exe'
        self.assertEqual(raw,sanitize(raw))


if __name__=='__main__': unittest.main()
