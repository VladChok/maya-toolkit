"""Pilot layout policy, reviewed-kit integrity and reversible removal."""
import json
import os
import shutil
import stat
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest
import uuid
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'scripts')]
import forge_installation as base
import forge_pilot_setup as setup


@unittest.skipUnless(os.name=='nt','Windows pilot')
class PilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parent=base.local_pilot().parent
        cls.private=base.plain(parent/('forge-p031-qa-'+uuid.uuid4().hex))
        assert cls.private.parent==parent and not cls.private.exists()
        setup.private_directory(cls.private)
        cls.addClassCleanup(shutil.rmtree,cls.private)

    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=self.private)
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.root=self.folder/'FORGE-PILOT-STAGE/apps/FORGE'
        self.root.parent.mkdir(parents=True)
        self.info={'source':'1'*40,'version':'2.1.0-rc.1','files':{'release.zip':'2'*64}}

    def clean_binding(self,root):
        import winreg
        self.assertTrue(root.is_relative_to(self.folder))
        try:winreg.DeleteKey(winreg.HKEY_CURRENT_USER,base.site_key(root))
        except FileNotFoundError:pass

    def test_layout_never_promotes_an_rc7_or_unreviewed_target(self):
        self.assertTrue(base.pilot_root(base.layout(self.root)))
        self.assertTrue(base.pilot_root(base.layout(setup.LIVE)))
        local=base.local_pilot()
        with patch.dict(os.environ,LOCALAPPDATA=str(self.folder)):
            self.assertEqual(base.permanent_kind(base.layout(local)),'PERMANENT_USER')
            with self.assertRaisesRegex(ValueError,'WORKING_INSTALLATION_DENIED'):
                base.layout(local/'FORGE-PILOT-STAGE/apps/FORGE')
        with self.assertRaisesRegex(ValueError,'AUTHORIZATION'):setup.retire(local,False)
        self.assertFalse(base.pilot_root(self.folder/'FORGE-P02-QA/FORGE'))
        with self.assertRaisesRegex(ValueError,'PILOT_SETUP'):base.initialize(self.root)
        with self.assertRaisesRegex(ValueError,'ISOLATED_LAYOUT'):base.layout(self.folder/'apps/FORGE')
        with self.assertRaisesRegex(ValueError,'AUTHORIZATION'):setup.retire(setup.LIVE,False)

    def test_occupied_target_and_parent_writers_block_deployment_plan(self):
        self.root.mkdir()
        (self.root/'owner-file').write_text('preserve')
        with patch.object(setup,'site_security',return_value={'issues':['PARENT_ACL_ALLOWS_REPLACEMENT']}):
            result=setup.plan(self.root,self.info,42)
        self.assertEqual(result['issues'],['PARENT_ACL_ALLOWS_REPLACEMENT','OCCUPIED_TARGET'])
        self.assertEqual((self.root/'owner-file').read_text(),'preserve')

    def test_replaceable_ancestor_untrusted_owner_and_reparse_are_denied(self):
        rules=[dict(type='AccessAllowed',sid='S-1-1-0',rights=0x40)]  # FILE_DELETE_CHILD
        row=dict(owner='S-1-5-18',null_dacl=False,rules=rules)
        self.assertFalse(setup.classify_acl(self.folder,row,'me','ancestor')['safe'])
        self.assertTrue(setup.classify_acl(self.root.parent,{**row,'rules':[]},'me','parent')['safe'])
        self.assertFalse(setup.classify_acl(self.folder,{**row,'owner':'foreign','rules':[]},'me','ancestor')['safe'])
        self.assertFalse(setup.classify_acl(self.folder,{**row,'null_dacl':True,'rules':[]},'me','ancestor')['safe'])
        owner_rule=[dict(type='AccessAllowed',sid='S-1-3-4',rights=0x40)]
        for owner,safe in [('me',True),('foreign',False)]:
            self.assertEqual(setup.classify_acl(self.folder,{**row,'owner':owner,'rules':owner_rule},'me','parent')['safe'],safe)
        marker=type('Metadata',(),{'st_file_attributes':stat.FILE_ATTRIBUTE_REPARSE_POINT})()
        with patch.object(Path,'lstat',return_value=marker),patch.object(Path,'is_symlink',return_value=False):
            with self.assertRaisesRegex(ValueError,'LINK_DENIED'):base.plain(self.root)

    def test_bootstrap_tamper_and_untrusted_backup_fail_before_use(self):
        self.root.mkdir()
        pins={}
        for n in base.PILOT_BOOT:
            p=self.root/n;p.write_bytes(b'original');pins[n]=base.sha(p)
        base.write(self.root/'identity.json',dict(root=str(self.root),id='sample',abi=1,scope=base.PILOT,bootstrap=pins))
        with self.assertRaisesRegex(ValueError,'EXTERNAL_SITE_BINDING'):base.identity(self.root)
        record=dict(root=str(self.root),id='sample',directory=base.directory_id(self.root),kind='STAGING',bootstrap=pins)
        with patch.object(base,'site_record',return_value={**record,'kind':'PERMANENT_USER'}):
            with self.assertRaisesRegex(ValueError,'EXTERNAL_SITE_BINDING'):base.identity(self.root)
        with patch.object(base,'site_record',return_value=record):
            base.identity(self.root)
            other=self.folder/'copy'
            shutil.copytree(self.root,other)
            with self.assertRaisesRegex(ValueError,'EXTERNAL_SITE_BINDING'):base.identity(self.root,directory=other)
            (self.root/'FORGE Operator.pyw').write_text('changed')
            with self.assertRaisesRegex(ValueError,'BOOTSTRAP_CHANGED'):base.identity(self.root)
        receipt=self.folder/'invalid.json';receipt.write_text('{}')
        with self.assertRaisesRegex(ValueError,'RESTORE_TARGET_OR_PIN'):setup.restore(self.root,receipt,'f'*64,False)

    def test_bad_outer_sha_precedes_zip_and_bootstrap(self):
        kit=self.folder/'not-a-zip'
        kit.write_bytes(b'inert fixture')
        proc=subprocess.run([sys.executable,'-I','-B',str(ROOT/'tools/forge_verify_kit.py'),'plan',
                             '--kit',str(kit),'--sha256','0'*64],capture_output=True)
        self.assertEqual(proc.returncode,2)
        self.assertEqual(json.loads(proc.stdout)['reason'],'KIT_DIGEST_BEFORE_BOOTSTRAP')

    def test_verified_kit_update_drift_rollback_and_restore(self):
        from forge_p02_pack import build
        secured=self.folder/'private'
        setup.private_directory(secured)
        root=secured/'FORGE-PILOT-STAGE/apps/FORGE'
        root.parent.mkdir(parents=True)
        self.addCleanup(self.clean_binding,root)
        kit=self.folder/'pilot.zip'
        kit2=self.folder/'update.zip'
        with patch.dict(os.environ,GIT_CONFIG_COUNT='0'):
            result=build('HEAD','2.1.0-rc.91',kit,pilot=True)
            second=build('HEAD','2.1.0-rc.92',kit2,pilot=True)
        def gate(action,archive,pin,*extra):
            proc=subprocess.run([sys.executable,'-I','-B',str(ROOT/'tools/forge_verify_kit.py'),action,'--root',str(root),
                                 '--kit',str(archive),'--sha256',pin,*extra],capture_output=True)
            self.assertEqual(proc.returncode,0,(proc.stdout,proc.stderr))
            return json.loads(proc.stdout)
        one=gate('install',kit,result['sha256'])['active']
        (root/'settings'/'sentinel').write_bytes(b'keep')
        two=gate('install',kit2,second['sha256'])['active']
        self.assertNotEqual(one,two)
        before=base.sha(root/'state.json')
        with patch.object(setup,'site_security',return_value={'issues':['UNSAFE_ANCESTOR']}):
            with self.assertRaisesRegex(ValueError,'UNSAFE_ANCESTOR'):base.rollback(root)
            with self.assertRaisesRegex(ValueError,'UNSAFE_ANCESTOR'):setup.retire(root,False)
        self.assertEqual(base.sha(root/'state.json'),before)
        record=base.site_record(root)
        with patch.object(base,'site_record',return_value={**record,'editions':{}}):
            with self.assertRaisesRegex(ValueError,'UNAPPROVED_EDITION'):base.edition(root,two)
        output=subprocess.check_output([sys.executable,'-I','-B',str(root/'forge_installation.py'),'--root',str(root),'rollback'])
        self.assertEqual(json.loads(output)['active'],one)
        archived=gate('uninstall',kit,result['sha256'])
        self.assertFalse(root.exists())
        self.assertIn('BOUND_DIRECTORY_ABSENT_RESTORE_REQUIRED',gate('plan',kit,result['sha256'])['issues'])
        with patch.object(setup,'site_security',return_value={'issues':['UNSAFE_ANCESTOR']}):
            with self.assertRaisesRegex(ValueError,'UNSAFE_ANCESTOR'):
                setup.restore(root,Path(archived['receipt']),archived['sha256'],False)
        self.assertFalse(root.exists())
        restored=gate('restore',kit,result['sha256'],'--receipt',archived['receipt'],'--receipt-sha256',archived['sha256'])
        self.assertEqual(restored['state'],'RESTORED')
        self.assertEqual((root/'settings'/'sentinel').read_bytes(),b'keep')
        self.assertEqual(base.directory_id(root),record['directory'])
        self.assertEqual(base.read(root/'state.json')['active'],one)
