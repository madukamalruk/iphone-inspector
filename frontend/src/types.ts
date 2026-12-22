export type Severity = "PASS" | "INFO" | "CAUTION" | "AVOID" | "HARD_STOP";
export type BuyerVerdict = "BUY" | "NEGOTIATE" | "WALK_AWAY";
export type ChecklistStatus = "PASS" | "CAUTION" | "FAIL" | "PENDING" | "NA";
export type RegionTier = "TIER_1_BEST" | "TIER_2_ACCEPTABLE" | "CAUTION_VERIFY" | "AVOID";
export type TargetProfile = "any" | "iphone16pro_256";
export type BenchmarkStatus = "OPTIMUM" | "ACCEPTABLE" | "BELOW" | "AVOID" | "UNKNOWN";
export type RelativeVerdict = "ABOVE_OPTIMUM" | "MEETS_OPTIMUM" | "BELOW_OPTIMUM" | "AVOID";

export interface BenchmarkMetricCheck {
  id: string;
  label: string;
  target_label: string;
  actual_label: string;
  status: BenchmarkStatus;
  score_weight: number;
  earned_weight: number;
  note: string;
}

export interface OptimumBenchmarkResult {
  profile_name: string;
  fit_pct: number;
  relative_verdict: RelativeVerdict;
  summary: string;
  metrics: BenchmarkMetricCheck[];
}

export interface Finding {
  code: string;
  module: string;
  severity: Severity;
  title: string;
  detail: string;
  evidence: Record<string, unknown>;
}

export interface DeviceIdentity {
  udid: string;
  device_name: string;
  product_type: string;
  marketing_name: string;
  model_number: string;
  regulatory_model_number: string;
  region_info: string;
  serial_number: string;
  imei: string;
  imei2: string;
  total_disk_capacity_bytes: number | null;
  device_color: string;
  enclosure_color?: string;
  product_version: string;
  build_version: string;
  activation_state: string;
  is_supervised: boolean;
  wifi_address: string;
  bluetooth_address: string;
  radio_mac_missing?: boolean;
  sim_status: string;
  carrier_lock_hint: string;
  first_use_date: string | null;
  hardware_model?: string;
  hardware_platform?: string;
  cpu_architecture?: string;
  baseband_version?: string;
  firmware_version?: string;
  time_zone?: string;
  carrier_name?: string;
  password_protected?: boolean | null;
  brick_state?: boolean | null;
  total_data_capacity_bytes?: number | null;
  total_data_available_bytes?: number | null;
}

export interface RawBatteryTelemetry {
  design_capacity_mah: number | null;
  nominal_charge_capacity_mah: number | null;
  apple_raw_max_capacity_mah: number | null;
  apple_raw_current_capacity_mah: number | null;
  cycle_count: number | null;
  voltage_mv: number | null;
  instant_amperage_ma: number | null;
  temperature_c: number | null;
  state_of_charge_pct: number | null;
  is_charging: boolean | null;
  external_connected: boolean | null;
  serial: string;
  manufacture_date: string | null;
  cell_disconnect_count?: number | null;
  total_operating_hours?: number | null;
  lifetime_max_temp_c?: number | null;
  lifetime_min_temp_c?: number | null;
  lifetime_max_voltage_mv?: number | null;
  lifetime_min_voltage_mv?: number | null;
  adapter_watts?: number | null;
  gas_gauge_firmware?: string;
  lifetime_avg_temp_c?: number | null;
  lifetime_max_charge_current_ma?: number | null;
  lifetime_max_discharge_current_ma?: number | null;
  lifetime_max_fcc_mah?: number | null;
  lifetime_min_fcc_mah?: number | null;
  lifetime_max_qmax_mah?: number | null;
  lifetime_min_qmax_mah?: number | null;
  weighted_ra?: number | null;
  battery_health_metric?: number | null;
  daily_max_soc?: number | null;
  daily_min_soc?: number | null;
  gauge_reset_count?: number | null;
  charger_description?: string;
  charger_voltage_mv?: number | null;
  charger_current_ma?: number | null;
  is_wireless_charging?: boolean | null;
  slow_charging_reason?: number | null;
  not_charging_reason?: number | null;
  time_charging_thermally_limited_s?: number | null;
  captured_at: string;
}

export interface RawCrashLog {
  filename: string;
  content: string;
  modified_at?: string | null;
}

export interface ConfigurationProfile {
  identifier: string;
  display_name: string;
  organization: string;
  description: string;
  payload_types: string[];
  is_mdm: boolean;
  is_managed: boolean;
  has_root_ca: boolean;
  has_vpn_or_dns: boolean;
}

export interface DeviceSnapshot {
  source_mode: "usb" | "demo" | "import";
  scenario_id: string | null;
  captured_at: string;
  identity: DeviceIdentity;
  battery: RawBatteryTelemetry | null;
  profiles: ConfigurationProfile[];
  analytics_logs?: RawCrashLog[];
  warnings: string[];
}

export interface RegionAssessment {
  overall_severity: Severity;
  product_family: string;
  a_number: string;
  a_number_source?: "lockdown" | "inferred" | "manual" | "missing";
  a_number_region: string;
  sim_hardware: string;
  region_code: string;
  region_name: string;
  region_tier?: RegionTier;
  is_supervised: boolean;
  model_prefix_code: string;
  model_prefix_label: string;
  device_color_name: string;
  storage_tier_gb?: number | null;
  findings: Finding[];
  check_coverage_url: string;
  trcsl_sms_number: string;
  trcsl_sms_text: string;
  cross_check_prompts: string[];
}

export interface BatteryAssessment {
  overall_severity: Severity;
  design_capacity_mah: number | null;
  nominal_charge_capacity_mah: number | null;
  apple_raw_max_capacity_mah: number | null;
  nominal_ratio_pct: number | null;
  raw_ratio_pct: number | null;
  effective_real_health_pct: number | null;
  settings_health_pct: number | null;
  settings_health_source?: "manual" | "analytics" | "none";
  settings_gap_pct: number | null;
  cycle_count: number | null;
  voltage_mv: number | null;
  instant_amperage_ma: number | null;
  power_w: number | null;
  temperature_c: number | null;
  state_of_charge_pct: number | null;
  manufacture_date: string | null;
  cell_disconnect_count?: number | null;
  total_operating_hours?: number | null;
  lifetime_max_temp_c?: number | null;
  lifetime_min_temp_c?: number | null;
  lifetime_max_voltage_mv?: number | null;
  lifetime_min_voltage_mv?: number | null;
  adapter_watts?: number | null;
  gas_gauge_firmware?: string;
  battery_serial?: string;
  lifetime_avg_temp_c?: number | null;
  lifetime_max_charge_current_ma?: number | null;
  lifetime_max_discharge_current_ma?: number | null;
  lifetime_max_fcc_mah?: number | null;
  lifetime_min_fcc_mah?: number | null;
  lifetime_max_qmax_mah?: number | null;
  lifetime_min_qmax_mah?: number | null;
  weighted_ra?: number | null;
  battery_health_metric?: number | null;
  daily_max_soc?: number | null;
  daily_min_soc?: number | null;
  gauge_reset_count?: number | null;
  charger_description?: string;
  charger_voltage_mv?: number | null;
  charger_current_ma?: number | null;
  is_wireless_charging?: boolean | null;
  slow_charging_reason?: number | null;
  not_charging_reason?: number | null;
  time_charging_thermally_limited_s?: number | null;
  findings: Finding[];
}

export interface AnalyticsBatterySnapshot {
  filename: string;
  log_date: string | null;
  max_capacity_pct: number | null;
  nominal_charge_capacity_mah: number | null;
  maximum_fcc_mah: number | null;
  apple_raw_max_capacity_mah: number | null;
  design_capacity_mah: number | null;
  cycle_count: number | null;
  avg_temp_c: number | null;
  max_temp_c: number | null;
  min_temp_c: number | null;
  daily_max_soc: number | null;
  daily_min_soc: number | null;
  minimum_fcc_mah?: number | null;
  maximum_qmax_mah?: number | null;
  minimum_qmax_mah?: number | null;
  weighted_ra?: number | null;
  total_operating_hours?: number | null;
  min_pack_voltage_mv?: number | null;
  max_pack_voltage_mv?: number | null;
  thermal_events_count?: number;
  unexpected_shutdowns_count?: number;
}

export interface AnalyticsBatteryAssessment {
  overall_severity: Severity;
  log_count: number;
  latest: AnalyticsBatterySnapshot | null;
  history: AnalyticsBatterySnapshot[];
  findings: Finding[];
}

export interface WhCheckResult {
  product_type: string | null;
  design_capacity_mah: number;
  nominal_voltage_v: number;
  start_soc_pct: number;
  end_soc_pct: number;
  claimed_health_pct: number;
  expected_min_wh: number;
  expected_mid_wh: number;
  expected_max_wh: number;
  measured_wh: number | null;
  estimated_health_min_pct: number | null;
  estimated_health_mid_pct: number | null;
  estimated_health_max_pct: number | null;
  health_delta_pct: number | null;
  finding: Finding | null;
}

export interface PanicSignature {
  id: string;
  name: string;
  subsystem: string;
  severity: Severity;
  probable_cause: string;
  buyer_action: string;
  source_ref: string;
}

export interface ParsedCrashLog {
  filename: string;
  log_type: "panic_full" | "reset_counter" | "jetsam" | "other";
  timestamp: string | null;
  bug_type: string;
  product: string;
  os_version: string;
  incident_id: string;
  panic_string: string;
  excerpt: string;
  matched_signatures: PanicSignature[];
  severity: Severity;
}

export interface PanicAssessment {
  overall_severity: Severity;
  verdict_label: "CLEAN" | "INVESTIGATE" | "HARD_STOP";
  panic_full_total: number;
  panic_7d_count: number;
  panic_30d_count: number;
  panic_90d_count: number;
  reset_counter_count: number;
  jetsam_count: number;
  parsed_logs: ParsedCrashLog[];
  findings: Finding[];
}

export interface IocMatch {
  indicator_id: string;
  indicator_name: string;
  matched_value: string;
  target: string;
}

export interface SecurityAssessment {
  overall_severity: Severity;
  is_supervised: boolean;
  profile_count: number;
  mdm_count: number;
  root_ca_count: number;
  vpn_dns_count: number;
  ioc_match_count: number;
  ioc_matches: IocMatch[];
  findings: Finding[];
}

export interface ImportedPartRow {
  item: string;
  value: string;
  status: string;
  flagged: boolean;
}

export interface ImportedVerificationReport {
  filename: string;
  source_format: string;
  overall_severity: Severity;
  serial_number: string;
  imei: string;
  region_code: string;
  verification_score: number | null;
  battery_health_pct: number | null;
  cycle_count: number | null;
  changed_parts: string[];
  parts: ImportedPartRow[];
  findings: Finding[];
}

export interface ChecklistItemState {
  id: string;
  order: number;
  title: string;
  category: string;
  weight: number;
  kind: "auto" | "manual";
  critical: boolean;
  status: ChecklistStatus;
  earned_points: number;
  note: string;
}

export interface BuyerScoreResult {
  score: number;
  verdict: BuyerVerdict;
  overall_severity: Severity;
  checklist_complete: boolean;
  completed_count: number;
  pending_count: number;
  hard_stop_reasons: string[];
  items: ChecklistItemState[];
  findings: Finding[];
}

export interface ScanResponse {
  snapshot: DeviceSnapshot;
  region: RegionAssessment;
  battery: BatteryAssessment | null;
  analytics_battery?: AnalyticsBatteryAssessment | null;
  wh_check: WhCheckResult | null;
  panic: PanicAssessment;
  security: SecurityAssessment;
  buyer_score: BuyerScoreResult;
  benchmark?: OptimumBenchmarkResult | null;
  imports: ImportedVerificationReport[];
}

export interface SessionComparisonEntry {
  id: string;
  rank?: number;
  scanned_at: string;
  source_mode: string;
  product_family: string;
  a_number: string;
  region_code: string;
  region_tier?: RegionTier | string;
  storage_tier_gb: number | null;
  serial_number: string;
  serial_suffix: string;
  real_battery_pct: number | null;
  cycle_count: number | null;
  cell_disconnect_count: number | null;
  total_operating_hours: number | null;
  weighted_ra?: number | null;
  lifetime_max_temp_c?: number | null;
  analytics_max_capacity_pct?: number | null;
  analytics_cycle_count?: number | null;
  benchmark_fit_pct?: number | null;
  panic_full_total: number;
  is_supervised: boolean;
  score: number;
  verdict: BuyerVerdict;
  red_flags?: string[];
}

export interface MockScenarioInfo {
  id: string;
  label: string;
  summary: string;
  expected_verdict: string;
}

export interface BatteryPreset {
  product_type: string;
  marketing_name: string;
  design_capacity_mah: number;
  nominal_voltage_v: number;
}

export interface TelemetrySample {
  tick: number;
  captured_at: string;
  voltage_mv: number | null;
  instant_amperage_ma: number | null;
  power_w: number | null;
  temperature_c: number | null;
  state_of_charge_pct: number | null;
  apple_raw_current_capacity_mah?: number | null;
  nominal_charge_capacity_mah?: number | null;
  design_capacity_mah?: number | null;
  is_charging: boolean | null;
  external_connected?: boolean | null;
  frozen_warning?: Finding | null;
}

export type ChargeTestConfidence = "none" | "low" | "medium" | "high";

export interface ChargeTestSummary {
  status: string;
  elapsed_sec: number;
  sample_count: number;
  start_soc_pct: number | null;
  current_soc_pct: number | null;
  edge_start_soc_pct: number | null;
  edge_end_soc_pct: number | null;
  edge_delta_soc_pct: number | null;
  accumulated_mah: number;
  accumulated_wh: number;
  edge_accumulated_mah: number;
  raw_current_delta_mah: number | null;
  projected_pack_mah: number | null;
  projected_health_pct: number | null;
  confidence: ChargeTestConfidence;
  cv_taper_warning: boolean;
  avg_power_w: number | null;
  peak_temp_c: number | null;
  interpretation: string;
}

export interface UsbServiceStatus {
  platform: string;
  service_name: string;
  available: boolean;
  status: string;
  detail: string;
}

export interface HealthResponse {
  app: string;
  version: string;
  read_only: boolean;
  usb_available: boolean;
  usb_service?: UsbServiceStatus;
}

export interface WhCheckResponse {
  wh_check: WhCheckResult;
  buyer_score: BuyerScoreResult | null;
}

export interface ScenariosResponse {
  scenarios: MockScenarioInfo[];
  battery_presets: Record<string, BatteryPreset>;
}

export interface ImportResponse {
  report: ImportedVerificationReport;
  correlation_findings: Finding[];
  buyer_score: BuyerScoreResult | null;
}

export interface ReportExportResponse {
  filename: string;
  saved_path: string | null;
  generated_at: string;
  html: string;
}

export interface ReportJsonExportResponse {
  filename: string;
  saved_path: string | null;
  generated_at: string;
  json_text: string;
}

export interface WholeReportExportResponse {
  html_filename: string;
  html_saved_path: string | null;
  json_filename: string;
  json_saved_path: string | null;
  generated_at: string;
  html: string;
  json_text: string;
}

export interface CreditEntry {
  name: string;
  license: string;
  role: string;
  url: string;
}

export interface CreditsResponse {
  app: string;
  version: string;
  clean_room_notice: string;
  libraries: CreditEntry[];
}
