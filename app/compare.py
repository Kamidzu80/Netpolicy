"""Сравнение двух конфигураций одного и того же парка устройств
("было" / "стало"), а не факта с эталоном — этим занимаются app/rules/*.

Используется двумя способами:
  1. Автоматически в `check`: текущий konfiguratsii.xlsx сравнивается с
     konfiguratsii_previous.xlsx (снимком с прошлого запуска), если он есть.
  2. Вручную через команду `diff <старый.xlsx> <новый.xlsx>` — для любых
     двух файлов конфигурации, не обязательно "предыдущий/текущий".
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from openpyxl import Workbook

from app.parser import DeviceConfig

CHANGE_COLUMNS = ["device_id", "interface", "change_type", "old_value", "new_value"]


@dataclass
class ConfigChange:
    device_id: str
    interface: str
    change_type: str
    old_value: str
    new_value: str


def _key(c: DeviceConfig) -> tuple[str, str]:
    return (c.device_id, c.interface)


def compare_configs(old: list[DeviceConfig], new: list[DeviceConfig]) -> list[ConfigChange]:
    """Находит добавленные/удалённые интерфейсы и изменения VLAN/ACL/QoS
    на тех интерфейсах, что есть в обоих снимках."""
    old_by_key = {_key(c): c for c in old}
    new_by_key = {_key(c): c for c in new}

    changes: list[ConfigChange] = []

    for key, c in new_by_key.items():
        if key not in old_by_key:
            device_id, interface = key
            changes.append(ConfigChange(device_id, interface, "интерфейс добавлен", "", _describe(c)))

    for key, c in old_by_key.items():
        if key not in new_by_key:
            device_id, interface = key
            changes.append(ConfigChange(device_id, interface, "интерфейс удалён", _describe(c), ""))

    for key in old_by_key.keys() & new_by_key.keys():
        device_id, interface = key
        old_c = old_by_key[key]
        new_c = new_by_key[key]

        if old_c.vlan != new_c.vlan:
            changes.append(
                ConfigChange(device_id, interface, "VLAN", str(old_c.vlan), str(new_c.vlan))
            )

        if old_c.acl_lines != new_c.acl_lines:
            changes.append(
                ConfigChange(
                    device_id, interface, "ACL", " | ".join(old_c.acl_lines), " | ".join(new_c.acl_lines)
                )
            )

        old_qos = (old_c.qos_class, old_c.qos_priority)
        new_qos = (new_c.qos_class, new_c.qos_priority)
        if old_qos != new_qos:
            changes.append(
                ConfigChange(
                    device_id,
                    interface,
                    "QoS",
                    f"{old_c.qos_class} / {old_c.qos_priority}",
                    f"{new_c.qos_class} / {new_c.qos_priority}",
                )
            )

    return changes


def _describe(c: DeviceConfig) -> str:
    return f"VLAN {c.vlan}, QoS {c.qos_class}/{c.qos_priority}, ACL: {' | '.join(c.acl_lines)}"


def write_changes_report(changes: list[ConfigChange], path: Path) -> None:
    wb = Workbook()
    sheet = wb.active
    sheet.title = "Изменения конфигурации"
    sheet.append(CHANGE_COLUMNS)
    for c in changes:
        sheet.append([c.device_id, c.interface, c.change_type, c.old_value, c.new_value])
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


