"""Чтение входных файлов обмена с 1С (Excel) в простые структуры Python.

Схема входных файлов (ячейки первой строки — заголовки). Эталонная политика
и фактическая конфигурация используют ОДИНАКОВЫЙ построчный формат — одна
строка на интерфейс устройства — именно в этом виде 1С их и выгружает:

oborudovanie.xlsx
    device_id | hostname | ip | role

etalon_politik.xlsx
    device_id | interface | vlan | qos_class | qos_priority | acl_lines

konfiguratsii.xlsx
    device_id | interface | vlan | qos_class | qos_priority | acl_lines

acl_lines — строки ACL, разделённые "|", в порядке применения.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from openpyxl import load_workbook


class ParseError(Exception):
    """Файл обмена повреждён, не читается как таблица или не хватает колонок."""


@dataclass
class Device:
    device_id: str
    hostname: str
    ip: str
    role: str


@dataclass
class DeviceConfig:
    device_id: str
    interface: str
    vlan: int | None
    acl_lines: list[str] = field(default_factory=list)
    qos_class: str = ""
    qos_priority: int | None = None


# Эталонная политика хранится в том же построчном формате, что и факт —
# это ровно то, что выгружает 1С для обоих справочников.
EtalonPolicy = DeviceConfig

REQUIRED_COLUMNS = {
    "oborudovanie.xlsx": ("device_id", "hostname", "ip", "role"),
    "etalon_politik.xlsx": ("device_id", "interface", "vlan", "qos_class", "qos_priority", "acl_lines"),
    "konfiguratsii.xlsx": ("device_id", "interface", "vlan", "qos_class", "qos_priority", "acl_lines"),
}


def _read_rows(path: Path, required_columns: tuple[str, ...] = ()) -> list[dict]:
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
        header = []

    missing = [c for c in required_columns if c not in header]
    if missing:
        raise ParseError(f"в файле {path.name} отсутствуют обязательные колонки: {', '.join(missing)}")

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
    for row in _read_rows(path, REQUIRED_COLUMNS["oborudovanie.xlsx"]):
        devices.append(
            Device(
                device_id=str(row.get("device_id", "")).strip(),
                hostname=str(row.get("hostname", "")).strip(),
                ip=str(row.get("ip", "")).strip(),
                role=str(row.get("role", "")).strip(),
            )
        )
    return devices


def _load_device_configs(path: Path, filename_for_columns: str) -> list[DeviceConfig]:
    configs = []
    for row in _read_rows(path, REQUIRED_COLUMNS[filename_for_columns]):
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


def load_etalon(path: Path) -> list[EtalonPolicy]:
    return _load_device_configs(path, "etalon_politik.xlsx")


def load_konfiguratsii(path: Path) -> list[DeviceConfig]:
    return _load_device_configs(path, "konfiguratsii.xlsx")
