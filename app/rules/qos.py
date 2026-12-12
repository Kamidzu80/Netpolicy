"""Правило QoS: голосовой трафик (класс 'voice') должен иметь приоритет
не ниже минимума, заданного эталоном для устройства.
"""
from __future__ import annotations

from app.parser import DeviceConfig, EtalonPolicy
from app.rules.vlan import Finding

VOICE_CLASS = "voice"


def check_qos(configs: list[DeviceConfig], etalon_by_device: dict[str, EtalonPolicy]) -> list[Finding]:
    findings = []
    for c in configs:
        if c.qos_class.lower() != VOICE_CLASS:
            continue
        if c.qos_priority is None:
            continue  # отсутствие приоритета для voice — тоже формат, но здесь не дублируем
        policy = etalon_by_device.get(c.device_id)
        min_priority = policy.qos_voice_min_priority if policy else 0
        if c.qos_priority < min_priority:
            findings.append(
                Finding(
                    c.device_id,
                    "QoS",
                    f"интерфейс {c.interface}: голосовой трафик имеет приоритет {c.qos_priority}, "
                    f"требуется не ниже {min_priority}",
                )
            )
    return findings
