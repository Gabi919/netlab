// Tipuri pentru contractul API NetLab (/api/v1), conform backend/.

export type NodeType = "client" | "router" | "server" | "switch";

export interface TopologyInterface {
  network: string;
  address: string; // ex. "192.168.10.10/24"
  gateway?: string;
}

export interface TopologyNode {
  id: string;
  type: NodeType;
  label: string;
  network?: string; // doar pentru switch
  interfaces: TopologyInterface[];
}

export interface TopologyLink {
  id: string;
  source: string;
  target: string;
}

export interface Subnet {
  id: string;
  cidr: string;
  docker_network: string;
  ipam_gateway: string;
}

export interface Topology {
  nodes: TopologyNode[];
  links: TopologyLink[];
  subnets: Subnet[];
}

export type ContainerState = "running" | "exited" | "created" | "paused" | "restarting" | "missing" | string;
export type Reachability = "reachable" | "unreachable" | "unknown";

export interface Device {
  id: string;
  type: NodeType;
  label: string;
  observed_at: string;
  network_state?: "present" | "missing";
  container_state?: ContainerState;
  reachability?: Reachability;
  reachability_observed_at?: string | null;
}

export interface ConfigInterface {
  network: string | null;
  address: string;
  device?: string;
}

export interface ConfigRoute {
  network: string | null;
  destination: string;
  gateway: string | null;
  device?: string;
}

export interface DeviceConfigSide {
  interfaces?: ConfigInterface[];
  routes?: ConfigRoute[];
  ipv4_forwarding?: boolean | null;
  // switch
  cidr?: string;
  docker_network?: string;
  ipam_gateway?: string;
  ipam?: unknown;
}

export interface DeviceConfig {
  id: string;
  expected: DeviceConfigSide;
  observed: DeviceConfigSide | null;
  differences: string[];
}

interface ProbeBase {
  source_id: string;
  target_id: string;
  target_ip: string;
  timed_out: boolean;
  exit_code: number;
  raw_output: string;
  observed_at: string;
}

export interface PingResult extends ProbeBase {
  sent: number;
  received: number;
  loss_pct: number;
  rtt_min_ms: number | null;
  rtt_avg_ms: number | null;
  rtt_max_ms: number | null;
  reachable: boolean;
}

export interface TraceHop {
  ttl: number;
  ip: string | null;
  rtt_ms: number | null;
}

export interface TracerouteResult extends ProbeBase {
  hops: TraceHop[];
  reached: boolean;
}

// Monitorizare (etapa 5): GET /monitoring și GET /alerts, vezi backend/modules/monitoring.py.
export interface InterfaceSample {
  name: string;
  rx_bytes: number | null;
  tx_bytes: number | null;
  rx_bytes_per_second: number | null;
  tx_bytes_per_second: number | null;
}

export interface RawMonitoringSample {
  observed_at: string;
  interfaces: InterfaceSample[];
}

export interface MonitoringDevice {
  id: string;
  container_state: string;
  stats_available: boolean;
  samples: RawMonitoringSample[];
}

export interface MonitoringResponse {
  available: boolean;
  observed_at: string | null;
  interval_seconds: number;
  devices: MonitoringDevice[];
}

/** Eșantion agregat pe container (suma interfețelor); rata este null dacă lipsește pe vreo interfață. */
export interface MonitoringSample {
  observed_at: string;
  rx_rate_bps: number | null;
  tx_rate_bps: number | null;
  rx_bytes: number | null;
  tx_bytes: number | null;
  interfaces: InterfaceSample[];
}

export interface MonitoringData {
  available: boolean;
  intervalSeconds: number;
  devices: Record<string, { statsAvailable: boolean; containerState: string; samples: MonitoringSample[] }>;
}

export interface AlertEvent {
  id: number;
  device_id: string;
  code: "CONTAINER_STOPPED" | "UNREACHABLE" | string;
  status: "open" | "resolved";
  message: string;
  opened_at: string;
  observed_at: string;
}

export interface AlertsData {
  available: boolean;
  active: AlertEvent[];
  events: AlertEvent[];
}
