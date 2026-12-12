"""Точка входа: команды `check` и `report`.

Все пути — внутри папки exchange/, через которую идёт обмен с 1С:
  exchange/oborudovanie.xlsx     <- 1С
  exchange/etalon_politik.xlsx   <- 1С
  exchange/konfiguratsii.xlsx    <- 1С
  exchange/nesootvetstviya.xlsx  -> 1С (пишет check)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from openpyxl import load_workbook

from app.parser import ParseError, load_etalon, load_konfiguratsii, load_oborudovanie
from app.recommend import build_recommendations, write_report
from app.rules.acl import check_acl
from app.rules.qos import check_qos
from app.rules.vlan import check_vlan
from app.validate import validate_all

EXCHANGE_DIR = Path("exchange")
OBORUDOVANIE = EXCHANGE_DIR / "oborudovanie.xlsx"
ETALON = EXCHANGE_DIR / "etalon_politik.xlsx"
KONFIGURATSII = EXCHANGE_DIR / "konfiguratsii.xlsx"
REPORT = EXCHANGE_DIR / "nesootvetstviya.xlsx"


def run_check() -> int:
    """Одна проверка целиком: приём файлов от 1С -> разбор -> контроль формата
    -> правила VLAN/ACL/QoS -> серьёзность и рекомендации -> запись отчёта."""
    try:
        devices = load_oborudovanie(OBORUDOVANIE)
        etalon = load_etalon(ETALON)
        configs = load_konfiguratsii(KONFIGURATSII)
    except ParseError as exc:
        print(f"Ошибка чтения файлов обмена: {exc}", file=sys.stderr)
        return 1

    format_issues = validate_all(devices, etalon, configs)
    if format_issues:
        print(f"Найдено ошибок формата: {len(format_issues)} — проверка правил для этих строк пропущена:")
        for issue in format_issues:
            print(f"  [{issue.device_id or '?'}] {issue.field}: {issue.message}")

    etalon_by_device = {p.device_id: p for p in etalon}
    hostnames = {d.device_id: d.hostname for d in devices}

    findings = []
    findings += check_vlan(configs, etalon_by_device)
    findings += check_acl(configs, etalon_by_device)
    findings += check_qos(configs, etalon_by_device)

    recommendations = build_recommendations(findings, hostnames)
    write_report(recommendations, REPORT)

    print(f"Готово: {len(recommendations)} несоответствий записано в {REPORT}")
    return 0


def run_report() -> int:
    """Печатает сводку по уже записанному отчёту, не пересчитывая его заново."""
    if not REPORT.exists():
        print(f"Файл {REPORT} ещё не создан — сначала выполните: python -m app.main check", file=sys.stderr)
        return 1

    wb = load_workbook(REPORT, read_only=True, data_only=True)
    sheet = wb.active
    rows = list(sheet.iter_rows(values_only=True))
    if not rows:
        print("Отчёт пуст.")
        return 0

    header, *data_rows = rows
    print(f"Отчёт {REPORT.name}: {len(data_rows)} строк")

    severity_idx = header.index("severity") if "severity" in header else None
    if severity_idx is not None:
        counts: dict[str, int] = {}
        for row in data_rows:
            sev = row[severity_idx]
            counts[sev] = counts.get(sev, 0) + 1
        for sev, count in sorted(counts.items(), key=lambda kv: kv[1], reverse=True):
            print(f"  {sev}: {count}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="netpolicy")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="прочитать файлы из exchange/ и записать отчёт о несоответствиях")
    sub.add_parser("report", help="показать сводку по уже записанному отчёту")

    args = parser.parse_args(argv)
    if args.command == "check":
        return run_check()
    if args.command == "report":
        return run_report()
    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
