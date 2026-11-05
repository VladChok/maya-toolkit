import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile, ZipInfo
from unittest.mock import patch

import rebuild_rc02 as builder
from extract_verified import extract

class ReleaseTests(unittest.TestCase):
    def branches(self):
        return tuple({folder+'file.py':'id'} for folder in (builder.ARTIST,builder.INSTALL,builder.RELEASE))

    def test_only_new_files_within_reviewed_directories(self):
        a,i,r=self.branches()
        actual=builder.union_paths({}, {'scripts/engine.py':'e'}, a,i,r)
        self.assertEqual(actual['artist'],['tools/forge_artist/file.py'])
        with self.assertRaisesRegex(ValueError,'Unexpected'):
            builder.union_paths({}, {}, dict(a,unrelated='id'),i,r)

    def test_overlapping_or_case_aliases_block_assembly(self):
        a,i,r=self.branches()
        with self.assertRaisesRegex(ValueError,'Overlapping'):
            builder.union_paths({}, {'TOOLS/FORGE_ARTIST/FILE.PY':'x'},a,i,r)
        with self.assertRaisesRegex(ValueError,'directory alias'):
            builder.union_paths({}, {'TOOLS/FORGE_ARTIST':'x'},a,i,r)

    def test_unreviewed_fixture_is_not_executed(self):
        with patch('subprocess.run') as proc:
            with self.assertRaisesRegex(ValueError,'Unreviewed'):
                builder.example(b'print("untrusted")')
            proc.assert_not_called()

    def test_staging_rejects_compiled_private_and_windows_alias_paths(self):
        for name in ('scripts/__pycache__/cache.pyc','dir/extra.pyc','../alias','NUL.txt',
                     'drive:c','root/../b.py','tools/evil.',' tools/a/**'):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError,'Unsafe'):
                builder.safe(name)

    def package(self,root,override=None):
        content=b'print("test")'
        members={'maya-toolkit/test.py':content}
        manifest=builder.canonical({'schema':'forge-internal-rc/2','files':{name:builder.digest(data) for name,data in members.items()}})
        members['RC02_Manifest.json']=manifest
        members.update(override or {})
        archive=root/'fixture.zip'
        with ZipFile(archive,'x') as z:
            for name,data in members.items():
                frame=ZipInfo(name); frame.external_attr=0o100644 << 16
                z.writestr(frame,data)
        return archive,builder.digest(archive.read_bytes()),builder.digest(manifest)

    def test_extraction_refuses_bad_pins_and_existing_destinations(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);archive,zip_pin,manifest_pin=self.package(root)
            dest=root/'safe'
            for z,m in [('0'*64,manifest_pin),(zip_pin,'0'*64)]:
                with self.assertRaises(ValueError):
                    extract(archive,dest,z,m)
                self.assertFalse(dest.exists())
            result=extract(archive,dest,zip_pin,manifest_pin)
            self.assertEqual(result['files'],2)
            with self.assertRaisesRegex(ValueError,'OCCUPIED'):
                extract(archive,dest,zip_pin,manifest_pin)

    def test_invalid_members_never_publish(self):
        for change in ({'maya-toolkit/test.py':b'tampered'}, {'../escape':b'x'}, {'AUX.txt':b'x'}, {'extra.py':b'x'}):
            with self.subTest(change=change),tempfile.TemporaryDirectory() as name:
                root=Path(name);archive,z,m=self.package(root,change)
                with self.assertRaises(ValueError):
                    extract(archive,root/'handoff',z,m)
                self.assertFalse((root/'handoff').exists())

if __name__=='__main__':
    unittest.main()
