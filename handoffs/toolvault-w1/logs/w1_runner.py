"""W1 runner: Windows-only subset (32 named tests) and full suite at the pinned commit. Records per-test outcomes as JSON.
Usage (from the repo root):  python -B ..\\w1_runner.py <phase: win32|full> <out.json>"""
import json, os, platform, subprocess, sys, time, unittest
sys.path.insert(0, os.getcwd())  # repo root (script lives outside the repo)

WIN32 = [
 "tests.test_toolvault_windows_handle_walk.DirectoryBufferParserTests." + n for n in (
  "test_bad_utf16_nul_and_short_name_length", "test_exact_windows_abi_layout", "test_name_cannot_cross_next_record_boundary",
  "test_next_offset_alignment_progress_and_buffer_bounds", "test_truncated_header_and_name_lengths",
  "test_valid_final_without_padding_and_two_record_chain")] + [
 "tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof." + n for n in (
  "test_child_handle_closes_after_recursive_depth_error", "test_handle_closes_after_recursive_enumeration_error",
  "test_mocked_identity_and_volume_mismatch_fail_closed", "test_new_root_handle_closes_after_validation_error",
  "test_real_ntfs_concurrent_file_replacement_rejected_by_identity", "test_real_ntfs_concurrent_swap_to_external_symlink_rejected",
  "test_real_ntfs_depth_entry_and_time_bounds", "test_real_ntfs_directory_symlink_rejected", "test_real_ntfs_file_access_denied_is_fail_closed",
  "test_real_ntfs_junction_rejected", "test_real_ntfs_long_name_when_supported", "test_real_ntfs_metadata_only_unicode_and_nested_tree",
  "test_real_ntfs_missing_root_reports_win32_error")] + [
 "tests.test_toolvault_generation_store.GenerationStoreTests." + n for n in (
  "test_damaged_hot_journal_on_disposable_copies_d18", "test_external_kill_after_build_d03", "test_external_kill_after_file_verification_d05",
  "test_external_kill_after_pointer_commit_d09", "test_external_kill_after_seal_d06", "test_external_kill_before_build_d02",
  "test_external_kill_during_pointer_transaction_d08", "test_fresh_process_after_every_lineage_publication_d10",
  "test_fresh_process_after_first_publication_d01", "test_fresh_process_rejects_damaged_sealed_intent_d17",
  "test_missing_and_truncated_active_fail_on_fresh_process_d13_d14", "test_missing_and_truncated_control_fail_on_reopen_d18",
  "test_multiprocess_reader_stays_pinned_d11")]


class Recorder(unittest.TextTestResult):
    def __init__(self, *a, **k):
        super().__init__(*a, **k); self.rows = []; self._t = {}
    def startTest(self, test):
        self._t[test.id()] = time.perf_counter(); super().startTest(test)
    def _add(self, test, outcome, detail=""):
        self.rows.append({"id": test.id(), "outcome": outcome, "seconds": round(time.perf_counter() - self._t.get(test.id(), time.perf_counter()), 3),
                          "detail": detail[-4000:]})
    def addSuccess(self, t): super().addSuccess(t); self._add(t, "PASS")
    def addFailure(self, t, e): super().addFailure(t, e); self._add(t, "FAIL", self._exc_info_to_string(e, t))
    def addError(self, t, e): super().addError(t, e); self._add(t, "ERROR", self._exc_info_to_string(e, t))
    def addSkip(self, t, r): super().addSkip(t, r); self._add(t, "SKIP", r)
    def addExpectedFailure(self, t, e): super().addExpectedFailure(t, e); self._add(t, "XFAIL")
    def addUnexpectedSuccess(self, t): super().addUnexpectedSuccess(t); self._add(t, "XPASS")
    def addSubTest(self, test, sub, err):
        super().addSubTest(test, sub, err)
        if err is not None: self.rows.append({"id": sub.id(), "outcome": "FAIL" if issubclass(err[0], test.failureException) else "ERROR", "seconds": 0, "detail": self._exc_info_to_string(err, test)[-4000:]})

def main():
    phase, out = sys.argv[1], sys.argv[2]
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromNames(WIN32) if phase == "win32" else loader.discover("tests")
    started = time.time()
    runner = unittest.TextTestRunner(verbosity=2, resultclass=Recorder, stream=sys.stdout)
    result = runner.run(suite)
    counts = {}
    for r in result.rows: counts[r["outcome"]] = counts.get(r["outcome"], 0) + 1
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True).stdout.strip()
    env = {"python": sys.version, "platform": platform.platform(), "win32_ver": platform.win32_ver(), "machine": platform.machine(),
           "elevated": bool(__import__("ctypes").windll.shell32.IsUserAnAdmin()), "tempdir": "%TEMP% (local NTFS)"}
    json.dump({"phase": phase, "head": head, "worktree_clean": dirty == "", "tests_run": result.testsRun, "counts": counts,
               "wall_seconds": round(time.time() - started, 1), "environment": env, "results": result.rows},
              open(out, "w", encoding="utf-8"), indent=1)
    print("W1 SUMMARY", phase, head, counts, "clean" if dirty == "" else "DIRTY")
    return 0 if result.wasSuccessful() else 1

if __name__ == "__main__":
    sys.exit(main())

