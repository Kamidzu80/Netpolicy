"""Правило ACL.

Cisco-подобные ACL применяются сверху вниз, первое совпадение побеждает.
Проверяются две проблемы порядка и одна проблема полноты:

1. Избыточное разрешение всего трафика ("permit ip any any", "permit ip any
   any log" и любые варианты с тем же смыслом — распознаются по первым
   четырём словам, а не точным совпадением строки), расположенное РАНЬШЕ
   запрещающего правила "deny ip any any" (или при отсутствии такого deny
   вообще) — оно перекрывает запрет и фактически открывает сеть в обход
   политики.
2. Любое правило, расположенное ПОСЛЕ "deny ip any any" — оно никогда не
   будет применено, так как deny ip any any уже отклонил абсолютно весь
   трафик. Это не угроза безопасности, а мёртвые строки в конфигурации.
3. Если в эталонной политике интерфейса явно задан deny, а в проверяемой
   конфигурации deny отсутствует вовсе — это нарушение полноты ACL.
"""
from __future__ import annotations

from app.parser import DeviceConfig, EtalonPolicy
from app.rules.vlan import Finding, _key


def _is_permit_all(line: str) -> bool:
    return line.lower().split()[:4] == ["permit", "ip", "any", "any"]


def _is_deny_all(line: str) -> bool:
    return line.lower().split()[:4] == ["deny", "ip", "any", "any"]


def check_acl(configs: list[DeviceConfig], etalon: list[EtalonPolicy]) -> list[Finding]:
    etalon_by_key = {_key(p): p for p in etalon}
    findings = []

    for c in configs:
        if not c.acl_lines:
            continue  # пустой ACL — ошибка формата, её ловит validate.py

        deny_all_index = next(
            (i for i, line in enumerate(c.acl_lines) if _is_deny_all(line)), None
        )

        for i, line in enumerate(c.acl_lines):
            if _is_permit_all(line) and (deny_all_index is None or i < deny_all_index):
                suffix = " и перекрывает идущий следом запрет" if deny_all_index is not None else ""
                findings.append(
                    Finding(
                        c.device_id,
                        c.interface,
                        "ACL",
                        f"правило {i + 1} ('{line}') разрешает весь трафик{suffix}",
                    )
                )

        if deny_all_index is not None and deny_all_index < len(c.acl_lines) - 1:
            dead_rules = c.acl_lines[deny_all_index + 1:]
            findings.append(
                Finding(
                    c.device_id,
                    c.interface,
                    "ACL",
                    "правила после 'deny ip any any' никогда не применяются: "
                    + ", ".join(dead_rules),
                )
            )

        policy = etalon_by_key.get(_key(c))
        etalon_requires_deny = bool(policy) and any(
            line.lower().startswith("deny") for line in policy.acl_lines
        )
        has_deny = any(line.lower().startswith("deny") for line in c.acl_lines)
        if etalon_requires_deny and not has_deny:
            findings.append(
                Finding(
                    c.device_id,
                    c.interface,
                    "ACL",
                    "эталон требует явный deny, но его нет в проверяемой конфигурации",
                )
            )

    return findings
