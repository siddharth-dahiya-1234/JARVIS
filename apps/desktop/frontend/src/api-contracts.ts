/** Shared client contracts for the versioned JARVIS HTTP and event APIs. */
export const API_CONTRACT_VERSION = "1.0.0" as const;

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

