"""Серьёзность и рекомендации по находкам + запись готового отчёта
exchange/nesootvetstviya.xlsx, который заберёт 1С.

Это последний шаг одной проверки: отдельного "хранения" в проекте нет,
recommend.py сам пишет результат в файл.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from openpyxl import Workbook

from app.rules.vlan import Finding

REPORT_COLUMNS = ["device_id", "hostname", "check_type", "severity", "description", "recommendation"]

# Чем выше число, тем серьёзнее; используется и для сортировки отчёта.
SEVERITY_ORDER = {"высокая": 3, "средняя": 2, "низкая": 1}

RECOMMENDATIONS = {
    "VLAN": (
        "Переключите интерфейс на один из разрешённых VLAN "
        "или согласуйте изменение эталона с сетевым инженером."
    ),
    "ACL": "Добавьте явный запрещающий список в конец ACL и уберите избыточное 'permit ip any any'.",
    "QoS": "Повысьте приоритет класса voice на интерфейсе до требуемого эталоном значения.",
}


@dataclass
class Recommendation:
    device_id: str
    hostname: str
    check_type: str
    severity: str
    description: str
    recommendation: str


def _severity_for(check_type: str, description: str) -> str:
    """Простое правило серьёзности: ACL с разрешением всего трафика — высокая,
    остальные ACL/VLAN — средняя, QoS — низкая (деградация качества, не угроза)."""
    if check_type == "ACL" and "permit ip any any" in description:
        return "высокая"
    if check_type in ("VLAN", "ACL"):
        return "средняя"
    return "низкая"


def build_recommendations(findings: list[Finding], hostnames: dict[str, str]) -> list[Recommendation]:
    result = []
    for f in findings:
        result.append(
            Recommendation(
                device_id=f.device_id,
                hostname=hostnames.get(f.device_id, ""),
                check_type=f.check_type,
                severity=_severity_for(f.check_type, f.description),
                description=f.description,
                recommendation=RECOMMENDATIONS.get(f.check_type, "Проверьте настройку вручную."),
            )
        )
    result.sort(key=lambda r: SEVERITY_ORDER.get(r.severity, 0), reverse=True)
    return result


def write_report(recommendations: list[Recommendation], path: Path) -> None:
    wb = Workbook()
    sheet = wb.active
    sheet.title = "Несоответствия"
    sheet.append(REPORT_COLUMNS)
    for r in recommendations:
        sheet.append([r.device_id, r.hostname, r.check_type, r.severity, r.description, r.recommendation])
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
