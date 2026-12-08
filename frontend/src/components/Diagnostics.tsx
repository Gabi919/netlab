import { useMemo, useState } from "react";
import { api, ApiError } from "../api";
import type { Device, PingResult, Topology, TracerouteResult } from "../types";
import type { Animator } from "../lib/animator";
import { Traffic } from "../lib/traffic";
import { isContainer, nodeByIp, targetIp } from "../lib/topology";

type Outcome =
  | { kind: "ping"; result: PingResult }
  | { kind: "traceroute"; result: TracerouteResult }
  | { kind: "error"; message: string };

interface Props {
  topology: Topology;
  devices: Record<string, Device>;
  animator: Animator;
  disabled: boolean;
  onFinished: () => void;
}

const ms = (v: number | null) => (v == null ? "—" : `${v.toFixed(2)} ms`);

export function Diagnostics({ topology, devices, animator, disabled, onFinished }: Props) {
  const containers = topology.nodes.filter(isContainer);
  const [source, setSource] = useState(containers[0]?.id ?? "");
  const targets = containers.filter((n) => n.id !== source);
  const [target, setTarget] = useState(containers.find((n) => n.type === "server")?.id ?? targets[0]?.id ?? "");
  const [running, setRunning] = useState<null | "ping" | "traceroute">(null);
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const [showRaw, setShowRaw] = useState(false);
  const traffic = useMemo(() => new Traffic(animator, topology), [animator, topology]);

  const effectiveTarget = targets.some((t) => t.id === target) ? target : targets[0]?.id ?? "";
  const address = targetIp(topology, source, effectiveTarget);
  const sourceRunning = devices[source]?.container_state === "running";

  async function run(kind: "ping" | "traceroute") {
    if (!address || running) return;
    setRunning(kind);
    setOutcome(null);
    setShowRaw(false);
    let done = false;
    const pending = traffic.pending(source, effectiveTarget, devices, () => done);
    try {
      if (kind === "ping") {
        const result = await api.ping(source, effectiveTarget, address);
        done = true;
        await pending;
        setOutcome({ kind, result });
        await traffic.ping(result, devices);
      } else {
        const result = await api.traceroute(source, effectiveTarget, address);
        done = true;
        await pending;
        setOutcome({ kind, result });
        await traffic.traceroute(result, devices);
      }
    } catch (e) {
      done = true;
      await pending;
      setOutcome({ kind: "error", message: (e as ApiError).message });
    } finally {
      setRunning(null);
      onFinished();
    }
  }

  return (
    <>
      <section className="card">
        <div className="card-head">
          <h2>Diagnosticare</h2>
        </div>
        <label className="field">
          <span>Sursă</span>
          <select value={source} onChange={(e) => setSource(e.target.value)} disabled={!!running}>
            {containers.map((n) => (
              <option key={n.id} value={n.id}>
                {n.label}
                {devices[n.id] && devices[n.id].container_state !== "running" ? " (oprit)" : ""}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Destinație</span>
          <select value={effectiveTarget} onChange={(e) => setTarget(e.target.value)} disabled={!!running}>
            {targets.map((n) => (
              <option key={n.id} value={n.id}>
                {n.label} · {targetIp(topology, source, n.id)}
              </option>
            ))}
          </select>
        </label>
        {!sourceRunning && Object.keys(devices).length > 0 && (
          <div className="muted small">Sursa trebuie să ruleze pentru a trimite probe.</div>
        )}
        <div className="row-buttons">
          <button className="btn" disabled={disabled || !!running || !sourceRunning} onClick={() => run("ping")}>
            {running === "ping" ? "Ping în curs…" : "Ping"}
          </button>
          <button className="btn" disabled={disabled || !!running || !sourceRunning} onClick={() => run("traceroute")}>
            {running === "traceroute" ? "Traceroute în curs…" : "Traceroute"}
          </button>
        </div>
        <div className="legend small">
          <span><i className="packet-dot packet-request" /> cerere</span>
          <span><i className="packet-dot packet-reply" /> răspuns</span>
          <span><i className="packet-dot packet-ttl" /> TTL expirat</span>
          <span><i className="packet-dot packet-lost" /> pierdut</span>
        </div>
      </section>

      <section className="card" aria-live="polite">
        <div className="card-head">
          <h2>Rezultat</h2>
          {outcome && outcome.kind !== "error" && (
            <span className="muted small">{new Date(outcome.result.observed_at).toLocaleTimeString("ro-RO")}</span>
          )}
        </div>
        {!outcome && !running && <div className="muted small">Rulează un test ca să vezi pachetele pe topologie.</div>}
        {running && !outcome && <div className="muted small">Se așteaptă rezultatul real din container…</div>}
        {outcome?.kind === "error" && <div className="banner banner-err small">{outcome.message}</div>}
        {outcome?.kind === "ping" && (
          <>
            <div className="result-head">
              <span className={`pill ${outcome.result.reachable ? "pill-ok" : "pill-off"}`}>
                {outcome.result.reachable ? "accesibil" : "inaccesibil"}
              </span>
              <span className="mono small">
                {topology.nodes.find((n) => n.id === outcome.result.source_id)?.label} → {outcome.result.target_ip}
              </span>
            </div>
            <div className="kv"><span className="muted">Primite</span><span>{outcome.result.received}/{outcome.result.sent}</span></div>
            <div className="kv"><span className="muted">Pierderi</span><span>{outcome.result.loss_pct}%</span></div>
            <div className="kv">
              <span className="muted">RTT min / med / max</span>
              <span className="mono">
                {ms(outcome.result.rtt_min_ms)} / {ms(outcome.result.rtt_avg_ms)} / {ms(outcome.result.rtt_max_ms)}
              </span>
            </div>
            {outcome.result.timed_out && <div className="muted small">Comanda a atins limita de timp.</div>}
          </>
        )}
        {outcome?.kind === "traceroute" && (
          <>
            <div className="result-head">
              <span className={`pill ${outcome.result.reached ? "pill-ok" : "pill-off"}`}>
                {outcome.result.reached ? "destinație atinsă" : "destinație neatinsă"}
              </span>
              <span className="mono small">→ {outcome.result.target_ip}</span>
            </div>
            {outcome.result.hops.map((h) => (
              <div className="kv mono" key={h.ttl}>
                <span>
                  {h.ttl}. {h.ip ?? "*"} {h.ip && <span className="muted">({nodeByIp(topology, h.ip)?.label ?? "?"})</span>}
                </span>
                <span>{ms(h.rtt_ms)}</span>
              </div>
            ))}
          </>
        )}
        {outcome && outcome.kind !== "error" && (
          <>
            <button className="link small" onClick={() => setShowRaw(!showRaw)}>
              {showRaw ? "Ascunde ieșirea brută" : "Arată ieșirea brută"}
            </button>
            {showRaw && <pre className="raw">{outcome.result.raw_output}</pre>}
          </>
        )}
      </section>
    </>
  );
}
