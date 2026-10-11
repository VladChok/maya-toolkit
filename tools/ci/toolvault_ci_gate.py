"""ToolVault W3 CI gate: runs the existing tests and checks; never edits product code or test expectations.

Subcommands (run from the repository root):
  suite        --platform linux|windows --out FILE   full unittest discovery with an explicit skip policy
  windows-only --out FILE                            the 32 named Windows-only tests (handle walker + NTFS store)
  fixtures     --out FILE                            fixture byte integrity, line-ending attributes and preview HTTP 200
  http         --out FILE                            static allow-list, encoded aliases, empty query marker, 405, 503

Each subcommand writes a JSON record and exits non-zero on any failure. Synthetic data only: tests build their
own disposable fixtures under the OS temp directory; nothing outside the checkout or temp is read or written.
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
import platform
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))

# Skip reasons that are allowed on non-Windows runners. Every other skip (for example a missing browser) fails.
WINDOWS_ONLY_REASONS = {"Windows NTFS process proof", "Windows ABI requires Windows",
                        "real Windows proof requires Windows"}
WINDOWS_ONLY_TESTS = [
    "tests.test_toolvault_windows_handle_walk.DirectoryBufferParserTests." + n for n in (
        "test_bad_utf16_nul_and_short_name_length", "test_exact_windows_abi_layout",
        "test_name_cannot_cross_next_record_boundary", "test_next_offset_alignment_progress_and_buffer_bounds",
        "test_truncated_header_and_name_lengths", "test_valid_final_without_padding_and_two_record_chain")] + [
    "tests.test_toolvault_windows_handle_walk.WindowsHandleWalkProof." + n for n in (
        "test_child_handle_closes_after_recursive_depth_error", "test_handle_closes_after_recursive_enumeration_error",
        "test_mocked_identity_and_volume_mismatch_fail_closed", "test_new_root_handle_closes_after_validation_error",
        "test_real_ntfs_concurrent_file_replacement_rejected_by_identity",
        "test_real_ntfs_concurrent_swap_to_external_symlink_rejected", "test_real_ntfs_depth_entry_and_time_bounds",
        "test_real_ntfs_directory_symlink_rejected", "test_real_ntfs_file_access_denied_is_fail_closed",
        "test_real_ntfs_junction_rejected", "test_real_ntfs_long_name_when_supported",
        "test_real_ntfs_metadata_only_unicode_and_nested_tree", "test_real_ntfs_missing_root_reports_win32_error")] + [
    "tests.test_toolvault_generation_store.GenerationStoreTests." + n for n in (
        "test_damaged_hot_journal_on_disposable_copies_d18", "test_external_kill_after_build_d03",
        "test_external_kill_after_file_verification_d05", "test_external_kill_after_pointer_commit_d09",
        "test_external_kill_after_seal_d06", "test_external_kill_before_build_d02",
        "test_external_kill_during_pointer_transaction_d08", "test_fresh_process_after_every_lineage_publication_d10",
        "test_fresh_process_after_first_publication_d01", "test_fresh_process_rejects_damaged_sealed_intent_d17",
        "test_missing_and_truncated_active_fail_on_fresh_process_d13_d14",
        "test_missing_and_truncated_control_fail_on_reopen_d18", "test_multiprocess_reader_stays_pinned_d11")]
FIXTURES = ("toolvault/fixtures/catalog-v0.1.json", "toolvault/fixtures/sources/sample.py.txt")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()


def environment() -> dict:
    return {"platform": platform.platform(), "python": platform.python_version(), "machine": platform.machine(),
            "head": git("rev-parse", "HEAD"), "worktree_clean": git("status", "--porcelain") == "",
            "core.autocrlf": subprocess.run(["git", "config", "core.autocrlf"], capture_output=True,
                                            text=True).stdout.strip() or "(unset)",
            "github_run": os.environ.get("GITHUB_RUN_ID"), "runner": os.environ.get("RUNNER_NAME")}


class Recorder(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rows, self._start = [], {}

    def startTest(self, test):
        self._start[test.id()] = time.perf_counter()
        super().startTest(test)

    def _row(self, test, outcome, detail=""):
        self.rows.append({"id": test.id(), "outcome": outcome, "detail": detail[-3000:],
                          "seconds": round(time.perf_counter() - self._start.get(test.id(), time.perf_counter()), 3)})

    def addSuccess(self, test):
        super().addSuccess(test); self._row(test, "PASS")

    def addFailure(self, test, err):
        super().addFailure(test, err); self._row(test, "FAIL", self._exc_info_to_string(err, test))

    def addError(self, test, err):
        super().addError(test, err); self._row(test, "ERROR", self._exc_info_to_string(err, test))

    def addSkip(self, test, reason):
        super().addSkip(test, reason); self._row(test, "SKIP", reason)

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err); self._row(test, "XFAIL")

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test); self._row(test, "XPASS")

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            failed = issubclass(err[0], test.failureException)
            self._row(subtest, "FAIL" if failed else "ERROR", self._exc_info_to_string(err, test))


def run_tests(suite: unittest.TestSuite) -> tuple[unittest.TestResult, dict]:
    result = unittest.TextTestRunner(verbosity=2, resultclass=Recorder, stream=sys.stdout).run(suite)
    counts: dict[str, int] = {}
    for row in result.rows:
        counts[row["outcome"]] = counts.get(row["outcome"], 0) + 1
    return result, counts


def write(out: str, record: dict, problems: list[str]) -> int:
    record["problems"] = problems
    record["verdict"] = "PASS" if not problems else "FAIL"
    Path(out).write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"TOOLVAULT GATE {record['gate']}: {record['verdict']} {record.get('counts', '')}")
    for problem in problems:
        print("  problem:", problem)
    return 0 if not problems else 1


def cmd_suite(args) -> int:
    result, counts = run_tests(unittest.TestLoader().discover("tests"))
    problems = [f"{row['outcome']} {row['id']}" for row in result.rows if row["outcome"] in {"FAIL", "ERROR", "XPASS"}]
    skips = [row for row in result.rows if row["outcome"] == "SKIP"]
    if args.platform == "windows":
        problems += [f"unexpected skip on Windows: {row['id']} ({row['detail']})" for row in skips]
    else:
        problems += [f"skip not allowed off Windows: {row['id']} ({row['detail']})" for row in skips
                     if row["detail"] not in WINDOWS_ONLY_REASONS]
        if len(skips) != len(WINDOWS_ONLY_TESTS):
            problems.append(f"expected exactly {len(WINDOWS_ONLY_TESTS)} Windows-only skips, got {len(skips)}")
    if result.testsRun < args.min_tests:
        problems.append(f"only {result.testsRun} tests ran (minimum {args.min_tests})")
    return write(args.out, {"gate": f"suite-{args.platform}", "tests_run": result.testsRun, "counts": counts,
                            "environment": environment(), "results": result.rows}, problems)


def cmd_windows_only(args) -> int:
    problems = [] if os.name == "nt" else ["windows-only gate must run on Windows"]
    result, counts = run_tests(unittest.TestLoader().loadTestsFromNames(WINDOWS_ONLY_TESTS))
    if counts.get("PASS", 0) != len(WINDOWS_ONLY_TESTS) or result.testsRun != len(WINDOWS_ONLY_TESTS):
        problems.append(f"expected {len(WINDOWS_ONLY_TESTS)} PASS, got {counts}")
    return write(args.out, {"gate": "windows-only", "tests_run": result.testsRun, "counts": counts,
                            "environment": environment(), "results": result.rows}, problems)


def serve(server):
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return thread


def request(server, method: str, path: str) -> tuple[int, dict, bytes]:
    connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
    try:
        connection.request(method, path)
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        connection.close()


def cmd_fixtures(args) -> int:
    from toolvault.backend.read_api import make_server
    problems, files = [], {}
    autocrlf = environment()["core.autocrlf"]
    if args.require_autocrlf and autocrlf != "true":
        problems.append(f"core.autocrlf is {autocrlf!r}, expected 'true'")
    eol = {line.split("\t")[-1]: line.split("\t")[0] for line in git("ls-files", "--eol", *FIXTURES).splitlines()}
    catalog = json.loads(Path(FIXTURES[0]).read_bytes())
    recorded = {item["source_id"]: item["digest"] for item in catalog["source_fingerprints"]}
    for path in FIXTURES:
        work = hashlib.sha256(Path(path).read_bytes()).hexdigest()
        blob = hashlib.sha256(subprocess.run(["git", "cat-file", "blob", f"HEAD:{path}"], capture_output=True,
                                             check=True).stdout).hexdigest()
        attr = git("check-attr", "text", "--", path).split(": ")[-1]
        files[path] = {"worktree_sha256": work, "blob_sha256": blob, "eol": eol.get(path, ""), "text_attr": attr}
        if work != blob:
            problems.append(f"{path}: worktree bytes differ from the committed blob")
        if attr != "unset" or "w/lf" not in eol.get(path, ""):
            problems.append(f"{path}: expected text attribute unset and w/lf, got {attr!r} / {eol.get(path)!r}")
    if files[FIXTURES[1]]["worktree_sha256"] != recorded.get("source-python"):
        problems.append("sample.py.txt digest differs from the catalog fingerprint")
    server = make_server(0)
    thread = serve(server)
    try:
        status, _, body = request(server, "GET", "/api/v1/tools/synthetic-python/sources/source-python/preview")
        preview = json.loads(body) if status == 200 else {}
    finally:
        server.shutdown(); server.server_close(); thread.join(5)
    if status != 200:
        problems.append(f"fixture preview returned HTTP {status}, expected 200")
    return write(args.out, {"gate": "fixtures", "environment": environment(), "files": files,
                            "catalog_fingerprint": recorded, "preview_status": status,
                            "preview_source_revision": preview.get("source_revision")}, problems)


def cmd_http(args) -> int:
    from toolvault.backend.read_api import make_server
    from toolvault.core.inventory_registry import build_registry
    from tests.test_toolvault_read_api import _SelectedRegistryStore
    from tests.test_toolvault_registry_catalog_adapter import records
    problems, checks = [], []

    def check(name, ok, observed):
        checks.append({"check": name, "ok": bool(ok), "observed": observed})
        if not ok:
            problems.append(f"{name}: {observed}")

    with tempfile.TemporaryDirectory(prefix="toolvault-w3-gate-") as temp:
        path = Path(temp) / "synthetic.sqlite"
        build_registry(path, records(3), generation_id="gen-w3", root_id="synthetic")
        registry = make_server(0, provider="registry", registry_store=_SelectedRegistryStore(path))
        fixture = make_server(0)
        missing = make_server(0, provider="registry", registry_store=_SelectedRegistryStore(Path(temp) / "absent.sqlite"))
        threads = [serve(s) for s in (registry, fixture, missing)]
        try:
            for server, label, alias, canonical in (
                    (registry, "registry", "/%72egistry.html", "/registry.html"),
                    (registry, "registry", "/browser/adapters/registry/%69ndex.js", "/browser/adapters/registry/index.js"),
                    (fixture, "fixture", "/%61pp.js", "/app.js")):
                a, c = request(server, "GET", alias), request(server, "GET", canonical)
                check(f"{label} alias {alias} serves the same allow-listed bytes", a[0] == 200 and a[2] == c[2],
                      {"alias": a[0], "canonical": c[0], "same_bytes": a[2] == c[2]})
            for server, label, denied in (
                    (registry, "registry", "/%61pp.js"), (fixture, "fixture", "/%72egistry.html"),
                    (registry, "registry", "/browser/adapters/registry/%2e%2e/index.js"),
                    (registry, "registry", "/%2e%2e/backend/read_api.py"), (registry, "registry", "/browser/package.json"),
                    (fixture, "fixture", "/fixtures/catalog-v0.1.json")):
                status = request(server, "GET", denied)[0]
                check(f"{label} {denied} is not served", status == 404, status)
            for server, label in ((registry, "registry"), (fixture, "fixture")):
                plain, marked = request(server, "GET", "/"), request(server, "GET", "/?")
                check(f"{label} empty query marker equals no query", marked[0] == 200 and marked[2] == plain[2],
                      {"plain": plain[0], "marked": marked[0]})
                check(f"{label} non-empty static query rejected", request(server, "GET", "/?x=1")[0] == 400, "?x=1")
                for method in ("POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
                    status = request(server, method, "/api/v1/catalog")[0]
                    check(f"{label} {method} is read-only 405", status == 405, status)
            status, _, body = request(missing, "GET", "/api/v1/catalog")
            check("unavailable Registry is 503 without fixture fallback",
                  status == 503 and b"catalog_unavailable" in body and b"synthetic-python" not in body,
                  {"status": status})
        finally:
            for server, thread in zip((registry, fixture, missing), threads):
                server.shutdown(); server.server_close(); thread.join(5)
    return write(args.out, {"gate": "http", "environment": environment(), "checks": checks,
                            "counts": {"PASS": sum(c["ok"] for c in checks),
                                       "FAIL": sum(not c["ok"] for c in checks)}}, problems)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    suite = sub.add_parser("suite")
    suite.add_argument("--platform", choices=("linux", "windows"), required=True)
    suite.add_argument("--min-tests", type=int, default=254)
    suite.add_argument("--out", required=True)
    sub.add_parser("windows-only").add_argument("--out", required=True)
    fixtures = sub.add_parser("fixtures")
    fixtures.add_argument("--require-autocrlf", action="store_true")
    fixtures.add_argument("--out", required=True)
    sub.add_parser("http").add_argument("--out", required=True)
    args = parser.parse_args()
    return {"suite": cmd_suite, "windows-only": cmd_windows_only, "fixtures": cmd_fixtures,
            "http": cmd_http}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
