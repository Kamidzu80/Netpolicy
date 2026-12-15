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

REPORT_COLUMNS = [
    "device_id",
    "hostname",
    "interface",
    "check_type",
    "severity",
    "description",
    "recommendation",
]

# Чем выше число, тем серьёзнее; используется и для сортировки отчёта.
SEVERITY_ORDER = {"высокая": 3, "средняя": 2, "низкая": 1}

RECOMMENDATIONS = {
    "VLAN": (
        "Переключите интерфейс на VLAN, заданный эталоном, "
        "или согласуйте изменение эталона с сетевым инженером."
    ),
    "ACL": "Приведите порядок правил ACL в соответствие с эталоном: уберите избыточное "
    "'permit ip any any' и уберите мёртвые правила после 'deny ip any any'.",
    "QoS": "Задайте и повысьте приоритет класса voice на интерфейсе до требуемого эталоном значения.",
}


@dataclass
class Recommendation:
    device_id: str
    hostname: str
    interface: str
    check_type: str
    severity: str
    description: str
    recommendation: str


def _severity_for(check_type: str, description: str) -> str:
    """Серьёзность по типу правила и характеру находки:
    - ACL, разрешающее весь трафик в обход эталона — высокая;
    - мёртвые правила после deny ip any any — низкая (не угроза, а "мусор");
    - отсутствие приоритета QoS для voice — средняя, заниженный приоритет — низкая;
    - несовпадение VLAN с эталоном — средняя.
    """
    if check_type == "ACL":
        if "разрешает весь трафик" in description:
            return "высокая"
        if "никогда не применяются" in description:
            return "низкая"
        return "средняя"
    if check_type == "QoS":
        return "средняя" if "не имеет приоритета" in description else "низкая"
    if check_type == "VLAN":
        return "средняя"
    return "низкая"


def build_recommendations(findings: list[Finding], hostnames: dict[str, str]) -> list[Recommendation]:
    result = []
    for f in findings:
        result.append(
            Recommendation(
                device_id=f.device_id,
                hostname=hostnames.get(f.device_id, ""),
                interface=f.interface,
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
        sheet.append(
            [r.device_id, r.hostname, r.interface, r.check_type, r.severity, r.description, r.recommendation]
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
