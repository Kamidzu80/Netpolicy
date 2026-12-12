"""Правило ACL: список доступа не должен заканчиваться неявным
'разрешить всё' и обязан завершаться явным deny, если это требует эталон.
"""
from __future__ import annotations

from app.parser import DeviceConfig, EtalonPolicy
from app.rules.vlan import Finding

RISKY_LAST_LINE = "permit ip any any"


def check_acl(configs: list[DeviceConfig], etalon_by_device: dict[str, EtalonPolicy]) -> list[Finding]:
    findings = []
    for c in configs:
        if not c.acl_lines:
            continue  # пустой ACL — ошибка формата, её ловит validate.py
        policy = etalon_by_device.get(c.device_id)
        last_line = c.acl_lines[-1].lower()

        if last_line == RISKY_LAST_LINE:
            findings.append(
                Finding(
                    c.device_id,
                    "ACL",
                    f"интерфейс {c.interface}: последняя строка ACL — '{RISKY_LAST_LINE}', "
                    "это разрешает любой трафик",
                )
            )

        must_have_deny = policy.acl_must_have_deny if policy else False
        has_deny = any(line.lower().startswith("deny") for line in c.acl_lines)
        if must_have_deny and not has_deny:
            findings.append(
                Finding(
                    c.device_id,
                    "ACL",
                    f"интерфейс {c.interface}: эталон требует явный deny в конце ACL, но его нет",
                )
            )
    return findings
