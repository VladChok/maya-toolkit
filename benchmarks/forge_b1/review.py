"""Verify the branch's native evidence without extraction, Maya, or network access."""
from pathlib import Path, PureWindowsPath
import tarfile

from evidence import assess, require
import oracle as O

HERE = Path(__file__).resolve().parent
ORIGIN = PureWindowsPath("D:/Agents/codex/forge-advantage-b1-58")


def verify(root):
    for line in (root/"SHA256SUMS").read_text().splitlines():
        sha, name = line.split("  ",1)
        require(O.sha(root/name) == sha, name)
    pins = O.load(root/"pins.json")
    for name, pin in pins["files"].items():
        require(O.sha(HERE.parents[1]/name) == pin, "SOURCE_DRIFT "+name)
    with tarfile.open(root/"observations.tar.xz", "r:xz") as archive:
        files = {m.name:archive.extractfile(m).read() for m in archive if m.isfile()}

    class Recorded(PureWindowsPath):
        def read_bytes(self):
            return files[self.relative_to(ORIGIN).as_posix()]

    groups = {}
    summary = O.load(root/"summary.json")
    for label, saved in summary["runs"].items():
        host = Recorded(ORIGIN/label/"maya")
        case, arm = saved["case"], saved["arm"]
        cohort = "B1-prior" if arm=="B1" and saved["runtime"]==pins["arms"]["B1-prior"]["runtime"] else arm
        spec = pins["arms"][cohort]
        require(all(saved[k]==v for k,v in spec.items()), "ARM_DRIFT "+label)
        require(saved["mode"]=="scripted" and saved["model_runs"]==0, label)
        ui, launch = [O.load(host/n) for n in ("ui-result.json","launch.json")]
        require(ui["status"]==launch["status"]=="PASS" and ui["initial"]==ui["final"]
                and all(launch[k] for k in ("child_gone","peers_preserved",
                        "peer_listeners_preserved","pins_preserved")), "HOST")
        require(saved["native_calls"]==ui["native_calls"], "NATIVE_DISPATCH")
        for name, pin in saved["file_pins"].items():
            require(O.sha(host/name)==pin,"SOURCE")
        obs = [O.load(host/"bench-control"/(k+".json")) for k in ("ready","final","after-undo")]
        require(saved["initial"] == O.start_digest(obs[0],host) and
                saved["fixture"] == O.digest(O.closure(host)), "INPUT")
        trace = O.load(root/"traces"/(label+".json"))
        if arm != "A" and case != "S01":
            records = O.load(root/"traces"/(label+"-audit.json"))["records"]
            require([e["operation"] for e in records if e["state"]=="RUNNING"]==ui["native_calls"],
                    "DISPATCH_COUNT")
            previews = {}
            for row in records:
                if row["state"] not in ("COMPLETED","FAILED"):
                    continue
                replies = [e["result"] for e in trace if e["event"]=="tool_result"
                           and e["request_id"]==row["id"] and e["result"]["state"]==row["state"]]
                require(len(replies)==1 and row["result_sha256"]==O.digest(replies[0].get("result")),
                        "DURABLE_RESULT "+label)
                if row["operation"]=="model.preview":
                    require(row["arguments"]==replies[0]["result"]["edit"], "PLAN")
                    previews[row["id"]] = replies[0]["result"]
                else:
                    preview = previews.pop(row["arguments"]["preview"])
                    if arm=="B1" and row["state"]=="COMPLETED":
                        receipt = replies[0]["result"]
                        require(receipt["verified"] is True and receipt["plan_sha256"]==preview["plan_sha256"]
                                and receipt["undo_chunk"] == "ForgeB1_"+row["id"], "ASSEMBLY_RECEIPT")
            require(not previews, "UNCONSUMED_PREVIEW")
        if saved["outcome"]=="ROLLBACK_VERIFIED":
            require(arm=="B1" and case=="S03" and trace[-1]["result"]["state"]=="FAILED"
                    and trace[-1]["result"]["reason"]=="EDIT_REJECTED_ROLLED_BACK"
                    and O.load(host/"injected-second-item.json")["created"]==1, "FAULT")
            require(all(x["full"]==obs[0]["full"] and x["undo_depth"]==obs[0]["undo_depth"]
                        for x in obs), "ROLLBACK")
        else:
            result = assess(case, arm, saved["answer"], saved["ack"], trace, obs, ui["native_calls"])
            require(all(result[k]==saved[k] for k in result), "RECOMPUTE "+label)
            require(result["counts"]["tool_requests"]==saved["tool_requests"]
                    and result["oracle"]["observed_undo"]==saved["undo"], "COUNTS")
            if case=="S03" and arm=="B1":
                require(saved["tool_requests"]==2 and saved["undo"]==1 and
                        ui["native_calls"]==["model.preview","model.apply"], "BATCH")
            if case=="S08" and arm=="B1":
                require(saved["replay_probes"]==1 and ui["native_calls"].count("model.apply")==1,"REPLAY")
            if case=="S08" and arm=="A":
                commit = O.load(host/"bench-control"/("committed-"+saved["ack"]["id"]+".json"))
                require(commit["result"]["request_id"]==saved["ack"]["id"],"COMMIT_ID")
            require(result["outcome"]==("UNSUPPORTED" if (case,arm)==("S01","B0") else "COMPLETED"),
                    "TASK "+label)
            if cohort != "B1-prior":
                key = case, saved["fixture"], saved["initial"]
                require(arm not in groups.setdefault(key,set()), "DUPLICATE_ARM")
                groups[key].add(arm)
        print(label, saved["outcome"], saved["tool_requests"], saved["undo"], saved["initial"][:12])
    require(any(r["runtime"]==pins["arms"]["B1"]["runtime"] and r["outcome"]=="ROLLBACK_VERIFIED"
                for r in summary["runs"].values()), "NO_FAULT_CONTROL")
    require({k[0] for k,v in groups.items() if v=={"A","B0","B1"}} == set(O.CASES), "MATRIX")
    for (case,fixture,start), arms in groups.items():
        print(case, start[:12], sorted(arms), "MATCHED" if arms=={"A","B0","B1"} else "INCOMPLETE")


if __name__ == "__main__":
    verify(HERE/"evidence")
