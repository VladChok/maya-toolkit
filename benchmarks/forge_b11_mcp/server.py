"""MCP stdio entry point for one guarded B1.1 session: python -I -B server.py SESSION_DIRECTORY serve

The message loop, ledger, receipts and wire protocol are the reviewed ones. This file narrows them to
`assembly.create`: preview, apply once, status.
"""
import copy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'scripts'), str(ROOT/'benchmarks')]
from forge_b11_mcp import ADAPTER, MARKER, pins

try:
    BUNDLE = pins.verify(ROOT/'scripts/maya_toolkit/code_mode')  # before the first import of the code it covers
except pins.PinMismatch as error:
    raise SystemExit(str(error)) from None

import forge_b11
pins.located(forge_b11)
from forge_b11 import EDITION
from forge_b11.client import SessionB11
from maya_toolkit.code_mode.core import Fault
from maya_toolkit.code_mode.p031.reconciliation import Baseline, identifier
from maya_toolkit.code_mode.p031.registry import Denied
from maya_toolkit.code_mode.v1 import mcp as b0
from maya_toolkit.code_mode.v1.b1.contract import ASSEMBLY_GRANT, is_assembly, plan_digest
from maya_toolkit.code_mode.v1.b1.mcp import assembly_schema
from maya_toolkit.code_mode.v1.contract import require

SETTLED = ('COMPLETED','FAILED','CANCELLED')
STATUS, CLOSE = 'STATUS_SAME_REQUEST_ID', 'STOP_AND_CLOSE_DISPOSABLE_SCENE'
# Admission refusals the host raises before it records anything. Only these prove that a submit had no effect.
REFUSED = {'HOLD_'+code for code in (
    'ASSEMBLY_ONLY','CAPABILITY','COMPLETED_PREVIEW_REQUIRED','PREVIEW_BASELINE_CHANGED','PREVIEW_ALREADY_USED',
    'EXECUTOR_HELD','STALE_SCENE_SESSION_OR_GENERATION','EXECUTOR_LIMIT')}

TOOLS = {
    'forge_health': 'Check edition '+EDITION+', the grant, the scene binding and the hold state.',
    'forge_preview': 'Dry-run one assembly.create with 1-4 new primitives. Needs the '+ASSEMBLY_GRANT
                     +' capability. The whole request must fit in 1024 bytes.',
    'forge_apply': 'Apply a completed preview of this client once, as one Undo entry. After a lost reply call '
                   'forge_status with the same request_id. Never repeat the edit under a new ID.',
    'forge_status': 'Read the receipt of a recorded request. It never submits. scene_current=false means the scene '
                    'changed since the receipt, so its object IDs may be stale.',
}
DEFINITIONS = {name:dict(copy.deepcopy(b0.DEFINITIONS[name]), description=text) for name, text in TOOLS.items()}
DEFINITIONS['forge_preview']['inputSchema']['properties']['edit'] = assembly_schema()


class AssemblySession(SessionB11):
    def __init__(self, folder):
        super().__init__(folder)
        self.settled, self.refused = set(), {}

    def stored(self, rid):
        """Every record used here must be an assembly intent, also one written by an inherited client."""
        req = super().stored(rid)
        source = super().stored(req['arguments']['preview']) if req['operation'] == 'model.apply' else req
        require(req['registry_version'] == source['registry_version'] == EDITION
                and source['operation'] == 'model.preview' and is_assembly(source['arguments']),
                'INTENT_OUTSIDE_ADAPTER')
        return req

    def receipt(self, route, request):
        try:
            return super().receipt(route, request)
        except Fault as error:
            if route == 'submit' and str(error) in REFUSED:
                self.refused[request['request_id']] = str(error)
            raise

    def observe(self, req, ack=None):
        if req['request_id'] in self.refused:
            raise Fault(self.refused[req['request_id']])
        row = super().observe(req, ack)
        if req['operation'] != 'model.apply':
            return row
        if row['state'] == 'UNKNOWN':
            lost = row['reason'] in ('STATUS_UNCONFIRMED','TIMEOUT_NOT_CANCELLED')
            return dict(row, next=STATUS if lost else CLOSE)
        if row['state'] == 'COMPLETED':
            try:
                current = self.health()['context']['fingerprint'] == row['result']['after']
            except (Fault, Denied):
                current = None  # a proven receipt stays valid when this extra read fails
            return dict(row, scene_current=current)
        return row

    def action(self, op, args, rid):
        self.registry.validate(op, args, EDITION)
        require(op == 'model.apply' or op == 'model.preview' and is_assembly(args), 'ASSEMBLY_ONLY')
        if (self.ledger/identifier(rid)).exists():
            return self.replay(op, args, rid)
        reply = self.health()
        require(reply['held'] is False, 'HOLD_'+CLOSE)
        self.check_ledger(args.get('preview'))
        if op == 'model.apply':
            self.check_preview(args['preview'], reply['context'])
        return super().action(op, args, rid)

    def check_ledger(self, preview):
        """No new work next to an apply without a final receipt. The ledger keeps this rule across restarts."""
        for path in self.ledger.iterdir():
            req = self.stored(path.name)
            if req['operation'] != 'model.apply' or path.name in self.refused:
                continue
            require(req['arguments']['preview'] != preview, 'PREVIEW_ALREADY_USED')
            if path.name not in self.settled:
                require(self.observe(req)['state'] in SETTLED, 'HOLD_UNRESOLVED_APPLY')
                self.settled.add(path.name)

    def check_preview(self, rid, context):
        req = self.stored(rid)
        require(req['operation'] == 'model.preview', 'COMPLETED_PREVIEW_REQUIRED')
        require(all(req[k] == context[k] for k in Baseline.__dataclass_fields__), 'PREVIEW_BASELINE_CHANGED')
        # The host receipt is bound to the digest of this local intent, so an edited record cannot pass.
        row = self.observe(req)
        require(row['state'] == 'COMPLETED', 'COMPLETED_PREVIEW_REQUIRED')
        require(row['result'].get('edition') == EDITION
                and row['result'].get('plan_sha256') == plan_digest(req['arguments']), 'PREVIEW_PLAN_CHANGED')


def serve(folder):
    marker = folder/MARKER
    if not marker.is_file():
        raise SystemExit('GUARDED_HOST_REQUIRED')
    if json.loads(marker.read_bytes()) != dict(adapter=ADAPTER, edition=EDITION, bundle=BUNDLE):
        raise SystemExit('PIN_MISMATCH host')
    b0.messages(AssemblySession(folder), None, definitions=DEFINITIONS)


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[2] != 'serve':
        raise SystemExit('usage: server.py SESSION_DIRECTORY serve')
    serve(Path(sys.argv[1]))
