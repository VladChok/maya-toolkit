"""Prepare the reviewed additional Receiver entry in a separate Companion copy."""
import hashlib
from pathlib import Path


def config_bytes(original, contract):
    if hashlib.sha256(original).hexdigest() != contract["previous_companion_config"]:
        raise ValueError("COMPANION_SOURCE_PIN")
    anchor = b"RUNTIME_FILES = {"
    if original.count(anchor) != 1:
        raise ValueError("COMPANION_CONFIG_SHAPE")
    table = contract["receiver_lf"]
    added = ("RECEIVER_COHORTS[" + repr(contract["name"]) + "] = {\n" +
             "".join(f"    {name!r}: {pin!r},\n" for name, pin in sorted(table.items())) + "}\n")
    result = original.replace(anchor, added.encode("ascii") + anchor)
    if hashlib.sha256(result).hexdigest() != contract["companion"]["operator_host/config.py"]:
        raise ValueError("COMPANION_CONTRACT_PIN")
    return result
