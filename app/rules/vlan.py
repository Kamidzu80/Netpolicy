"""Правило VLAN: фактический VLAN на интерфейсе должен входить в список,
разрешённый эталоном для этого устройства.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.parser import DeviceConfig, EtalonPolicy


@dataclass
class Finding:
    device_id: str
    check_type: str
    description: str


def check_vlan(configs: list[DeviceConfig], etalon_by_device: dict[str, EtalonPolicy]) -> list[Finding]:
    findings = []
    for c in configs:
        if c.vlan is None:
            continue  # отсутствие VLAN — ошибка формата, её ловит validate.py
        policy = etalon_by_device.get(c.device_id)
        if policy is None:
            findings.append(
                Finding(
                    c.device_id,
                    "VLAN",
                    f"интерфейс {c.interface}: для устройства нет эталонной политики VLAN",
                )
            )
            continue
        if c.vlan not in policy.vlan_allowed:
            allowed = ", ".join(str(v) for v in policy.vlan_allowed) or "(пусто)"
            findings.append(
                Finding(
                    c.device_id,
                    "VLAN",
                    f"интерфейс {c.interface}: настроен VLAN {c.vlan}, разрешены только [{allowed}]",
                )
            )
    return findings
