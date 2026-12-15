"""Compare two completed trials after blind human scoring. No default points or inferred verdict."""
import json
import secrets
from .plan import HERE, BUDGET, verify, require, digest, pin, encode
from .capture import frames

RUBRIC=json.loads((HERE/'rubric.json').read_bytes())


def grade(review):
    require(set(review['gates'])==set(RUBRIC['gates']) and
            all(type(v)==bool for v in review['gates'].values()),'GATES')
    require(type(review['notes'])==str and review['notes'].strip(),'REVIEW_NOTES')
    result={}
    for section in ('geometry','art'):
        weights=RUBRIC[section]
        points=review[section]
        require(set(points)==set(weights) and all(type(n)==int and 0<=n<=5 for n in points.values()),'SCORES')
        result[section]=sum(points[k]*w for k,w in weights.items())/5
    result['eligible']=all(review['gates'].values())
    return result


def summarize(root,arm,review):
    folder=root/arm
    log=json.loads((folder/'trial.json').read_bytes())
    require(log['status']=='REVIEW_REQUIRED' and log['arm']==arm and
            log['history']==dict(undo=True,redo=True,identity=True),'INCOMPLETE')
    require(review['trial_sha256']==pin(folder/'trial.json'),'WRONG_TRIAL')
    closed=json.loads((folder/'closed.json').read_bytes())
    session=json.loads((folder/'session.json').read_bytes())
    require(closed['status']=='CLOSED' and closed['plan_sha256']==pin(root/'plan.json') and
            closed['trial_sha256']==review['trial_sha256'],'CLOSURE')
    require(session['chatgpt'] and session['ordinary_usage'] and not session['extra_credits']
            and session['model']=='gpt-6.3-astra' and session['effort']=='high' and session['tier']=='default'
            and session['history']==0,'ROUTE')
    scores=grade(review)
    require(all(e['completed'] for e in log['events']),'FAILED_CALL')
    sequence=['maya_python_create'] if arm=='A' else ['forge_mesh_preview','forge_mesh_apply']
    require(0<log['proposals']<=BUDGET['proposals'] and
            [e['name'] for e in log['events']]==sequence*log['proposals'],'CALLS')
    require(len(log['turns'])==len(log['captures'])==log['proposals']+1 and
            log['corrections']==log['proposals']-1,'CORRECTIONS')
    for i,row in enumerate(log['captures'],1):
        folder_i=folder/f'view-{i}'
        require(frames(folder_i)==row['images'] and row['files']=={
            p.name:pin(p) for p in folder_i.iterdir() if p.is_file()},'CAPTURE_DRIFT')
    detail=json.loads((folder_i/'measurements.json').read_bytes())
    width,height=detail['dimensions_cm']
    # A reviewer can reject a good numeric result, but cannot waive a known failure.
    from modeler_mesh.geometry import MeshError,validate
    final=folder/('proposal-'+str(log['proposals'])+'.json')
    proposal=json.loads(final.read_bytes())
    require(digest(encode(proposal))==log['events'][-len(sequence)]['input_sha256'],'PROPOSAL_DRIFT')
    try:
        valid=validate(proposal['mesh'])['ok']
    except MeshError:
        valid=False
    lo,hi=detail['relief_range_cm']
    checks=dict(mesh=valid,relief=lo>=.5-1e-4 and hi<=1.8+1e-4,size=10<=width<=12 and 17<=height<=20,
                rear=detail['views']['rear']['visible_crest_px']==0,
                silhouette=all(detail['views'][v]['outside_source_px']==0 for v in ('front','rear')),
                placement=detail["clearance"]["min_gap_cm"]>=-1e-5 and detail['penetration_pixels']==0 and len(detail['contact_xy_cm'])==3,
                visible=all(detail['views'][v]['visible_crest_px']>0 for v in ('front','three_quarter')))
    scores.update(measured=checks,eligible=scores['eligible'] and all(checks.values()))
    require(len(log['events'])==log['model_calls']<=BUDGET['model_tools'] and
            log['wall_ms']<=1000*BUDGET['seconds'],'BUDGET')
    tokens=log['turns'][-1]['tokens']
    require(0<tokens['total']==tokens['input']+tokens['output']<=BUDGET['tokens'],'TOKENS')
    require(type(review['manual_interventions'])==int and review['manual_interventions']>=0,'MANUAL')
    return dict(**scores,model_tools=len(log['events']),native_operations=log['mutations']+2,
                corrections=log['corrections'],turn_ms=sum(t['elapsed_ms'] for t in log['turns']),
                wall_ms=log['wall_ms'],capture_ms=sum(c['ms'] for c in log['captures']),
                manual_interventions=review['manual_interventions'],
                **{'tokens_'+k:tokens[k] for k in ('total','input','output','cached','reasoning')})


def blind_packet(root,destination):
    """Share only views/, keep the key outside it. No arm name or route in the images' names."""
    from .plan import save
    verify(root)
    require(destination.parent==root and destination.resolve()==destination,'DESTINATION')
    destination.mkdir()
    views=destination/'views'
    views.mkdir()
    order=['A','B']
    secrets.SystemRandom().shuffle(order)
    mapping={}
    for label,arm in zip(('X','Y'),order):
        folder=root/arm
        trial=folder/'trial.json'
        log=json.loads(trial.read_bytes())
        require(log['status']=='REVIEW_REQUIRED' and log['arm']==arm,'INCOMPLETE')
        last=log['captures'][-1]
        src=folder/f"view-{len(log['captures'])}"
        require(frames(src)==last['images'],'CAPTURE_DRIFT')
        mapping[label]=dict(arm=arm,trial_sha256=pin(trial))
        dst=views/label
        dst.mkdir()
        for name in ('front','rear','side','three_quarter'):
            for suffix in ('','_wire','_mask'):
                p=src/(name+suffix+'.png')
                raw=p.read_bytes()
                require(digest(raw)==last['files'][p.name],'FRAME_DRIFT')
                with (dst/p.name).open('xb') as f:
                    f.write(raw)
    save(destination/'private-key.json',mapping)
    save(views/'rubric.json',RUBRIC)
    return views


def compare(root,reviews):
    plan=verify(root)
    rows={arm:summarize(root,arm,reviews[arm]) for arm in ('A','B')}
    return dict(plan=pin(root/"plan.json"),arms=rows,cost_comparison_eligible=all(
        row['eligible'] for row in rows.values()),delta_B_minus_A={
            k:rows['B'][k]-rows['A'][k] for k in ('geometry','art',*RUBRIC['metrics'])})
