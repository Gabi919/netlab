import type {
  AlertsData,
  Device,
  DeviceConfig,
  MonitoringData,
  MonitoringResponse,
  MonitoringSample,
  PingResult,
  Topology,
  TracerouteResult,
} from "./types";

const BASE = "/api/v1";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public deviceId: string | null = null,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit & { timeoutMs?: number }): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), init?.timeoutMs ?? 15000);
  let response: Response;
  try {
    response = await fetch(BASE + path, {
      ...init,
      signal: controller.signal,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    });
  } catch (error) {
    if ((error as Error).name === "AbortError") {
      throw new ApiError(0, "CLIENT_TIMEOUT", "Backendul nu a răspuns la timp.");
    }
    throw new ApiError(0, "BACKEND_UNREACHABLE", "Backendul NetLab nu este disponibil. Pornește API-ul pe 127.0.0.1:8000.");
  } finally {
    clearTimeout(timer);
  }

  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const err = body?.error;
    if (response.status === 502 && !err) {
      throw new ApiError(502, "BACKEND_UNREACHABLE", "Backendul NetLab nu este disponibil. Pornește API-ul pe 127.0.0.1:8000.");
    }
    throw new ApiError(
      response.status,
      err?.code ?? "HTTP_" + response.status,
      err?.message ?? `Cererea a eșuat (HTTP ${response.status}).`,
      err?.device_id ?? null,
    );
  }
  return body as T;
}

const post = <T>(path: string, body?: unknown, timeoutMs?: number) =>
  request<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body), timeoutMs });

// Colectorul de monitorizare trimite periodic probe din PC1; o probă manuală care se suprapune
// primește 409 LAB_BUSY pentru aceeași sursă. Se reîncearcă de câteva ori după o pauză scurtă.
async function probe<T>(path: string, body: unknown, timeoutMs: number): Promise<T> {
  for (let attempt = 0; ; attempt++) {
    try {
      return await post<T>(path, body, timeoutMs);
    } catch (e) {
      const err = e as ApiError;
      if (err.code !== "LAB_BUSY" || err.deviceId === null || attempt >= 3) throw err;
      await new Promise((r) => setTimeout(r, 1200));
    }
  }
}

export const api = {
  health: () => request<{ status: string; docker: string }>("/health", { timeoutMs: 6000 }),
  topology: () => request<Topology>("/topology"),
  devices: () => request<Device[]>("/devices"),
  deviceConfig: (id: string) => request<DeviceConfig>(`/devices/${encodeURIComponent(id)}/config`),
  lab: (action: "start" | "stop" | "reset") => post<{ action: string; status: string }>(`/lab/${action}`, undefined, 75000),
  device: (id: string, action: "start" | "stop") =>
    post<{ id: string; container_state: string }>(`/devices/${encodeURIComponent(id)}/${action}`, undefined, 20000),
  ping: (source_id: string, target_id: string, target_ip: string, count = 4) =>
    probe<PingResult>("/diagnostics/ping", { source_id, target_id, target_ip, count }, 15000),
  traceroute: (source_id: string, target_id: string, target_ip: string, max_hops = 8) =>
    probe<TracerouteResult>("/diagnostics/traceroute", { source_id, target_id, target_ip, max_hops }, 20000),
  monitoring: async (): Promise<MonitoringData> => aggregateMonitoring(await request<MonitoringResponse>("/monitoring")),
  alerts: () => request<AlertsData>("/alerts"),
};

// Suma pe interfețele unui container; o rată lipsă pe oricare interfață face rata totală lipsă (nu zero).
function sum(values: (number | null)[]): number | null {
  if (!values.length || values.some((v) => v == null)) return null;
  return values.reduce<number>((a, v) => a + (v as number), 0);
}

export function aggregateMonitoring(body: MonitoringResponse): MonitoringData {
  const devices: MonitoringData["devices"] = {};
  for (const d of body.devices ?? []) {
    devices[d.id] = {
      statsAvailable: d.stats_available,
      containerState: d.container_state,
      samples: (d.samples ?? []).map((s): MonitoringSample => ({
        observed_at: s.observed_at,
        interfaces: s.interfaces ?? [],
        rx_rate_bps: sum((s.interfaces ?? []).map((i) => i.rx_bytes_per_second)),
        tx_rate_bps: sum((s.interfaces ?? []).map((i) => i.tx_bytes_per_second)),
        rx_bytes: sum((s.interfaces ?? []).map((i) => i.rx_bytes)),
        tx_bytes: sum((s.interfaces ?? []).map((i) => i.tx_bytes)),
      })),
    };
  }
  return { available: body.available, intervalSeconds: body.interval_seconds ?? 5, devices };
}
