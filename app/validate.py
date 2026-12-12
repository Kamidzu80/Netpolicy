"""Контроль формата данных до запуска правил VLAN/ACL/QoS.

Здесь проверяется не соответствие эталону (это делают app/rules/*), а то, что
сами данные в принципе корректны: VLAN — число в допустимом диапазоне,
у устройства есть идентификатор и т.д. Любая такая ошибка означает, что
строку нельзя дальше проверять по правилам, и выводится отдельно от находок
rules как "ошибка формата".
"""
from __future__ import annotations

from dataclasses import dataclass

from app.parser import Device, DeviceConfig, EtalonPolicy

VLAN_MIN = 1
VLAN_MAX = 4094


@dataclass
class FormatIssue:
    device_id: str
    field: str
    message: str


def validate_vlan_range(value: int | None, device_id: str, interface: str) -> FormatIssue | None:
    """VLAN 0 и 4095 — служебные/недопустимые значения и отклоняются.

    1 и 4094 — границы официального диапазона 802.1Q и принимаются.
    """
    if value is None:
        return FormatIssue(device_id, "vlan", f"интерфейс {interface}: VLAN не указан")
    if value < VLAN_MIN or value > VLAN_MAX:
        return FormatIssue(
            device_id,
            "vlan",
            f"интерфейс {interface}: VLAN {value} вне допустимого диапазона {VLAN_MIN}-{VLAN_MAX}",
        )
    return None


def validate_devices(devices: list[Device]) -> list[FormatIssue]:
    issues = []
    seen_ids = set()
    for d in devices:
        if not d.device_id:
            issues.append(FormatIssue("", "device_id", f"у устройства {d.hostname!r} не указан device_id"))
            continue
        if d.device_id in seen_ids:
            issues.append(
                FormatIssue(d.device_id, "device_id", "device_id повторяется в справочнике оборудования")
            )
        seen_ids.add(d.device_id)
    return issues


def validate_configs(configs: list[DeviceConfig]) -> list[FormatIssue]:
    issues = []
    for c in configs:
        if not c.device_id:
            issues.append(
                FormatIssue(
                    "", "device_id", f"у строки конфигурации интерфейса {c.interface!r} не указан device_id"
                )
            )
            continue
        vlan_issue = validate_vlan_range(c.vlan, c.device_id, c.interface)
        if vlan_issue:
            issues.append(vlan_issue)
        if not c.acl_lines:
            issues.append(FormatIssue(c.device_id, "acl_lines", f"интерфейс {c.interface}: ACL не заданы"))
    return issues


def validate_etalon(policies: list[EtalonPolicy]) -> list[FormatIssue]:
    issues = []
    for p in policies:
        if not p.device_id:
            issues.append(FormatIssue("", "device_id", "в эталоне политик есть строка без device_id"))
            continue
        bad_vlans = [v for v in p.vlan_allowed if v < VLAN_MIN or v > VLAN_MAX]
        for v in bad_vlans:
            issues.append(FormatIssue(p.device_id, "vlan_allowed", f"эталон содержит недопустимый VLAN {v}"))
    return issues


def validate_all(
    devices: list[Device], etalon: list[EtalonPolicy], configs: list[DeviceConfig]
) -> list[FormatIssue]:
    """Запускает все проверки формата и возвращает единый список проблем."""
    issues: list[FormatIssue] = []
    issues += validate_devices(devices)
    issues += validate_etalon(etalon)
    issues += validate_configs(configs)
    return issues
