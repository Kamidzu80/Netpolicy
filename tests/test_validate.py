from app.validate import validate_vlan_range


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
