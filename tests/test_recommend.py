from pathlib import Path

from openpyxl import load_workbook

from app.recommend import build_recommendations, write_report
from app.rules.vlan import Finding


def test_severity_high_for_permit_any_any():
    findings = [Finding("SW-1", "ACL", "последняя строка ACL — 'permit ip any any'")]
    recs = build_recommendations(findings, {"SW-1": "sw-1"})
    assert recs[0].severity == "высокая"


def test_recommendations_sorted_by_severity_desc():
    findings = [
        Finding("SW-1", "QoS", "приоритет ниже нормы"),
        Finding("SW-1", "ACL", "последняя строка ACL — 'permit ip any any'"),
        Finding("SW-1", "VLAN", "VLAN вне списка"),
    ]
    recs = build_recommendations(findings, {})
    severities = [r.severity for r in recs]
    assert severities == ["высокая", "средняя", "низкая"]


def test_write_report_creates_readable_xlsx(tmp_path: Path):
    findings = [Finding("SW-1", "VLAN", "VLAN вне списка")]
    recs = build_recommendations(findings, {"SW-1": "sw-1"})
    out = tmp_path / "nesootvetstviya.xlsx"

    write_report(recs, out)

    assert out.exists()
    wb = load_workbook(out)
    rows = list(wb.active.iter_rows(values_only=True))
    assert rows[0] == ("device_id", "hostname", "check_type", "severity", "description", "recommendation")
    assert rows[1][0] == "SW-1"
