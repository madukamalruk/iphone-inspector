"""Module 1: Identity, regional variant, SIM-hardware, and supervision scam guard."""

from __future__ import annotations

import re
from dataclasses import dataclass

from iphone_inspector.core.models import (
    DeviceIdentity,
    Finding,
    RegionAssessment,
    Severity,
    worst_severity,
)

CHECK_COVERAGE_URL = "https://checkcoverage.apple.com/"
TRCSL_SMS_NUMBER = "1909"

_A_NUMBER_PATTERN = re.compile(r"\b(A\d{4})\b", re.IGNORECASE)
_MODEL_REGION_PATTERN = re.compile(r"([A-Z]{1,3}/[A-Z])$")

_PRODUCT_FAMILY_MAP: dict[str, str] = {
    "iPhone17,1": "iPhone 16 Pro",
    "iPhone17,2": "iPhone 16 Pro Max",
    "iPhone17,3": "iPhone 16",
    "iPhone17,4": "iPhone 16 Plus",
    "iPhone16,1": "iPhone 15 Pro",
    "iPhone16,2": "iPhone 15 Pro Max",
    "iPhone15,4": "iPhone 15",
    "iPhone15,5": "iPhone 15 Plus",
}


@dataclass(frozen=True, slots=True)
class _ANumberSpec:
    family: str
    region_label: str
    sim_hardware: str
    severity: Severity
    code: str
    title: str
    detail: str


_A_NUMBER_SPECS: dict[str, _ANumberSpec] = {
    # iPhone 16 Pro
    "A3293": _ANumberSpec(
        family="iPhone 16 Pro",
        region_label="Global / AU / SG / EU / UK / KR",
        sim_hardware="1x nano-SIM + dual eSIM",
        severity=Severity.PASS,
        code="A_NUMBER_GLOBAL_PREFERRED",
        title="Global A3293 hardware (nano-SIM + eSIM)",
        detail=(
            "A3293 is the preferred international iPhone 16 Pro variant with factory "
            "nano-SIM slot and full eSIM / FaceTime / Apple Intelligence support."
        ),
    ),
    "A3292": _ANumberSpec(
        family="iPhone 16 Pro",
        region_label="Canada / Japan / UAE / Bahrain / Kuwait / Qatar / SA / MX",
        sim_hardware="1x nano-SIM + dual eSIM",
        severity=Severity.PASS,
        code="A_NUMBER_GLOBAL_SECONDARY",
        title="International A3292 hardware (nano-SIM + eSIM)",
        detail=(
            "A3292 includes factory nano-SIM and eSIM hardware; pair with the region "
            "suffix check below for Japan shutter sound or Middle East FaceTime rules."
        ),
    ),
    "A3294": _ANumberSpec(
        family="iPhone 16 Pro",
        region_label="China Mainland / Hong Kong / Macao",
        sim_hardware="Dual physical nano-SIM (No eSIM)",
        severity=Severity.AVOID,
        code="A_NUMBER_NO_ESIM_CN_HK",
        title="China/HK/Macao A3294 lacks eSIM hardware",
        detail=(
            "A3294 omits eSIM hardware entirely (dual physical nano-SIM only). Hong Kong/Macao "
            "units lack eSIM, and China Mainland CH/A units also disable FaceTime Audio, "
            "Group FaceTime, and FaceTime Links."
        ),
    ),
    "A3083": _ANumberSpec(
        family="iPhone 16 Pro",
        region_label="United States / Puerto Rico",
        sim_hardware="Dual eSIM only (No physical SIM slot)",
        severity=Severity.AVOID,
        code="A_NUMBER_US_ESIM_ONLY",
        title="US A3083 is eSIM-only — high CNC cut-SIM & housing-swap risk",
        detail=(
            "Factory A3083 has no physical SIM tray. If a physical SIM slot is present on an "
            "A3083 / LL/A unit, the frame was CNC-cut or the housing/board was swapped; US units "
            "also carry elevated carrier-lock and financial blacklist risk."
        ),
    ),
    # iPhone 15 Pro
    "A3102": _ANumberSpec(
        family="iPhone 15 Pro",
        region_label="Global / AU / SG / EU / UK / KR",
        sim_hardware="1x nano-SIM + dual eSIM",
        severity=Severity.PASS,
        code="A_NUMBER_GLOBAL_PREFERRED",
        title="Global A3102 hardware (nano-SIM + eSIM)",
        detail=(
            "A3102 is the preferred international iPhone 15 Pro variant with factory "
            "nano-SIM slot and full eSIM support."
        ),
    ),
    "A3101": _ANumberSpec(
        family="iPhone 15 Pro",
        region_label="Canada / Japan / UAE / MX / SA",
        sim_hardware="1x nano-SIM + dual eSIM",
        severity=Severity.PASS,
        code="A_NUMBER_GLOBAL_SECONDARY",
        title="International A3101 hardware (nano-SIM + eSIM)",
        detail=(
            "A3101 includes factory nano-SIM and eSIM hardware; check regional suffix "
            "below for Japan shutter or Middle East FaceTime notes."
        ),
    ),
    "A3104": _ANumberSpec(
        family="iPhone 15 Pro",
        region_label="China Mainland / Hong Kong / Macao",
        sim_hardware="Dual physical nano-SIM (No eSIM)",
        severity=Severity.AVOID,
        code="A_NUMBER_NO_ESIM_CN_HK",
        title="China/HK/Macao A3104 lacks eSIM hardware",
        detail=(
            "A3104 omits eSIM hardware (dual physical nano-SIM only), and CH/A units "
            "restrict FaceTime Audio, Group FaceTime, and FaceTime Links."
        ),
    ),
    "A2848": _ANumberSpec(
        family="iPhone 15 Pro",
        region_label="United States / Puerto Rico",
        sim_hardware="Dual eSIM only (No physical SIM slot)",
        severity=Severity.AVOID,
        code="A_NUMBER_US_ESIM_ONLY",
        title="US A2848 is eSIM-only — high CNC cut-SIM & housing-swap risk",
        detail=(
            "Factory A2848 has no physical SIM tray. Physical SIM trays on A2848 / LL/A "
            "units indicate CNC frame modification or housing/board tampering."
        ),
    ),
}


@dataclass(frozen=True, slots=True)
class _RegionSuffixSpec:
    region_name: str
    severity: Severity
    code: str
    title: str
    detail: str


_PREFERRED_REGION_CODES: dict[str, str] = {
    "X/A": "Australia / New Zealand",
    "ZA/A": "Singapore",
    "B/A": "United Kingdom / Ireland",
    "ZD/A": "Europe (DE/FR/IT/ES/NL/CH)",
    "C/A": "Canada",
}

_MIDDLE_EAST_CODES: dict[str, str] = {
    "AE/A": "United Arab Emirates",
    "AA/A": "United Arab Emirates (AE Variant)",
    "AH/A": "Bahrain / Kuwait",
    "AB/A": "Saudi Arabia / Middle East",
}

_SPECIFIC_REGION_SPECS: dict[str, _RegionSuffixSpec] = {
    "LL/A": _RegionSuffixSpec(
        region_name="United States",
        severity=Severity.AVOID,
        code="REGION_US_LLA_SCAM_RISK",
        title="US LL/A model — eSIM-only / cut-SIM & carrier-lock risk",
        detail=(
            "US LL/A iPhones (14/15/16 Pro) ship eSIM-only. Units sold in Sri Lanka with a "
            "physical SIM slot often have CNC-cut frames or swapped housings, and US carrier "
            "financed devices can re-lock."
        ),
    ),
    "CH/A": _RegionSuffixSpec(
        region_name="China Mainland",
        severity=Severity.AVOID,
        code="REGION_CHINA_CHA_RESTRICTIONS",
        title="China Mainland CH/A — no eSIM & permanent FaceTime restrictions",
        detail=(
            "CH/A units lack eSIM hardware, permanently disable FaceTime Audio, Group FaceTime, "
            "and FaceTime Links in software, and restrict global Apple Intelligence rollout."
        ),
    ),
    "KH/A": _RegionSuffixSpec(
        region_name="South Korea",
        severity=Severity.INFO,
        code="REGION_KOREA_SHUTTER_INFO",
        title="South Korea KH/A — verify camera shutter mute behavior",
        detail=(
            "KH/A devices may enforce camera shutter audio unless switched to Silent Mode "
            "with a non-Korean local SIM inserted; verify live with a Sri Lankan SIM."
        ),
    ),
    "J/A": _RegionSuffixSpec(
        region_name="Japan",
        severity=Severity.INFO,
        code="REGION_JAPAN_SHUTTER_INFO",
        title="Japan J/A — verify camera shutter mute behavior",
        detail=(
            "J/A devices enforce shutter sound inside Japan; confirm the shutter mutes when "
            "a Sri Lankan SIM is active and Silent Mode is enabled."
        ),
    ),
}


def build_check_coverage_url() -> str:
    """Return Apple's official serial/warranty verification URL."""
    return CHECK_COVERAGE_URL


def build_trcsl_sms(imei: str) -> str:
    """Format a TRCSL 1909 verification SMS ('IMEI <15-digit>') or '' if invalid."""
    stripped = imei.strip()
    if not stripped or not re.fullmatch(r"[0-9\-\s]+", stripped):
        return ""
    digits = re.sub(r"[^0-9]", "", stripped)
    if len(digits) != 15:
        return ""
    return f"IMEI {digits}"


def extract_region_code(region_info: str, model_number: str) -> str:
    """Resolve the Apple region suffix (e.g. 'X/A', 'LL/A') from RegionInfo or ModelNumber."""
    cleaned_region = region_info.strip().upper()
    if cleaned_region and "/" in cleaned_region:
        return cleaned_region

    cleaned_model = model_number.strip().upper()
    match = _MODEL_REGION_PATTERN.search(cleaned_model)
    if match:
        return match.group(1)
    return cleaned_region


def normalize_a_number(regulatory_model_number: str, model_number: str = "") -> str:
    """Extract normalized A-number (e.g. 'A3293') from regulatory or model strings."""
    for candidate in (regulatory_model_number, model_number):
        match = _A_NUMBER_PATTERN.search(candidate.strip())
        if match:
            return match.group(1).upper()
    return ""


def _evaluate_zp_region(a_number: str) -> tuple[str, Finding]:
    region_name = "Hong Kong / Macao"
    if a_number in {"A3294", "A3104"}:
        return region_name, Finding(
            code="REGION_ZPA_NO_ESIM",
            module="M1",
            severity=Severity.AVOID,
            title=f"Hong Kong/Macao ZP/A ({a_number}) lacks eSIM hardware",
            detail=(
                f"{a_number} ZP/A ships with dual physical nano-SIM only and no eSIM hardware."
            ),
            evidence={"region_code": "ZP/A", "a_number": a_number},
        )
    if a_number:
        return region_name, Finding(
            code="REGION_ZPA_VERIFY_ESIM",
            module="M1",
            severity=Severity.INFO,
            title=f"ZP/A suffix paired with {a_number} — verify physical Model & SIM config",
            detail=(
                "Confirm Settings -> General -> About A-number matches the USB-C port "
                "engraving and test eSIM availability if needed."
            ),
            evidence={"region_code": "ZP/A", "a_number": a_number},
        )
    return region_name, Finding(
        code="REGION_ZPA_UNKNOWN_ANUMBER",
        module="M1",
        severity=Severity.CAUTION,
        title="ZP/A suffix with unverified A-number — check for HK/Macao no-eSIM hardware",
        detail=(
            "ZP/A units may be dual-SIM A3294/A3104 variants without eSIM. Verify the "
            "regulatory A-number directly inside the USB-C port and Settings -> About."
        ),
        evidence={"region_code": "ZP/A", "a_number": ""},
    )


def evaluate_region_and_identity(identity: DeviceIdentity) -> RegionAssessment:
    """Run Module 1 identity, A-number, regional suffix, and MDM supervision rules."""
    findings: list[Finding] = []

    a_number = normalize_a_number(identity.regulatory_model_number, identity.model_number)
    region_code = extract_region_code(identity.region_info, identity.model_number)
    product_family = (
        identity.marketing_name.strip()
        or _PRODUCT_FAMILY_MAP.get(identity.product_type, "")
        or identity.product_type
        or "Unknown iPhone"
    )

    if identity.is_supervised:
        findings.append(
            Finding(
                code="MDM_SUPERVISED",
                module="M1",
                severity=Severity.HARD_STOP,
                title="Device is Supervised (MDM / Remote Management Active)",
                detail=(
                    "Lockdown reports IsSupervised=True. The device belongs to an organization "
                    "or school and can be remotely locked or wiped after purchase."
                ),
                evidence={"is_supervised": True},
            )
        )

    a_spec = _A_NUMBER_SPECS.get(a_number)
    if a_spec is not None:
        product_family = a_spec.family
        a_number_region = a_spec.region_label
        sim_hardware = a_spec.sim_hardware
        findings.append(
            Finding(
                code=a_spec.code,
                module="M1",
                severity=a_spec.severity,
                title=a_spec.title,
                detail=a_spec.detail,
                evidence={"a_number": a_number, "sim_hardware": sim_hardware},
            )
        )
    elif a_number:
        a_number_region = "Unmapped / Verify Apple Model Table"
        sim_hardware = "Verify Settings -> Cellular -> Add eSIM & SIM tray"
        findings.append(
            Finding(
                code="A_NUMBER_UNMAPPED",
                module="M1",
                severity=Severity.INFO,
                title=f"Regulatory model {a_number} requires manual SIM/region confirmation",
                detail=(
                    f"{a_number} is outside the built-in iPhone 15 Pro / 16 Pro table. Confirm "
                    "physical SIM vs eSIM hardware and regional restrictions before buying."
                ),
                evidence={"a_number": a_number},
            )
        )
    else:
        a_number_region = "Not Reported via Lockdown"
        sim_hardware = "Verify USB-C port engraving & Settings -> Legal & Regulatory"
        findings.append(
            Finding(
                code="A_NUMBER_MISSING",
                module="M1",
                severity=Severity.CAUTION,
                title="Regulatory A-number not reported — verify USB-C port engraving",
                detail=(
                    "Inspect the tiny laser-engraved A-number inside the USB-C port and compare "
                    "with Settings -> General -> About -> Model Number."
                ),
            )
        )

    if region_code == "ZP/A":
        region_name, zp_finding = _evaluate_zp_region(a_number)
        findings.append(zp_finding)
    elif region_code in _SPECIFIC_REGION_SPECS:
        spec = _SPECIFIC_REGION_SPECS[region_code]
        region_name = spec.region_name
        findings.append(
            Finding(
                code=spec.code,
                module="M1",
                severity=spec.severity,
                title=spec.title,
                detail=spec.detail,
                evidence={"region_code": region_code},
            )
        )
    elif region_code in _MIDDLE_EAST_CODES:
        region_name = _MIDDLE_EAST_CODES[region_code]
        findings.append(
            Finding(
                code="REGION_MIDDLE_EAST_FACETIME",
                module="M1",
                severity=Severity.CAUTION,
                title=f"Middle East {region_code} — verify FaceTime activation with SL SIM",
                detail=(
                    "Middle East variants (AE/A, AA/A, AH/A, AB/A) require verifying that "
                    "FaceTime activates cleanly after full erase using a Sri Lankan SIM."
                ),
                evidence={"region_code": region_code},
            )
        )
    elif region_code in _PREFERRED_REGION_CODES:
        region_name = _PREFERRED_REGION_CODES[region_code]
        findings.append(
            Finding(
                code="REGION_PREFERRED",
                module="M1",
                severity=Severity.PASS,
                title=f"Preferred region {region_code} ({region_name})",
                detail=(
                    f"{region_name} ({region_code}) units have no FaceTime or forced shutter "
                    "restrictions and pair cleanly with Sri Lankan carriers."
                ),
                evidence={"region_code": region_code},
            )
        )
    elif region_code:
        region_name = f"Other Region ({region_code})"
        findings.append(
            Finding(
                code="REGION_OTHER_VERIFY",
                module="M1",
                severity=Severity.INFO,
                title=f"Region suffix {region_code} — verify eSIM & FaceTime behavior",
                detail=(
                    f"Confirm regional code {region_code} matches the seller's box/invoice "
                    "and test FaceTime + local SIM activation."
                ),
                evidence={"region_code": region_code},
            )
        )
    else:
        region_name = "Unknown Region"
        findings.append(
            Finding(
                code="REGION_MISSING",
                module="M1",
                severity=Severity.CAUTION,
                title="Region suffix unavailable — check Settings -> General -> About",
                detail="Confirm the model suffix (e.g. X/A, ZA/A, LL/A, CH/A) directly in iOS.",
            )
        )

    lock_hint = identity.carrier_lock_hint.lower()
    if "lock" in lock_hint and "no carrier" not in lock_hint and "unlocked" not in lock_hint:
        findings.append(
            Finding(
                code="CARRIER_LOCK_RISK",
                module="M1",
                severity=Severity.AVOID,
                title="Carrier lock indicator detected",
                detail=(
                    f"Reported carrier status '{identity.carrier_lock_hint}'. Verify Settings -> "
                    "General -> About -> Carrier Lock reads 'No SIM restrictions'."
                ),
                evidence={"carrier_lock_hint": identity.carrier_lock_hint},
            )
        )

    if identity.activation_state and identity.activation_state.lower() != "activated":
        findings.append(
            Finding(
                code="ACTIVATION_STATE_ABNORMAL",
                module="M1",
                severity=Severity.CAUTION,
                title=f"ActivationState is '{identity.activation_state}'",
                detail=(
                    "Expected 'Activated'. Complete setup with your own SIM/Apple ID after "
                    "Erase All Content and Settings to confirm Activation Lock is off."
                ),
                evidence={"activation_state": identity.activation_state},
            )
        )

    prompts = [
        (
            "Verify Settings -> General -> About -> Model Number (tap to reveal A-number) "
            "matches the microscopic laser engraving inside the USB-C port."
        ),
        (
            "Confirm Settings -> General -> About -> Carrier Lock displays 'No SIM restrictions' "
            "and test both physical nano-SIM and eSIM setup."
        ),
        (
            "Cross-check Serial Number on checkcoverage.apple.com and verify IMEI with TRCSL "
            "(SMS 'IMEI <15-digit>' to 1909)."
        ),
    ]

    return RegionAssessment(
        overall_severity=worst_severity(f.severity for f in findings),
        product_family=product_family,
        a_number=a_number,
        a_number_region=a_number_region,
        sim_hardware=sim_hardware,
        region_code=region_code,
        region_name=region_name,
        is_supervised=identity.is_supervised,
        findings=findings,
        check_coverage_url=build_check_coverage_url(),
        trcsl_sms_number=TRCSL_SMS_NUMBER,
        trcsl_sms_text=build_trcsl_sms(identity.imei),
        cross_check_prompts=prompts,
    )
