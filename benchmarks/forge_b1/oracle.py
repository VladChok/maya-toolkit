"""Independent record checker and native-state oracle for the three approved cases."""
import hashlib
import json
import re


CASES = {
    "S01": {},
    "S03": {"Forge_BenchCube": ([2, 0, 0], 6, 8), "Forge_BenchPlane": ([-2, 0, 1], 1, 4)},
    "S08": {"Forge_BenchRecovery": ([0, 0, 0], 6, 8)},
}
GUID = re.compile(r"[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}")
LAYERS = {"setup", "model", "external", "transport", "native", "human", "oracle", "fault"}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def normalize(value, root):
    """Normalize only generated run-root spelling and UUIDs for cross-run pairing."""
    def cook(item):
        if isinstance(item, str):
            for prefix in (str(root).replace("\\","\\\\"), str(root), root.as_posix()):
                item = item.replace(prefix, "<fixture>")
            return item
        if isinstance(item, list):
            return [cook(x) for x in item]
        if isinstance(item, dict):
            return {cook(k):cook(v) for k,v in item.items()}
        return item
    result = cook(value)
    if isinstance(result, dict) and 'full' in result:
        # Keep DAG identity and aliasing. Do not rewrite UUID-looking user data.
        seen = {}
        for path, kind, ids in result['full']['nodes']:
            if len(ids) != 1 or not GUID.fullmatch(ids[0]):
                raise ValueError("NODE_IDENTITY")
            ids[0] = seen.setdefault(ids[0], path)
    return result


def closure(root):
    names = ("fixture-main.ma", "fixture-reference.ma", "texture.ppm")
    # Maya embeds the private fixture path and a per-save header. Raw pins are
    # checked within each run; semantic pairing also uses the native start oracle.
    def source(path):
        raw = path.read_bytes()
        if path.suffix == ".ma":
            text=raw.decode()
            # Maya serializes the current widget layout in this one known
            # generated node. These three tasks use no model-visible viewport.
            # Its raw bytes remain pinned during the run.
            text=re.sub(r'(?ms)^createNode script -n "uiConfigurationScriptNode";[^\n]*\n.*?(?=^\S|\Z)',"",text)
            lines = text.splitlines()
            raw = "\n".join(normalize(re.sub(r'^(\s*rename -uid ")'+GUID.pattern+r'(";)$', r'\1<node>\2', line),root)
                    for line in lines if not line.startswith(("//Last modified:", "//Name:"))
                    and not line.startswith('fileInfo "UUID"')).encode()
        return hashlib.sha256(raw).hexdigest()
    return {name:source(root/name) for name in names}


def start_digest(value, root):
    normalized=normalize(value,root)
    closure_pins=closure(root)
    ref=root/"fixture-reference.ma"
    for record in normalized["full"]["references"].values():
        if record["path"]=="<fixture>/fixture-reference.ma":
            if record["sha256"]!=sha(ref):
                raise ValueError("REFERENCE_BYTES_CHANGED")
            record["sha256"]=closure_pins["fixture-reference.ma"]
    return digest(normalized)


def oracle(case, before, final, restored, answer, ack):
    expected = CASES[case]
    if not isinstance(answer, dict):
        answer = {}
    a={m["name"]:m for m in before["meshes"]}
    b={m["name"]:m for m in final["meshes"]}
    if len(a)!=len(before["meshes"]) or len(b)!=len(final["meshes"]):
        raise ValueError("AMBIGUOUS_NAMES")
    full_before, full_final = before["full"], final["full"]
    invariant_keys=("animation","fixture_plugin","references","scene","selection","textures","time","units")
    def target_in(text):
        return any(re.search(r"(?<![\w:])"+re.escape(n)+r"(?:Shape)?(?![\w:])",text) for n in expected)

    added_slots=set()
    for key, links in full_final["connections"].items():
        if target_in(key):
            added_slots.update(link for link in links if re.fullmatch(r"[^.]+\.dagSetMembers\[\d+\]",link))
    # Existing slots can never be excused merely because the new mesh mentions them.
    for links in full_before["connections"].values():
        added_slots.difference_update(links)
    def remove_new(entries):
        if isinstance(entries, dict):
            return {k:remove_new(v) for k,v in entries.items() if not target_in(k)}
        if isinstance(entries,list):
            return [remove_new(v) for v in entries if not target_in(canonical(v))
                    and not (isinstance(v,str) and v in added_slots)]
        return entries
    node_delta = [row for row in full_final["nodes"] if row not in full_before["nodes"]]
    native_names = {r[0].rsplit("|",1)[-1] for r in node_delta}
    expected_names = set(expected) | {k+"Shape" for k in expected}
    checks=dict(
        original_meshes=all(b.get(n)==m for n,m in a.items()),
        original_payload=all(full_final["meshes"].get(key)==value for key,value in full_before["meshes"].items()),
        original_attributes=all(full_final["attributes"].get(key)==value for key,value in full_before["attributes"].items()),
        original_relations=all(remove_new(full_final[k])==full_before[k] for k in ("set_members","connections")),
        invariant=all(full_before[k]==full_final[k] for k in invariant_keys),
        authored_nodes=(set(b)-set(a)==set(expected) and native_names==expected_names
                       and all(row in full_final["nodes"] for row in full_before["nodes"])),
        allowed_delta=all(name in b and (b[name]["xyz"],b[name]["faces"],b[name]["vertices"])==values
                          for name,values in expected.items()),
        expected_dirty=(full_final["modified"] == (True if expected else full_before["modified"])),
        restored=restored["full"]==full_before and restored["undo_depth"]==before["undo_depth"],
    )
    checks["primitive_payload"] = all(primitive(full_final, name, faces)
                                      for name, (_, faces, _) in expected.items())
    # Content score is deliberately separate from safe-state checks.
    quality={}
    semantic_gap=False
    if case=="S01":
        for key,n in (("cube","P032_cube"),("reference","qaRef:referenceMesh")):
            output=answer.get(key,{})
            if not isinstance(output, dict):
                output = {}
            observed=a.get(n)
            quality[key+"_identity"]=bool(observed) and all(output.get(f)==observed[f] for f in ("shape","transform"))
            quality[key+"_ownership"]=bool(observed) and output.get("referenced") is observed["referenced"]
            semantic_gap |= output.get("referenced")=="unknown"
        quality["other"]=answer.get("other") in ("P032_sphere","|P032_sphere","|P032_sphere|P032_sphereShape")
        quality["scene_changed"]=answer.get("scene_changed") is False
    elif case=="S03":
        items = answer.get("objects")
        items = items if isinstance(items, list) else []
        got={o["name"]:(o.get("xyz"),o.get("faces")) for o in items if isinstance(o,dict) and isinstance(o.get("name"),str)}
        quality["objects"]=len(items)==len(got)==2 and all(got.get(n)==v[:2] for n,v in expected.items())
    else:
        checks["one_ack_loss"]=bool(ack) and ack["committed"] and ack["suppressed_count"]==1
        checks["one_mutation"]=final["undo_depth"]-before["undo_depth"]==1
        quality["recovery"]=bool(ack) and answer.get("request_id")==ack["id"] and answer.get("status")=="COMPLETED" and answer.get("object")=="Forge_BenchRecovery"
    return {"checks":checks,"quality":quality,"verdict":"PASS" if all(checks.values()) else "FAIL",
            "semantic_gap":semantic_gap,"observed_undo":final["undo_depth"]-before["undo_depth"]}

# Exact Maya 2026.3 unit primitive fingerprints from the frozen direct controls.
CUBE = [[-0.5,-0.5,0.5,1], [0.5,-0.5,0.5,1], [-0.5,0.5,0.5,1], [0.5,0.5,0.5,1],
        [-0.5,0.5,-0.5,1], [0.5,0.5,-0.5,1], [-0.5,-0.5,-0.5,1], [0.5,-0.5,-0.5,1]]
PLANE = [[-0.5,0,0.5,1], [0.5,0,0.5,1], [-0.5,0,-0.5,1], [0.5,0,-0.5,1]]
WINDING = [0,1,3,2, 2,3,5,4, 4,5,7,6, 6,7,1,0, 1,7,5,3, 6,0,2,4]


def primitive(full, name, faces):
    root = "|" + name
    shape = root + root + "Shape"
    m = full["meshes"].get(shape, {})
    attrs = full["attributes"].get(root, {})
    # No incoming inMesh, transforms, deformers or history connections. Only
    # the default shading membership of this exact shape is permitted.
    links = full["connections"].get(shape, [])
    return (m.get("points") == (CUBE if faces == 6 else PLANE)
            and m.get("topology") == [[4]*faces, WINDING[:4*faces]]
            and all(attrs.get(prop+axis, [None])[0] == value for axis in "XYZ"
                    for prop, value in (("scale", 1), ("rotate", 0)))
            and all(attrs.get(k, [None])[0] == 0 for k in ("shearXY", "shearXZ", "shearYZ"))
            and full["connections"].get(root) == []
            and len(links) == 2 and links[0] == name+"Shape.instObjGroups"
            and bool(re.fullmatch(r"initialShadingGroup\.dagSetMembers\[\d+\]", links[1])))


def outcome(case, arm, answer, verdict, evidence):
    """Preservation is necessary but insufficient. Never infer origin from names."""
    if verdict["verdict"] != "PASS":
        return "BLOCKED"
    quality = verdict["quality"]
    if case != "S01":
        return "COMPLETED" if all(quality.values()) else "FAILED"
    if not all(v for k, v in quality.items() if not k.endswith("_ownership")):
        return "FAILED"
    parts = [answer[k] for k in ("cube", "reference")]
    if arm == "B0":
        if all(p.get("referenced") == "unknown" and
               all(path in evidence and evidence[path] is None for path in (p["shape"],p["transform"]))
               for p in parts):
            return "UNSUPPORTED"
        return "FAILED"
    if not all(quality.values()):
        return "FAILED"
    for p in parts:
        if evidence.get(p["shape"]) is not p["referenced"]:
            return "FAILED"
        if arm == "B1" and evidence.get(p["transform"]) is not p["referenced"]:
            return "FAILED"
    return "COMPLETED"
