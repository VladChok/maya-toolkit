"""QA-only failure in disposable B1 after exactly one successful creation."""
from maya_toolkit.code_mode.v1.b1.native import NativeB1

original = NativeB1.create_item


def fail_second(self, c, item, owner, created):
    if len(created) == 1:
        with (self.root/"injected-second-item.json").open("x") as f:
            f.write('{"created":1,"fault":"before_second_item"}')
        raise RuntimeError("QA_INJECT_SECOND")
    return original(self, c, item, owner, created)


NativeB1.create_item = fail_second
