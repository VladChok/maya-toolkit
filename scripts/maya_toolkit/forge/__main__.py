"""One artist entry point. Local config, pinned native packages, and exact human approval."""
import argparse
import json
from pathlib import Path
from uuid import UUID
import sys
import subprocess
from . import store, pipeline, delivery
from .host import Host
from ..forge_artist import markdown, summarize
from ..shared_asset import require
from ..portable_clean import copy_checked


def arguments(argv):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',required=True,type=Path)
    parser.add_argument('--config-sha256',help='Pin the trusted host before any job directory or subprocess is created')
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('diagnose',help='Read-only static GLB inspection with an independently supplied source digest')
    p.add_argument('asset',type=Path)
    p.add_argument('--source-sha256',required=True)
    p.add_argument('--sid-head', action='store_true', help='Inspect the pinned SID two-material COLOR_0 delivery and its adjacent provenance files')
    p=sub.add_parser('verify-diagnostic',help='Reopen a relocated BaseColor diagnostic scene against its verified local job')
    p.add_argument('job')
    p.add_argument('package',type=Path)
    for cmd in ('inspect','preserve'):
        p=sub.add_parser(cmd)
        p.add_argument('asset',type=Path)
        p.add_argument('--contract-sha256')
        p.add_argument('--pivot-strategy',choices=('keep','bounds-center'),default='bounds-center')
    for cmd in ('repair','status','export','resume','rollback'):
        p=sub.add_parser(cmd)
        p.add_argument('job')
        if cmd=='repair':
            p.add_argument('--approve-plan',required=True)
    p=sub.add_parser('inspect-received',help='Inspect one operator-pinned upload in a trusted Mesh Scout receiver root')
    p.add_argument('root',type=Path)
    p.add_argument('job_id')
    p.add_argument('--receipt-sha256',required=True)
    p.add_argument('--source-sha256',required=True)
    p.add_argument('--preserve',action='store_true')
    p.add_argument('--pivot-strategy',choices=('keep','bounds-center'),default='bounds-center')
    for cmd in ('verify','open-copy'):
        p=sub.add_parser(cmd)
        p.add_argument('delivery',type=Path)
        p.add_argument('--manifest-sha256',required=True)
    return parser.parse_args(argv)


def main(argv=None):
    args=arguments(argv)
    host=Host(args.config,expected_sha=args.config_sha256)
    command=args.command
    if command=='verify-diagnostic':
        from .project import verify_copy
        print(json.dumps(verify_copy(host,args.job,args.package),ensure_ascii=True))
        return 0
    if command in ('verify','open-copy'):
        from .review import open_delivery
        result=open_delivery(host,args.delivery,args.manifest_sha256,review=command=='open-copy')
        print(json.dumps(result,ensure_ascii=True))
        return 0
    new_job=command in ('inspect','preserve','inspect-received','diagnose')
    if new_job:
        if command=='inspect-received':
            require(str(UUID(args.job_id))==args.job_id,'HOLD_RECEIVER_JOB_ID')
            source=store.local(args.root/args.job_id/'payload.glb')
        else:
            source=store.local(args.asset)
        preserve=command=='preserve' or (command=='inspect-received' and args.preserve)
        profile='INSPECT_ONLY' if command=='diagnose' else ('PRESERVE_VERIFIED' if preserve else 'CLEAN_STRICT')
        job,state=store.create(host.jobs,source,profile,getattr(args,'pivot_strategy','keep'))
    else:
        job,state=store.lookup(host.jobs,args.job)
    with store.writer(job):
        _,state=store.lookup(host.jobs,job.name)
        # Reject an unrelated caller before recovery, reports, or quarantine touch the job.
        if not new_job and state.get('host_config_sha256')!=host.config_sha:
            print(json.dumps(dict(job_id=job.name,status='HOLD',reason='HOLD_CHANGED_HOST_CONFIG')))
            return 2
        try:
            if state['status'] not in ('ROLLED_BACK','STAGING'):
                delivery.quarantine_orphans(job,state)
            if new_job:
                state['host_config_sha256']=host.config_sha
                store.save(job/'state.json',state)
                if command=='diagnose':
                    require(source.suffix.lower()=='.glb','HOLD_DIAGNOSTIC_FORMAT')
                    state['requested_pin']=args.source_sha256
                    if args.sid_head:
                        from .sid_head import SOURCE_PIN
                        require(args.source_sha256 == SOURCE_PIN, 'HOLD_SID_HEAD_DIGEST')
                        state['sid_head'] = True
                if command=='inspect-received':
                    probe=pipeline.attempt(job,'provenance')
                    bound=host.run('received',dict(root=str(store.local(args.root)),job_id=args.job_id,
                                   receipt_pin=args.receipt_sha256,source_pin=args.source_sha256),probe)
                    require(store.local(bound['source'])==source,'HOLD_RECEIVER_SOURCE')
                    receipt=job/'inputs'/'Receiver.json'
                    copy_checked(source.parent/'receipt.json',receipt,args.receipt_sha256)
                    store.pin(job,state,'receiver_receipt',receipt)
                    state['receiver']=dict(job_id=args.job_id,receipt_sha256=args.receipt_sha256,
                                           source_sha256=args.source_sha256)
                pipeline.intake(job,state,getattr(args,'contract_sha256',None),host)
                if command=='diagnose':
                    from . import project
                    project.prepare(host,job,state)
                else:
                    pipeline.prepare(host,job,state)
            else:
                if command=='rollback':
                    delivery.rollback(job,state)
                else:
                    require(state['status']!='ROLLED_BACK' or command=='status','HOLD_REVOKED_JOB')
                    if state['status']!='ROLLED_BACK':
                        store.check(job,state)
                    if command=='repair':
                        pipeline.repair(host,job,state,args.approve_plan)
                    if command=='resume':
                        require('originals' in state and state['gates']['G1']=='PASS','HOLD_STAGE_AGAIN')
                        if state['profile']=='INSPECT_ONLY':
                            if state['status']!='DIAGNOSTIC_VERIFIED':
                                from . import project
                                project.prepare(host,job,state)
                        elif 'execution' in state['artifacts'] and 'candidate' not in state['artifacts']:
                            pipeline.validate(host,job,state)
                        elif state['status']=='VALIDATING' and 'candidate' in state['artifacts']:
                            store.stage(job,state,'READY_TO_EXPORT')
                        elif state['status'] in ('APPLYING','REVIEW_RETRY'):
                            store.stage(job,state,'REVIEW_RETRY')
                        elif state['status'] not in ('READY_TO_EXPORT','DELIVERED','AWAITING_APPROVAL','PUBLISHING'):
                            pipeline.prepare(host,job,state)
                    if command=='export':
                        delivery.publish(host,job,state)
            if state['status']=='ROLLED_BACK':
                print(json.dumps(dict(job_id=job.name,status='ROLLED_BACK',delivery=None)))
                return 0
            view=delivery.summary(job,state)
        except (ValueError,OSError,KeyError,RuntimeError,TypeError,subprocess.TimeoutExpired) as exc:
            reason=str(exc)
            # A denied command does not consume an approved plan or destroy a good job.
            denied=reason in ('HOLD_STALE_APPROVAL','HOLD_REPAIR_NOT_AUTHORIZED','HOLD_DELIVERY_NOT_AUTHORIZED',
                              'HOLD_ALREADY_ROLLED_BACK','HOLD_REVOKED_JOB','HOLD_STAGE_AGAIN')
            if not denied and state['status']!='ROLLED_BACK':
                was_applying=state['status']=='APPLYING'
                store.stage(job,state,'REVIEW_RETRY' if was_applying else 'HOLD')
                state['error']=reason
                store.save(job/'state.json',state)
                # Integrity failures may implicate a report itself. Avoid reading it for the error summary.
                try:
                    store.check(job,state)
                    failed=delivery.summary(job,state)
                except (OSError,ValueError,KeyError,TypeError):
                    failed=summarize(dict(state,artifacts={},gates={k:'NOT_VERIFIED' for k in state['gates']}))
                store.save(job/'reports'/'Artist_Report.json',failed)
                (job/'reports'/'Artist_Report.md').write_text(markdown(failed),encoding='utf8')
            print(json.dumps(dict(job_id=job.name,status='HOLD',reason=reason),ensure_ascii=True))
            return 2
        if command!='status':
            store.save(job/'reports'/'Artist_Report.json',view)
            (job/'reports'/'Artist_Report.md').write_text(markdown(view),encoding='utf8')
        print(json.dumps(dict(job_id=job.name,status=state['status'],approval=state.get('approval_digest'),
                              report=str(job/'reports'/'Artist_Report.md'),artifacts=state['artifacts'],error=state.get('error'))))
        return 2 if state['status'] in ('HOLD','REVIEW_RETRY') else 0


if __name__=='__main__':
    try:
        raise SystemExit(main())
    except (OSError,KeyError,TypeError,ValueError,RuntimeError) as exc:
        print(json.dumps(dict(status='HOLD',reason=str(exc)),ensure_ascii=True),file=sys.stderr)
        raise SystemExit(2)
