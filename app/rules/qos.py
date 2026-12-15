"""Правило QoS: голосовой трафик (класс 'voice') обязан иметь указанный
приоритет, и этот приоритет не должен быть ниже минимума, заданного
эталоном для этого устройства и интерфейса.
"""
from __future__ import annotations

from app.parser import DeviceConfig, EtalonPolicy
from app.rules.vlan import Finding, _key

VOICE_CLASS = "voice"


def check_qos(configs: list[DeviceConfig], etalon: list[EtalonPolicy]) -> list[Finding]:
    etalon_by_key = {_key(p): p for p in etalon}
    findings = []
    for c in configs:
        if c.qos_class.lower() != VOICE_CLASS:
            continue

        if c.qos_priority is None:
            findings.append(
                Finding(
                    c.device_id,
                    c.interface,
                    "QoS",
                    "голосовой трафик (класс voice) не имеет приоритета QoS",
                )
            )
            continue

        policy = etalon_by_key.get(_key(c))
        min_priority = policy.qos_priority if policy and policy.qos_priority is not None else 0
        if c.qos_priority < min_priority:
            findings.append(
                Finding(
                    c.device_id,
                    c.interface,
                    "QoS",
                    f"голосовой трафик имеет приоритет {c.qos_priority}, требуется не ниже {min_priority}",
                )
            )
    return findings
