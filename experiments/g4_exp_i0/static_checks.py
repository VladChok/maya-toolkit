"""Static-only parser/inventory checks. Never imports experiment modules/tests."""
import ast
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
EXP = ROOT / "experiments" / "g4_exp_i0"
OUT = ROOT / "handoffs" / "toolvault-native-g4-exp-i0-1"
QA_REVIEW_SHA = "6047411a73209f2415b3fc23aefe001c7e54d3af"


def main():
    trees = {}
    hashes = {}
    for p in sorted(EXP.glob("*.py")):
        raw = p.read_bytes()
        source = raw.decode("utf-8")
        tree = ast.parse(source, filename=str(p))
        # Compile code objects for syntax/context verification, never exec them.
        compile(tree, str(p), "exec", dont_inherit=True)
        trees[p.name] = tree
        hashes[p.relative_to(ROOT).as_posix()] = hashlib.sha256(raw).hexdigest()
    for name in ("test-matrix.json", "evidence-contract.json", "qa-regressions.json"):
        p = EXP / name
        json.loads(p.read_text(encoding="utf-8"))
        hashes[p.relative_to(ROOT).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()

    matrix = json.loads((EXP / "test-matrix.json").read_text(encoding="utf-8"))
    cases = matrix["cases"]
    ids = [x["id"] for x in cases]
    assert len(ids) == len(set(ids)) == 44
    assert sum(x["experiment"] == "EXP-A" for x in cases) == 9
    assert sum(x["experiment"] == "EXP-B" for x in cases) == 35
    assert all(x["runtime_status"] == "NOT_RUN" for x in cases)
    assert all(x["required_layer"] == "REAL_WINDOWS" for x in cases)
    assert all(x["oracle_version"] == 2 for x in cases if x["id"].endswith("_replay"))
    assert 120 + 44 * 20 == matrix["budgets"]["campaign_seconds"] == 1000
    assert matrix["pins"]["spec"] == "e5931f7dc979d8cebb93bb1e24cb839c5f6b6b9a"
    assert matrix["pins"]["contract"] == "a2dd10c2ec631950e213e8f42476abd62f12bf7b"
    assert matrix["pins"]["review"] == "a8c00d864dd98e3f2fca60eca27aca0a565d97dd"

    negatives = None
    for node in trees["fixtures.py"].body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "NEGATIVES"
                                               for t in node.targets):
            negatives = ast.literal_eval(node.value)
    assert len(negatives) == len(set(negatives)) == 16
    classes = {n.name: {m.name for m in n.body if isinstance(m, ast.FunctionDef)
                       and m.name.startswith("test_")}
               for n in trees["test_models.py"].body if isinstance(n, ast.ClassDef)}
    baseline_explicit = sum(len(v) for v in classes.values())
    assert baseline_explicit == 40
    regression_classes = {
        n.name: {m.name for m in n.body if isinstance(m, ast.FunctionDef)
                 and m.name.startswith("test_")}
        for n in trees["test_qa_regressions.py"].body if isinstance(n, ast.ClassDef)}
    regression_count = sum(len(v) for v in regression_classes.values())
    assert regression_count == 26
    classes.update(regression_classes)
    qa_inventory = json.loads((EXP / "qa-regressions.json").read_text(encoding="utf-8"))
    assert qa_inventory["qa_review_sha"] == QA_REVIEW_SHA
    assert qa_inventory["baseline_sha"] == "ad9af45f9516bec15becd1a8d469d03b52e64c65"
    assert qa_inventory["new_regression_tests"] == regression_count
    assert qa_inventory["runtime_status"] == "NOT_RUN"
    assert [row["finding"] for row in qa_inventory["findings"]] == [
        "QA-01", "QA-02", "QA-03", "QA-04", "QA-05"]
    listed = []
    for row in qa_inventory["findings"]:
        assert row["status"] == "AUTHORED_NOT_RUN"
        assert row["exact_counterexample_test"] in row["tests"]
        for reference in row["tests"]:
            cls, method = reference.split(".")
            assert method in regression_classes[cls]
            listed.append(reference)
    assert len(listed) == len(set(listed)) == regression_count
    evidence_contract = json.loads((EXP / "evidence-contract.json").read_text(encoding="utf-8"))
    assert evidence_contract["version"] == 2
    assert evidence_contract["qa_review_sha"] == QA_REVIEW_SHA
    assert evidence_contract["provenance_labels"] == ["FAKE", "SYNTHETIC", "REAL_WINDOWS"]
    # Dynamic negative expansion is checked from its literal finite fixture list.
    classes["TransportNegatives"] = {"test_" + phase + "_" + tail
                                    for phase in ("before", "after") for tail in negatives}
    for c in cases:
        cls, method = c["offline_test"].split(".")
        assert method in classes[cls], c["id"]
    expected_a = {"O-29.W." + m.removeprefix("test_") for m in classes["ObserverCases"]}
    expected_b = {"O-14.W." + phase + "_" + tail
                  for phase in ("before", "after") for tail in negatives}
    expected_b.update(("O-14.W.collector_probe_separate_tokens",
                       "O-15.W.valid_bound_collector_receipts",
                       "O-17.W.probe_denied_owner_simulation"))
    assert set(ids) == expected_a | expected_b

    banned = []
    for filename, tree in trees.items():
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = ([node.module or ""] if isinstance(node, ast.ImportFrom)
                         else [a.name for a in node.names])
                if any("maya_native" in n or n in ("maya", "pymel", "subprocess", "multiprocessing")
                       for n in names):
                    banned.append((filename, node.lineno, names))
    assert not banned, banned

    manifest = {"version": 1, "kind": "DETERMINISTIC_CODE_ONLY_FIXTURE",
                "pins": matrix["pins"], "source_sha256": hashes,
                "baseline_sha": qa_inventory["baseline_sha"], "qa_review_sha": QA_REVIEW_SHA,
                "matrix_ids": ids, "restart_policy": "INVALIDATE_ALL_PREVIOUS_AUTHORITY",
                "fixture_layers": ["FAKE", "SYNTHETIC"],
                "windows_tuple": None, "approved_actor_identities": None,
                "real_endpoint_binding": None, "etw_schema_and_oplock_parameters": None,
                "runtime_status": "NOT_RUN",
                "null_prerequisite_effect": "BLOCKED_REAL_EXECUTION",
                "secrets_exported": False}
    # Repo-local review artifacts only, no runtime/private/protected evidence sink.
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "fixture-manifest.json").write_text(
        json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n")
    report = {"check_kind": "STATIC_ONLY", "status": "STATIC_OK",
              "compiled_not_executed_python_files": len(trees),
              "python_version": sys.version.split()[0],
              "matrix_unique_ids": len(ids), "matrix_counts": {"EXP-A": 9, "EXP-B": 35},
              "authored_model_test_count": sum(len(v) for v in classes.values()),
              "baseline_authored_tests": 72, "qa_regression_tests": regression_count,
              "qa_review_sha": QA_REVIEW_SHA,
              "checks": ["AST parse and code-object compile without exec/import",
                         "strict literal inventory and exact 44 IDs",
                         "oracle v2 for both restart replay IDs",
                         "NOT_RUN/provenance/pins/budget consistency",
                         "offline test reference resolution",
                         "five QA exact-counterexample references and 26 authored regressions",
                         "evidence contract v2 with unchanged provenance labels",
                         "no production Native/Maya/subprocess/multiprocessing imports",
                         "deterministic source SHA-256 manifest"],
              "unit_tests_executed": False, "runner_executed": False,
              "fixture_actor_executed": False, "capability_discovery_executed": False,
              "windows_experiments_executed": False, "runtime_pass": False}
    (OUT / "static-checks.json").write_text(
        json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
