import hashlib, json, sys, unittest
from pathlib import Path
sys.path.insert(0, "tools/ci"); sys.path.insert(0, ".")
import toolvault_ci_gate as gate
v2 = json.loads(Path("tools/ci/toolvault_required_tests.v2.json").read_text(encoding="utf-8"))
discovered = sorted(gate.normalize(t.id()) for t in gate._flatten(unittest.TestLoader().discover("tests")))
assert len(discovered) == len(set(discovered))
assert set(v2["required"]) <= set(discovered), sorted(set(v2["required"]) - set(discovered))
added = sorted(set(discovered) - set(v2["required"]))
assert all(i.split(".")[0] in ("test_toolvault_c4_support_selfcheck", "test_toolvault_c4_acceptance_policy") for i in added), added
by = {m: sum(i.startswith(m + ".") for i in added) for m in ("test_toolvault_c4_support_selfcheck", "test_toolvault_c4_acceptance_policy")}
data = {"inventory": "toolvault-required-tests", "version": 3,
 "previous": {"file": "toolvault_required_tests.v2.json", "version": 2, "required_count": v2["required_count"], "required_sha256": v2["required_sha256"]},
 "derived_from": {"base_commit": "705020b2f090e4579eaa608542538298a654b1e5",
   "method": "unittest discovery of tests/ (start dir 'tests') on codex/toolvault-c4-i0-foundation; every v2 ID retained; cross-checked against the I0 Linux and Windows full-suite gate records",
   "composition": {"v2": len(v2["required"]), **{f"c4_i0_{k.split('test_toolvault_c4_')[1]}": v for k, v in by.items()}}},
 "id_format": v2["id_format"], "update_policy": v2["update_policy"],
 "required_count": len(discovered),
 "required_sha256": hashlib.sha256("\n".join(discovered).encode("utf-8")).hexdigest(),
 "windows_only": v2["windows_only"], "browser_modules": v2["browser_modules"], "browser_count": v2["browser_count"],
 "required": discovered}
Path("tools/ci/toolvault_required_tests.v3.json").write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
gate.load_inventory("tools/ci/toolvault_required_tests.v3.json")
print(len(discovered), by, data["required_sha256"])
