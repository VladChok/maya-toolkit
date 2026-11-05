"""One artist entry point. Local config, pinned native packages, and exact human approval."""
import argparse
import json
from pathlib import Path
import sys
from . import store, pipeline, delivery
from .host import Host
from ..forge_artist import markdown
from ..shared_asset import require


def arguments(argv):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',required=True,type=Path)
    sub=parser.add_subparsers(dest='command',required=True)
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
    return parser.parse_args(argv)


def main(argv=None):
    args=arguments(argv)
    host=Host(args.config)
    command=args.command
    if command in ('inspect','preserve'):
        source=store.local(args.asset)
        job,state=store.create(host.jobs,source,'PRESERVE_VERIFIED' if command=='preserve' else 'CLEAN_STRICT',args.pivot_strategy)
    else:
        job,state=store.lookup(host.jobs,args.job)
    with store.writer(job):
        _,state=store.lookup(host.jobs,job.name)
        try:
            if command in ('inspect','preserve'):
                state['host_config_sha256']=host.config_sha
                store.save(job/'state.json',state)
                pipeline.intake(job,state,args.contract_sha256)
                pipeline.prepare(host,job,state)
            else:
                require(state['host_config_sha256']==host.config_sha,'HOLD_CHANGED_HOST_CONFIG')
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
                        if 'execution' in state['artifacts'] and 'candidate' not in state['artifacts']:
                            pipeline.validate(host,job,state)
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
        except (ValueError,OSError,KeyError,RuntimeError,TypeError,TimeoutError) as exc:
            reason=str(exc)
            # A denied command does not consume an approved plan or destroy a good job.
            denied=reason in ('HOLD_STALE_APPROVAL','HOLD_REPAIR_NOT_AUTHORIZED','HOLD_DELIVERY_NOT_AUTHORIZED',
                              'HOLD_ALREADY_ROLLED_BACK','HOLD_REVOKED_JOB','HOLD_STAGE_AGAIN')
            if not denied and state['status']!='ROLLED_BACK':
                was_applying=state['status']=='APPLYING'
                store.stage(job,state,'REVIEW_RETRY' if was_applying else 'HOLD')
                state['error']=reason
                store.save(job/'state.json',state)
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
