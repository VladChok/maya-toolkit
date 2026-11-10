"""Unbatched route with the same limits; no production dispatch registration."""
from .core import Fault, encoded, schema


def single(executor, op):
    schema(op)
    if executor.cancelled():
        raise Fault('CANCELLED')
    start = executor.clock()
    executor.audit(dict(event='single_begin', op=op))
    value = executor.bridge(op, {})
    raw = encoded(value)
    if not isinstance(value, list) or len(value) > 256:
        raise Fault('OPERATION_RESULT_SHAPE')
    if len(raw) > min(executor.max_response, executor.max_intermediate):
        raise Fault('RESPONSE_LIMIT')
    executor.audit(dict(event='single', op=op, result=value))
    if executor.cancelled():
        raise Fault('CANCELLED')
    if executor.clock() - start >= executor.timeout:
        raise Fault('TIMEOUT')
    return value
