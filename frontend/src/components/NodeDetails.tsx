import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { Device, DeviceConfig, DeviceConfigSide, Topology } from "../types";
import { isContainer, subnetLabel } from "../lib/topology";

interface Props {
  topology: Topology;
  device?: Device;
  nodeId: string;
  busy: boolean;
  refreshKey: number;
  onAction: (id: string, action: "start" | "stop") => void;
}

const STATE_LABEL: Record<string, string> = {
  running: "rulează",
  exited: "oprit",
  created: "creat, oprit",
  paused: "suspendat",
  restarting: "repornește",
  missing: "necreat",
};

function Routes({ side }: { side: DeviceConfigSide }) {
  if (!side.routes?.length) return <div className="muted small">Fără rute.</div>;
  return (
    <>
      {side.routes.map((r, i) => (
        <div className="kv mono" key={i}>
          <span>{r.destination}</span>
          <span>{r.gateway ? `via ${r.gateway}` : r.device ?? "direct"}</span>
        </div>
      ))}
    </>
  );
}

export function NodeDetails({ topology, device, nodeId, busy, refreshKey, onAction }: Props) {
  const node = topology.nodes.find((n) => n.id === nodeId)!;
  const [config, setConfig] = useState<DeviceConfig | null>(null);
  const [error, setError] = useState<string | null>(null);
  const state = device?.container_state;
  const running = state === "running";

  useEffect(() => {
    let alive = true;
    setError(null);
    api
      .deviceConfig(nodeId)
      .then((c) => alive && setConfig(c))
      .catch((e: ApiError) => alive && (setConfig(null), setError(e.message)));
    return () => {
      alive = false;
    };
  }, [nodeId, refreshKey, state]);

  const observed = config?.observed;
  const sw = !isContainer(node);

  return (
    <section className="card">
      <div className="card-head">
        <h2>{node.label}</h2>
        {sw ? (
          <span className={`pill ${device?.network_state === "missing" ? "pill-off" : "pill-ok"}`}>
            {device?.network_state === "missing" ? "rețea lipsă" : "rețea activă"}
          </span>
        ) : (
          <span className={`pill ${running ? "pill-ok" : state ? "pill-off" : "pill-muted"}`}>
            {state ? STATE_LABEL[state] ?? state : "necunoscut"}
          </span>
        )}
      </div>

      {sw ? (
        <>
          <div className="kv">
            <span className="muted">Subrețea</span>
            <span className="mono">{subnetLabel(topology, node)}</span>
          </div>
          <div className="kv">
            <span className="muted">Rețea Docker</span>
            <span className="mono">{topology.subnets.find((s) => s.id === node.network)?.docker_network}</span>
          </div>
          <div className="kv">
            <span className="muted">Gateway bridge</span>
            <span className="mono">{topology.subnets.find((s) => s.id === node.network)?.ipam_gateway}</span>
          </div>
          <p className="muted small">Bridge Docker, nu container: nu se pornește sau oprește individual.</p>
        </>
      ) : (
        <>
          {node.interfaces.map((i) => (
            <div className="kv" key={i.address}>
              <span className="muted">IP · {i.network}</span>
              <span className="mono">{i.address}</span>
            </div>
          ))}
          <div className="kv">
            <span className="muted">Gateway</span>
            <span className="mono">
              {node.interfaces.find((i) => i.gateway)?.gateway ?? (node.type === "router" ? "— (forwarding)" : "—")}
            </span>
          </div>
          {device?.reachability && device.reachability !== "unknown" && (
            <div className="kv">
              <span className="muted">Ultimul Ping</span>
              <span className={device.reachability === "reachable" ? "ok-text" : "err-text"}>
                {device.reachability === "reachable" ? "accesibil" : "inaccesibil"}
              </span>
            </div>
          )}

          <h3>Configurație observată</h3>
          {error && <div className="err-text small">{error}</div>}
          {!error && !observed && <div className="muted small">Containerul nu rulează; se afișează doar valorile așteptate.</div>}
          {observed && (
            <>
              {observed.interfaces?.map((i) => (
                <div className="kv mono" key={i.address + i.device}>
                  <span>{i.device}</span>
                  <span>{i.address}</span>
                </div>
              ))}
              <Routes side={observed} />
              {node.type === "router" && (
                <div className="kv">
                  <span className="muted">Forwarding IPv4</span>
                  <span>{observed.ipv4_forwarding ? "activ" : "oprit"}</span>
                </div>
              )}
            </>
          )}
          {config && config.differences.length > 0 && (
            <div className="banner banner-warn small">
              {config.differences.map((d) => (
                <div key={d}>{d}</div>
              ))}
            </div>
          )}
          {config && observed && config.differences.length === 0 && (
            <div className="ok-text small">Configurația corespunde manifestului.</div>
          )}

          <button className="btn wide" disabled={busy || !state || state === "missing"} onClick={() => onAction(node.id, running ? "stop" : "start")}>
            {running ? `Oprește ${node.label}` : `Pornește ${node.label}`}
          </button>
        </>
      )}
    </section>
  );
}
