"""Контроль формата данных до запуска правил VLAN/ACL/QoS.

Здесь проверяется не соответствие эталону (это делают app/rules/*), а то, что
сами данные в принципе корректны: VLAN — число в допустимом диапазоне,
у устройства есть идентификатор и т.д. Любая такая ошибка означает, что
строку нельзя дальше проверять по правилам, и выводится отдельно от находок
rules как "ошибка формата". Эталон и факт имеют одинаковую построчную
структуру (app.parser.EtalonPolicy — это app.parser.DeviceConfig), поэтому
проверяются одной и той же функцией validate_configs.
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
    interface: str = ""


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


def _row_format_issues(c: DeviceConfig) -> list[FormatIssue]:
    """Проверки одной строки конфигурации/эталона. Если хоть одна найдена,
    строка считается непригодной для проверки правилами VLAN/ACL/QoS —
    вызывающий код обязан исключить её, а не просто сообщить о проблеме."""
    if not c.device_id:
        return [
            FormatIssue(
                "", "device_id", f"у строки конфигурации интерфейса {c.interface!r} не указан device_id"
            )
        ]
    if not c.interface:
        return [FormatIssue(c.device_id, "interface", "не указан интерфейс")]

    issues = []
    vlan_issue = validate_vlan_range(c.vlan, c.device_id, c.interface)
    if vlan_issue:
        vlan_issue.interface = c.interface
        issues.append(vlan_issue)
    if not c.acl_lines:
        issues.append(
            FormatIssue(c.device_id, "acl_lines", f"интерфейс {c.interface}: ACL не заданы", c.interface)
        )
    return issues


def validate_configs(configs: list[DeviceConfig]) -> list[FormatIssue]:
    issues = []
    for c in configs:
        issues += _row_format_issues(c)
    return issues


def split_valid_configs(configs: list[DeviceConfig]) -> tuple[list[DeviceConfig], list[FormatIssue]]:
    """Делит строки на пригодные для проверки правилами и строки с ошибками
    формата. Именно результат этой функции (а не исходный список) нужно
    передавать в check_vlan/check_acl/check_qos — иначе строка с ошибкой
    формата (например, VLAN вне диапазона) всё равно попадёт в отчёт, хотя
    сообщение об ошибке формата утверждает обратное."""
    valid: list[DeviceConfig] = []
    issues: list[FormatIssue] = []
    for c in configs:
        row_issues = _row_format_issues(c)
        if row_issues:
            issues += row_issues
        else:
            valid.append(c)
    return valid, issues


def validate_etalon(policies: list[EtalonPolicy]) -> list[FormatIssue]:
    """Эталон хранится в том же формате, что и факт — проверяется так же."""
    return validate_configs(policies)


def validate_all(
    devices: list[Device], etalon: list[EtalonPolicy], configs: list[DeviceConfig]
) -> list[FormatIssue]:
    """Запускает все проверки формата и возвращает единый список проблем
    (используется там, где достаточно просто узнать обо всех ошибках,
    не исключая строки из дальнейшей обработки — например, в тестах)."""
    issues: list[FormatIssue] = []
    issues += validate_devices(devices)
    issues += validate_etalon(etalon)
    issues += validate_configs(configs)
    return issues
