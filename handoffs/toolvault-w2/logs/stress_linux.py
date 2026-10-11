import os, sys; sys.path.insert(0, os.getcwd())
import sys, unittest, io
mod, n = sys.argv[1], int(sys.argv[2])
names = [f"{mod}.RegistryHTTPTests.{t}" for t in ("test_all_routes_zero_package_and_private_data",
         "test_revision_cursor_binding_and_a_b_a2", "test_pin_alive_during_serialization_and_closed_on_errors",
         "test_pin_closes_after_server_tail_not_before_client_read")]
fails = {}
for i in range(n):
    r = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(unittest.TestLoader().loadTestsFromNames(names))
    for t, tb in r.failures + r.errors:
        fails[t.id().split('.')[-1]] = fails.get(t.id().split('.')[-1], 0) + 1
        print("FAIL", i, t.id(), tb[-800:], flush=True)
print(mod, "iterations", n, "tests", len(names) * n, "failures", fails or 0)
