import { useEffect, useMemo, useRef, useState } from "react";
import {
  CategoryScale,
  Chart,
  Legend,
  LinearScale,
  LineController,
  LineElement,
  PointElement,
  Tooltip,
} from "chart.js";
import { api, ApiError } from "../api";
import type { AlertEvent, AlertsData, MonitoringData, Topology } from "../types";
import { isContainer } from "../lib/topology";

Chart.register(LineController, LineElement, PointElement, LinearScale, CategoryScale, Legend, Tooltip);

const POLL_MS = 5000;

type Status = "loading" | "ok" | "not-implemented" | "error";

export const rate = (v: number | null | undefined) =>
  v == null ? "—" : v >= 1024 * 1024 ? `${(v / 1024 / 1024).toFixed(1)} MB/s` : v >= 1024 ? `${(v / 1024).toFixed(1)} KB/s` : `${Math.round(v)} B/s`;
const bytes = (v: number | null | undefined) =>
  v == null ? "—" : v >= 1024 * 1024 ? `${(v / 1024 / 1024).toFixed(1)} MB` : v >= 1024 ? `${(v / 1024).toFixed(1)} KB` : `${v} B`;
const time = (iso: string | null | undefined) => (iso ? new Date(iso).toLocaleTimeString("ro-RO") : "—");

const CODE_LABEL: Record<string, string> = { CONTAINER_STOPPED: "container oprit", UNREACHABLE: "inaccesibil" };

export function Monitoring({ topology }: { topology: Topology }) {
  const containers = topology.nodes.filter(isContainer);
  const [device, setDevice] = useState(containers.find((n) => n.type === "router")?.id ?? containers[0]?.id ?? "");
  const [data, setData] = useState<MonitoringData | null>(null);
  const [alerts, setAlerts] = useState<AlertsData | null>(null);
  const [status, setStatus] = useState<Status>("loading");
  const [message, setMessage] = useState("");
  const canvas = useRef<HTMLCanvasElement>(null);
  const chart = useRef<Chart | null>(null);

  useEffect(() => {
    let alive = true;
    async function poll() {
      try {
        const [m, a] = await Promise.all([api.monitoring(), api.alerts()]);
        if (!alive) return;
        setData(m);
        setAlerts(a);
        setStatus("ok");
      } catch (e) {
        if (!alive) return;
        const err = e as ApiError;
        setStatus(err.status === 404 ? "not-implemented" : "error");
        setMessage(err.message);
      }
    }
    poll();
    const timer = setInterval(poll, POLL_MS);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, []);

  const entry = data?.devices[device];
  const samples = useMemo(() => entry?.samples ?? [], [entry]);
  // Valorile curente se afișează doar când backendul le marchează disponibile.
  const current = data?.available && entry?.statsAvailable ? samples.at(-1) : undefined;

  useEffect(() => {
    if (!canvas.current) return;
    const muted = getComputedStyle(document.documentElement).getPropertyValue("--text-muted").trim() || "#888";
    if (!chart.current) {
      chart.current = new Chart(canvas.current, {
        type: "line",
        data: {
          labels: [],
          datasets: [
            { label: "RX", data: [], borderColor: "#1D9E75", backgroundColor: "#1D9E75", borderWidth: 2, pointRadius: 0, tension: 0.3, spanGaps: false },
            { label: "TX", data: [], borderColor: "#7F77DD", backgroundColor: "#7F77DD", borderWidth: 2, pointRadius: 0, tension: 0.3, spanGaps: false },
          ],
        },
        options: {
          animation: false,
          maintainAspectRatio: false,
          interaction: { mode: "index", intersect: false },
          plugins: {
            legend: { labels: { color: muted, boxWidth: 10 } },
            tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${rate(c.parsed.y)}` } },
          },
          scales: {
            x: { ticks: { color: muted, maxTicksLimit: 6 }, grid: { display: false } },
            y: { beginAtZero: true, suggestedMax: 1024, ticks: { color: muted, callback: (v) => rate(Number(v)) }, grid: { color: "rgba(136,135,128,.15)" } },
          },
        },
      });
    }
    const c = chart.current;
    c.data.labels = samples.map((s) => time(s.observed_at));
    c.data.datasets[0].data = samples.map((s) => s.rx_rate_bps);
    c.data.datasets[1].data = samples.map((s) => s.tx_rate_bps);
    c.update();
  }, [samples]);

  useEffect(
    () => () => {
      chart.current?.destroy();
      chart.current = null;
    },
    [],
  );

  const label = (id: string | null | undefined) => topology.nodes.find((n) => n.id === id)?.label ?? id ?? "";
  const active = alerts?.active ?? [];
  const recent: AlertEvent[] = [...(alerts?.events ?? [])].reverse().slice(0, 10);

  return (
    <section className="card">
      <div className="card-head">
        <h2>Monitorizare și alerte</h2>
        <label className="inline-field">
          <span className="muted small">Container</span>
          <select value={device} onChange={(e) => setDevice(e.target.value)}>
            {containers.map((n) => (
              <option key={n.id} value={n.id}>{n.label}</option>
            ))}
          </select>
        </label>
      </div>

      {status === "not-implemented" && (
        <div className="banner banner-info small">
          Backendul pornit nu are încă rutele <code>/api/v1/monitoring</code> și <code>/api/v1/alerts</code>. Repornește API-ul
          după actualizarea la versiunea cu etapa 5.
        </div>
      )}
      {status === "error" && <div className="banner banner-err small">Date indisponibile: {message}</div>}
      {status === "ok" && data && !data.available && (
        <div className="banner banner-err small">Docker nu răspunde: valorile curente sunt indisponibile; se afișează istoricul păstrat.</div>
      )}

      <div className="metrics">
        <div className="metric"><div className="muted small">RX</div><div className="metric-v">{rate(current?.rx_rate_bps)}</div></div>
        <div className="metric"><div className="muted small">TX</div><div className="metric-v">{rate(current?.tx_rate_bps)}</div></div>
        <div className="metric"><div className="muted small">Total RX / TX</div><div className="metric-v">{bytes(current?.rx_bytes)} / {bytes(current?.tx_bytes)}</div></div>
        <div className="metric"><div className="muted small">Ultimul eșantion</div><div className="metric-v">{time(samples.at(-1)?.observed_at)}</div></div>
      </div>

      <div className="monitor-grid">
        <div>
          <div className="chart-box">
            <canvas ref={canvas} aria-label={`Trafic RX/TX pentru ${label(device)}`} />
            {status === "ok" && samples.length === 0 && <div className="chart-empty muted small">Niciun eșantion încă.</div>}
            {status !== "ok" && <div className="chart-empty muted small">Fără date</div>}
          </div>
          <div className="muted small">
            B/s, suma interfețelor containerului · eșantion la {data?.intervalSeconds ?? 5} s · prima probă și resetarea contoarelor nu au rată
          </div>
          {current && current.interfaces.length > 1 && (
            <div className="iface-list small">
              {current.interfaces.map((i) => (
                <span key={i.name} className="mono">
                  {i.name}: ↓ {rate(i.rx_bytes_per_second)} · ↑ {rate(i.tx_bytes_per_second)}
                </span>
              ))}
            </div>
          )}
        </div>
        <div>
          <div className="muted small" style={{ marginBottom: 6 }}>Alerte active</div>
          {status === "ok" && active.length === 0 && <div className="muted small">Fără alerte active.</div>}
          {active.map((a) => (
            <div key={"a" + a.id} className="banner banner-err small">
              <strong>{label(a.device_id)}</strong> · {CODE_LABEL[a.code] ?? a.code}: {a.message}
              <div className="mono">din {time(a.opened_at)}</div>
            </div>
          ))}
          <div className="muted small" style={{ margin: "10px 0 4px" }}>Evenimente recente</div>
          <div className="events">
            {recent.map((a) => (
              <div key={"e" + a.id} className="event small">
                <span className="mono muted">{time(a.observed_at)}</span>
                <span className={a.status === "open" ? "err-text" : "ok-text"}>
                  {label(a.device_id)}: {a.message}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
