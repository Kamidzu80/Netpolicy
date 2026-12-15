"""Правило VLAN: фактический VLAN на интерфейсе должен совпадать с эталонным
VLAN того же устройства и интерфейса.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.parser import DeviceConfig, EtalonPolicy


@dataclass
class Finding:
    device_id: str
    interface: str
    check_type: str
    description: str


def _key(c: DeviceConfig) -> tuple[str, str]:
    return (c.device_id, c.interface)


def check_vlan(configs: list[DeviceConfig], etalon: list[EtalonPolicy]) -> list[Finding]:
    etalon_by_key = {_key(p): p for p in etalon}
    findings = []
    for c in configs:
        if c.vlan is None:
            continue  # отсутствие VLAN — ошибка формата, её ловит validate.py
        policy = etalon_by_key.get(_key(c))
        if policy is None:
            findings.append(
                Finding(
                    c.device_id,
                    c.interface,
                    "VLAN",
                    f"для интерфейса {c.interface} нет эталонной записи политики",
                )
            )
            continue
        if c.vlan != policy.vlan:
            findings.append(
                Finding(
                    c.device_id,
                    c.interface,
                    "VLAN",
                    f"настроен VLAN {c.vlan}, эталон требует {policy.vlan}",
                )
            )
    return findings
