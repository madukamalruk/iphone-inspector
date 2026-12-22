"""Module 1: Identity, regional variant, SIM-hardware, and supervision scam guard."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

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
_BARE_REGION_PATTERN = re.compile(r"^[A-Z]{1,3}$")

_PRODUCT_FAMILY_MAP: dict[str, str] = {
    # iPhone 16 family
    "iPhone17,1": "iPhone 16 Pro",
    "iPhone17,2": "iPhone 16 Pro Max",
    "iPhone17,3": "iPhone 16",
    "iPhone17,4": "iPhone 16 Plus",
    "iPhone17,5": "iPhone 16e",
    # iPhone 15 family
    "iPhone16,1": "iPhone 15 Pro",
    "iPhone16,2": "iPhone 15 Pro Max",
    "iPhone15,4": "iPhone 15",
    "iPhone15,5": "iPhone 15 Plus",
    # iPhone 14 family
    "iPhone15,2": "iPhone 14 Pro",
    "iPhone15,3": "iPhone 14 Pro Max",
    "iPhone14,7": "iPhone 14",
    "iPhone14,8": "iPhone 14 Plus",
    # iPhone 13 family
    "iPhone14,2": "iPhone 13 Pro",
    "iPhone14,3": "iPhone 13 Pro Max",
    "iPhone14,4": "iPhone 13 mini",
    "iPhone14,5": "iPhone 13",
    # iPhone 12 family
    "iPhone13,1": "iPhone 12 mini",
    "iPhone13,2": "iPhone 12",
    "iPhone13,3": "iPhone 12 Pro",
    "iPhone13,4": "iPhone 12 Pro Max",
}

_MODEL_PREFIX_SPECS: dict[str, tuple[str, Severity | None, str, str]] = {
    "M": (
        "Brand New Retail Unit",
        None,
        "MODEL_PREFIX_RETAIL",
        "Standard new retail iPhone sold by Apple or authorized resellers.",
    ),
    "F": (
        "Apple Certified Refurbished Unit",
        Severity.INFO,
        "MODEL_PREFIX_REFURBISHED",
        "Model number starts with 'F' (Apple Certified Refurbished unit).",
    ),
    "N": (
        "Apple Replacement Unit",
        Severity.INFO,
        "MODEL_PREFIX_REPLACEMENT",
        "Model number starts with 'N' (official AppleCare / service replacement unit).",
    ),
    "P": (
        "Personalized / Engraved Unit",
        Severity.INFO,
        "MODEL_PREFIX_PERSONALIZED",
        "Model number starts with 'P' (factory-personalized/engraved Apple retail unit).",
    ),
    "3": (
        "Retail Store Demo Unit",
        Severity.AVOID,
        "MODEL_PREFIX_DEMO_UNIT",
        "Model starts with '3' (store display demo unit — OLED burn-in & retail restrictions).",
    ),
}

_RAW_COLOR_BY_PRODUCT: dict[str, dict[str, str]] = {
    "iPhone17,1": {
        "1": "Black Titanium",
        "2": "White Titanium",
        "3": "Natural Titanium",
        "4": "Desert Titanium",
        "#1d1d1f": "Black Titanium",
        "#f2f1ed": "White Titanium",
        "#c2bcb2": "Natural Titanium",
        "#bfa48f": "Desert Titanium",
    },
    "iPhone17,2": {
        "1": "Black Titanium",
        "2": "White Titanium",
        "3": "Natural Titanium",
        "4": "Desert Titanium",
        "#1d1d1f": "Black Titanium",
        "#f2f1ed": "White Titanium",
        "#c2bcb2": "Natural Titanium",
        "#bfa48f": "Desert Titanium",
    },
    "iPhone17,3": {
        "1": "Black",
        "2": "White",
        "3": "Pink",
        "4": "Teal",
        "5": "Ultramarine",
    },
    "iPhone17,4": {
        "1": "Black",
        "2": "White",
        "3": "Pink",
        "4": "Teal",
        "5": "Ultramarine",
    },
    "iPhone16,1": {
        "1": "Black Titanium",
        "2": "White Titanium",
        "3": "Blue Titanium",
        "4": "Natural Titanium",
    },
    "iPhone16,2": {
        "1": "Black Titanium",
        "2": "White Titanium",
        "3": "Blue Titanium",
        "4": "Natural Titanium",
    },
    "iPhone14,5": {
        "1": "Midnight",
        "2": "Starlight",
        "3": "(PRODUCT)RED",
        "4": "Blue",
        "5": "Pink",
        "6": "Green",
    },
}

_GENERIC_COLOR_CODES: dict[str, str] = {
    "1": "Black / Space Black",
    "2": "White / Silver",
    "3": "Gold / Natural",
    "4": "Blue / Midnight / Desert",
    "5": "Green / Ultramarine",
    "6": "Purple / Red",
    "#1d1d1f": "Black / Space Black",
    "#000000": "Black",
    "#ffffff": "White",
    "#f5f5f7": "Silver / White",
    "#f2f1ed": "White Titanium",
    "#c2bcb2": "Natural Titanium",
    "#bfa48f": "Desert Titanium",
    "#3b3b3d": "Graphite / Space Gray",
    "#2f3742": "Blue Titanium / Pacific Blue",
    "black": "Black",
    "white": "White",
    "silver": "Silver",
    "gold": "Gold",
    "graphite": "Graphite",
    "midnight": "Midnight",
    "starlight": "Starlight",
    "blue": "Blue",
    "pink": "Pink",
    "green": "Green",
    "purple": "Purple",
    "red": "(PRODUCT)RED",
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
    # iPhone 16 Pro Max
    "A3296": _ANumberSpec(
        family="iPhone 16 Pro Max",
        region_label="Global / AU / SG / EU / UK / KR",
        sim_hardware="1x nano-SIM + dual eSIM",
        severity=Severity.PASS,
        code="A_NUMBER_GLOBAL_PREFERRED",
        title="Global A3296 hardware (nano-SIM + eSIM)",
        detail=(
            "A3296 is the preferred international iPhone 16 Pro Max variant with "
            "nano-SIM + eSIM."
        ),
    ),
    "A3295": _ANumberSpec(
        family="iPhone 16 Pro Max",
        region_label="Canada / Japan / UAE / Bahrain / Kuwait / Qatar / SA / MX",
        sim_hardware="1x nano-SIM + dual eSIM",
        severity=Severity.PASS,
        code="A_NUMBER_GLOBAL_SECONDARY",
        title="International A3295 hardware (nano-SIM + eSIM)",
        detail=(
            "A3295 includes factory nano-SIM and eSIM hardware; check regional "
            "suffix notes below."
        ),
    ),
    "A3297": _ANumberSpec(
        family="iPhone 16 Pro Max",
        region_label="China Mainland / Hong Kong / Macao",
        sim_hardware="Dual physical nano-SIM (No eSIM)",
        severity=Severity.AVOID,
        code="A_NUMBER_NO_ESIM_CN_HK",
        title="China/HK/Macao A3297 lacks eSIM hardware",
        detail="A3297 omits eSIM hardware entirely (dual physical nano-SIM only).",
    ),
    "A3084": _ANumberSpec(
        family="iPhone 16 Pro Max",
        region_label="United States / Puerto Rico",
        sim_hardware="Dual eSIM only (No physical SIM slot)",
        severity=Severity.AVOID,
        code="A_NUMBER_US_ESIM_ONLY",
        title="US A3084 is eSIM-only — high CNC cut-SIM & housing-swap risk",
        detail=(
            "Factory A3084 has no physical SIM tray; physical SIM trays indicate "
            "frame cutting or swap."
        ),
    ),
    # iPhone 15 Pro Max
    "A3106": _ANumberSpec(
        family="iPhone 15 Pro Max",
        region_label="Global / AU / SG / EU / UK / KR",
        sim_hardware="1x nano-SIM + dual eSIM",
        severity=Severity.PASS,
        code="A_NUMBER_GLOBAL_PREFERRED",
        title="Global A3106 hardware (nano-SIM + eSIM)",
        detail=(
            "A3106 is the preferred international iPhone 15 Pro Max variant with "
            "nano-SIM + eSIM."
        ),
    ),
    "A3105": _ANumberSpec(
        family="iPhone 15 Pro Max",
        region_label="Canada / Japan / UAE / MX / SA",
        sim_hardware="1x nano-SIM + dual eSIM",
        severity=Severity.PASS,
        code="A_NUMBER_GLOBAL_SECONDARY",
        title="International A3105 hardware (nano-SIM + eSIM)",
        detail=(
            "A3105 includes factory nano-SIM and eSIM hardware; check regional "
            "suffix notes below."
        ),
    ),
    "A3108": _ANumberSpec(
        family="iPhone 15 Pro Max",
        region_label="China Mainland / Hong Kong / Macao",
        sim_hardware="Dual physical nano-SIM (No eSIM)",
        severity=Severity.AVOID,
        code="A_NUMBER_NO_ESIM_CN_HK",
        title="China/HK/Macao A3108 lacks eSIM hardware",
        detail="A3108 omits eSIM hardware entirely (dual physical nano-SIM only).",
    ),
    "A2849": _ANumberSpec(
        family="iPhone 15 Pro Max",
        region_label="United States / Puerto Rico",
        sim_hardware="Dual eSIM only (No physical SIM slot)",
        severity=Severity.AVOID,
        code="A_NUMBER_US_ESIM_ONLY",
        title="US A2849 is eSIM-only — high CNC cut-SIM & housing-swap risk",
        detail=(
            "Factory A2849 has no physical SIM tray; physical SIM trays indicate "
            "frame cutting or swap."
        ),
    ),
    # iPhone 16
    "A3287": _ANumberSpec(
        family="iPhone 16",
        region_label="Global / AU / SG / EU / UK / KR",
        sim_hardware="1x nano-SIM + dual eSIM",
        severity=Severity.PASS,
        code="A_NUMBER_GLOBAL_PREFERRED",
        title="Global A3287 hardware (nano-SIM + eSIM)",
        detail="A3287 is the international iPhone 16 variant with factory nano-SIM + eSIM.",
    ),
    # iPhone 14 Pro / Pro Max
    "A2890": _ANumberSpec(
        family="iPhone 14 Pro",
        region_label="Global / AU / SG / EU / UK / KR",
        sim_hardware="1x nano-SIM + dual eSIM",
        severity=Severity.PASS,
        code="A_NUMBER_GLOBAL_PREFERRED",
        title="Global A2890 hardware (nano-SIM + eSIM)",
        detail="A2890 is the international iPhone 14 Pro variant with factory nano-SIM + eSIM.",
    ),
    "A2892": _ANumberSpec(
        family="iPhone 14 Pro",
        region_label="China Mainland / Hong Kong / Macao",
        sim_hardware="Dual physical nano-SIM (No eSIM)",
        severity=Severity.AVOID,
        code="A_NUMBER_NO_ESIM_CN_HK",
        title="China/HK/Macao A2892 lacks eSIM hardware",
        detail="A2892 omits eSIM hardware entirely (dual physical nano-SIM only).",
    ),
    "A2650": _ANumberSpec(
        family="iPhone 14 Pro",
        region_label="United States / Puerto Rico",
        sim_hardware="Dual eSIM only (No physical SIM slot)",
        severity=Severity.AVOID,
        code="A_NUMBER_US_ESIM_ONLY",
        title="US A2650 is eSIM-only — high CNC cut-SIM & housing-swap risk",
        detail=(
            "Factory A2650 has no physical SIM tray; physical SIM trays indicate "
            "frame cutting or swap."
        ),
    ),
    "A2894": _ANumberSpec(
        family="iPhone 14 Pro Max",
        region_label="Global / AU / SG / EU / UK / KR",
        sim_hardware="1x nano-SIM + dual eSIM",
        severity=Severity.PASS,
        code="A_NUMBER_GLOBAL_PREFERRED",
        title="Global A2894 hardware (nano-SIM + eSIM)",
        detail="A2894 is the international iPhone 14 Pro Max variant with factory nano-SIM + eSIM.",
    ),
    # iPhone 13 / 13 Pro
    "A2633": _ANumberSpec(
        family="iPhone 13",
        region_label="Global / AU / SG / EU / UK / KR",
        sim_hardware="1x nano-SIM + dual eSIM",
        severity=Severity.PASS,
        code="A_NUMBER_GLOBAL_PREFERRED",
        title="Global A2633 hardware (nano-SIM + eSIM)",
        detail="A2633 is the international iPhone 13 variant with factory nano-SIM + eSIM.",
    ),
    "A2631": _ANumberSpec(
        family="iPhone 13",
        region_label="Canada / Japan / Mexico / Saudi Arabia",
        sim_hardware="1x nano-SIM + dual eSIM",
        severity=Severity.PASS,
        code="A_NUMBER_GLOBAL_SECONDARY",
        title="International A2631 hardware (nano-SIM + eSIM)",
        detail=(
            "A2631 includes factory nano-SIM and eSIM hardware; check regional "
            "suffix notes below."
        ),
    ),
    "A2634": _ANumberSpec(
        family="iPhone 13",
        region_label="China Mainland / Hong Kong / Macao",
        sim_hardware="Dual physical nano-SIM (No eSIM)",
        severity=Severity.AVOID,
        code="A_NUMBER_NO_ESIM_CN_HK",
        title="China/HK/Macao A2634 lacks eSIM hardware",
        detail="A2634 omits eSIM hardware entirely (dual physical nano-SIM only).",
    ),
    "A2482": _ANumberSpec(
        family="iPhone 13",
        region_label="United States / Puerto Rico",
        sim_hardware="1x nano-SIM + dual eSIM (Legacy US SIM)",
        severity=Severity.INFO,
        code="A_NUMBER_US_LEGACY_SIM",
        title="US iPhone 13 (A2482) includes factory nano-SIM + eSIM",
        detail=(
            "US iPhone 13 shipped with a physical nano-SIM tray; verify Carrier Lock "
            "reads 'No SIM restrictions'."
        ),
    ),
    "A2638": _ANumberSpec(
        family="iPhone 13 Pro",
        region_label="Global / AU / SG / EU / UK / KR",
        sim_hardware="1x nano-SIM + dual eSIM",
        severity=Severity.PASS,
        code="A_NUMBER_GLOBAL_PREFERRED",
        title="Global A2638 hardware (nano-SIM + eSIM)",
        detail="A2638 is the international iPhone 13 Pro variant with factory nano-SIM + eSIM.",
    ),
    "A2483": _ANumberSpec(
        family="iPhone 13 Pro",
        region_label="United States / Puerto Rico",
        sim_hardware="1x nano-SIM + dual eSIM (Legacy US SIM)",
        severity=Severity.INFO,
        code="A_NUMBER_US_LEGACY_SIM",
        title="US iPhone 13 Pro (A2483) includes factory nano-SIM + eSIM",
        detail=(
            "US iPhone 13 Pro shipped with a physical nano-SIM tray; verify Carrier Lock "
            "reads 'No SIM restrictions'."
        ),
    ),
}

_STANDARD_STORAGE_TIERS_GB: tuple[int, ...] = (64, 128, 256, 512, 1024)

# Unambiguous (ProductType, tier) -> A-number lookup.
# ZP/A and ZA/A are intentionally omitted so HK dual-SIM A3294/A3104 never auto-pass as SG.
_INFER_BY_PRODUCT: dict[str, dict[str, str]] = {
    "iPhone17,1": {"global": "A3293", "secondary": "A3292", "cn": "A3294", "us": "A3083"},
    "iPhone17,2": {"global": "A3296", "secondary": "A3295", "cn": "A3297", "us": "A3084"},
    "iPhone17,3": {"global": "A3287"},
    "iPhone16,1": {"global": "A3102", "secondary": "A3101", "cn": "A3104", "us": "A2848"},
    "iPhone16,2": {"global": "A3106", "secondary": "A3105", "cn": "A3108", "us": "A2849"},
    "iPhone15,2": {"global": "A2890", "cn": "A2892", "us": "A2650"},
    "iPhone15,3": {"global": "A2894"},
    "iPhone14,5": {"global": "A2633", "secondary": "A2631", "cn": "A2634", "us": "A2482"},
    "iPhone14,2": {"global": "A2638", "us": "A2483"},
}

_GLOBAL_TIER_REGIONS: frozenset[str] = frozenset(
    {
        "X/A",
        "B/A",
        "ZD/A",
        "DN/A",
        "D/A",
        "F/A",
        "QL/A",
        "QN/A",
        "FD/A",
        "MY/A",
        "TH/A",
        "VN/A",
        "TA/A",
        "HN/A",
        "PP/A",
        "ID/A",
        "KH/A",
        "PM/A",
        "RO/A",
        "SE/A",
        "T/A",
        "Y/A",
        "IP/A",
        "GR/A",
        "TU/A",
        "RU/A",
        "RM/A",
    }
)
_SECONDARY_TIER_REGIONS: frozenset[str] = frozenset(
    {"C/A", "VC/A", "J/A", "E/A", "BZ/A", "LZ/A", "AE/A", "AA/A", "AH/A", "AB/A"}
)


def infer_a_number(product_type: str, region_code: str) -> str:
    """Infer regulatory A-number when (ProductType, RegionInfo) is unambiguous."""
    cleaned_region = region_code.strip().upper()
    if not cleaned_region or cleaned_region in {"ZP/A", "ZA/A"}:
        return ""
    mapping = _INFER_BY_PRODUCT.get(product_type.strip())
    if not mapping:
        return ""
    if cleaned_region == "LL/A":
        return mapping.get("us", "")
    if cleaned_region == "CH/A":
        return mapping.get("cn", "")
    if cleaned_region in _GLOBAL_TIER_REGIONS:
        return mapping.get("global", "")
    if cleaned_region in _SECONDARY_TIER_REGIONS:
        return mapping.get("secondary", "")
    return ""


def compute_storage_tier(
    total_disk_capacity_bytes: int | None,
) -> tuple[int | None, Finding | None]:
    """Normalize disk capacity bytes into Apple storage tiers and flag unusual NAND sizes."""
    if total_disk_capacity_bytes is None or total_disk_capacity_bytes <= 0:
        return None, None
    gb_decimal = total_disk_capacity_bytes / 1_000_000_000
    gb_binary = total_disk_capacity_bytes / (1024**3)
    nearest_dec = min(_STANDARD_STORAGE_TIERS_GB, key=lambda t: abs(t - gb_decimal))
    nearest_bin = min(_STANDARD_STORAGE_TIERS_GB, key=lambda t: abs(t - gb_binary))
    err_dec = abs(nearest_dec - gb_decimal) / nearest_dec
    err_bin = abs(nearest_bin - gb_binary) / nearest_bin
    best_tier, best_err = (
        (nearest_dec, err_dec) if err_dec <= err_bin else (nearest_bin, err_bin)
    )
    if best_err > 0.15:
        return round(gb_decimal), Finding(
            code="STORAGE_CAPACITY_UNUSUAL",
            module="M1",
            severity=Severity.CAUTION,
            title=f"Non-standard storage capacity ({gb_decimal:.1f} GB reported)",
            detail=(
                "Reported storage does not match standard Apple tiers (64/128/256/512/1024 GB). "
                "Verify Settings -> About capacity and check for NAND storage swap."
            ),
            evidence={"total_disk_capacity_bytes": total_disk_capacity_bytes},
        )
    return best_tier, None


@dataclass(frozen=True, slots=True)
class _RegionSuffixSpec:
    region_name: str
    severity: Severity
    code: str
    title: str
    detail: str


_PREFERRED_REGION_CODES: dict[str, str] = {
    "X/A": "Australia / New Zealand",
    "B/A": "United Kingdom / Ireland",
    "ZD/A": "Europe (DE/FR/IT/ES/NL/CH)",
    "DN/A": "Austria / Germany / Netherlands",
    "D/A": "Germany",
    "F/A": "France / Luxembourg",
    "QL/A": "Italy / Spain / Portugal",
    "QN/A": "Nordics (Denmark / Norway / Sweden / Iceland)",
    "FD/A": "Austria / Liechtenstein / Switzerland",
    "C/A": "Canada",
    "VC/A": "Canada",
    "MY/A": "Malaysia",
    "TH/A": "Thailand",
    "VN/A": "Vietnam",
    "TA/A": "Taiwan",
    "HN/A": "India",
    "PP/A": "Philippines",
    "ID/A": "Indonesia",
}

_ACCEPTABLE_REGION_CODES: dict[str, str] = {
    "KH/A": "South Korea",
    "J/A": "Japan",
    "E/A": "Mexico",
    "BZ/A": "Brazil",
    "LZ/A": "Chile / Latin America",
    "PM/A": "Poland",
    "RO/A": "Romania",
    "SE/A": "Serbia",
    "T/A": "Italy",
    "Y/A": "Spain",
    "IP/A": "Italy / Portugal",
    "GR/A": "Greece",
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
    "RU/A": _RegionSuffixSpec(
        region_name="Russia",
        severity=Severity.AVOID,
        code="REGION_RUSSIA_RESTRICTED",
        title="Russia RU/A — grey-market sanctions & Apple service restrictions",
        detail=(
            "RU/A devices face Apple warranty/service exclusions, carrier/5G limits, and "
            "non-standard parallel import channels."
        ),
    ),
    "RM/A": _RegionSuffixSpec(
        region_name="Russia / CIS",
        severity=Severity.AVOID,
        code="REGION_RUSSIA_RESTRICTED",
        title="Russia / CIS RM/A — restricted Apple services & warranty channel",
        detail=(
            "RM/A devices share Russian/CIS service restrictions and should be avoided when "
            "clean global retail stock is available."
        ),
    ),
    "TU/A": _RegionSuffixSpec(
        region_name="Turkey",
        severity=Severity.CAUTION,
        code="REGION_TURKEY_VERIFY",
        title="Turkey TU/A — verify IMEI export/tax & carrier lock status",
        detail=(
            "TU/A retail stock uses standard hardware but requires confirming clean "
            "carrier unlock and zero domestic IMEI registration disputes."
        ),
    ),
    "KH/A": _RegionSuffixSpec(
        region_name="South Korea",
        severity=Severity.INFO,
        code="REGION_KOREA_SHUTTER_INFO",
        title="South Korea KH/A — verify camera shutter mute behavior",
        detail=(
            "KH/A devices mute camera shutter automatically when switched to Silent Mode "
            "with a Sri Lankan SIM inserted; verify live before buying."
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
    if cleaned_region:
        if "/" in cleaned_region:
            return cleaned_region
        if _BARE_REGION_PATTERN.fullmatch(cleaned_region):
            return f"{cleaned_region}/A"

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


def decode_model_prefix(model_number: str) -> tuple[str, str, Finding | None]:
    """Decode Apple model number prefix (M/F/N/P/3) and return optional finding."""
    cleaned = model_number.strip().upper()
    if not cleaned:
        return "", "Unknown Origin", None
    prefix = cleaned[0]
    spec = _MODEL_PREFIX_SPECS.get(prefix)
    if spec is None:
        return prefix, f"Other Prefix ({prefix})", None
    label, severity, code, detail = spec
    finding: Finding | None = None
    if severity is not None:
        finding = Finding(
            code=code,
            module="M1",
            severity=severity,
            title=f"Model prefix '{prefix}': {label}",
            detail=detail,
            evidence={"model_number": cleaned, "prefix": prefix},
        )
    return prefix, label, finding


def decode_device_color(
    product_type: str,
    device_color: str,
    enclosure_color: str = "",
) -> str:
    """Translate raw Apple DeviceColor/DeviceEnclosureColor codes into readable names."""
    first_code = ""
    product_map = _RAW_COLOR_BY_PRODUCT.get(product_type, {})
    for candidate in (device_color, enclosure_color):
        text = candidate.strip()
        if not text:
            continue
        if not first_code:
            first_code = text
        lowered = text.lower()
        if lowered in product_map:
            return product_map[lowered]
        if lowered in _GENERIC_COLOR_CODES:
            return _GENERIC_COLOR_CODES[lowered]
        if not text.isdigit() and not text.startswith("#"):
            return text
    if first_code:
        return f"Color Code ({first_code})"
    return "Unknown"


def _evaluate_hk_sg_region(region_code: str, a_number: str) -> tuple[str, Finding]:
    is_za = region_code == "ZA/A"
    region_name = "Singapore" if is_za else "Hong Kong / Macao"

    if a_number in {"A3294", "A3104"}:
        return region_name, Finding(
            code="REGION_ZPA_NO_ESIM" if not is_za else "REGION_ZAA_NO_ESIM",
            module="M1",
            severity=Severity.AVOID,
            title=f"{region_name} {region_code} ({a_number}) lacks eSIM hardware",
            detail=(
                f"{a_number} {region_code} ships with dual physical nano-SIM only "
                "and no eSIM hardware."
            ),
            evidence={"region_code": region_code, "a_number": a_number},
        )

    if a_number:
        if is_za:
            if a_number in {"A3292", "A3293", "A3101", "A3102"}:
                return region_name, Finding(
                    code="REGION_ZAA_VERIFIED_GLOBAL",
                    module="M1",
                    severity=Severity.PASS,
                    title=f"Preferred Singapore {region_code} paired with {a_number}",
                    detail=(
                        f"{region_name} ({region_code}) with confirmed {a_number} has full "
                        "nano-SIM + eSIM support and no FaceTime restrictions."
                    ),
                    evidence={"region_code": region_code, "a_number": a_number},
                )
            return region_name, Finding(
                code="REGION_ZAA_VERIFY_ESIM",
                module="M1",
                severity=Severity.INFO,
                title=f"ZA/A suffix paired with {a_number} — verify physical Model & SIM config",
                detail=(
                    "Confirm Settings -> General -> About A-number matches the USB-C port "
                    "engraving and test eSIM availability before buying."
                ),
                evidence={"region_code": region_code, "a_number": a_number},
            )
        return region_name, Finding(
            code="REGION_ZPA_VERIFY_ESIM",
            module="M1",
            severity=Severity.INFO,
            title=f"ZP/A suffix paired with {a_number} — verify physical Model & SIM config",
            detail=(
                "Confirm Settings -> General -> About A-number matches the USB-C port "
                "engraving and test eSIM availability if needed."
            ),
            evidence={"region_code": region_code, "a_number": a_number},
        )

    return region_name, Finding(
        code="REGION_ZAA_UNKNOWN_ANUMBER" if is_za else "REGION_ZPA_UNKNOWN_ANUMBER",
        module="M1",
        severity=Severity.CAUTION,
        title=f"{region_code} suffix with unverified A-number — confirm non-HK/CN hardware",
        detail=(
            f"Some {region_code} stock (especially HK/Macao A3294/A3104) lacks eSIM hardware. "
            "Confirm the A-number inside the USB-C port / Settings -> About before buying."
        ),
        evidence={"region_code": region_code, "a_number": ""},
    )


def _is_actual_carrier_lock(carrier_lock_hint: str) -> bool:
    hint = carrier_lock_hint.strip().lower()
    if not hint:
        return False
    advisory_phrases = (
        "verify",
        "no sim restrictions",
        "no carrier",
        "unlocked",
    )
    if any(phrase in hint for phrase in advisory_phrases):
        return False
    return "lock" in hint


def evaluate_region_and_identity(
    identity: DeviceIdentity,
    *,
    manual_a_number: str | None = None,
    target_profile: Literal["any", "iphone16pro_256"] = "any",
) -> RegionAssessment:
    """Run Module 1 identity, A-number, regional suffix, prefix, and MDM rules."""
    findings: list[Finding] = []

    manual_clean = normalize_a_number(manual_a_number or "")
    lockdown_clean = normalize_a_number(identity.regulatory_model_number, identity.model_number)
    region_code = extract_region_code(identity.region_info, identity.model_number)
    inferred_clean = (
        ""
        if (manual_clean or lockdown_clean)
        else infer_a_number(identity.product_type, region_code)
    )

    a_number_source: Literal["lockdown", "inferred", "manual", "missing"]
    if manual_clean:
        a_number = manual_clean
        a_number_source = "manual"
    elif lockdown_clean:
        a_number = lockdown_clean
        a_number_source = "lockdown"
    elif inferred_clean:
        a_number = inferred_clean
        a_number_source = "inferred"
    else:
        a_number = ""
        a_number_source = "missing"

    product_family = (
        identity.marketing_name.strip()
        or _PRODUCT_FAMILY_MAP.get(identity.product_type, "")
        or identity.product_type
        or "Unknown iPhone"
    )
    prefix_code, prefix_label, prefix_finding = decode_model_prefix(identity.model_number)
    color_name = decode_device_color(
        identity.product_type, identity.device_color, identity.enclosure_color
    )
    storage_tier_gb, storage_finding = compute_storage_tier(identity.total_disk_capacity_bytes)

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
        detail_text = a_spec.detail
        if a_number_source == "inferred":
            detail_text = (
                f"{a_spec.detail} (Inferred from {identity.product_type} + {region_code}; "
                "visually confirm against USB-C port / Settings -> About.)"
            )
        findings.append(
            Finding(
                code=a_spec.code,
                module="M1",
                severity=a_spec.severity,
                title=a_spec.title,
                detail=detail_text,
                evidence={
                    "a_number": a_number,
                    "a_number_source": a_number_source,
                    "inferred": a_number_source == "inferred",
                    "sim_hardware": sim_hardware,
                    "manual_confirmed": bool(manual_clean),
                },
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
                title="Regulatory A-number not reported — confirm USB-C port / About A-number",
                detail=(
                    "Inspect the tiny laser-engraved A-number inside the USB-C port or tap "
                    "Settings -> General -> About -> Model Number, then confirm it below."
                ),
            )
        )

    if prefix_finding is not None:
        findings.append(prefix_finding)
    if storage_finding is not None:
        findings.append(storage_finding)

    if region_code in {"ZP/A", "ZA/A"}:
        region_name, hk_sg_finding = _evaluate_hk_sg_region(region_code, a_number)
        findings.append(hk_sg_finding)
    elif region_code == "LL/A" and identity.product_type.startswith(("iPhone13,", "iPhone14,")):
        region_name = "United States (Legacy Physical SIM)"
        findings.append(
            Finding(
                code="REGION_US_LLA_LEGACY_SIM",
                module="M1",
                severity=Severity.INFO,
                title="US LL/A (iPhone 12/13 series) includes factory nano-SIM + eSIM",
                detail=(
                    "US iPhone 12 and 13 models shipped with a physical nano-SIM tray and "
                    "eSIM (only iPhone 14 and newer are eSIM-only in the US). Still verify "
                    "Settings -> General -> About -> Carrier Lock reads 'No SIM restrictions'."
                ),
                evidence={
                    "region_code": region_code,
                    "product_type": identity.product_type,
                },
            )
        )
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
                severity=Severity.AVOID,
                title=f"Avoid Middle East {region_code} — FaceTime feature restriction risk",
                detail=(
                    "Middle East variants (AE/A, AA/A, AH/A, AB/A) risk hardware/regional "
                    "FaceTime restrictions and frequent grey-market Dubai repackaging. Choose "
                    "X/A, ZA/A (A3293), B/A, ZD/A, C/A, or MY/A instead."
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
                title=f"Preferred Tier 1 region {region_code} ({region_name})",
                detail=(
                    f"{region_name} ({region_code}) units have factory nano-SIM + dual eSIM, "
                    "zero FaceTime or shutter restrictions, and clean Sri Lankan carrier support."
                ),
                evidence={"region_code": region_code},
            )
        )
    elif region_code in _ACCEPTABLE_REGION_CODES:
        region_name = _ACCEPTABLE_REGION_CODES[region_code]
        findings.append(
            Finding(
                code="REGION_TIER2_ACCEPTABLE",
                module="M1",
                severity=Severity.INFO,
                title=f"Acceptable Tier 2 region {region_code} ({region_name})",
                detail=(
                    f"{region_name} ({region_code}) uses nano-SIM + eSIM with full FaceTime and "
                    "Apple Intelligence support; confirm warranty origin and carrier unlock."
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

    if _is_actual_carrier_lock(identity.carrier_lock_hint):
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

    if identity.radio_mac_missing or (
        bool(identity.wifi_address.strip()) != bool(identity.bluetooth_address.strip())
    ):
        findings.append(
            Finding(
                code="WIFI_BT_MAC_MISSING",
                module="M1",
                severity=Severity.AVOID,
                title="Wi-Fi / Bluetooth MAC address missing in lockdown",
                detail=(
                    "Missing WiFiAddress or BluetoothAddress can indicate NAND storage tamper, "
                    "baseband fault, or motherboard repair — verify Settings -> About Wi-Fi/BT."
                ),
                evidence={
                    "wifi_address": bool(identity.wifi_address.strip()),
                    "bluetooth_address": bool(identity.bluetooth_address.strip()),
                },
            )
        )

    if (
        identity.product_type.startswith("iPhone17,")
        and identity.imei.strip()
        and not identity.imei2.strip()
        and a_number not in {"A3294", "A3297"}
    ):
        findings.append(
            Finding(
                code="IMEI2_MISSING_ESIM_RISK",
                module="M1",
                severity=Severity.CAUTION,
                title="IMEI2 not reported — eSIM availability may be missing or swapped",
                detail=(
                    "iPhone 16 Pro units with eSIM report both IMEI and IMEI2. Check Settings "
                    "-> Cellular for 'Add eSIM' to confirm this is not a HK/CN dual-SIM unit."
                ),
                evidence={"imei_present": True, "imei2_present": False},
            )
        )

    if target_profile == "iphone16pro_256":
        if identity.product_type and identity.product_type != "iPhone17,1":
            findings.append(
                Finding(
                    code="TARGET_MODEL_MISMATCH",
                    module="M1",
                    severity=Severity.CAUTION,
                    title=f"Connected model ({product_family}) is not iPhone 16 Pro (iPhone17,1)",
                    detail=(
                        "Target guard is set to iPhone 16 Pro 256GB; verify the seller handed over "
                        "the expected device."
                    ),
                    evidence={"product_type": identity.product_type},
                )
            )
        if storage_tier_gb is not None:
            if storage_tier_gb < 256:
                findings.append(
                    Finding(
                        code="TARGET_STORAGE_MISMATCH",
                        module="M1",
                        severity=Severity.AVOID,
                        title=f"Storage mismatch: device is {storage_tier_gb} GB (expected 256 GB)",
                        detail=(
                            f"Reported storage is {storage_tier_gb} GB rather than your 256 GB "
                            "target — confirm pricing or reject if listed as 256 GB."
                        ),
                        evidence={"storage_tier_gb": storage_tier_gb, "expected_gb": 256},
                    )
                )
            elif storage_tier_gb > 256:
                findings.append(
                    Finding(
                        code="TARGET_STORAGE_EXCEEDS",
                        module="M1",
                        severity=Severity.INFO,
                        title=f"Higher storage tier ({storage_tier_gb} GB vs 256 GB target)",
                        detail=(
                            f"Device has {storage_tier_gb} GB capacity, "
                            "exceeding the 256 GB target."
                        ),
                        evidence={"storage_tier_gb": storage_tier_gb, "expected_gb": 256},
                    )
                )
            elif identity.product_type == "iPhone17,1":
                findings.append(
                    Finding(
                        code="TARGET_SPEC_MATCH",
                        module="M1",
                        severity=Severity.PASS,
                        title="Matches Target Spec: iPhone 16 Pro 256 GB",
                        detail="Verified iPhone17,1 hardware and 256 GB storage tier.",
                        evidence={"product_type": "iPhone17,1", "storage_tier_gb": 256},
                    )
                )

    region_tier: Literal["TIER_1_BEST", "TIER_2_ACCEPTABLE", "CAUTION_VERIFY", "AVOID"]
    region_specific_codes = {
        "A_NUMBER_NO_ESIM_CN_HK",
        "A_NUMBER_US_ESIM_ONLY",
        "REGION_US_LLA_SCAM_RISK",
        "REGION_CHINA_CHA_RESTRICTIONS",
        "REGION_RUSSIA_RESTRICTED",
        "REGION_MIDDLE_EAST_FACETIME",
        "REGION_ZPA_NO_ESIM",
        "REGION_ZAA_NO_ESIM",
    }
    if any(
        f.code in region_specific_codes and f.severity in {Severity.AVOID, Severity.HARD_STOP}
        for f in findings
    ):
        region_tier = "AVOID"
    elif region_code in _PREFERRED_REGION_CODES or (
        region_code == "ZA/A" and a_number in {"A3292", "A3293", "A3101", "A3102"}
    ):
        region_tier = "TIER_1_BEST"
    elif (
        region_code in _ACCEPTABLE_REGION_CODES
        or (region_code == "ZP/A" and a_number in {"A3292", "A3293", "A3101", "A3102"})
        or (region_code == "LL/A" and identity.product_type.startswith(("iPhone13,", "iPhone14,")))
    ):
        region_tier = "TIER_2_ACCEPTABLE"
    else:
        region_tier = "CAUTION_VERIFY"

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
        a_number_source=a_number_source,
        a_number_region=a_number_region,
        storage_tier_gb=storage_tier_gb,
        sim_hardware=sim_hardware,
        region_code=region_code,
        region_name=region_name,
        region_tier=region_tier,
        is_supervised=identity.is_supervised,
        model_prefix_code=prefix_code,
        model_prefix_label=prefix_label,
        device_color_name=color_name,
        findings=findings,
        check_coverage_url=build_check_coverage_url(),
        trcsl_sms_number=TRCSL_SMS_NUMBER,
        trcsl_sms_text=build_trcsl_sms(identity.imei),
        cross_check_prompts=prompts,
    )
