import hashlib, json, sys, unittest
from pathlib import Path
sys.path.insert(0, "tools/ci"); sys.path.insert(0, ".")
import toolvault_ci_gate as gate
v4 = json.loads(Path("tools/ci/toolvault_required_tests.v4.json").read_text(encoding="utf-8"))
discovered = sorted(gate.normalize(t.id()) for t in gate._flatten(unittest.TestLoader().discover("tests")))
assert len(discovered) == len(set(discovered))
assert not any("_FailedTest" in i or "loader" in i for i in discovered), [i for i in discovered if "loader" in i]
assert set(v4["required"]) <= set(discovered), sorted(set(v4["required"]) - set(discovered))
added = sorted(set(discovered) - set(v4["required"]))
mods = ("test_toolvault_c4_support_selfcheck", "test_toolvault_c4_acceptance_policy")
assert all(i.split(".")[0] in mods for i in added), added
by = {m: sum(i.startswith(m + ".") for i in added) for m in mods}
data = {"inventory": "toolvault-required-tests", "version": 5,
 "previous": {"file": "toolvault_required_tests.v4.json", "version": 4, "required_count": v4["required_count"], "required_sha256": v4["required_sha256"]},
 "derived_from": {"base_commit": "a32695948a2064a62e28dd96bc8469191d636eff",
   "method": "unittest discovery of tests/ (start dir 'tests') on codex/toolvault-c4-i0-2-contract-closure; every v4 ID retained",
   "composition": {"v4": len(v4["required"]), **{f"c4_i0_2_{k.split('test_toolvault_c4_')[1]}": v for k, v in by.items()}}},
 "id_format": v4["id_format"], "update_policy": v4["update_policy"].replace("(v3, v4, ...)", "(v3, v4, v5, ...)"),
 "required_count": len(discovered),
 "required_sha256": hashlib.sha256("\n".join(discovered).encode("utf-8")).hexdigest(),
 "windows_only": v4["windows_only"], "browser_modules": v4["browser_modules"], "browser_count": v4["browser_count"],
 "required": discovered}
Path("tools/ci/toolvault_required_tests.v5.json").write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
gate.load_inventory("tools/ci/toolvault_required_tests.v5.json")
print(len(discovered), by, data["required_sha256"])
