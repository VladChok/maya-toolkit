"""Private stdio profile. Only one bounded V1 tool is advertised."""
import json
from pathlib import Path
import sys

root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root/'tools'),str(root/'scripts')]
from forge_live.client import Reader
from forge_live.authority import require,uuid_text
from maya_toolkit.code_mode.v1.mcp import messages, tool, UID


class LoggedReader(Reader):
    def __init__(self,config,folder):
        super().__init__(config)
        self.folder=folder

    def action(self,op,payload,rid):
        from forge_installation import write
        require(uuid_text(rid),"REQUEST_ID")
        receipt=self.folder/("read-"+rid+".json")
        # Reserve the ID before sending. A crash or lost reply remains unknown,
        # including when a client starts again after an Operator rollback.
        try:
            with receipt.open("x") as f:
                json.dump(dict(id=rid,state="UNKNOWN"),f)
                f.flush()
                import os
                os.fsync(f.fileno())
        except FileExistsError:
            require(False,"REQUEST_ALREADY_RECORDED")
        result=super().action(op,payload,rid)
        write(receipt,dict(id=rid,state=result["state"]))
        return result


if __name__=='__main__':
    definition=tool('inspect','Read the selected test Maya selection count, once per request.',
                    dict(request_id=UID,section={'const':'summary'},offset={'type':'integer','const':0},limit={'type':'integer','const':1}))
    path=Path(sys.argv[1])
    config=json.loads(path.read_bytes())
    reader=LoggedReader(config,path.parent) if path.parent.name=="live-"+config["pair"] else Reader(config)
    messages(reader,None,definitions={'forge_inspect':definition})
