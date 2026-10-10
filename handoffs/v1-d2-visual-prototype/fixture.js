/* SYNTHETIC design data. Presentation model, not raw API responses. */
window.categories=[
{id:"modeling",label:"Modeling",icon:"◇",description:"Shape, clean and refine geometry"},
{id:"animation",label:"Animation",icon:"↝",description:"Work with motion and keyframes"},
{id:"rigging",label:"Rigging",icon:"⌘",description:"Build and maintain character rigs"},
{id:"workflow",label:"Workflow",icon:"▦",description:"Organize repetitive scene work"}];
const seeds=[
["Edge Flow Helper","Adjust edge spacing along curved surfaces.","modeling"],
["Motion Offset","Explore timing offsets across selected animation curves.","animation"],
["Joint Naming Assistant","Review consistent names across a joint hierarchy.","rigging"],
["Scene Organization","Group and inspect scene metadata without changing the Registry.","workflow"],
["Surface Selection and Very Long UnbrokenFamilyNameForResponsiveContentVisibilityChecks","Review mesh regions and compare selection intent across a complex production asset.","modeling"],
["Curve Cleanup","Inspect animation curves for redundant keys.","animation"],
["Rig Relationship Viewer","Describe relationships between control groups.","rigging"],
["Workspace Notes","Read documented workflow notes for a scene.","workflow"]];
window.families=Array.from({length:28},(_,i)=>{const s=seeds[i%8];return {
familyId:"synthetic-family-"+(i+1),displayName:s[0]+(i>=8?" · Variant "+(Math.floor(i/8)+1):""),summary:s[1],categoryIds:[s[2]],
versionCount:i===0?0:i===1?3:1,inventoryStatus:i===0?"UNKNOWN":i%3===0?"DISCOVERED":"METADATA_RECORDED",
verificationStatus:i===0?"UNKNOWN":i%2?"REPORTED":"STATIC_CHECKED",
evidenceGrades:i===0?[]:["source_located"],evidenceScope:"family",
packages:i===0?[]:Array.from({length:i===1?3:1},(_,j)=>({packageVersionId:"synthetic-package-"+i+"-"+j,versionLabel:"1."+j+".0",sourceKind:"OWN",licenseStatus:"unknown"})),
familyProvenance:{provenanceId:"synthetic-provenance-"+i,originKind:"manual_record",trustLevel:"REPORTED",observedAt:"2026-10-11T00:00:00Z"},
claims:i===0?[]:[{claimId:"synthetic-claim-"+i,scope:"family",subjectId:"synthetic-family-"+(i+1),field:"purpose",claimClass:"REPORTED",value:"Purpose is recorded as synthetic author metadata.",evidenceId:null}],
evidence:i===0?[]:Array.from({length:27},(_,j)=>({evidenceId:"synthetic-evidence-"+i+"-"+j,scope:"family",familyId:"synthetic-family-"+(i+1),originRef:"synthetic-provenance-"+i,recordedAt:"2026-10-11T00:00:00Z",limitations:["Synthetic illustration; no runtime test"],grade:"source_located",claim:"Synthetic family evidence record "+(j+1)+". No runtime verification implied."}))
}});