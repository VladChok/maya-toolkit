"""Paired A/B/C microbenchmark, no LLM requests or manufactured token counts."""
import argparse
import hashlib
import json
import statistics
import time
from pathlib import Path

from .core import Executor, GROUPS, encoded, recipe, reduce_group
from .mcp_server import Audit, Gateway
from .mock import MockBridge, fixture
from .single import single


def invoke(gateway, name, arguments, ident=1):
    request = dict(jsonrpc='2.0', id=ident, method='tools/call',
                   params=dict(name=name, arguments=arguments))
    wire = encoded(request)
    response = encoded(gateway.handle(json.loads(wire)))
    reply = json.loads(response)['result']
    if reply['isError']:
        raise RuntimeError(reply)
    return json.loads(reply['content'][0]['text']), len(wire), len(response)


def run(bridge, audit, repeats=30, label='MOCK'):
    rows = []
    for kind, ops in GROUPS.items():
        expected = reduce_group(kind, *(bridge(op, {}) for op in ops))
        for iteration in range(repeats):
            # Rotate order to avoid consistently assigning warm-cache advantage to C.
            order = ('A', 'B', 'C')
            order = order[iteration % 3:] + order[:iteration % 3]
            for mode in order:
                executor = Executor(bridge, audit)
                gateway = Gateway(executor)
                request_bytes = response_bytes = intermediates = 0
                start = time.perf_counter_ns()
                if mode == 'A':
                    values = []
                    for op in ops:
                        request_bytes += len(encoded(dict(name=op, arguments={})))
                        value = single(executor, op)
                        response_bytes += len(encoded(value))
                        intermediates += len(encoded(value))
                        values.append(value)
                    data = reduce_group(kind, *values)
                elif mode == 'B':
                    values = []
                    for op in ops:
                        value, sent, received = invoke(gateway, 'forge_call', {'name': op})
                        request_bytes += sent
                        response_bytes += received
                        intermediates += len(encoded(value))
                        values.append(value)
                    data = reduce_group(kind, *values)
                else:
                    value, request_bytes, response_bytes = invoke(gateway, 'forge_execute', {'program': recipe(kind)})
                    data = value['data'][kind]
                    # Intermediate operation values cross no model/tool boundary in C.
                elapsed = (time.perf_counter_ns() - start) / 1e6
                rows.append(dict(scenario=kind, mode=mode, iteration=iteration, latency_ms=elapsed,
                                 external_tool_requests=1 if mode == 'C' else 2,
                                 model_api_calls=0, internal_operations=2,
                                 input_bytes=request_bytes, output_bytes=response_bytes,
                                 intermediate_exposed_bytes=intermediates,
                                 input_tokens=None, output_tokens=None, token_status='NOT_MEASURED_NO_MODEL',
                                 exact_equal=data == expected,
                                 result_sha256=hashlib.sha256(encoded(data)).hexdigest()))
    summary = []
    for kind in GROUPS:
        for mode in ('A', 'B', 'C'):
            selected = [r for r in rows if r['scenario'] == kind and r['mode'] == mode]
            latencies = sorted(r['latency_ms'] for r in selected)
            summary.append(dict(scenario=kind, mode=mode, samples=len(selected),
                                median_ms=statistics.median(latencies),
                                p95_ms=latencies[min(len(latencies)-1, int(.95*len(latencies)))],
                                **{k: selected[0][k] for k in ('external_tool_requests', 'model_api_calls',
                                   'internal_operations', 'input_bytes', 'output_bytes', 'intermediate_exposed_bytes')},
                                all_equal=all(r['exact_equal'] for r in selected)))
    return dict(status='EXPERIMENTAL_PRODUCTION_HOLD', dataset=label,
                transport='A injected Python callable; B/C in-process JSON-RPC serialization (not network latency)',
                accuracy='full P01 result equality; no independent Maya truth oracle',
                discovery='warm; search/describe excluded equally, add search + 2 describes = 3 cold calls per scenario',
                summary=summary, samples=rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('--repeats', type=int, default=30)
    args = parser.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    audit = Audit(out/'audit.jsonl')
    try:
        report = run(MockBridge(), audit, args.repeats)
        (out/'benchmark.json').write_bytes(encoded(report))
        (out/'operations.json').write_bytes(encoded(fixture()))
    finally:
        audit.close()


if __name__ == '__main__':
    main()
