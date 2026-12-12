export interface Facility {
  id: number;
  code: string;
  name: string;
  region: string;
  climate_zone: string;
  cooling_type: string;
  total_capacity_kw: number;
  is_simulated: number | boolean;
  data_label: string;
}

export interface DashboardSummary {
  data_label: string;
  is_simulated: boolean;
  selected_facility_id: number | null;
  facilities: Facility[];
  energy: {
    total_kwh_24h: number;
    it_load_kwh_24h: number;
    avg_pue: number;
    avg_renewable_pct: number;
    heat_recovered_kwh_24h: number;
  };
  water: {
    consumed_liters_24h: number;
    withdrawal_liters_24h: number;
    avg_wue: number;
  };
  carbon: {
    scope2_kg_24h: number;
    avg_grid_intensity_gco2_kwh: number;
  };
  utilization: {
    total_servers: number;
    active_servers: number;
    avg_cpu_pct: number;
    avg_gpu_pct: number;
  };
  kb_stats: {
    document_count: number;
    total_chunks: number;
    total_pages: number;
  };
  recent_analyses: Array<{
    id: string;
    prompt: string;
    intent: string | null;
    status: string;
    created_at: string;
  }>;
}

export interface TelemetrySnapshot {
  id: number;
  facility_id: number;
  recorded_at: string;
  it_load_kwh: number;
  total_facility_kwh: number;
  pue: number;
  renewable_share_pct: number;
  grid_carbon_intensity_gco2_kwh: number;
  scope2_emissions_kgco2: number;
  water_withdrawal_liters: number;
  water_consumed_liters: number;
  wue_l_per_kwh: number;
  intake_temp_c: number;
  exhaust_temp_c: number;
  cooling_cop: number;
  heat_recovered_kwh_th: number;
  community_heat_exported_kwh_th: number;
  data_label: string;
}

export interface ServerNode {
  id: number;
  facility_id: number;
  rack_id: string;
  hostname: string;
  hardware_tier: string;
  rated_power_w: number;
  cpu_utilization_pct: number;
  gpu_utilization_pct: number;
  memory_utilization_pct: number;
  status: string;
  data_label: string;
}

export interface WorkloadItem {
  id: number;
  server_id: number;
  hostname: string;
  rack_id: string;
  workload_name: string;
  workload_type: string;
  priority: string;
  is_deferrable: number;
  power_draw_kw: number;
  duration_hours: number;
  data_label: string;
}

export interface FacilityTelemetryResponse {
  data_label: string;
  is_simulated: boolean;
  facility: Facility;
  telemetry: TelemetrySnapshot[];
  servers: ServerNode[];
  workloads: WorkloadItem[];
}
