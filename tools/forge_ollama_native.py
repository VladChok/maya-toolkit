"""Bounded local Ollama chat for the expanded fixture. Relay only actual native tool calls to OpenCode."""
import json
import uuid


def native_request(request):
    names={}
    messages=[]
    for original in request['messages']:
        msg=dict(role=original['role'],content=original.get('content') or '')
        if type(msg['content']) is not str:
            raise ValueError('UNSUPPORTED_MODEL_MESSAGE')
        if msg['role']=='assistant' and original.get('tool_calls'):
            calls=[]
            for source in original['tool_calls']:
                name=source['function']['name']
                args=json.loads(source['function']['arguments'])
                if not isinstance(args,dict):
                    raise ValueError('TOOL_ARGUMENT_OBJECT')
                names[source['id']]=name
                calls.append(dict(id=source['id'],type='function',function=dict(name=name,arguments=args)))
            msg['tool_calls']=calls
        if msg['role']=='tool':
            cid=original.get('tool_call_id')
            msg.update(tool_name=names[cid],tool_call_id=cid)
        messages.append(msg)
    return dict(model=request['model'],messages=messages,tools=request.get('tools',[]),stream=False,
                options=dict(num_ctx=16384,num_gpu=20,temperature=0,num_predict=1024))


def openai_response(original, result):
    if result.get('model')!=original['model'] or not result.get('done'):
        raise ValueError('NATIVE_MODEL_INCOMPLETE')
    msg=result['message']
    if msg.get('role')!='assistant':
        raise ValueError('NATIVE_ROLE')
    tools=[]
    for i,c in enumerate(msg.get('tool_calls') or []):
        fn=c['function']
        if type(fn.get('name')) is not str or not isinstance(fn.get('arguments'),dict):
            raise ValueError('MALFORMED_NATIVE_CALL')
        args=json.dumps(fn['arguments'],ensure_ascii=False,separators=(',',':'))
        tools.append(dict(index=i,id=c.get('id') or 'call_'+uuid.uuid4().hex[:16],type='function',
                          function=dict(name=fn['name'],arguments=args)))
    content=msg.get('content') or ''
    reason='tool_calls' if tools else ('length' if result.get('done_reason')=='length' else 'stop')
    usage=dict(prompt_tokens=result.get('prompt_eval_count',0),completion_tokens=result.get('eval_count',0))
    usage['total_tokens']=sum(usage.values())
    base=dict(id='chatcmpl-'+uuid.uuid4().hex,model=result['model'],created=0)
    if not original.get('stream'):
        message=dict(role='assistant',content=content)
        if tools:
            message['tool_calls']=[{k:v for k,v in t.items() if k!='index'} for t in tools]
        return json.dumps(dict(**base,object='chat.completion',choices=[dict(index=0,message=message,finish_reason=reason)],
                               usage=usage),ensure_ascii=False).encode(),'application/json'
    delta=dict(role='assistant',content=content)
    if tools:
        delta['tool_calls']=tools
    events=[dict(**base,object='chat.completion.chunk',choices=[dict(index=0,delta=delta,finish_reason=None)]),
            dict(**base,object='chat.completion.chunk',choices=[dict(index=0,delta={},finish_reason=reason)],usage=usage)]
    return b''.join(b'data: '+json.dumps(e,ensure_ascii=False).encode()+b'\n\n' for e in events)+b'data: [DONE]\n\n','text/event-stream'
