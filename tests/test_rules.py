from app.parser import DeviceConfig, EtalonPolicy
from app.rules.acl import check_acl
from app.rules.qos import check_qos
from app.rules.vlan import check_vlan


def etalon(device_id="SW-1", vlan_allowed=(10, 20), acl_must_have_deny=True, qos_voice_min_priority=5):
    policy = EtalonPolicy(device_id, list(vlan_allowed), acl_must_have_deny, qos_voice_min_priority)
    return {device_id: policy}


def test_vlan_outside_etalon_is_flagged():
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=99)]
    findings = check_vlan(cfg, etalon())
    assert len(findings) == 1
    assert findings[0].check_type == "VLAN"


def test_vlan_inside_etalon_passes():
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=10)]
    findings = check_vlan(cfg, etalon())
    assert findings == []


def test_acl_permit_any_any_is_flagged():
    acl_lines = ["permit tcp any any eq 443", "permit ip any any"]
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=10, acl_lines=acl_lines)]
    findings = check_acl(cfg, etalon())
    assert any("permit ip any any" in f.description for f in findings)


def test_acl_missing_deny_is_flagged_when_required():
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=10, acl_lines=["permit tcp any any eq 443"])]
    findings = check_acl(cfg, etalon(acl_must_have_deny=True))
    assert any("deny" in f.description for f in findings)


def test_acl_with_deny_passes():
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=10, acl_lines=["permit tcp any any eq 443", "deny ip any any"])]
    findings = check_acl(cfg, etalon(acl_must_have_deny=True))
    assert findings == []


def test_qos_voice_below_minimum_is_flagged():
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=10, qos_class="voice", qos_priority=2)]
    findings = check_qos(cfg, etalon(qos_voice_min_priority=5))
    assert len(findings) == 1
    assert findings[0].check_type == "QoS"


def test_qos_voice_at_minimum_passes():
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=10, qos_class="voice", qos_priority=5)]
    findings = check_qos(cfg, etalon(qos_voice_min_priority=5))
    assert findings == []


def test_qos_non_voice_class_is_ignored():
    cfg = [DeviceConfig("SW-1", "Gi0/1", vlan=10, qos_class="data", qos_priority=0)]
    findings = check_qos(cfg, etalon(qos_voice_min_priority=5))
    assert findings == []
