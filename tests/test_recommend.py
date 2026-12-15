from pathlib import Path

from openpyxl import load_workbook

from app.recommend import build_recommendations, write_report
from app.rules.vlan import Finding


def test_severity_high_for_permit_any_any():
    findings = [Finding("SW-1", "Gi0/1", "ACL", "правило 1 ('permit ip any any') разрешает весь трафик")]
    recs = build_recommendations(findings, {"SW-1": "sw-1"})
    assert recs[0].severity == "высокая"


def test_severity_low_for_dead_rules_after_deny():
    findings = [
        Finding(
            "SW-1",
            "Gi0/1",
            "ACL",
            "правила после 'deny ip any any' никогда не применяются: permit tcp any any",
        )
    ]
    recs = build_recommendations(findings, {})
    assert recs[0].severity == "низкая"


def test_recommendations_sorted_by_severity_desc():
    findings = [
        Finding("SW-1", "Gi0/1", "QoS", "голосовой трафик имеет приоритет 1, требуется не ниже 5"),
        Finding("SW-1", "Gi0/1", "ACL", "правило 1 ('permit ip any any') разрешает весь трафик"),
        Finding("SW-1", "Gi0/1", "VLAN", "настроен VLAN 99, эталон требует 10"),
    ]
    recs = build_recommendations(findings, {})
    severities = [r.severity for r in recs]
    assert severities == ["высокая", "средняя", "низкая"]


def test_write_report_creates_readable_xlsx(tmp_path: Path):
    findings = [Finding("SW-1", "Gi0/1", "VLAN", "настроен VLAN 99, эталон требует 10")]
    recs = build_recommendations(findings, {"SW-1": "sw-1"})
    out = tmp_path / "nesootvetstviya.xlsx"

    write_report(recs, out)

    assert out.exists()
    wb = load_workbook(out)
    rows = list(wb.active.iter_rows(values_only=True))
    assert rows[0] == (
        "device_id",
        "hostname",
        "interface",
        "check_type",
        "severity",
        "description",
        "recommendation",
    )
    assert rows[1][0] == "SW-1"
    assert rows[1][2] == "Gi0/1"
