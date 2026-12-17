from app.parser import DeviceConfig
from app.validate import split_valid_configs, validate_vlan_range


def test_vlan_0_rejected():
    issue = validate_vlan_range(0, "SW-1", "Gi0/1")
    assert issue is not None


def test_vlan_4095_rejected():
    issue = validate_vlan_range(4095, "SW-1", "Gi0/1")
    assert issue is not None


def test_vlan_1_accepted():
    assert validate_vlan_range(1, "SW-1", "Gi0/1") is None


def test_vlan_4094_accepted():
    assert validate_vlan_range(4094, "SW-1", "Gi0/1") is None


def test_vlan_missing_rejected():
    issue = validate_vlan_range(None, "SW-1", "Gi0/1")
    assert issue is not None
    assert issue.field == "vlan"


def test_split_valid_configs_excludes_row_with_bad_vlan():
    """Регрессия на замечание: сообщение "проверка правил для этих строк
    пропущена" раньше не соответствовало действительности — VLAN 5000
    всё равно попадал дальше, в check_vlan/check_acl/check_qos и в итоге
    в отчёт. Строка с ошибкой формата обязана НЕ попасть в список valid."""
    good = DeviceConfig(
        device_id="SW-1", interface="Gi0/1", vlan=10, acl_lines=["permit ip any any"]
    )
    bad = DeviceConfig(
        device_id="SW-2", interface="Gi0/2", vlan=5000, acl_lines=["permit ip any any"]
    )
    valid, issues = split_valid_configs([good, bad])

    assert valid == [good]
    assert len(issues) == 1
    assert issues[0].device_id == "SW-2"
    assert issues[0].field == "vlan"


def test_split_valid_configs_keeps_all_rows_without_issues():
    good = DeviceConfig(
        device_id="SW-1", interface="Gi0/1", vlan=10, acl_lines=["permit ip any any"]
    )
    valid, issues = split_valid_configs([good])
    assert valid == [good]
    assert issues == []
