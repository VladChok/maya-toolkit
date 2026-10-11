"""Synthetic-only typed intake and canonical hashing contract tests."""
import copy
import hashlib
import unittest
from dataclasses import FrozenInstanceError, asdict, replace
from unittest import mock

from toolvault.core import inventory_intake as intake
from toolvault.core.inventory_registry import _prepare

TICKS = intake.FILETIME_UNIX_EPOCH + 1234567


def provenance(identifier="prov-source", *, scope="SOURCE", **changes):
    data = dict(provenance_id=identifier, scope=scope, source_id="source-fixture",
                root_id="root-fixture", origin_kind="manual_record",
                local_ref_id="ref-synthetic", observed_at="UNKNOWN",
                trust_level="UNKNOWN")
    data.update(changes)
    return intake.Provenance(**data)


def observation(identifier="obs-0", ordinal=0, path="tool.py", *, kind="FILE",
                file_id=1, **changes):
    data = dict(observation_id=identifier, ordinal=ordinal,
                source_id="source-fixture", root_id="root-fixture",
                relative_path=path, kind=kind, volume_serial=42,
                file_id=file_id if isinstance(file_id, str) else f"{file_id:032x}",
                size_bytes=12, mtime_ticks=TICKS,
                source_provenance_id="prov-source")
    data.update(changes)
    return intake.Observation(**data)


def batch(*observations, source=True, **changes):
    records = (provenance("prov-generation", scope="GENERATION"),)
    if source:
        records += (provenance(),)
    data = dict(source_id="source-fixture", root_id="root-fixture",
                operation_id="operation-1", expected_parent_id=None,
                producer_kind="SYNTHETIC_FIXTURE", policy_version="synthetic-v1",
                generation_provenance_id="prov-generation", provenance=records,
                observations=tuple(observations))
    data.update(changes)
    return intake.Batch(**data)


class SyntheticIntakeTests(unittest.TestCase):
    def reject(self, value):
        with self.assertRaises(intake.IntakeError):
            intake.validate_batch(value)

    def test_valid_nested_inventory_and_registry_v1_projection(self):
        directory = observation("obs-dir", 0, "tools", kind="DIRECTORY", file_id=1)
        file = observation("obs-file", 1, "tools/工具.py", file_id=2)
        accepted = intake.validate_batch(batch(directory, file))
        records = intake.to_registry_records(accepted)
        self.assertEqual(len(records["file_candidates"]), 1)
        candidate = records["file_candidates"][0]
        self.assertEqual(candidate["relative_path"], "tools/工具.py")
        self.assertEqual(candidate["suffix"], ".py")
        self.assertEqual(candidate["mtime_ns"], 123456700)
        self.assertEqual(candidate["inventory_status"], "DISCOVERED")
        self.assertEqual(candidate["provenance_id"], "prov-source")
        self.assertTrue(candidate["candidate_id"].startswith("inv-"))
        self.assertEqual(len(candidate["candidate_id"]), 64)
        self.assertEqual(set(records), {
            "provenance", "file_candidates", "tool_families", "tool_packages",
            "package_candidates", "evidence", "claims"})
        for empty in ("tool_families", "tool_packages", "package_candidates",
                      "evidence", "claims"):
            self.assertEqual(records[empty], [])
        self.assertEqual(len(records["provenance"]), 2)
        self.assertEqual(len(_prepare(records, accepted.batch.root_id)["file_candidate"]), 1)
        self.assertEqual(intake.to_registry_records(accepted), records)

    def test_empty_batch_and_immutable_input_types(self):
        accepted = intake.validate_batch(batch(source=False))
        self.assertEqual(intake.to_registry_records(accepted)["file_candidates"], [])
        with self.assertRaises(FrozenInstanceError):
            accepted.batch.root_id = "changed"
        with self.assertRaises(TypeError):
            accepted.batch.observations[0] = observation()

    def test_unknown_fields_and_malformed_collections(self):
        payload = asdict(batch(observation()))
        payload["observations"] = [asdict(observation())]
        payload["provenance"] = [asdict(p) for p in batch(observation()).provenance]
        self.assertEqual(intake.validate_batch(intake.Batch.from_mapping(payload)).batch,
                         batch(observation()))
        changed = copy.deepcopy(payload)
        changed["unexpected"] = 1
        with self.assertRaises(intake.IntakeError):
            intake.Batch.from_mapping(changed)
        changed = copy.deepcopy(payload)
        changed["observations"][0]["unexpected"] = 1
        with self.assertRaises(intake.IntakeError):
            intake.Batch.from_mapping(changed)
        changed = copy.deepcopy(payload)
        changed["provenance"][0]["unexpected"] = 1
        with self.assertRaises(intake.IntakeError):
            intake.Batch.from_mapping(changed)
        self.reject(replace(batch(observation()), observations=[observation()]))
        self.reject(replace(batch(observation()), provenance=[provenance()]))
        self.reject({"source_id": "source-fixture"})

    def test_duplicate_observation_provenance_ids_ordinals_and_paths(self):
        first = observation()
        self.reject(batch(first, replace(first, ordinal=1, relative_path="other.py", file_id="2"*32)))
        self.reject(batch(first, observation("obs-1", 0, "other.py", file_id=2)))
        self.reject(batch(first, observation("obs-1", 1, "tool.py", file_id=2)))
        self.reject(batch(first, observation("obs-1", 1, "TOOL.py", file_id=2)))
        self.reject(batch(first, provenance=(provenance("prov-generation", scope="GENERATION"),
                                             provenance(), provenance())))

    def test_unicode_nfc_and_casefold_collisions(self):
        self.reject(batch(observation(path="cafe\u0301.py")))
        self.reject(batch(observation(path="a.py"),
                          observation("obs-1", 1, "A.py", file_id=2)))
        self.reject(batch(observation(path="Straße.py"),
                          observation("obs-1", 1, "STRASSE.py", file_id=2)))
        self.assertEqual(intake.validate_batch(batch(observation(path="café.py"))).batch
                         .observations[0].relative_path, "café.py")
        self.assertEqual(len(intake.validate_batch(batch(observation(path="a"*512)))
                             .batch.observations[0].relative_path), 512)
        self.reject(batch(observation(path="a"*513)))

    def test_traversal_unc_drive_device_and_invalid_segments(self):
        invalid = ("/root.py", "../tool.py", "a/../tool.py", "a//tool.py",
                   "C:/tool.py", "C:tool.py", "\\\\server\\share", "\\\\?\\C:\\tool.py",
                   "//?/C:/tool.py", "a\\tool.py", "CON.py", "aux.txt",
                   "a/./tool.py", "a/tool.py.", "a/tool.py ", "a/NO\x00.py",
                   "a/dir?.py", "a/dir*.py", "a/\u202efile.py")
        for path in invalid:
            with self.subTest(path=repr(path)):
                self.reject(batch(observation(path=path)))

    def test_missing_directory_ancestor_and_file_as_parent(self):
        self.reject(batch(observation(path="nested/tool.py")))
        self.reject(batch(observation(path="a/b/tool.py"),
                          observation("obs-1", 1, "a", kind="DIRECTORY", file_id=2)))
        self.reject(batch(observation(path="a"),
                          observation("obs-1", 1, "a/tool.py", file_id=2)))
        valid = batch(observation("obs-0", 0, "a", kind="DIRECTORY", file_id=1),
                      observation("obs-1", 1, "a/b", kind="DIRECTORY", file_id=2),
                      observation("obs-2", 2, "a/b/tool.py", file_id=3))
        self.assertEqual(len(intake.validate_batch(valid).batch.observations), 3)

    def test_duplicate_file_identity_and_cross_volume(self):
        self.reject(batch(observation(), observation("obs-1", 1, "other.py", file_id=1)))
        self.reject(batch(observation(), observation("obs-1", 1, "other.py",
                                                   file_id=2, volume_serial=43)))
        self.reject(batch(observation(file_id="0"*32)))
        self.reject(batch(observation(file_id="ABCDEF" + "0"*26)))
        self.reject(batch(observation(file_id="f"*31)))

    def test_invalid_numeric_types_overflow_and_kind(self):
        cases = [
            observation(ordinal=True), observation(ordinal=-1),
            observation(volume_serial=True), observation(volume_serial=-1),
            observation(volume_serial=1<<64), observation(size_bytes=True),
            observation(size_bytes=1<<63), observation(mtime_ticks=True),
            observation(mtime_ticks=1<<63), observation(kind=[]),
            observation(source_provenance_id=[]),
        ]
        for item in cases:
            with self.subTest(item=repr(item)):
                self.reject(batch(item))
        self.reject(batch(observation(ordinal=1)))

    def test_filetime_conversion_boundaries(self):
        epoch = intake.FILETIME_UNIX_EPOCH
        self.assertEqual(intake.to_registry_records(intake.validate_batch(
            batch(observation(mtime_ticks=epoch))))["file_candidates"][0]["mtime_ns"], 0)
        last = epoch + intake.MAX_SQLITE_INTEGER // 100
        value = intake.to_registry_records(intake.validate_batch(
            batch(observation(mtime_ticks=last))))["file_candidates"][0]["mtime_ns"]
        self.assertLessEqual(value, intake.MAX_SQLITE_INTEGER)
        self.reject(batch(observation(mtime_ticks=epoch-1)))
        self.reject(batch(observation(mtime_ticks=last+1)))

    def test_content_hash_stable_across_permitted_reorder_receipt_distinct(self):
        a = observation("obs-a", 1, "a.py", file_id=1)
        b = observation("obs-b", 0, "b.py", file_id=2)
        first = batch(a, b)
        reordered = replace(first, observations=(b, a),
                            provenance=tuple(reversed(first.provenance)))
        one, two = intake.validate_batch(first), intake.validate_batch(reordered)
        self.assertEqual(one.content_sha256, two.content_sha256)
        self.assertNotEqual(one.input_receipt_sha256, two.input_receipt_sha256)
        self.assertEqual(intake.to_registry_records(one), intake.to_registry_records(two))
        again = intake.validate_batch(replace(first, operation_id="operation-2"))
        self.assertEqual(one.content_sha256, again.content_sha256)
        self.assertNotEqual(one.input_receipt_sha256, again.input_receipt_sha256)

    def test_hash_domain_separation_and_canonical_scalar_frame(self):
        values = ("x", 0, None)
        self.assertNotEqual(intake._hash("receipt", values), intake._hash("content", values))
        frame = b"".join(len(raw).to_bytes(8, "big") + raw
                         for raw in (b"Sx", b"I0", b"N"))
        expected = hashlib.sha256(
            b"toolvault.synthetic-intake.v1\0receipt\0" + frame).hexdigest()
        self.assertEqual(intake._hash("receipt", values), expected)
        content_expected = hashlib.sha256(
            b"toolvault.synthetic-intake.v2\0content\0" + frame).hexdigest()
        self.assertEqual(intake._hash("content", values), content_expected)
        self.assertEqual(len(intake.validate_batch(batch(source=False)).content_sha256), 64)

    def test_registry_visible_provenance_is_semantic(self):
        original = batch(observation())
        first = intake.validate_batch(original)
        for scope, changes in (
                ("SOURCE", {"observed_at": "2026-10-10T00:00:00Z"}),
                ("SOURCE", {"local_ref_id": "ref-revised"}),
                ("GENERATION", {"observed_at": "2026-10-10T00:00:00Z"}),
                ("GENERATION", {"local_ref_id": "ref-generation-revised"})):
            with self.subTest(scope=scope, changes=changes):
                updated = replace(original, provenance=tuple(
                    replace(p, **changes) if p.scope == scope else p
                    for p in original.provenance))
                second = intake.validate_batch(updated)
                self.assertNotEqual(first.input_receipt_sha256,
                                    second.input_receipt_sha256)
                self.assertNotEqual(first.content_sha256, second.content_sha256)
                self.assertNotEqual(intake.to_registry_records(first),
                                    intake.to_registry_records(second))
        renamed = replace(original, generation_provenance_id="prov-new",
                          provenance=tuple(
                              replace(p, provenance_id="prov-new")
                              if p.scope == "GENERATION" else p
                              for p in original.provenance))
        second = intake.validate_batch(renamed)
        self.assertNotEqual(first.content_sha256, second.content_sha256)
        self.assertNotEqual(intake.to_registry_records(first),
                            intake.to_registry_records(second))

    def test_replaced_accepted_batch_cannot_be_projected(self):
        accepted = intake.validate_batch(batch(observation()))
        invalid = replace(accepted.batch, observations=(
            replace(accepted.batch.observations[0], relative_path="../escape.py"),))
        changed = replace(accepted.batch, observations=(
            replace(accepted.batch.observations[0], size_bytes=13),))
        candidates = (("tool.py", "inv-" + "0" * 60),)
        for altered in (replace(accepted, batch=invalid),
                        replace(accepted, batch=changed),
                        replace(accepted, candidate_ids=candidates)):
            with self.subTest(altered=repr(altered)):
                with self.assertRaises(intake.IntakeError):
                    intake.to_registry_records(altered)
        self.assertEqual(intake.to_registry_records(accepted)["file_candidates"][0]
                         ["size_bytes"], 12)

    def test_deterministic_candidate_id_and_collision_rejection(self):
        first = intake.validate_batch(batch(observation()))
        second = intake.validate_batch(batch(observation()))
        self.assertEqual(first.candidate_ids, second.candidate_ids)
        with mock.patch.object(intake, "_candidate_id", return_value="inv-"+"a"*60):
            self.reject(batch(observation(), observation("obs-1", 1, "other.py", file_id=2)))

    def test_privacy_provenance_and_source_root_restrictions(self):
        self.reject(replace(batch(observation()), producer_kind="WINDOWS_HANDLE"))
        self.reject(replace(batch(observation()), policy_version="unknown"))
        self.reject(replace(batch(observation()), root_id="C:\\local"))
        self.reject(batch(observation(source_id="other")))
        self.reject(batch(observation(root_id="other")))
        self.reject(batch(observation(source_provenance_id="missing")))
        self.reject(batch(observation(), generation_provenance_id="prov-source"))
        self.reject(batch(observation(), provenance=(
            provenance("prov-generation", scope="GENERATION"),
            provenance(local_ref_id="C:\\local"))))
        self.reject(batch(observation(), provenance=(
            provenance("prov-generation", scope="GENERATION"),
            provenance(origin_kind="filesystem_metadata"))))
        self.reject(batch(observation(), provenance=(
            provenance("prov-generation", scope="GENERATION"),
            provenance(trust_level="FACT"))))
        self.reject(batch(observation(), provenance=(
            provenance("prov-generation", scope="GENERATION"), provenance(),
            provenance("unused"))))
        self.reject(batch(observation(), provenance=(
            provenance("prov-generation", scope="GENERATION", root_id="other"),
            provenance())))
        self.reject(batch(observation(), provenance=(
            provenance("prov-generation", scope="GENERATION", observed_at="invalid"),
            provenance())))

    def test_observation_count_and_32_mib_envelope_cap(self):
        self.assertEqual(intake.MAX_OBSERVATIONS, 25000)
        self.assertEqual(intake.MAX_ENVELOPE_BYTES, 32 * 1024 * 1024)
        item = observation()
        self.reject(batch(*(item for _ in range(25001))))
        with mock.patch.object(intake, "MAX_ENVELOPE_BYTES", 100):
            self.reject(batch(item))
        # A real oversized envelope with individually valid Unicode paths.
        many = tuple(observation(f"obs-{i:05d}", i,
                                 f"{i:05d}" + "😀"*507, file_id=i+1)
                     for i in range(16384))
        self.reject(batch(*many))

    def test_unvalidated_batch_cannot_be_projected(self):
        raw = batch(observation())
        forged = intake.AcceptedBatch(raw, "0"*64, "0"*64, (), None)
        with self.assertRaises(intake.IntakeError):
            intake.to_registry_records(forged)

    def test_no_tool_family_or_verification_promotion(self):
        accepted = intake.validate_batch(batch(observation()))
        records = intake.to_registry_records(accepted)
        self.assertEqual(records["tool_families"], [])
        self.assertEqual(records["tool_packages"], [])
        self.assertEqual(records["evidence"], [])
        self.assertEqual(records["claims"], [])
        self.assertEqual(records["file_candidates"][0]["inventory_status"], "DISCOVERED")
        self.assertFalse(any("VERIFIED" in str(rows) for rows in records.values()))


if __name__ == "__main__":
    unittest.main()
