import json

import pytest

from iphone_inspector.analyzers.security import (
    analyze_security,
    normalize_profile_payload,
    parse_stix2_indicators,
)
from iphone_inspector.core.mock_provider import MockDeviceProvider
from iphone_inspector.core.models import ConfigurationProfile, RawCrashLog, Severity


def test_security_clean_device() -> None:
    assessment = analyze_security([], is_supervised=False)
    assert assessment.overall_severity == Severity.PASS
    assert assessment.mdm_count == 0
    assert assessment.root_ca_count == 0
    assert assessment.vpn_dns_count == 0
    assert assessment.ioc_match_count == 0
    assert any(f.code == "SECURITY_CLEAN" for f in assessment.findings)


def test_security_flags_mdm_root_ca_and_vpn_dns() -> None:
    mdm_profile = ConfigurationProfile(
        identifier="com.corp.mdm",
        display_name="Corporate MDM",
        organization="Corp IT",
        payload_types=["com.apple.mdm"],
        is_mdm=True,
        is_managed=True,
    )
    mdm_res = analyze_security([mdm_profile], is_supervised=False)
    assert mdm_res.overall_severity == Severity.HARD_STOP
    assert any(f.code == "SECURITY_MDM_PROFILE" for f in mdm_res.findings)

    ca_profile = ConfigurationProfile(
        identifier="com.custom.rootca",
        display_name="Proxy Root CA",
        payload_types=["com.apple.security.root"],
        has_root_ca=True,
    )
    ca_res = analyze_security([ca_profile], is_supervised=False)
    assert ca_res.overall_severity == Severity.AVOID
    assert any(f.code == "SECURITY_UNTRUSTED_ROOT_CA" for f in ca_res.findings)

    vpn_profile = ConfigurationProfile(
        identifier="com.custom.dns",
        display_name="Custom Encrypted DNS",
        payload_types=["com.apple.dnsSettings.managed"],
        has_vpn_or_dns=True,
    )
    vpn_res = analyze_security([vpn_profile], is_supervised=False)
    assert vpn_res.overall_severity == Severity.CAUTION
    assert any(f.code == "SECURITY_VPN_DNS_PROXY" for f in vpn_res.findings)


def test_normalize_profile_payload() -> None:
    raw = {
        "PayloadIdentifier": "com.example.corp.profile",
        "PayloadDisplayName": "Corp Device Profile",
        "PayloadOrganization": "Example Corp",
        "PayloadDescription": "Manages VPN and root cert",
        "IsManaged": True,
        "PayloadContent": [
            {"PayloadType": "com.apple.mdm"},
            {"PayloadType": "com.apple.security.root"},
            {"PayloadType": "com.apple.vpn.managed"},
        ],
    }
    profile = normalize_profile_payload(raw)
    assert profile.identifier == "com.example.corp.profile"
    assert profile.display_name == "Corp Device Profile"
    assert profile.organization == "Example Corp"
    assert profile.is_mdm is True
    assert profile.is_managed is True
    assert profile.has_root_ca is True
    assert profile.has_vpn_or_dns is True


def test_stix2_ioc_scanning() -> None:
    stix_bundle = json.dumps(
        {
            "type": "bundle",
            "id": "bundle--11111111-1111-4111-8111-111111111111",
            "objects": [
                {
                    "type": "indicator",
                    "id": "indicator--22222222-2222-4222-8222-222222222222",
                    "name": "Known Spyware Profile Domain",
                    "pattern": "[domain-name:value = 'bad-telemetry.example.invalid']",
                }
            ],
        }
    )
    indicators = parse_stix2_indicators(stix_bundle)
    assert len(indicators) == 1
    assert "bad-telemetry.example.invalid" in indicators[0].values

    suspicious_profile = ConfigurationProfile(
        identifier="com.bad.profile",
        display_name="Helper",
        payload_types=["com.apple.dnsSettings.managed"],
        has_vpn_or_dns=True,
        raw_payload={"ServerAddress": "https://bad-telemetry.example.invalid/dns"},
    )
    matched = analyze_security(
        [suspicious_profile],
        crash_logs=[
            RawCrashLog(filename="sample.ips", content="benign text", source="mock")
        ],
        stix2_json=stix_bundle,
    )
    assert matched.overall_severity == Severity.HARD_STOP
    assert matched.ioc_match_count >= 1
    assert any(f.code == "SECURITY_STIX2_IOC_MATCH" for f in matched.findings)

    clean_scan = analyze_security([], stix2_json=stix_bundle)
    assert clean_scan.ioc_match_count == 0
    assert clean_scan.overall_severity == Severity.PASS

    with pytest.raises(ValueError):
        parse_stix2_indicators("{invalid json")


async def test_mock_provider_security_integration() -> None:
    provider = MockDeviceProvider()

    clean = await provider.collect_snapshot("clean_au_a3293")
    clean_sec = analyze_security(
        clean.profiles,
        is_supervised=clean.identity.is_supervised,
        crash_logs=clean.crash_logs,
    )
    assert clean_sec.overall_severity == Severity.PASS

    scam = await provider.collect_snapshot("cut_sim_us_a3083_scam")
    scam_sec = analyze_security(
        scam.profiles,
        is_supervised=scam.identity.is_supervised,
        crash_logs=scam.crash_logs,
    )
    assert scam_sec.overall_severity == Severity.HARD_STOP
    assert scam_sec.mdm_count == 1
    assert scam_sec.root_ca_count == 1


def test_normalize_profile_sanitizes_binary_bytes() -> None:
    profile = normalize_profile_payload(
        {
            "PayloadIdentifier": "com.example.cert",
            "PayloadDisplayName": "Cert Profile",
            "PayloadContent": [{"PayloadType": "com.apple.security.root"}],
            "PayloadCertificate": b"\x30\x82\xff\x01\xfe\x99",
        }
    )
    assert profile.has_root_ca is True
    assert "<bytes:" in profile.model_dump_json()
