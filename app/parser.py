"""Чтение входных файлов обмена с 1С (Excel) в простые структуры Python.

Схема входных файлов (ячейки первой строки — заголовки):

oborudovanie.xlsx
    device_id | hostname | ip | role

etalon_politik.xlsx
    device_id | vlan_allowed | acl_must_have_deny | qos_voice_min_priority
    vlan_allowed задаётся как список VLAN через ";", например "10;20;30"
    acl_must_have_deny — "yes"/"no"
    qos_voice_min_priority — целое число (минимальный приоритет для голосового трафика)

konfiguratsii.xlsx
    device_id | interface | vlan | acl_lines | qos_class | qos_priority
    acl_lines — строки ACL, разделённые "|", в порядке применения
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from openpyxl import load_workbook


class ParseError(Exception):
    """Файл обмена повреждён или не читается как таблица."""


@dataclass
class Device:
    device_id: str
    hostname: str
    ip: str
    role: str


@dataclass
class EtalonPolicy:
    device_id: str
    vlan_allowed: list[int]
    acl_must_have_deny: bool
    qos_voice_min_priority: int


@dataclass
class DeviceConfig:
    device_id: str
    interface: str
    vlan: int | None
    acl_lines: list[str] = field(default_factory=list)
    qos_class: str = ""
    qos_priority: int | None = None


def _read_rows(path: Path) -> list[dict]:
    """Читает первый лист книги Excel как список словарей (ключи — заголовки)."""
    if not path.exists():
        raise ParseError(f"файл не найден: {path}")
    try:
        wb = load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:  # битый xlsx, не Excel-файл и т.п.
        raise ParseError(f"не удалось открыть {path.name} как Excel-файл: {exc}") from exc

    sheet = wb.active
    rows = sheet.iter_rows(values_only=True)
    try:
        header = [str(h).strip() if h is not None else "" for h in next(rows)]
    except StopIteration:
        return []

    result = []
    for raw in rows:
        if raw is None or all(v is None for v in raw):
            continue
        row = {header[i]: raw[i] for i in range(len(header)) if i < len(raw)}
        result.append(row)
    return result


def _to_int(value, field_name: str, row: dict) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ParseError(
            f"поле '{field_name}' должно быть числом, получено {value!r} в строке {row}"
        ) from exc


def load_oborudovanie(path: Path) -> list[Device]:
    devices = []
    for row in _read_rows(path):
        devices.append(
            Device(
                device_id=str(row.get("device_id", "")).strip(),
                hostname=str(row.get("hostname", "")).strip(),
                ip=str(row.get("ip", "")).strip(),
                role=str(row.get("role", "")).strip(),
            )
        )
    return devices


def load_etalon(path: Path) -> list[EtalonPolicy]:
    policies = []
    for row in _read_rows(path):
        vlan_raw = str(row.get("vlan_allowed", "") or "")
        vlan_allowed = [int(v) for v in vlan_raw.split(";") if v.strip()]
        acl_flag = str(row.get("acl_must_have_deny", "")).strip().lower() in ("yes", "да", "1", "true")
        min_priority = _to_int(
            row.get("qos_voice_min_priority"), "qos_voice_min_priority", row
        )
        policies.append(
            EtalonPolicy(
                device_id=str(row.get("device_id", "")).strip(),
                vlan_allowed=vlan_allowed,
                acl_must_have_deny=acl_flag,
                qos_voice_min_priority=min_priority or 0,
            )
        )
    return policies


def load_konfiguratsii(path: Path) -> list[DeviceConfig]:
    configs = []
    for row in _read_rows(path):
        acl_raw = str(row.get("acl_lines", "") or "")
        acl_lines = [line.strip() for line in acl_raw.split("|") if line.strip()]
        configs.append(
            DeviceConfig(
                device_id=str(row.get("device_id", "")).strip(),
                interface=str(row.get("interface", "")).strip(),
                vlan=_to_int(row.get("vlan"), "vlan", row),
                acl_lines=acl_lines,
                qos_class=str(row.get("qos_class", "") or "").strip(),
                qos_priority=_to_int(row.get("qos_priority"), "qos_priority", row),
            )
        )
    return configs
