"""Data-only semantic/privacy checks. Never imports or executes inventoried tools."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT/'contracts/toolvault-p11'
FILES = ('catalog.v1.json','sources.v1.json','top10.v1.json','duplicates.v1.json','shelf-observations.v1.json')
PRIVATE = re.compile(r'(?i)(?:\b[a-z]:[\\/]|\\\\[A-Za-z0-9]|file://|/Users/|/home/|[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,})')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    problems=[]
    data={}
    hashes={}
    def require(condition,message):
        if not condition: problems.append(message)
    def strings(value):
        if isinstance(value,str):
            yield value
        elif isinstance(value,dict):
            for key,child in value.items():
                yield key
                yield from strings(child)
        elif isinstance(value,list):
            for child in value: yield from strings(child)
    for name in FILES:
        raw=(DATA/name).read_bytes()
        hashes[name]=hashlib.sha256(raw).hexdigest()
        data[name]=json.loads(raw)
        require(not any(PRIVATE.search(s) for s in strings(data[name])),f'{name}: private absolute path/email')
        require('literal_command_private' not in raw.decode('utf-8'),f'{name}: raw shelf command')
    catalog=data['catalog.v1.json']
    entries=catalog['entries']
    ids=[r['tool_id'] for r in entries]
    require(len(ids)==len(set(ids)),'duplicate entry IDs')
    source_rows=data['sources.v1.json']['sources']
    source_ids=[r['source_id'] for r in source_rows]
    require(len(source_ids)==len(set(source_ids)),'duplicate source IDs')
    sources=set(source_ids)
    indexed={r['tool_id']:r for r in entries}
    for row in entries:
        key=row['tool_id']
        require(row['origin'] in {'OWN','THIRD_PARTY','STOCK','UNKNOWN'},key+': origin')
        require(row['applicability'] in {'MAYA_NATIVE','CROSS_DCC','EXTERNAL_REFERENCE'},key+': applicability')
        require(row['executable_policy']=='DENY_READ_ONLY_INVENTORY',key+': execution policy')
        require(row['approval']['toolvault_approved'] is False,key+': invented approval')
        require(row['approval']['status']=='NOT_GRANTED',key+': approval status')
        require(row['tests']['status']=='NOT_RUN' and row['tests']['current_runtime']=='NOT_RUN',key+': current test claim')
        require(row['independent_flags']['APPROVED'] is False and row['independent_flags']['TESTED'] is None,key+': flag promotion')
        require(row['installation']['current_loaded']=='NOT_QUERIED',key+': current loaded inference')
        require(bool(row['source_refs']),key+': missing evidence')
        require(set(row['source_refs']) <= sources,key+': unresolved source reference')
        require('local_paths_private' not in row,key+': private paths field in public catalog')
        for relation in row['related_entries']:
            require(relation['tool_id'] in indexed,key+': unresolved related entry')
        if feature := row.get('integrated_feature'):
            parent_id = feature['parent_tool_id']
            parent = indexed.get(parent_id)
            require(row['entry_kind']=='INTEGRATION_COMPONENT' and not row['count_as_unique_tool'],key+': feature counted as a family')
            require(row['entrypoint']['status']=='HOST_OWNED_UI_CONTROL',key+': feature control is not host owned')
            require({'tool_id': parent_id, 'relation': 'PART_OF'} in row['related_entries'],key+': missing feature parent link')
            require(parent and parent['count_as_unique_tool'] and
                    {'tool_id': key, 'relation': 'HAS_INTEGRATED_FEATURE'} in parent['related_entries'],key+': missing parent backlink')
            require(row['installation']['status']=='REPORTED_INSTALLED' and row['independent_flags']['INSTALLED'] is None,
                    key+': integrated feature installation evidence')
        if row['count_as_unique_tool']:
            require(row['entry_kind']=='TOOL_FAMILY',key+': component counted as family')
        if row['installation']['status']=='FILES_PRESENT':
            require(row['independent_flags']['INSTALLED'] is None,key+': file presence promoted to installed')
    families=[r for r in entries if r['count_as_unique_tool']]
    summary=catalog['summary']
    require(summary['catalog_entries']==len(entries),'entry count mismatch')
    require(summary['unique_tool_families']==len(families),'family count mismatch')
    require(summary['non_counted_components_config_and_uncertain_groups']==len(entries)-len(families),'non-family count mismatch')
    require(summary['families_by_origin']==dict(Counter(r['origin'] for r in families)),'origin counts')
    require(summary['families_by_applicability']==dict(Counter(r['applicability'] for r in families)),'applicability counts')
    require(summary['families_by_installation_evidence']==dict(Counter(r['installation']['status'] for r in families)),'installation counts')
    require(summary['source_records']==len(source_rows),'source count mismatch')
    require(summary['new_runtime_tests']==0 and summary['toolvault_run_approvals']==0,'invented run/approval totals')
    required={f'MAYA-{i:03}' for i in range(1,29)}
    require(required <= set(ids),'missing MAYA001-028 coverage')
    require(indexed['LOCAL-HARD-EDGE-CANDIDATES']['count_as_unique_tool'] is False,'uncertain hard-edge merge/count')
    require(indexed['MAYA-013']['count_as_unique_tool'] is False,'configuration counted as tool')
    mesh=indexed['MESH-SCOUT']
    require(mesh['count_as_unique_tool'] is True,'missing Mesh Scout parent family')
    require(all(not indexed[r['tool_id']]['count_as_unique_tool'] for r in mesh['related_entries']),'Mesh component double count')
    shortlist=data['top10.v1.json']['tools']
    require(len(shortlist)==10 and len({r['tool_id'] for r in shortlist})==10,'top10 size/duplicates')
    require([r['rank'] for r in shortlist]==list(range(1,11)),'top10 rank sequence')
    for pick in shortlist:
        row=indexed.get(pick['tool_id'])
        require(bool(row),pick['tool_id']+': missing shortlist family')
        if row:
            require(row['origin']=='OWN' and row['applicability']=='MAYA_NATIVE',pick['tool_id']+': shortlist origin/scope')
            require(row['discovery']['source_available'] is True,pick['tool_id']+': shortlist missing source')
        require(pick['readiness']=='SOURCE_REVIEW_NEXT_NOT_EXECUTION_READY',pick['tool_id']+': premature readiness')
        require(set(pick['source_refs']) <= sources,pick['tool_id']+': shortlist missing source refs')
    phoenix=next(s for s in source_rows if s['source_id']=='INST-0291')
    require(phoenix['read_policy']=='STAT_ONLY' and phoenix['sha256'] is None,'unverified Phoenix binary read/copied')
    groups=data['duplicates.v1.json']['groups']
    empty=next(g for g in groups if g.get('sha256','').startswith('e3b0c442'))
    require(empty['kind']=='BYTE_IDENTICAL_SUPPORT_FILES','empty support counted as duplicate tools')
    require(all(g.get('automatic_delete') is False for g in groups),'automatic duplicate deletion')
    shelf=data['shelf-observations.v1.json']
    require(len(shelf['shelves'])==26 and len(shelf['custom_bindings'])==60,'shelf coverage counts')
    for binding in shelf['custom_bindings']:
        require(binding['source_ref'] in sources,binding['binding_id']+': missing shelf source')
        require(binding['execution_policy']=='DENY' and binding['not_counted_as_new_tool'],binding['binding_id']+': binding promotion')
        require(not re.search(r'[\n\r;$`{}=]|\b(?:import|from|def|class)\s|//',binding['label']),binding['binding_id']+': raw command fragment in label')
    for path in (ROOT/'docs/inventory/p11').glob('*.md'):
        require(not PRIVATE.search(path.read_text(encoding='utf-8')),str(path.name)+': private path/email in prose')
    record={'schema':'toolvault-p11-validation@1','verdict':'FAIL' if problems else 'PASS',
            'checks_scope':'Static data integrity, status semantics, shortlist, privacy and source crossrefs only; no tool/Maya tests',
            'entries':len(entries),'unique_tool_families':len(families),'sources':len(source_rows),
            'file_sha256':hashes,'problems':problems}
    if args.out:
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False))
    return bool(problems)

if __name__=='__main__':
    sys.exit(main())
