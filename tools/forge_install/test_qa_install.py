from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import qa_install as kit


class ProfileCopyTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.base=Path(temp.name);self.source=self.base/'real';self.qa=self.base/'qa'
        shelves=self.source/'2026/prefs/shelves';shelves.mkdir(parents=True)
        (shelves/'custom.mel').write_text('owned by artist')
        scripts=self.source/'scripts';scripts.mkdir();(scripts/'userSetup.py').write_text('raise RuntimeError()')
        (self.source/'projects').mkdir();(self.source/'projects/unrelated.mb').write_bytes(b'scene')

    def test_backup_and_copy_have_independent_bytes(self):
        result=kit.clone(self.source,self.qa);facts=kit.read(self.qa/kit.COPY,result['copy_sha256'])
        kit.verify_copy(self.qa,facts)
        self.assertNotIn('projects',facts['entries'])
        (self.qa/'profile/2026/prefs/shelves/custom.mel').write_text('edited on the copy')
        self.assertEqual((self.source/'2026/prefs/shelves/custom.mel').read_text(),'owned by artist')
        with self.assertRaisesRegex(ValueError,'HOLD_BACKUP_OR_COPIED_PROFILE_CHANGED'):kit.verify_copy(self.qa,facts)

    def test_working_profile_and_reused_destination_denied(self):
        with self.assertRaisesRegex(ValueError,'HOLD_WORKING_PROFILE'):kit.clone(self.source,self.source/'subdir')
        self.qa.mkdir()
        with self.assertRaises(FileExistsError):kit.clone(self.source,self.qa)

    def test_uninstall_never_requires_running_rc_or_overwrites_an_unrecognized_file(self):
        copy=kit.clone(self.source,self.qa)['copy_sha256']
        lock=self.base/'pins.json';record=dict(schema='forge-qa-runtime/1',toolkit=str(self.base/'gone/maya-toolkit'),
             config=str(self.base/'gone/host.json'),config_sha256='0'*64,controller='python',installer_sha256='1'*64)
        pin=kit.write(lock,record);target=self.qa/'profile'/kit.INSTALL;target.mkdir()
        args=['uninstall','--qa',str(self.qa),'--copy-pin',copy,'--lock',str(lock),'--lock-pin',pin]
        (target/kit.START).write_bytes(kit.wrapper(self.qa,copy,lock,pin,record))
        (target/'foreign.txt').write_text('keep')
        with self.assertRaisesRegex(ValueError,'HOLD_CHANGED_INSTALLATION'):kit.main(args)
        self.assertEqual((target/'foreign.txt').read_text(),'keep')
        (target/'foreign.txt').unlink()
        with patch.object(kit,'runtime',side_effect=AssertionError('runtime was consulted')):
            self.assertEqual(kit.main(args)['status'],'ROLLED_BACK_TO_PROFILE_BACKUP')
        self.assertFalse(target.exists())

    def test_tampered_copy_and_release_pins_rejected_before_host_read(self):
        clone=kit.clone(self.source,self.qa);facts=self.qa/kit.COPY
        facts.write_bytes(facts.read_bytes()+b' ')
        with self.assertRaisesRegex(ValueError,'HOLD_PIN'):kit.read(facts,clone['copy_sha256'])
        release=self.base/'rc';tk=release/'maya-toolkit';tk.mkdir(parents=True)
        pin=kit.write(release/'RC02_Manifest.json',dict(schema='forge-internal-rc/2',files={}))
        (tk/'unexpected.py').write_text('never execute')
        with self.assertRaisesRegex(ValueError,'HOLD_RC_CONTENTS'):kit.runtime(tk,self.base/'nonexistent.json',pin,'0'*64)

    def test_jobs_inside_release_are_rejected_before_any_process_start(self):
        release=self.base/'rc';tk=release/'maya-toolkit';tk.mkdir(parents=True)
        pin=kit.write(release/'RC02_Manifest.json',dict(schema='forge-internal-rc/2',files={}))
        for rel in ('scratch','mesh-scout/QA','maya-toolkit/cache'):
            with self.subTest(rel=rel):
                config=self.base/(rel.replace('/','_')+'.json')
                cfg_pin=kit.write(config,dict(mayapy=str(self.base/'mayapy.exe'),blender=str(self.base/'blender.exe'),
                                              jobs=str(release/rel)))
                with self.assertRaisesRegex(ValueError,'HOLD_JOBS_LOCATION'):kit.runtime(tk,config,pin,cfg_pin)
                self.assertFalse((release/rel).exists())
