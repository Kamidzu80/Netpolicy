from app.parser import DeviceConfig, EtalonPolicy
from app.rules.acl import check_acl
from app.rules.qos import check_qos
from app.rules.vlan import check_vlan


def etalon(
    device_id="SW-1",
    interface="Gi0/1",
    vlan=10,
    acl_lines=("permit tcp any any eq 443", "deny ip any any"),
    qos_class="voice",
    qos_priority=5,
):
    return [EtalonPolicy(device_id, interface, vlan, list(acl_lines), qos_class, qos_priority)]


def test_vlan_outside_etalon_is_flagged():
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=99)]
    findings = check_vlan(cfg, etalon())
    assert len(findings) == 1
    assert findings[0].check_type == "VLAN"
    assert findings[0].interface == "Gi0/1"


def test_vlan_matching_etalon_passes():
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=10)]
    findings = check_vlan(cfg, etalon())
    assert findings == []


def test_vlan_no_etalon_record_is_flagged():
    cfg = [DeviceConfig("SW-1", "Gi0/2", vlan=10)]
    findings = check_vlan(cfg, etalon())
    assert len(findings) == 1


def test_acl_permit_any_any_is_flagged():
    acl_lines = ["permit tcp any any eq 443", "permit ip any any", "deny ip any any"]
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=10, acl_lines=acl_lines)]
    findings = check_acl(cfg, etalon())
    assert any("разрешает весь трафик" in f.description for f in findings)


def test_acl_permit_any_any_log_variant_is_flagged():
    acl_lines = ["permit tcp any any eq 443", "permit ip any any log", "deny ip any any"]
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=10, acl_lines=acl_lines)]
    findings = check_acl(cfg, etalon())
    assert any("разрешает весь трафик" in f.description for f in findings)


def test_acl_rule_after_deny_all_is_flagged_as_dead():
    acl_lines = ["deny ip any any", "permit tcp any any eq 443"]
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=10, acl_lines=acl_lines)]
    findings = check_acl(cfg, etalon())
    assert any("никогда не применяются" in f.description for f in findings)


def test_acl_missing_deny_is_flagged_when_etalon_requires_it():
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=10, acl_lines=["permit tcp any any eq 443"])]
    findings = check_acl(cfg, etalon())
    assert any("deny" in f.description for f in findings)


def test_acl_matching_etalon_passes():
    acl_lines = ["permit tcp any any eq 443", "deny ip any any"]
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=10, acl_lines=acl_lines)]
    findings = check_acl(cfg, etalon())
    assert findings == []


def test_qos_voice_below_minimum_is_flagged():
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=10, qos_class="voice", qos_priority=2)]
    findings = check_qos(cfg, etalon(qos_priority=5))
    assert len(findings) == 1
    assert findings[0].check_type == "QoS"


def test_qos_voice_without_priority_is_flagged():
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=10, qos_class="voice", qos_priority=None)]
    findings = check_qos(cfg, etalon(qos_priority=5))
    assert len(findings) == 1
    assert "не имеет приоритета" in findings[0].description


def test_qos_voice_at_minimum_passes():
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=10, qos_class="voice", qos_priority=5)]
    findings = check_qos(cfg, etalon(qos_priority=5))
    assert findings == []


def test_qos_non_voice_class_is_ignored():
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=10, qos_class="data", qos_priority=0)]
    findings = check_qos(cfg, etalon(qos_priority=5))
    assert findings == []
