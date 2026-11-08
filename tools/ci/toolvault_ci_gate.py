"""ToolVault W3 CI gate: runs the existing tests and checks; never edits product code or test expectations.

Subcommands (run from the repository root):
  suite          --platform linux|windows --out FILE  full discovery checked against the required-test inventory
  windows-only   --out FILE                           the inventory's 32 Windows-only tests (19 walker + 13 store)
  inventory-diff --out FILE                           reviewer aid: discovered IDs vs the inventory (read-only)
  fixtures     --out FILE                            fixture byte integrity, line-ending attributes and preview HTTP 200
  http         --out FILE                            static allow-list, encoded aliases, empty query marker, 405, 503

Each subcommand writes a JSON record and exits non-zero on any failure. W3.1: the required tests are listed in
the versioned, reviewed inventory tools/ci/toolvault_required_tests.v<N>.json; XFAIL is always a failure. W3.2: every
raw SKIP record (test, class/module fixture, subtest) is validated. C.4-I0.2: the default inventory is v5. Synthetic data only:
tests build their own disposable fixtures under the OS temp directory; nothing outside the checkout or temp is read
or written.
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
from collections import Counter
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))

# Skip reasons that are allowed on non-Windows runners, and only for the inventory's 32 Windows-only IDs.
WINDOWS_ONLY_REASONS = {"Windows NTFS process proof", "Windows ABI requires Windows",
                        "real Windows proof requires Windows"}
# W3.2: explicit default. v1 (254 W3 tests) stays unchanged as history; v2 adds the CI policy regression tests.
# C.4-I0: v3 = v2 unchanged + the C.4-I0 support self-checks and acceptance-policy tests.
# C.4-I0.1: v4 = v3 unchanged (all 314 IDs) + the C.4-I0.1 hardening self-checks and validator controls.
# C.4-I0.2: v5 = v4 unchanged (all 331 IDs) + the C.4-I0.2 contract-closure self-checks and validator controls.
DEFAULT_INVENTORY = Path(__file__).resolve().parent / "toolvault_required_tests.v5.json"
# W3.1: confirmed partition of the Windows-only tests (19 handle walker = 6 ABI + 13 NTFS; 13 Generation Store).
REQUIRED_PARTITION = {"handle_walker": 19, "generation_store": 13}
# W3-A1-01: every outcome except PASS and the inventory's own Windows-only SKIPs rejects the gate. There is
# deliberately no expected-failure exception list: XFAIL is a failure here.
REJECTED_OUTCOMES = ("FAIL", "ERROR", "XPASS", "XFAIL")


class InventoryError(Exception):
    pass


def normalize(test_id: str) -> str:
    """Discovery yields 'test_mod.Class.test'; explicit loading yields 'tests.test_mod.Class.test'."""
    return test_id[len("tests."):] if test_id.startswith("tests.") else test_id


def load_inventory(path: Path | str = DEFAULT_INVENTORY) -> dict:
    """Load and validate the versioned, reviewed required-test inventory. Any inconsistency is an error."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    required = data.get("required")
    if not isinstance(data.get("version"), int) or data["version"] < 1:
        raise InventoryError("inventory version must be a positive integer")
    if not isinstance(required, list) or not all(isinstance(i, str) and i and i == normalize(i) for i in required):
        raise InventoryError("required must be a list of normalized test IDs")
    if len(set(required)) != len(required):
        raise InventoryError("required test IDs are not unique")
    if required != sorted(required):
        raise InventoryError("required test IDs must be sorted (reviewable diffs)")
    if data.get("required_count") != len(required):
        raise InventoryError("required_count does not match the list")
    if data.get("required_sha256") != hashlib.sha256("\n".join(required).encode("utf-8")).hexdigest():
        raise InventoryError("required_sha256 does not match the list (unreviewed edit?)")
    partition = data.get("windows_only") or {}
    for group, size in REQUIRED_PARTITION.items():
        ids = partition.get(group)
        if not isinstance(ids, list) or len(ids) != size or len(set(ids)) != size:
            raise InventoryError(f"windows_only.{group} must list exactly {size} unique IDs")
    windows_only = partition["handle_walker"] + partition["generation_store"]
    if len(set(windows_only)) != len(windows_only) or not set(windows_only) <= set(required):
        raise InventoryError("windows_only IDs must be distinct and part of required")
    browser_modules = data.get("browser_modules", [])
    browser = [i for i in required if i.split(".")[0] in browser_modules]
    if data.get("browser_count") != len(browser):
        raise InventoryError("browser_count does not match the required browser test IDs")
    data["_windows_only"] = sorted(windows_only)
    data["_browser"] = browser
    return data


def evaluate_suite(rows: list[dict], platform_name: str, inventory: dict) -> tuple[list[str], dict]:
    """Pure gate policy over recorded rows. Returns (problems, summary). No problems means PASS.

    Each row carries the record kind set by Recorder: "test" (a leaf test method), "fixture" (a class/module
    setUp/tearDown holder), "subtest" or "unknown". Outcome policy (rejected outcomes, then every SKIP) runs over all
    raw rows first; only afterwards are leaf "test" rows used for identity (uniqueness, required coverage).
    """
    problems = [f"{row['outcome']} {row['id']}" for row in rows if row["outcome"] in REJECTED_OUTCOMES]
    # W3.2 (W3.1-A1-01): validate every raw SKIP record before any identity filtering.
    windows_only = set(inventory["_windows_only"])
    raw_skips = [row for row in rows if row["outcome"] == "SKIP"]
    leaf_skipped: dict[str, str] = {}
    approved: list[str] = []
    for row in raw_skips:
        kind, reason = record_kind(row), row["detail"]
        if kind != "test":
            where = "on Windows" if platform_name == "windows" else "off Windows"
            problems.append(f"unauthorized {kind} skip {where}: {row['id']} ({reason})")
            continue
        test_id = normalize(row["id"])
        leaf_skipped[test_id] = reason
        if platform_name == "windows":
            problems.append(f"unexpected skip on Windows: {test_id} ({reason})")
        elif test_id not in windows_only:
            problems.append(f"skip outside the Windows-only inventory: {test_id} ({reason})")
        elif reason not in WINDOWS_ONLY_REASONS:
            problems.append(f"Windows-only skip with an unexpected reason: {test_id} ({reason})")
        else:
            approved.append(test_id)
    # Identity: leaf test records only. Fixture and subtest records were judged above by outcome, never dropped.
    ids = [normalize(row["id"]) for row in rows if record_kind(row) == "test"]
    counts = Counter(ids)
    problems += [f"duplicate test ID {test_id} ({n}x)" for test_id, n in sorted(counts.items()) if n > 1]
    required, present = set(inventory["required"]), set(ids)
    browser = set(inventory["_browser"])
    for test_id in sorted(required - present):
        kind = "browser test" if test_id in browser else "required test"
        problems.append(f"missing {kind} {test_id}")
    if platform_name != "windows":
        problems += [f"Windows-only test did not skip off Windows: {i}"
                     for i in sorted(windows_only & present - set(leaf_skipped))]
    by_kind = Counter(record_kind(row) for row in raw_skips)
    summary = {"inventory_version": inventory["version"], "required": len(required),
               "required_present": len(required & present), "additions": sorted(present - required),
               "skipped": len(raw_skips), "skipped_by_kind": dict(sorted(by_kind.items())),
               "approved_windows_only_skips": len(approved)}
    return problems, summary


def record_kind(row: dict) -> str:
    """Rows without an explicit kind are 'unknown': never a permitted skip and never counted as a test identity."""
    kind = row.get("kind")
    return kind if kind in ("test", "fixture", "subtest") else "unknown"


def classify(test) -> str:
    """Record kind of a unittest result object (CPython: _SubTest for subtests, _ErrorHolder for fixtures)."""
    if isinstance(test, getattr(unittest.case, "_SubTest", ())):
        return "subtest"
    if isinstance(test, getattr(unittest.suite, "_ErrorHolder", ())):
        return "fixture"
    if isinstance(test, unittest.TestCase):
        return "test"
    return "unknown"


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
        self.rows.append({"id": test.id(), "kind": classify(test), "outcome": outcome, "detail": detail[-3000:],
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
    inventory = load_inventory(args.inventory)
    result, counts = run_tests(unittest.TestLoader().discover(args.start_dir))
    problems, summary = evaluate_suite(result.rows, args.platform, inventory)
    return write(args.out, {"gate": f"suite-{args.platform}", "tests_run": result.testsRun, "counts": counts,
                            "inventory": summary, "environment": environment(), "results": result.rows}, problems)


def cmd_windows_only(args) -> int:
    inventory = load_inventory(args.inventory)
    names = ["tests." + test_id for test_id in inventory["_windows_only"]]
    problems = [] if os.name == "nt" else ["windows-only gate must run on Windows"]
    result, counts = run_tests(unittest.TestLoader().loadTestsFromNames(names))
    problems += [f"{row['outcome']} {row['id']}" for row in result.rows if row["outcome"] != "PASS"]
    passed = sorted(normalize(row["id"]) for row in result.rows if row["outcome"] == "PASS")
    if passed != inventory["_windows_only"]:
        problems.append(f"expected the {len(names)} inventory Windows-only IDs to PASS, got {counts}")
    return write(args.out, {"gate": "windows-only", "tests_run": result.testsRun, "counts": counts,
                            "partition": {k: len(v) for k, v in inventory["windows_only"].items()},
                            "environment": environment(), "results": result.rows}, problems)


def cmd_inventory_diff(args) -> int:
    """Reviewer aid: compare discovered test IDs with the inventory. Never edits the inventory."""
    inventory = load_inventory(args.inventory)
    suite = unittest.TestLoader().discover(args.start_dir)
    discovered = sorted(normalize(t.id()) for t in _flatten(suite))
    missing = sorted(set(inventory["required"]) - set(discovered))
    added = sorted(set(discovered) - set(inventory["required"]))
    record = {"gate": "inventory-diff", "inventory_version": inventory["version"], "discovered": len(discovered),
              "missing": missing, "added": added, "environment": environment()}
    return write(args.out, record, [f"missing required test {i}" for i in missing])


def _flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _flatten(item)
        else:
            yield item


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
    suite.add_argument("--inventory", default=str(DEFAULT_INVENTORY))
    suite.add_argument("--start-dir", default="tests")
    suite.add_argument("--out", required=True)
    windows_only = sub.add_parser("windows-only")
    windows_only.add_argument("--inventory", default=str(DEFAULT_INVENTORY))
    windows_only.add_argument("--out", required=True)
    diff = sub.add_parser("inventory-diff")
    diff.add_argument("--inventory", default=str(DEFAULT_INVENTORY))
    diff.add_argument("--start-dir", default="tests")
    diff.add_argument("--out", required=True)
    fixtures = sub.add_parser("fixtures")
    fixtures.add_argument("--require-autocrlf", action="store_true")
    fixtures.add_argument("--out", required=True)
    sub.add_parser("http").add_argument("--out", required=True)
    args = parser.parse_args()
    return {"suite": cmd_suite, "windows-only": cmd_windows_only, "inventory-diff": cmd_inventory_diff,
            "fixtures": cmd_fixtures, "http": cmd_http}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
