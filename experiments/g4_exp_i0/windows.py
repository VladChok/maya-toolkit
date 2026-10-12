"""Code-only Windows discovery and local endpoint plan. Imports have no effects."""
from dataclasses import dataclass
import re
import sys
from .schema import require, digest

SERVER_RIGHTS = 0x0012019F
CLIENT_RIGHTS = 0x00120083
PROCESS_RIGHTS = 0x00101000  # QUERY_LIMITED_INFORMATION | SYNCHRONIZE
TOKEN_RIGHTS = 0x0008       # TOKEN_QUERY
FILE_FLAG_FIRST_PIPE_INSTANCE = 0x00080000
FILE_FLAG_OVERLAPPED = 0x40000000
PIPE_ACCESS_DUPLEX = 0x00000003
PIPE_TYPE_MESSAGE = 0x00000004
PIPE_READMODE_MESSAGE = 0x00000002
PIPE_REJECT_REMOTE_CLIENTS = 0x00000008
SECURITY_SQOS_PRESENT = 0x00100000
SECURITY_IDENTIFICATION = 0x00010000

REQUIRED_EXPORTS = {
    "kernel32": ("CreateNamedPipeW", "GetNamedPipeClientProcessId",
                 "GetNamedPipeServerProcessId", "CreateFileW", "GetProcessTimes",
                 "QueryFullProcessImageNameW", "WaitForSingleObject",
                 "DeviceIoControl", "QueryPerformanceCounter"),
    "advapi32": ("GetSecurityInfo", "ImpersonateNamedPipeClient", "OpenThreadToken",
                "GetTokenInformation", "RevertToSelf", "StartTraceW",
                "ControlTraceW", "ProcessTrace"),
}

@dataclass(frozen=True)
class EndpointPlan:
    probe_sid: str
    collector_sid: str
    bootstrap_id: str

    def __post_init__(self):
        for sid in (self.probe_sid, self.collector_sid):
            require(type(sid) is str and bool(re.fullmatch(r"S-1-(?:[0-9]+-)+[0-9]+", sid)), "SID")
        require(self.probe_sid != self.collector_sid, "distinct_SIDs")
        digest(self.bootstrap_id, "bootstrap_random_256bit_id")

    @property
    def name(self):
        return "\\\\.\\pipe\\ToolVault.G4.receipt.v2." + self.bootstrap_id

    @property
    def sddl(self):
        p, c = self.probe_sid, self.collector_sid
        return f"O:{p}G:{p}D:P(D;;GA;;;NU)(A;;0x0012019f;;;{p})(A;;0x00120083;;;{c})"

    def parameters(self):
        return {"name": self.name, "sddl": self.sddl, "max_instances": 1,
                "server_open_mode": PIPE_ACCESS_DUPLEX | FILE_FLAG_OVERLAPPED | FILE_FLAG_FIRST_PIPE_INSTANCE,
                "pipe_mode": PIPE_TYPE_MESSAGE | PIPE_READMODE_MESSAGE | PIPE_REJECT_REMOTE_CLIENTS,
                "client_access": CLIENT_RIGHTS,
                "client_flags": FILE_FLAG_OVERLAPPED | SECURITY_SQOS_PRESENT | SECURITY_IDENTIFICATION,
                "inherit_handles": False, "process_rights": PROCESS_RIGHTS,
                "token_rights": TOKEN_RIGHTS, "timeout_ms": 0,
                "execution_status": "NOT_RUN", "security_status": "NOT_PROVEN"}

def discover_exports():
    """Optional read-only discovery. Never called by imports, tests or runner."""
    report = {"platform": sys.platform, "layer": "REAL_WINDOWS",
              "behavior": "NOT_PROVEN", "exports": {}, "required_runtime_probes": [
                  "distinct-token identification query under approved token DACL",
                  "reciprocal PID/birth/image/handle and exact actual DACL",
                  "checked RevertToSelf and independent worker-exit verification",
                  "ETW schema/QPC/drainage/loss and private-image oplock calibration",
                  "real receiver restart and still-fresh BEFORE and AFTER replay"]}
    if sys.platform != "win32":
        report["status"] = "BLOCKED_PLATFORM"
        return report
    import ctypes
    for library, names in REQUIRED_EXPORTS.items():
        dll = ctypes.WinDLL(library, use_last_error=True, winmode=0x00000800)
        report["exports"][library] = {name: hasattr(dll, name) for name in names}
    report["status"] = "API_AVAILABLE_ONLY"
    return report
