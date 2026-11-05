"""Show the result of the public FORGE CLI in an artist's terminal (use python -I)."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import unicodedata

# The launcher is shipped inside the operator's fixed Toolkit tree.
sys.dont_write_bytecode = True
SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
if not (SCRIPTS / "maya_toolkit/forge/__main__.py").is_file():
    raise SystemExit("HOLD_INCOMPLETE_TOOLKIT")
sys.path.insert(0, str(SCRIPTS))

from maya_toolkit.forge import delivery, store
from maya_toolkit.forge.__main__ import arguments, main as forge
from maya_toolkit.forge.host import Host


def show(label, value):
    # Object names and Maya messages may originate in the asset.
    visible = "".join(c if unicodedata.category(c)[0] != "C" and c not in "\u2028\u2029" else " " for c in str(value))
    print(f"{label}  {visible}")


def show_job(host, job_id, failed):
    job, _ = store.lookup(host.jobs, job_id)
    with store.writer(job):
        _, state = store.lookup(host.jobs, job_id)
        if state["host_config_sha256"] != host.config_sha or state["status"] == "ROLLED_BACK":
            return
        if failed and (state["status"] != "HOLD" or "inspection" not in state["artifacts"]):
            return
        store.check(job, state)
        report = delivery.summary(job, state)
        show("Ассет", state["source"])
        show("Профиль", state["profile"])
        if state["profile"] == "INSPECT_ONLY" and state["status"] == "DIAGNOSTIC_VERIFIED":
            show("Диагностический импорт", state["status"])
        else:
            show("Импорт", report["import_status"])
        if report["initial"] is not None:
            show("Замечаний при осмотре", len(report["initial"]))
            for item in report["initial"][:6]:
                show(item.get("code", "Замечание"), item.get("subject", ""))
        plan = report["plan"]
        show("Предложено операций", len(plan["operations"]))
        for op in plan["operations"][:6]:
            show("План", f"{op.get('tool')} {op.get('subject')} → {op.get('value')}")
        if state["status"] == "AWAITING_APPROVAL":
            show("Digest для подтверждения владельцем", state["approval_digest"])
        if report["visual"]["images"]:
            show("Диагностических изображений", report["visual"]["images"])
        for key, label in (("contact_sheet", "Ракурсы"), ("vertex_color", "Ракурсы цвета вершин Maya"),
                           ("material_scene", "Диагностическая сцена"),
                           ("material_readback", "Повторное открытие"), ("delivery", "Готовый пакет")):
            if key in report["artifacts"]:
                show(label, job / report["artifacts"][key])
        show("Повторная проверка выдачи", report["independent_validation"])
        show("Отчёт", job / "reports/Artist_Report.md")


def run(argv):
    if not argv:
        print("FORGE 3D · Проверка модели")
        print("diagnose   осмотреть GLB по SHA из квитанции проекта")
        print("inspect    открыть поддерживаемую модель и показать возможные исправления")
        print("preserve   проверить поддерживаемый PBR-ассет с исходной геометрией")
        print("repair     применить подтверждённый план к копии")
        print("export     выдать пакет после независимого открытия в Maya")
        print("Параметры каждой команды доступны через --help.")
        return 0
    args = arguments(argv)
    if not args.config_sha256:
        raise ValueError("HOLD_OPERATOR_CONFIG_DIGEST_REQUIRED")
    host = Host(args.config, expected_sha=args.config_sha256)
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        code = forge(argv)
    reply = json.loads(output.getvalue())
    show("FORGE", reply["status"])
    if reply.get("job_id"):
        show("Job", reply["job_id"])
    if reply.get("reason") or reply.get("error"):
        show("Причина", reply.get("reason") or reply.get("error"))
    if reply.get("job_id") and reply["status"] != "ROLLED_BACK":
        show_job(host, reply["job_id"], failed=code != 0)
    if args.command in ("verify", "open-copy", "verify-diagnostic") and code == 0:
        show("Проверенный каталог", getattr(args, "delivery", None) or args.package)
        if "scene" in reply:
            show("Копия", reply["scene"])
    return code


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        raise SystemExit(run(sys.argv[1:]))
    except (OSError, ValueError, KeyError, RuntimeError, TypeError, subprocess.TimeoutExpired) as exc:
        show("FORGE", "HOLD")
        show("Причина", exc)
        raise SystemExit(2)
