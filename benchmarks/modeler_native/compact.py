"""Bound repeated context costs. Keep native frames and actual tool calls in full."""
import base64,io,json
from PIL import Image
from modeler_lab.plan import require,save,pin,BUDGET


def sheet(items):
    images=[i for i in items if i['type']=='image']
    require(len(images) in (6,7),'INCOMPLETE_SHEET')
    page=Image.new('RGB',(768,512),(43,43,43))
    # Front and oblique shaded views plus unscaled front detail.
    # Bottom row: side and rear share a tile. Two mesh views occupy the rest.
    for i,entry in enumerate(images):
        raw=base64.b64decode(entry['url'].split(',',1)[1],validate=True)
        with Image.open(io.BytesIO(raw)) as src:
            im=src.convert('RGB')
        if i==0:
            detail=im.crop((500,325,720,605))
        if i==6:
            detail=im
            continue
        x,y,size=[(0,0,256),(0,256,128),(128,256,128),(256,0,256),(256,256,256),(512,256,256)][i]
        if i in (1,2):
            y+=64
        if i in (4,5):
            # Inspect topology at the relief rather than downsampling the entire wire view.
            if i==4:
                im=im.crop((440,285,780,625))
        page.paste(im.resize((size,size),Image.Resampling.LANCZOS),(x,y))
    detail.thumbnail((256,256),Image.Resampling.LANCZOS)
    page.paste(detail,(640-detail.width//2,128-detail.height//2))
    buf=io.BytesIO()
    page.save(buf,format='PNG')
    return buf.getvalue()


def shorten(obj):
    if isinstance(obj,float):
        return round(obj,5)
    if isinstance(obj,dict):
        return {k:shorten(v) for k,v in obj.items()}
    if isinstance(obj,list):
        return [shorten(v) for v in obj]
    return obj


def inputs(items,folder,turn,used,estimate):
    obj=json.loads(items[0]['text'])
    rows=[]
    if turn==1:
        task=obj['task']
        # Omit workstation paths and operator-only procedures, retain artistic and numeric criteria.
        brief=task.split('## Измеренная')[0]
        criteria=task.split('## Предложенные критерии приёмки')[1].split('4. Запись')[0]
        obj['task']=brief+criteria+'\n'+task[task.index('You are the artist.'):]
        samples=obj.pop('samples')
        require(len(samples)==77,'SAMPLES')
        obj['cm_grid_z_y50_to_70_x_minus6_to6_step2']=[
            [next(p['z'] for p in samples if p['x']==x and p['y']==y) for x in range(-6,7,2)]
            for y in range(50,71,2)]
        obj['layout']='Top: front, three-quarter, detail. Bottom: side + rear, front detail wire, three-quarter wire. First sheet live, second frozen reference. Full views retained.'
    # Both routes reserve three inference passes for tools, then one for a final inspection.
    remaining=BUDGET['tokens']-used
    require(remaining>estimate+2500,'REVIEW_RESERVE')
    if turn>1 and (remaining<4*estimate+12500 or turn==4):
        obj['remaining']=0
        obj['decision']='Final inspection only. No tool calls. Return finish with assessment and exact frame, or hold.'
    obj['measurements']=shorten(obj['measurements'])
    rows.append(dict(type='text',text=json.dumps(obj,ensure_ascii=False,separators=(',',':'))))
    imgs=[r for r in items if r['type']=='image']
    require(len(imgs)==(13 if turn==1 else 7),'INPUT_COUNT')
    for name,parts in [('current',imgs[:7]),('reference',imgs[7:])]:
        if not parts:
            continue
        data=sheet(parts)
        file=folder/f'{name}-{turn}.png'
        with file.open('xb') as f:
            f.write(data)
        rows.append(dict(type='image',url='data:image/png;base64,'+base64.b64encode(data).decode()))
    return rows,obj['remaining']


def bounded(ask,folder):
    used=turn=0
    estimate=7000
    def step(items,call,metrics,seconds):
        nonlocal turn,used,estimate
        turn+=1
        packet,remaining=inputs(items,folder,turn,used,estimate)
        save(folder/f'budget-{turn}.json',dict(used=used,estimate=estimate,proposals_left=remaining,
             text_length=len(packet[0]['text']),images=len(packet)-1))
        def guarded(name,args):
            actual=(metrics.get('tokens') or {}).get('total',used)
            require(remaining>0 and actual+estimate+2300<BUDGET['tokens'],'NO_COSTLY_FOLLOWUP')
            return call(name,args)
        result=ask(packet,guarded,metrics,seconds)
        total=metrics['tokens']['total']
        estimate=int((total-used)/max(1,metrics['usage_updates']))+1850
        used=total
        return result
    return step
