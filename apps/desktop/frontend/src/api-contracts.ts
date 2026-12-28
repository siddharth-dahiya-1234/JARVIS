/** Shared client contracts for the versioned JARVIS HTTP and event APIs. */
export const API_CONTRACT_VERSION = "1.2.0" as const;

export type ServiceState =
  | "NOT_CONFIGURED"
  | "STARTING"
  | "READY"
  | "DEGRADED"
  | "UNAVAILABLE"
  | "FAILED"
  | "STOPPED";

export interface ServiceHealth {
  service_id: string;
  state: ServiceState;
  message: string;
  reason_code: string;
  checked_at: string;
}

export interface HealthResponse {
  status: "READY" | "DEGRADED" | "FAILED";
  version: string;
  services: ServiceHealth[];
}

export interface EventEnvelope<TPayload = Record<string, unknown>> {
  event_id: string;
  type: string;
  payload: TPayload;
  created_at: string;
}

export interface EventHandshake {
  type: "auth";
  token: string;
}

export interface DiagnosticsResponse {
  generated_at: string;
  version: string;
  overall_status: string;
  services: ServiceHealth[];
  runtime_budgets: {
    task_concurrency: number;
    provider_concurrency: number;
    network_concurrency: number;
    cpu_worker_concurrency: number;
    max_active_tasks: number;
    max_pending_events: number;
  };
  privacy: {
    credentials_included: false;
    request_bodies_included: false;
    filesystem_paths_included: false;
    scope: string;
  };
}

export interface UserSettings {
  log_level: "DEBUG" | "INFO" | "WARNING" | "ERROR" | "CRITICAL";
  voice_mode: "push_to_talk" | "wake_word" | "disabled";
  max_active_tasks: number;
  max_pending_events: number;
  max_workspace_scan_bytes: number;
}

export interface SettingsExport {
  schema_version: 1;
  exported_at: string;
  config: UserSettings;
  secrets_included: false;
}



export interface ChatResponse {
  conversation_id: string;
  provider: string;
  model: string;
  text: string;
  usage: Record<string, number | string | null>;
  intent: { intent: string; route: string; confidence: number; requires_confirmation: boolean; reason: string };
  provenance: Array<{ kind: string; reference: string; trust: string; characters: number }>;
  context_tokens_estimate: number;
  latency_ms: number;
  input_tokens: number | null;
  output_tokens: number | null;
  estimated_cost_usd: number | null;
  cost_estimate_status: string;
  fallback_used: boolean;
  verified: boolean;
}

export interface ChatStreamMeta {
  conversation_id: string;
  intent: ChatResponse["intent"];
  provenance: ChatResponse["provenance"];
  context_tokens_estimate: number;
}

export interface ModelCapability {
  provider_id: string;
  default_model: string;
  supports_streaming: boolean;
  supports_tools: boolean;
  supports_vision: boolean;
  context_tokens: number;
  local: boolean;
  health: "READY" | "DEGRADED" | "NOT_CONFIGURED" | "UNAVAILABLE" | "UNKNOWN" | "UNSUPPORTED";
}


export interface Reminder {
  id: string;
  title: string;
  notes: string;
  due_at: string;
  timezone: string;
  completed_at: string | null;
  notified_at: string | null;
  recurrence: "none" | "daily" | "weekdays" | "weekly" | "monthly";
  created_at: string;
  updated_at: string;
}


export interface DocumentReadResponse {
  path: string;
  format: string;
  page_count: number | null;
  text: string;
  character_count: number;
  truncated: boolean;
  read_only: true;
}

export interface WeatherResponse {
  location: { name: string; admin1: string; country: string; timezone: string };
  current: { time: string | null; temperature_c: number | null; feels_like_c: number | null; humidity_percent: number | null; precipitation_mm: number | null; weather_code: number | null; wind_speed_kmh: number | null };
  forecast: Array<{ date: string; high_c: number | null; low_c: number | null; precipitation_probability_percent: number | null }>;
  provider: "Open-Meteo";
  source: string;
  retrieved_at: string | null;
}
