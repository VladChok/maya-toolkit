"""Read-only artist reports from FORGE's authenticated job state and verified reports."""
import json
import re
import unicodedata


DOMAIN_LABELS = {"geometry": "Геометрия", "uv": "UV", "materials_textures": "Материалы и текстуры"}
FINDING_LABELS = {
    "UV_STACK_REVIEW": "UV-области перекрываются. Проверьте, предусмотрено ли это развёрткой.",
    "DEFAULT_OBJECT_NAME": "Объект сохранил стандартное имя Maya.",
    "EXTERNAL_PIVOT": "Опорная точка находится за границами объекта.",
    "DUPLICATE_SHORT_NAME": "У объектов совпадают короткие имена.",
    "NONIDENTITY_TRS": "Локальное преобразование отличается от единичного.",
    "NONMANIFOLD_EDGES": "У меша есть немногообразные рёбра.",
    "MISSING_TEXTURE_FILE": "Файл привязанной текстуры отсутствует.",
    "TEXTURE_PATH_UNRESOLVED": "Путь к текстуре требует проверки.",
    "MISSING_MATERIAL": "Обнаружена грань без подтверждённого материала.",
}


def _findings(items):
    return [{k: item[k] for k in ("code", "domain", "subject", "severity", "message", "evidence") if k in item}
            for item in items]


def summarize(state, inspection=None, plan=None, execution=None, visual=None):
    """Project evidence to display data. Gate ownership and authorization stay in the orchestrator."""
    gates = state.get("gates", {})
    inspection = inspection or {}
    execution = execution or {}
    scan = inspection.get("model_scan", {})
    initial = _findings(inspection.get("issues_before", scan.get("issues", [])))
    intent = (plan or inspection).get("plan", {})
    scanned = gates.get("G3") == "PASS" and bool(scan)
    domains = {}
    for domain in DOMAIN_LABELS:
        found = [item for item in initial if item.get("domain") == domain]
        if not scanned or domain not in scan.get("domains", []):
            status = "NOT_VERIFIED"
        elif any(item.get("severity") == "blocker" for item in found):
            status = "BLOCKED"
        else:
            status = "REVIEW" if found else "NO_FINDING_IN_SCAN"
        domains[domain] = status

    visual = visual if gates.get("G4") == "PASS" and visual else {}
    applied = (gates.get("G6") == "PASS" and execution.get("status") == "TECHNICALLY_VERIFIED"
               and execution.get("technical_validation") == "VERIFIED_THIS_RUN")
    completed = []
    if applied:
        for event in execution.get("actions", []):
            if event.get("verification") == "VERIFIED_THIS_RUN":
                completed.append({k: event[k] for k in ("tool", "subject", "changed_components") if k in event})
    remaining = initial if scanned else None
    basis = "ORIGINAL_INSPECTION" if scanned else "NOT_VERIFIED"
    if execution and not applied:
        remaining, basis = None, "NOT_VERIFIED"
    elif applied:
        remaining = _findings(execution["issues_after"]) if "issues_after" in execution else None
        basis = "EXECUTOR_RESCAN" if remaining is not None else "NOT_VERIFIED"

    return dict(schema_version=1, job_id=state["job_id"], asset=state["asset"], profile=state["profile"],
                status=state["status"], error=state.get("error"), gates=dict(gates),
                import_status=gates.get("G2", "NOT_VERIFIED"), domains=domains,
                counts={k: scan[k] for k in ("meshes", "objects", "file_nodes") if k in scan},
                initial=initial, remaining=remaining, remaining_basis=basis,
                visual=dict(capture=gates.get("G4", "NOT_VERIFIED"), package_id=visual.get("package_id"),
                            images=len(visual.get("images", {})), observations="NOT_RUN",
                            symmetry_intent=visual.get("asset_profile", {}).get("symmetry_intent", "unknown"),
                            artistic_review="NOT_VERIFIED"),
                plan=dict(status=intent.get("status", "NOT_VERIFIED"), id=intent.get("id"),
                          operations=[{k: op[k] for k in ("id", "tool", "subject", "value", "risk") if k in op}
                                      for op in intent.get("operations", [])],
                          refusals=intent.get("refusals", []), reason=intent.get("reason")),
                completed=completed, independent_validation=gates.get("G7", "NOT_VERIFIED"),
                delivery=gates.get("G8", "NOT_VERIFIED"), artifacts=dict(state.get("artifacts", {})))


def _display(value):
    """Keep asset-sourced names, messages and paths inert in Markdown and terminal output."""
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False)
    value = "".join(" " if unicodedata.category(c).startswith("C") or c in "\u2028\u2029" else c for c in value)
    fence = "`" * (1 + max((len(x) for x in re.findall(r"`+", value)), default=0))
    return f"{fence} {value} {fence}"


def _issue_lines(issues):
    if issues is None:
        return ["Для этого состояния наблюдений пока нет."]
    if not issues:
        return ["В доступном скане замечаний нет."]
    lines = []
    for item in issues:
        code = item.get("code", "")
        detail = FINDING_LABELS.get(code) or _display(item.get("message", ""))
        lines.append(f"- {_display(item.get('subject', ''))} — {detail} {_display(code)}")
    return lines


def markdown(summary):
    """Render the same JSON projection for terminal/file consumption. Does not probe any path."""
    s = summary
    lines = [f"# Проверка {_display(s['asset'])}", "",
             f"Задание {_display(s['job_id'])} · {_display(s['status'])} · {_display(s['profile'])}",
             "", f"Импорт — {_display(s['import_status'])}."]
    if s["error"]:
        lines.append(f"Причина остановки — {_display(s['error'])}.")
    for domain, label in DOMAIN_LABELS.items():
        lines.append(f"- {label} — {_display(s['domains'][domain])}")
    if s["counts"]:
        lines.append("Меши / объекты / файловые узлы — " +
                     " / ".join(str(s["counts"].get(k, "—")) for k in ("meshes", "objects", "file_nodes")) + ".")
    lines.extend(["", "## Замечания по исходной модели"])
    lines.extend(_issue_lines(s["initial"] if s["gates"].get("G3") == "PASS" else None))
    visual = s["visual"]
    lines.extend(["", "## Визуальная проверка",
                  f"Захват {_display(visual['capture'])}. Проверенных кадров — {visual['images']}.",
                  "Анализ мультимодальной моделью не запускался. Художественная приёмка ожидает просмотра."])
    if visual["symmetry_intent"] == "intentional_asymmetry":
        lines.append("В профиле ассета указана намеренная асимметрия.")
    plan = s["plan"]
    lines.extend(["", "## План", f"Статус {_display(plan['status'])}."])
    for op in plan["operations"]:
        label = _display(op.get("tool", op.get("id", "")))
        target = f" · {_display(op['subject'])}" if "subject" in op else ""
        value = f" → {_display(op['value'])}" if "value" in op else ""
        lines.append(f"- {label}{target}{value}")
    if plan["reason"]:
        lines.append(_display(plan["reason"]))
    for refusal in plan["refusals"]:
        lines.append("Операция отклонена — " + _display(refusal.get("subject", "")) + " " +
                     _display(refusal.get("reasons", [])))
    if plan["id"] and plan["operations"]:
        lines.append("Digest конкретного плана — " + _display(plan["id"]) + ".")
    lines.extend(["", "## Выполненные операции"])
    if not s["completed"]:
        lines.append("Подтверждённых изменений копии нет.")
    for op in s["completed"]:
        lines.append(f"- {_display(op['tool'])} · {_display(op.get('subject', ''))} " +
                     _display(op.get("changed_components", [])))
    if s["remaining_basis"] != "ORIGINAL_INSPECTION":
        lines.extend(["", "## Оставшиеся замечания", *_issue_lines(s["remaining"])])
    else:
        lines.append("Открыты замечания исходной диагностики, перечисленные выше.")
    lines.extend(["", f"Независимое повторное открытие — {_display(s['independent_validation'])}.",
                  f"Выдача пакета — {_display(s['delivery'])}.", "", "## Файлы задания"])
    for name, ref in s["artifacts"].items():
        lines.append(f"- {_display(name)} — {_display(ref)}")
    if not s["artifacts"]:
        lines.append("У задания пока нет зарегистрированных файлов для просмотра.")
    return "\n".join(lines) + "\n"
