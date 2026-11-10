"""Parent-side MCP stdio timing against a contained disposable Maya process."""
import hashlib
import json
import queue
import statistics
import threading
import time

from .core import GROUPS, encoded, recipe, reduce_group


def run(child, out, repeats):
    replies = queue.Queue(maxsize=4)

    def reader():
        while True:
            line = child.stdout.readline(512*1024)
            replies.put(line)
            if not line:
                return

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    counter = 0

    def request(method, params):
        nonlocal counter
        counter += 1
        raw = encoded(dict(jsonrpc='2.0', id=counter, method=method, params=params))+b'\n'
        child.stdin.write(raw); child.stdin.flush()
        response = replies.get(timeout=30)
        if not response or not response.endswith(b'\n'):
            raise RuntimeError('WIRE_CLOSED_OR_OVERSIZED')
        value = json.loads(response)
        if value.get('id') != counter or 'error' in value:
            raise RuntimeError('WIRE_PROTOCOL_ERROR')
        return value['result'], len(raw), len(response)

    init, _, _ = request('initialize', dict(protocolVersion='2025-06-18', capabilities={},
                                          clientInfo=dict(name='p01-benchmark', version='1')))
    child.stdin.write(encoded(dict(jsonrpc='2.0', method='notifications/initialized'))+b'\n')
    child.stdin.flush()
    request('tools/list', {})
    # Initial native direct-call benchmark has committed before initialize replies.
    baseline = json.loads((out/'benchmark.json').read_text(encoding='utf8'))
    operations = json.loads((out/'operations.json').read_text(encoding='utf8'))
    samples = [r for r in baseline['samples'] if r['mode'] == 'A']
    for kind, ops in GROUPS.items():
        expected = reduce_group(kind, *(operations[op] for op in ops))
        # Explicit cold discovery is recorded separately, not hidden in operation counts.
        request('tools/call', dict(name='forge_search', arguments={'query': kind}))
        for op in ops:
            request('tools/call', dict(name='forge_describe', arguments={'name': op}))
        for iteration in range(repeats):
            for mode in (('B', 'C') if iteration % 2 == 0 else ('C', 'B')):
                sent = received = exposed = 0
                start = time.perf_counter_ns()
                if mode == 'B':
                    values = []
                    for op in ops:
                        result, a, b = request('tools/call', dict(name='forge_call', arguments={'name': op}))
                        if result['isError']: raise RuntimeError(result)
                        value = json.loads(result['content'][0]['text'])
                        values.append(value); sent += a; received += b
                        exposed += len(encoded(value))
                    data = reduce_group(kind, *values)
                else:
                    result, sent, received = request('tools/call', dict(name='forge_execute', arguments={'program': recipe(kind)}))
                    if result['isError']: raise RuntimeError(result)
                    data = json.loads(result['content'][0]['text'])['data'][kind]
                elapsed = (time.perf_counter_ns()-start)/1e6
                samples.append(dict(scenario=kind, mode=mode, iteration=iteration, latency_ms=elapsed,
                    external_tool_requests=2 if mode == 'B' else 1, model_api_calls=0,
                    internal_operations=2, input_bytes=sent, output_bytes=received,
                    intermediate_exposed_bytes=exposed, input_tokens=None, output_tokens=None,
                    token_status='NOT_MEASURED_NO_MODEL', exact_equal=data == expected,
                    result_sha256=hashlib.sha256(encoded(data)).hexdigest()))
    child.stdin.close(); child.stdin = None
    child.wait(timeout=30)
    thread.join(timeout=5)
    if child.returncode != 0:
        raise RuntimeError('WIRE_CHILD_FAILED')
    summary = []
    for kind in GROUPS:
        for mode in ('A', 'B', 'C'):
            selected = [r for r in samples if r['scenario'] == kind and r['mode'] == mode]
            times = sorted(r['latency_ms'] for r in selected)
            summary.append(dict(scenario=kind, mode=mode, samples=len(selected),
                median_ms=statistics.median(times), p95_ms=times[min(len(times)-1, int(.95*len(times)))],
                external_tool_requests=selected[0]['external_tool_requests'],
                internal_operations=2, model_api_calls=0,
                input_bytes_min=min(r['input_bytes'] for r in selected),
                input_bytes_max=max(r['input_bytes'] for r in selected),
                output_bytes_min=min(r['output_bytes'] for r in selected),
                output_bytes_max=max(r['output_bytes'] for r in selected),
                all_equal=all(r['exact_equal'] for r in selected)))
    report = dict(dataset='REAL_SCENE_COPY', protocol=init['protocolVersion'],
        transport='A native injected callable in mayapy; B/C complete stdio round trip to same contained mayapy',
        order='A native phase first; B/C alternate; process initialization and cold discovery excluded',
        discovery='initialize + tools/list once; search + describe both operations = 3 cold calls per scenario',
        limitation='A is new read-only capability over Bridge callable contract, NOT deployed legacy Bridge RPC',
        summary=summary, samples=samples, read_only_proof=baseline['read_only_proof'])
    (out/'wire-benchmark.json').write_bytes(encoded(report))
    return report
