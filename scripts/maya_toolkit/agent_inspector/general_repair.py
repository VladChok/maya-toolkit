"""Object-scoped, contract-selected repairs. Called from MAYA-026's isolated worker."""
from collections import defaultdict
import re
import shutil
import tempfile
from pathlib import Path
import numpy as np

from ..mirror_texture_transfer import maya
from ..mirror_texture_transfer.files import sha256
from . import policy, scene_proof as proof
from .inspection import scan_scene
from .uv_proposal import local_proposal

NAME = "MAYA-027-NAME"
TRS = "MAYA-027-TRS"
PIVOT = "MAYA-027-PIVOT"


def next_name(path, occupied):
    leaf = path.rsplit("|",1)[-1]
    match = re.fullmatch(r"p(Cube|Sphere|Cylinder|Plane|Cone|Torus)(\d+)", leaf)
    stem = ("mesh_"+match[1].lower()+"_"+match[2]) if match else re.sub(r"[^A-Za-z0-9_]+","_",leaf).strip("_")
    if not stem or not stem[0].isalpha():
        stem = "mesh_"+stem
    name = stem
    suffix = 2
    while name.casefold() in occupied:
        name = f"{stem}_{suffix:02d}"
        suffix += 1
    return name


def _facts(cmds,node,tool,value,strategy):
    risks=proof.static_risks(cmds,node)
    facts=dict(general_mode=True,static_leaf=not risks)
    if tool==NAME:
        facts["portable_name_free"]=bool(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*",value)) and not cmds.ls(value)
    elif tool==TRS:
        facts["simple_uniform_trs"]=proof.simple_trs(cmds,node)
        facts["constant_shader"]=proof.constant_shader(cmds,node)
    elif tool==PIVOT:
        facts["pivot_policy_selected"]=strategy in ("bounds-center","bounds-base")
    return facts,risks


def build(inputs, findings, strategy, image, *, asset_dir=None):
    om,cmds=maya._api()
    shapes=sorted(cmds.ls(type="mesh",long=True,noIntermediate=True) or [])
    occupied={n.rsplit("|",1)[-1].casefold() for n in cmds.ls(long=True) or []}
    by_subject=defaultdict(list)
    for finding in findings:
        by_subject[finding["subject"]].append(finding)
    operations, refusals, uv_plans=[],[],[]
    contracts=policy.registry()
    retained_names=set()

    def offer(tool,node,value,issues):
        facts,risks=_facts(cmds,node,tool,value,strategy)
        codes=sorted({i["code"] for i in issues})
        contract=policy.select(contracts,"fix",codes,facts)
        if not contract or contract["id"]!=tool:
            missing=[p for p in contracts[tool]["preconditions"] if not facts.get(p)]
            refusals.append(dict(subject=node,tool=tool,issues=codes,reasons=risks+missing))
            return
        operations.append(dict(tool=tool,subject=node,value=value,issues=issues,risk=contract["risk"],
                               required=contract["verification"],rollback=contract["rollback"]))

    blockers=[i["code"] for i in findings if i["severity"]=="blocker"]
    if not blockers:
        for shape in shapes:
            node=shape.rsplit("|",1)[0]
            issues=by_subject[node]
            trs=proof.channels(cmds,node)
            if any(proof.delta(trs[field],goal)>1e-7 for field,goal in
                   (("translate",[0]*3),("rotate",[0]*3),("scale",[1]*3))):
                finding=policy.issue("NONIDENTITY_TRS","pivots_transforms",node,
                                     "Local transform differs from identity.",severity="review",channels=trs)
                findings.append(finding)
                offer(TRS,node,"identity",[finding])
            external=[i for i in issues if i["code"]=="EXTERNAL_PIVOT"]
            if strategy!="keep" and external:
                bounds=np.asarray(cmds.exactWorldBoundingBox(node)).reshape(2,3)
                pos=bounds.mean(0)
                if strategy=="bounds-base":
                    axis={"y":1,"z":2}[cmds.upAxis(q=True,axis=True)]
                    pos[axis]=bounds[0,axis]
                offer(PIVOT,node,pos.tolist(),external)
            leaf=node.rsplit("|",1)[-1]
            names=[i for i in issues if i["code"] in {"DEFAULT_OBJECT_NAME","DUPLICATE_SHORT_NAME"}]
            if leaf not in retained_names and all(i["code"]=="DUPLICATE_SHORT_NAME" for i in names):
                names=[]
            retained_names.add(leaf)
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*",leaf):
                finding=policy.issue("NONPORTABLE_MESH_NAME","names",node,"Name outside portable ASCII convention.",severity="review")
                names.append(finding)
                findings.append(finding)
            if names:
                value=next_name(node,occupied)
                offer(NAME,node,value,names)
                occupied.add(value.casefold())
        stacked=[s for s in shapes if any(i["code"]=="UV_STACK_REVIEW" for i in by_subject[s])]
        if stacked:
            inspector=policy.select(contracts,"inspect",["UV_STACK_REVIEW"],{"general_mode":True})
            if not inspector or inspector["id"]!="MAYA-027-UV-PLAN":
                raise ValueError("No registered local UV planner")
            meshes={s:maya.snapshot(s) for s in shapes}
            for s in stacked:
                m=meshes[s]
                fingerprints=[mesh.fingerprint() for mesh in meshes.values()]
                result=local_proposal(m,[other for key,other in meshes.items() if key!=s],image)
                if result["status"]=="CANDIDATE_FOR_REVIEW":
                    # Coincident UV coordinates can refer to multiple Maya IDs.
                    # Never offer to move a point unless its full scope is known.
                    table=np.column_stack(om.MFnMesh(maya._shape(s)).getUVs())
                    ids=np.flatnonzero((table==result["before_uv"]).all(1))
                    if len(ids)==1:
                        result["maya_uv_id"]=int(ids[0])
                    else:
                        result=dict(status="REFUSED",reason="AMBIGUOUS_UV_ID",executable=False)
                checks=dict(read_only=fingerprints==[mesh.fingerprint() for mesh in meshes.values()])
                policy.verify_contract(inspector,checks)
                uv_plans.append(dict(tool=inspector["id"],subject=s,changed_components=[],checks=checks,
                                     visual_qa="NOT_VERIFIED",rollback=inspector["rollback"],**result))
    if operations:
        try:
            dependencies=proof.texture_files(cmds, asset_dir)
        except ValueError as exc:
            refusals.append(dict(subject="scene",reasons=[str(exc)]))
            dependencies={}
    else:
        dependencies={}
    unsafe=bool(blockers or refusals)
    steps=[] if unsafe else [op["tool"] for op in operations]
    status="BLOCKED" if unsafe else "PLANNED" if steps else "INSPECTION_ONLY"
    if not steps and any(u["status"]=="REFUSED" for u in uv_plans):
        status="BLOCKED"
    binding=dict(inputs=inputs, strategy=strategy, findings=findings, operations=operations, uv=uv_plans,
                 refusals=refusals,contracts=contracts, dependencies=dependencies,schema=1)
    return dict(status=status,steps=steps,operations=operations,refusals=refusals,uv_plans=uv_plans,
                reason=", ".join(blockers) or ("Unsafe requested operation" if status=="BLOCKED" else None),
                requires_confirmation=bool(steps), dependency_digest=policy.digest(dependencies), id=policy.digest(binding))


def _edit(cmds,op):
    node=op["subject"]
    if op["tool"]==NAME:
        cmds.rename(node,op["value"],ignoreShape=True)
    elif op["tool"]==TRS:
        cmds.makeIdentity(node,apply=True,translate=True,rotate=True,scale=True,normal=0)
    elif op["tool"]==PIVOT:
        cmds.xform(node,worldSpace=True,pivots=op["value"],preserve=True)
    else:
        raise ValueError("Unregistered general handler")


def execute(args,out,stage,report,inputs,model_copy,texture,image,findings):
    _,cmds=maya._api()
    strategy=args.pivot_strategy
    asset_dir=args.model.resolve().parent
    intent=build(inputs,findings,strategy,image,asset_dir=asset_dir)
    report.update(planner="MAYA-027",plan=intent,issues_before=findings)
    if intent["status"]!="PLANNED":
        report["status"]=intent["status"]
        return
    if not args.apply:
        report["status"]="DRY_RUN"
        return
    if args.approve_plan!=intent["id"]:
        report["status"]="CONFIRMATION_REQUIRED"
        return
    report["phases"].append("FIX")
    dependencies=proof.texture_files(cmds, asset_dir)
    if policy.digest(dependencies)!=intent["dependency_digest"]:
        raise ValueError("Texture dependency changed since plan approval")
    environment=proof.surroundings(cmds)
    original=proof.capture()
    for op in intent["operations"]:
        node=op["subject"]
        if sha256(model_copy)!=inputs["model"] or (texture and sha256(texture)!=inputs["texture"]):
            raise ValueError("Staged inputs changed")
        facts,_=_facts(cmds,node,op["tool"],op["value"],strategy)
        contract=policy.authorize(op["tool"],intent,facts,True,args.approve_plan)
        before=proof.capture()
        key=proof.uuid(cmds,maya._shape(node).fullPathName())
        event=dict(tool=op["tool"],original_issues=op["issues"],subject=node,
                   before=proof.public(before[key]),rollback=contract["rollback"],
                   visual_qa="NOT_VERIFIED",verification="NOT_VERIFIED")
        report["actions"].append(event)
        _edit(cmds,op)
        after=proof.capture()
        error=proof.verify(before,after,key,op)
        event.update(after=proof.public(after[key]),changed_components=proof.changes(before[key],after[key]),
                     max_world_component_error=error,
                     checks=dict(component_postcondition=True,world_mesh_and_bounds=True,
                                 topology_uv_materials=True,dag_and_connections=True))
    report["phases"].append("VALIDATE")
    with tempfile.TemporaryDirectory(dir=stage) as temporary:
        _save_verified(cmds,Path(temporary)/"pending.mb",out,report,args,inputs,strategy,image,
                       original,after,environment,dependencies)


def _save_verified(cmds,final,out,report,args,inputs,strategy,image,original,after,environment,dependencies):
    cmds.file(rename=str(final))
    cmds.file(save=True,type="mayaBinary")
    cmds.file(str(final),open=True,force=True,executeScriptNodes=False)
    reopened=proof.capture()
    proof.verify(after,reopened)
    cumulative=max(proof.delta(old[k],reopened[key][k]) for key,old in original.items()
                   for k in ("points","normals","bounds"))
    if cumulative>proof.TOL:
        raise ValueError("Cumulative world-space drift exceeds tolerance")
    report["max_reopened_world_component_error"]=cumulative
    if proof.surroundings(cmds)!=environment:
        raise ValueError("Other DAG paths, transforms or scene context changed")
    scan=scan_scene(args.model.resolve().parent)
    report["issues_after"]=scan["issues"]
    # Require convergence for the same policy, including operations on renamed objects.
    if proof.texture_files(cmds,args.model.resolve().parent)!=dependencies:
        raise ValueError("Texture binding or file contents changed")
    followup=build(inputs,report["issues_after"],strategy,image,asset_dir=args.model.resolve().parent)
    if followup["operations"] or followup["refusals"] or any(i["severity"]=="blocker" for i in report["issues_after"]):
        raise ValueError("Reopened copy still needs requested repairs")
    for event in report["actions"]:
        event["checks"]["saved_scene_readback"]=True
        policy.verify_contract(policy.registry()[event["tool"]],event["checks"])
        event["verification"]="VERIFIED_THIS_RUN"
    # The saved file is opened only from a fresh private stage. Expose it after all checks.
    product=out/"work_products"/"Repaired.mb"
    product.parent.mkdir()
    shutil.copyfile(final,product)
    expected=sha256(final)
    if sha256(product)!=expected:
        raise ValueError("Candidate copy checksum mismatch")
    report.update(status="TECHNICALLY_VERIFIED",technical_validation="VERIFIED_THIS_RUN",
                  verified_outputs={product.name:expected})
