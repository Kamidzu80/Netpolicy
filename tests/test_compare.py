from pathlib import Path

from openpyxl import load_workbook

from app.compare import compare_configs, write_changes_report
from app.parser import DeviceConfig


def test_interface_added():
    old = []
    new = [DeviceConfig("SW-1", "Gi0/1", vlan=10)]
    changes = compare_configs(old, new)
    assert len(changes) == 1
    assert changes[0].change_type == "интерфейс добавлен"


def test_interface_removed():
    old = [DeviceConfig("SW-1", "Gi0/1", vlan=10)]
    new = []
    changes = compare_configs(old, new)
    assert len(changes) == 1
    assert changes[0].change_type == "интерфейс удалён"


def test_vlan_changed():
    old = [DeviceConfig("SW-1", "Gi0/1", vlan=10)]
    new = [DeviceConfig("SW-1", "Gi0/1", vlan=99)]
    changes = compare_configs(old, new)
    assert len(changes) == 1
    assert changes[0].change_type == "VLAN"
    assert changes[0].old_value == "10"
    assert changes[0].new_value == "99"


def test_acl_changed():
    old = [DeviceConfig("SW-1", "Gi0/1", vlan=10, acl_lines=["permit tcp any any eq 443"])]
    new = [DeviceConfig("SW-1", "Gi0/1", vlan=10, acl_lines=["permit tcp any any eq 443", "deny ip any any"])]
    changes = compare_configs(old, new)
    assert len(changes) == 1
    assert changes[0].change_type == "ACL"


def test_qos_changed():
    old = [DeviceConfig("SW-1", "Gi0/1", vlan=10, qos_class="voice", qos_priority=2)]
    new = [DeviceConfig("SW-1", "Gi0/1", vlan=10, qos_class="voice", qos_priority=5)]
    changes = compare_configs(old, new)
    assert len(changes) == 1
    assert changes[0].change_type == "QoS"


def test_no_changes_when_configs_identical():
    cfg = [
        DeviceConfig(
            "SW-1", "Gi0/1", vlan=10, acl_lines=["deny ip any any"], qos_class="data", qos_priority=1
        )
    ]
    changes = compare_configs(cfg, cfg)
    
    assert changes == []


def test_write_changes_report_creates_readable_xlsx(tmp_path: Path):
    old = [DeviceConfig("SW-1", "Gi0/1", vlan=10)]
    new = [DeviceConfig("SW-1", "Gi0/1", vlan=99)]
    changes = compare_configs(old, new)
    out = tmp_path / "izmeneniya_konfiguratsii.xlsx"

    write_changes_report(changes, out)

    assert out.exists()
    wb = load_workbook(out)
    rows = list(wb.active.iter_rows(values_only=True))
    assert rows[0] == ("device_id", "interface", "change_type", "old_value", "new_value")
    assert rows[1][0] == "SW-1"
