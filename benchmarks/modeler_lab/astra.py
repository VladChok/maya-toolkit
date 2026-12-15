"""Adapter for the already admitted Codex app-server. No launch, API key or turn at import."""
import sys
import json
from types import SimpleNamespace
from unittest.mock import patch
from .bridge import catalog
from .plan import BUDGET, HERE, MODEL, require, pin

R4=HERE.parents[3]/'forge-astra-r4-58/repo/benchmarks/astra_pilot'
INSTRUCTIONS='Work only with the supplied mesh tools and PNGs. Never run code. Return only the requested JSON.'


def bind(server,arm,workspace,record):
    """Use the previously qualified handshake, fresh ephemeral thread and pinned event loop.
    Caller must supply an isolated server per arm and close it on every exit.
    """
    plan=json.loads((HERE.parent/'first_assembly/plan.json').read_bytes())
    for f in ('route.py','turn.py','agent_r3.py'):
        require(pin(R4/f)==plan['files']['forge-astra-r4-58/repo/benchmarks/astra_pilot/'+f],'PIN')
    sys.path.insert(0,str(R4))
    import route
    from turn import run_turn
    require(type(server) is route.Server and not record and workspace.is_dir() and not any(workspace.iterdir()),'EMPTY')
    tools=catalog(arm)
    with patch.object(route,'EMPTY',workspace), patch.object(route,'INSTRUCTIONS',INSTRUCTIONS), \
         patch.object(route.C,'dynamic_catalog',lambda run:tools), patch.object(route,'catalog',lambda xs:xs), \
         patch.dict(route.C.PROMPTS,{'LAB':'pending'}):
        base=server.start(SimpleNamespace(case='LAB'),record,route.O.digest(tools))
    require(record['chatgpt'] and record['ordinary_usage'] and not record['extra_credits']
            and record['model']==MODEL['model'] and record['tier']==MODEL['tier']
            and record['effort']==MODEL['effort'] and record['history']==record['enabled_mcp_tools']==0
            and record['dynamic_tools']==[t['name'] for t in tools],'ROUTE')
    allowed={t['name'] for t in tools}
    previous={}
    seen=set()

    def ask(items,call,metrics,seconds):
        def attach(thread,turn):
            require(thread==base['threadId'] and turn,'THREAD')
            def invoke(name,args,call_id,row):
                require(call_id and call_id not in seen,'DUPLICATE')
                used=metrics.get('tokens') or previous
                require(used.get('total',0)<BUDGET['tokens'],'TOKEN_LIMIT')
                seen.add(call_id)
                return call(name,args)
            return invoke
        answer=run_turn(server,dict(base,input=items),allowed,None,metrics,
                        limit=len(allowed),seconds=min(seconds,BUDGET['seconds_per_turn']),adapter=attach)
        # app-server reports the cumulative usage for this ephemeral thread.
        tokens=metrics['tokens']
        require(all(tokens[k]>=v for k,v in previous.items()),'USAGE_REGRESSION')
        previous.update(tokens)
        return answer
    return ask
