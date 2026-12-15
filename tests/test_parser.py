from pathlib import Path

import pytest
from openpyxl import Workbook

from app.parser import ParseError, load_etalon, load_konfiguratsii, load_oborudovanie


def _write_xlsx(path: Path, header: list[str], rows: list[list]) -> None:
    wb = Workbook()
    sheet = wb.active
    sheet.append(header)
    for row in rows:
        sheet.append(row)
    wb.save(path)


def test_load_etalon_in_1c_export_format(tmp_path: Path):
    """Ровно формат, который выгружает обработка 1С (device_id, interface,
    vlan, qos_class, qos_priority, acl_lines) — а не старый агрегированный
    формат по устройству."""
    path = tmp_path / "etalon_politik.xlsx"
    _write_xlsx(
        path,
        ["device_id", "interface", "vlan", "qos_class", "qos_priority", "acl_lines"],
        [["SW-1", "Gi0/1", 10, "voice", 5, "permit tcp any any eq 443 | deny ip any any"]],
    )
    policies = load_etalon(path)
    assert len(policies) == 1
    assert policies[0].vlan == 10
    assert policies[0].acl_lines == ["permit tcp any any eq 443", "deny ip any any"]


def test_load_konfiguratsii_missing_required_column_raises(tmp_path: Path):
    path = tmp_path / "konfiguratsii.xlsx"
    _write_xlsx(
        path,
        ["device_id", "vlan", "qos_class", "qos_priority", "acl_lines"],  # нет interface
        [["SW-1", 10, "voice", 5, "deny ip any any"]],
    )
    with pytest.raises(ParseError, match="interface"):
        load_konfiguratsii(path)


def test_non_numeric_vlan_raises_parse_error_not_crash(tmp_path: Path):
    """Повреждённое значение VLAN не должно ронять программу необработанным
    исключением — должна подниматься понятная ParseError."""
    path = tmp_path / "etalon_politik.xlsx"
    _write_xlsx(
        path,
        ["device_id", "interface", "vlan", "qos_class", "qos_priority", "acl_lines"],
        [["SW-1", "Gi0/1", "abc", "voice", 5, "deny ip any any"]],
    )
    with pytest.raises(ParseError):
        load_etalon(path)


def test_load_oborudovanie_ok(tmp_path: Path):
    path = tmp_path / "oborudovanie.xlsx"
    _write_xlsx(path, ["device_id", "hostname", "ip", "role"], [["SW-1", "sw-1-core", "10.0.1.1", "ядро"]])
    devices = load_oborudovanie(path)
    assert devices[0].device_id == "SW-1"
