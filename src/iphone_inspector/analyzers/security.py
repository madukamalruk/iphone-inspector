"""Module 4: Configuration profile, MDM, root CA, VPN/DNS, and STIX2 IOC audit."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from pydantic import BaseModel, Field

from iphone_inspector.core.models import (
    ConfigurationProfile,
    Finding,
    RawCrashLog,
    Severity,
    sanitize_plist_for_json,
    worst_severity,
)

MAX_STIX_BYTES = 10 * 1024 * 1024
_STIX_LITERAL_PATTERN = re.compile(r"['\"]([^'\"]{4,256})['\"]")


class StixIndicator(BaseModel):
    """Normalized STIX2 IOC indicator extracted from a user-supplied bundle."""

    id: str
    name: str
    pattern: str
    values: list[str] = Field(default_factory=list)


class IocMatch(BaseModel):
    """Match between a STIX2 indicator literal and device telemetry/logs."""

    indicator_id: str
    indicator_name: str
    matched_value: str
    target: str


class SecurityAssessment(BaseModel):
    """Module 4 summary of configuration profiles, supervision, and IOC checks."""

    overall_severity: Severity
    is_supervised: bool
    profile_count: int
    mdm_count: int
    root_ca_count: int
    vpn_dns_count: int
    ioc_match_count: int
    ioc_matches: list[IocMatch] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)


def normalize_profile_payload(raw: Mapping[str, Any]) -> ConfigurationProfile:
    """Normalize an iOS MobileConfig dictionary into a typed ConfigurationProfile."""
    identifier = str(
        raw.get("PayloadIdentifier") or raw.get("identifier") or "unknown.profile"
    ).strip()
    display_name = str(
        raw.get("PayloadDisplayName") or raw.get("display_name") or identifier
    ).strip()
    organization = str(
        raw.get("PayloadOrganization") or raw.get("organization") or ""
    ).strip()
    description = str(
        raw.get("PayloadDescription") or raw.get("description") or ""
    ).strip()

    payload_types: list[str] = []
    content = raw.get("PayloadContent")
    if isinstance(content, list):
        for item in content:
            if isinstance(item, Mapping):
                p_type = item.get("PayloadType")
                if p_type:
                    payload_types.append(str(p_type).strip())
    raw_types = raw.get("payload_types")
    if isinstance(raw_types, list):
        for item in raw_types:
            if item:
                payload_types.append(str(item).strip())

    lowered_types = [ptype.lower() for ptype in payload_types]
    is_mdm = bool(raw.get("is_mdm")) or any(
        "com.apple.mdm" in pt or pt == "mdm" for pt in lowered_types
    )
    is_managed = bool(raw.get("IsManaged") or raw.get("is_managed") or is_mdm)
    has_root_ca = bool(raw.get("has_root_ca")) or any(
        "security.root" in pt or "security.pkcs" in pt or "certificate" in pt
        for pt in lowered_types
    )
    has_vpn_or_dns = bool(raw.get("has_vpn_or_dns")) or any(
        "vpn" in pt or "dnssettings" in pt or "dnsproxy" in pt or "proxy" in pt
        for pt in lowered_types
    )

    sanitized_raw = sanitize_plist_for_json(raw)
    return ConfigurationProfile(
        identifier=identifier,
        display_name=display_name,
        organization=organization,
        description=description,
        payload_types=payload_types,
        is_mdm=is_mdm,
        is_managed=is_managed,
        has_root_ca=has_root_ca,
        has_vpn_or_dns=has_vpn_or_dns,
        raw_payload=sanitized_raw if isinstance(sanitized_raw, dict) else {},
    )


def parse_stix2_indicators(raw_json: str) -> list[StixIndicator]:
    """Safely parse user-supplied STIX2 bundle/indicator JSON into StixIndicator items."""
    if len(raw_json.encode("utf-8")) > MAX_STIX_BYTES:
        raise ValueError("STIX2 bundle exceeds 10 MB size limit")
    try:
        parsed = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid STIX2 JSON payload: {exc}") from exc

    raw_objects: list[Any]
    if isinstance(parsed, Mapping):
        if isinstance(parsed.get("objects"), list):
            raw_objects = list(parsed["objects"])
        else:
            raw_objects = [parsed]
    elif isinstance(parsed, list):
        raw_objects = list(parsed)
    else:
        raise ValueError("STIX2 payload must be a JSON object or array")

    indicators: list[StixIndicator] = []
    for obj in raw_objects:
        if not isinstance(obj, Mapping):
            continue
        if obj.get("type") != "indicator":
            continue
        pattern = str(obj.get("pattern") or "").strip()
        if not pattern:
            continue
        values = sorted(
            {match.strip().lower() for match in _STIX_LITERAL_PATTERN.findall(pattern)}
        )
        if not values:
            continue
        indicators.append(
            StixIndicator(
                id=str(obj.get("id") or "indicator--unknown"),
                name=str(obj.get("name") or "Unnamed Indicator"),
                pattern=pattern,
                values=values,
            )
        )
    return indicators


def analyze_security(
    profiles: Sequence[ConfigurationProfile],
    *,
    is_supervised: bool = False,
    crash_logs: Sequence[RawCrashLog] = (),
    stix2_json: str | None = None,
) -> SecurityAssessment:
    """Audit configuration profiles, supervision, and optional STIX2 IOC indicators."""
    findings: list[Finding] = []
    mdm_count = 0
    root_ca_count = 0
    vpn_dns_count = 0

    if is_supervised:
        findings.append(
            Finding(
                code="SECURITY_SUPERVISED_FLAG",
                module="M4",
                severity=Severity.HARD_STOP,
                title="Device supervision flag active (IsSupervised=True)",
                detail=(
                    "Remote organizational supervision is enabled on this iPhone. "
                    "Do not purchase unless released from Apple Business/School Manager."
                ),
            )
        )

    for profile in profiles:
        label = profile.display_name or profile.identifier
        if profile.is_mdm or profile.is_managed:
            mdm_count += 1
            findings.append(
                Finding(
                    code="SECURITY_MDM_PROFILE",
                    module="M4",
                    severity=Severity.HARD_STOP,
                    title=f"Active MDM enrollment profile: {label}",
                    detail=(
                        f"Profile '{profile.identifier}' ({profile.organization or 'Unknown Org'}) "
                        "grants remote management/lock/wipe privileges."
                    ),
                    evidence={"identifier": profile.identifier},
                )
            )
        if profile.has_root_ca:
            root_ca_count += 1
            findings.append(
                Finding(
                    code="SECURITY_UNTRUSTED_ROOT_CA",
                    module="M4",
                    severity=Severity.AVOID,
                    title=f"Custom Root CA certificate profile: {label}",
                    detail=(
                        "User/profile-installed Root CA certificates allow TLS traffic "
                        "interception; require full erase and clean restore."
                    ),
                    evidence={"identifier": profile.identifier},
                )
            )
        if profile.has_vpn_or_dns:
            vpn_dns_count += 1
            findings.append(
                Finding(
                    code="SECURITY_VPN_DNS_PROXY",
                    module="M4",
                    severity=Severity.CAUTION,
                    title=f"Custom VPN / DNS proxy profile: {label}",
                    detail=(
                        "A persistent VPN or encrypted DNS profile is installed; remove "
                        "all profiles via full device erase before signing in."
                    ),
                    evidence={"identifier": profile.identifier},
                )
            )

    ioc_matches: list[IocMatch] = []
    if stix2_json is not None and stix2_json.strip():
        indicators = parse_stix2_indicators(stix2_json)
        searchable_targets: list[tuple[str, str]] = []
        for profile in profiles:
            blob = json.dumps(profile.model_dump(), default=str).lower()
            searchable_targets.append((f"profile:{profile.identifier}", blob))
        for log in crash_logs:
            searchable_targets.append((f"crash_log:{log.filename}", log.content.lower()))

        seen_pairs: set[tuple[str, str, str]] = set()
        for indicator in indicators:
            for literal in indicator.values:
                for target_name, corpus in searchable_targets:
                    if literal in corpus:
                        key = (indicator.id, literal, target_name)
                        if key not in seen_pairs:
                            seen_pairs.add(key)
                            ioc_matches.append(
                                IocMatch(
                                    indicator_id=indicator.id,
                                    indicator_name=indicator.name,
                                    matched_value=literal,
                                    target=target_name,
                                )
                            )

        for match in ioc_matches:
            findings.append(
                Finding(
                    code="SECURITY_STIX2_IOC_MATCH",
                    module="M4",
                    severity=Severity.HARD_STOP,
                    title=f"STIX2 IOC match: {match.indicator_name}",
                    detail=(
                        f"Indicator '{match.matched_value}' matched inside {match.target}. "
                        "Treat device as potentially compromised."
                    ),
                    evidence=match.model_dump(),
                )
            )

    if not findings:
        findings.append(
            Finding(
                code="SECURITY_CLEAN",
                module="M4",
                severity=Severity.PASS,
                title="No MDM, Root CA, proxy profiles, or IOC hits detected",
                detail=(
                    "Configuration profile list is empty and IsSupervised is False."
                ),
            )
        )

    return SecurityAssessment(
        overall_severity=worst_severity(f.severity for f in findings),
        is_supervised=is_supervised,
        profile_count=len(profiles),
        mdm_count=mdm_count,
        root_ca_count=root_ca_count,
        vpn_dns_count=vpn_dns_count,
        ioc_match_count=len(ioc_matches),
        ioc_matches=ioc_matches,
        findings=findings,
    )
