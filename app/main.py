"""Точка входа: команды `check`, `report`, `diff`.

Все пути — внутри папки exchange/, через которую идёт обмен с 1С:
  exchange/oborudovanie.xlsx           <- 1С
  exchange/etalon_politik.xlsx         <- 1С
  exchange/konfiguratsii.xlsx          <- 1С
  exchange/konfiguratsii_previous.xlsx -- снимок с прошлого запуска check
  exchange/nesootvetstviya.xlsx        -> 1С (пишет check)
  exchange/izmeneniya_konfiguratsii.xlsx -- пишет check (если есть снимок) и diff
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from openpyxl import load_workbook

from app.compare import compare_configs, write_changes_report
from app.parser import ParseError, load_etalon, load_konfiguratsii, load_oborudovanie
from app.recommend import build_recommendations, write_report
from app.rules.acl import check_acl
from app.rules.qos import check_qos
from app.rules.vlan import check_vlan
from app.validate import split_valid_configs, validate_devices

EXCHANGE_DIR = Path("exchange")
OBORUDOVANIE = EXCHANGE_DIR / "oborudovanie.xlsx"
ETALON = EXCHANGE_DIR / "etalon_politik.xlsx"
KONFIGURATSII = EXCHANGE_DIR / "konfiguratsii.xlsx"
KONFIGURATSII_PREVIOUS = EXCHANGE_DIR / "konfiguratsii_previous.xlsx"
REPORT = EXCHANGE_DIR / "nesootvetstviya.xlsx"
CHANGES_REPORT = EXCHANGE_DIR / "izmeneniya_konfiguratsii.xlsx"


def run_check() -> int:
    """Одна проверка целиком: приём файлов от 1С -> разбор -> контроль формата
    -> правила VLAN/ACL/QoS -> серьёзность и рекомендации -> запись отчёта
    -> (если есть снимок прошлой проверки) сравнение конфигураций."""
    try:
        devices = load_oborudovanie(OBORUDOVANIE)
        etalon = load_etalon(ETALON)
        configs = load_konfiguratsii(KONFIGURATSII)
    except ParseError as exc:
        print(f"Ошибка чтения файлов обмена: {exc}", file=sys.stderr)
        return 1

    etalon_valid, etalon_issues = split_valid_configs(etalon)
    configs_valid, configs_issues = split_valid_configs(configs)
    format_issues = validate_devices(devices) + etalon_issues + configs_issues

    if format_issues:
        print(f"Найдено ошибок формата: {len(format_issues)} — проверка правил для этих строк пропущена:")
        for issue in format_issues:
            print(f"  [{issue.device_id or '?'}] {issue.field}: {issue.message}")

    # Дальше идут ТОЛЬКО строки без ошибок формата — строка с, например,
    # VLAN вне диапазона 1-4094 в проверку правил уже не попадает.
    hostnames = {d.device_id: d.hostname for d in devices}

    findings = []
    findings += check_vlan(configs_valid, etalon_valid)
    findings += check_acl(configs_valid, etalon_valid)
    findings += check_qos(configs_valid, etalon_valid)

    recommendations = build_recommendations(findings, hostnames)
    write_report(recommendations, REPORT)
    print(f"Готово: {len(recommendations)} несоответствий записано в {REPORT}")

    if KONFIGURATSII_PREVIOUS.exists():
        try:
            previous = load_konfiguratsii(KONFIGURATSII_PREVIOUS)
        except ParseError as exc:
            print(f"Ошибка чтения снимка прошлой конфигурации: {exc}", file=sys.stderr)
            previous = None
        if previous is not None:
            changes = compare_configs(previous, configs)
            write_changes_report(changes, CHANGES_REPORT)
            print(f"Изменений по сравнению с прошлой проверкой: {len(changes)} -> {CHANGES_REPORT}")
    else:
        print("Снимка прошлой конфигурации ещё нет — сравнение изменений пропущено.")

    KONFIGURATSII_PREVIOUS.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(KONFIGURATSII, KONFIGURATSII_PREVIOUS)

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


def run_diff(old_path: Path, new_path: Path, out_path: Path) -> int:
    """Сравнивает два произвольных файла конфигурации, не связанных со
    снимком, который ведёт `check` автоматически."""
    try:
        old = load_konfiguratsii(old_path)
        new = load_konfiguratsii(new_path)
    except ParseError as exc:
        print(f"Ошибка чтения файлов: {exc}", file=sys.stderr)
        return 1

    changes = compare_configs(old, new)
    write_changes_report(changes, out_path)
    print(f"Найдено изменений: {len(changes)} -> {out_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="netpolicy")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="прочитать файлы из exchange/ и записать отчёт о несоответствиях")
    sub.add_parser("report", help="показать сводку по уже записанному отчёту")

    diff_parser = sub.add_parser("diff", help="сравнить два произвольных файла конфигурации")
    diff_parser.add_argument("old", type=Path)
    diff_parser.add_argument("new", type=Path)
    diff_parser.add_argument("--out", type=Path, default=CHANGES_REPORT)

    args = parser.parse_args(argv)
    if args.command == "check":
        return run_check()
    if args.command == "report":
        return run_report()
    if args.command == "diff":
        return run_diff(args.old, args.new, args.out)
    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
