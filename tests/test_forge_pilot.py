"""Pilot layout policy, reviewed-kit integrity and reversible removal."""
import json
import os
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'scripts')]
import forge_installation as base
import forge_pilot_setup as setup


@unittest.skipUnless(os.name=='nt','Windows pilot')
class PilotTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=Path.home())
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.root=self.folder/'FORGE-PILOT-STAGE/apps/FORGE'
        self.root.parent.mkdir(parents=True)
        self.info={'source':'1'*40,'version':'2.1.0-rc.1','files':{'release.zip':'2'*64}}

    def test_layout_never_promotes_an_rc7_or_unreviewed_target(self):
        self.assertTrue(base.pilot_root(base.layout(self.root)))
        self.assertTrue(base.pilot_root(base.layout(setup.LIVE)))
        self.assertFalse(base.pilot_root(self.folder/'FORGE-P02-QA/FORGE'))
        with self.assertRaisesRegex(ValueError,'PILOT_SETUP'):base.initialize(self.root)
        with self.assertRaisesRegex(ValueError,'ISOLATED_LAYOUT'):base.layout(self.folder/'apps/FORGE')
        with self.assertRaisesRegex(ValueError,'AUTHORIZATION'):setup.retire(setup.LIVE,False)

    def test_occupied_target_and_parent_writers_block_deployment_plan(self):
        self.root.mkdir()
        (self.root/'owner-file').write_text('preserve')
        with patch.object(setup,'audit_acl',return_value={'other_writers':['S-1-1-0'],'owner_trusted':True}):
            result=setup.plan(self.root,self.info,42)
        self.assertEqual(result['issues'],['PARENT_ACL_ALLOWS_REPLACEMENT','OCCUPIED_TARGET'])
        self.assertEqual((self.root/'owner-file').read_text(),'preserve')

    def test_bootstrap_tamper_and_untrusted_backup_fail_before_use(self):
        self.root.mkdir()
        pins={}
        for n in base.PILOT_BOOT:
            p=self.root/n;p.write_bytes(b'original');pins[n]=base.sha(p)
        base.write(self.root/'identity.json',dict(root=str(self.root),id='sample',abi=1,scope=base.PILOT,bootstrap=pins))
        base.identity(self.root)
        (self.root/'FORGE Operator.pyw').write_text('changed')
        with self.assertRaisesRegex(ValueError,'BOOTSTRAP_CHANGED'):base.identity(self.root)
        receipt=self.folder/'invalid.json';receipt.write_text('{}')
        with self.assertRaisesRegex(ValueError,'RESTORE_TARGET_OR_PIN'):setup.restore(self.root,receipt,'f'*64,False)

    def test_extracted_kit_and_isolated_python_rollback(self):
        from forge_p02_pack import build
        secured=self.folder/'private'
        setup.private_directory(secured)
        root=secured/'FORGE-PILOT-STAGE/apps/FORGE'
        root.parent.mkdir(parents=True)
        kit=self.folder/'pilot.zip'
        with patch.dict(os.environ,GIT_CONFIG_COUNT='0'):
            result=build('HEAD','2.1.0-rc.91',kit,pilot=True)
        bootstrap=self.folder/'bootstrap'
        with zipfile.ZipFile(kit) as z:z.extractall(bootstrap)
        subprocess.check_output([sys.executable,'-I','-B',str(bootstrap/'forge_pilot_setup.py'),'install','--root',str(root),
                                 '--kit',str(kit),'--sha256',result['sha256']])
        output=subprocess.check_output([sys.executable,'-I','-B',str(root/'forge_installation.py'),'--root',str(root),'rollback'])
        self.assertIsNone(json.loads(output)['active'])
        cmd=[sys.executable,'-I','-B',str(bootstrap/'forge_pilot_setup.py'),'--root',str(root)]
        archived=json.loads(subprocess.check_output([*cmd,'uninstall']))
        self.assertFalse(root.exists())
        restored=json.loads(subprocess.check_output([*cmd,'restore','--receipt',archived['receipt'],'--sha256',archived['sha256']]))
        self.assertEqual(restored['state'],'RESTORED')
