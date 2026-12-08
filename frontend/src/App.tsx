import { useCallback, useEffect, useMemo, useState } from "react";
import { api, ApiError } from "./api";
import type { Device, Topology } from "./types";
import { Animator } from "./lib/animator";
import { isContainer } from "./lib/topology";
import { TopologyView } from "./components/TopologyView";
import { NodeDetails } from "./components/NodeDetails";
import { Diagnostics } from "./components/Diagnostics";
import { Monitoring } from "./components/Monitoring";

const POLL_MS = 5000;
const ACTION_LABEL = { start: "Pornire laborator…", stop: "Oprire laborator…", reset: "Resetare laborator…" };

type Health = "checking" | "ok" | "docker" | "backend";

export default function App() {
  const [topology, setTopology] = useState<Topology | null>(null);
  const [devices, setDevices] = useState<Record<string, Device>>({});
  const [health, setHealth] = useState<Health>("checking");
  const [selected, setSelected] = useState("r1");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const animator = useMemo(() => new Animator(), []);

  const refresh = useCallback(async () => {
    try {
      await api.health();
      setHealth("ok");
    } catch (e) {
      const dockerDown = (e as ApiError).status === 503;
      setHealth(dockerDown ? "docker" : "backend");
      setDevices({});
      // Topologia vine din manifest: rămâne vizibilă și cu Docker oprit, cu stările „necunoscut”.
      if (dockerDown) api.topology().then(setTopology).catch(() => undefined);
      return;
    }
    try {
      const [topo, list] = await Promise.all([api.topology(), api.devices()]);
      setTopology(topo);
      setDevices(Object.fromEntries(list.map((d) => [d.id, d])));
    } catch (e) {
      setError((e as ApiError).message);
    }
  }, []);

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, POLL_MS);
    return () => clearInterval(timer);
  }, [refresh]);

  async function act(label: string, run: () => Promise<unknown>) {
    setBusy(label);
    setError(null);
    try {
      await run();
    } catch (e) {
      setError((e as ApiError).message);
    } finally {
      setBusy(null);
      await refresh();
      setRefreshKey((k) => k + 1);
    }
  }

  function labAction(action: "start" | "stop" | "reset") {
    if (
      action === "reset" &&
      !window.confirm(
        "Resetarea recreează containerele și rețelele NetLab. Istoricul temporar (rezultate, metrici, alerte) se pierde. Continui?",
      )
    )
      return;
    act(ACTION_LABEL[action], () => api.lab(action));
  }

  const containers = topology?.nodes.filter(isContainer) ?? [];
  const runningCount = containers.filter((n) => devices[n.id]?.container_state === "running").length;
  const missing = containers.some((n) => devices[n.id]?.container_state === "missing");
  const labState =
    health !== "ok" || !Object.keys(devices).length
      ? { text: "Stare necunoscută", cls: "pill-muted" }
      : runningCount === containers.length
        ? { text: "Laborator pornit", cls: "pill-ok" }
        : missing && runningCount === 0
          ? { text: "Laborator necreat", cls: "pill-muted" }
          : runningCount === 0
            ? { text: "Laborator oprit", cls: "pill-off" }
            : { text: `Parțial: ${runningCount}/${containers.length} pornite`, cls: "pill-warn" };

  return (
    <div className="app">
      <header className="toolbar">
        <div className="brand">
          <span className="logo" aria-hidden="true">⌘</span>
          <h1>NetLab</h1>
          <span className={`pill ${labState.cls}`}>{labState.text}</span>
          <span className="muted small">
            {health === "ok" ? "Docker disponibil" : health === "docker" ? "Docker indisponibil" : health === "backend" ? "Backend indisponibil" : "Verificare…"}
          </span>
        </div>
        <div className="row-buttons">
          {busy && <span className="muted small busy">{busy}</span>}
          <button className="btn" disabled={!!busy || health !== "ok"} onClick={() => labAction("start")}>Pornește</button>
          <button className="btn" disabled={!!busy || health !== "ok"} onClick={() => labAction("stop")}>Oprește</button>
          <button className="btn" disabled={!!busy || health !== "ok"} onClick={() => labAction("reset")}>Resetează</button>
        </div>
      </header>

      {health === "backend" && (
        <div className="banner banner-err">
          Backendul NetLab nu răspunde. Pornește-l din rădăcina repository-ului:{" "}
          <code>.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000</code>
        </div>
      )}
      {health === "docker" && <div className="banner banner-err">Motorul Docker nu este disponibil. Pornește Docker Desktop.</div>}
      {error && (
        <div className="banner banner-err">
          {error} <button className="link" onClick={() => setError(null)}>Închide</button>
        </div>
      )}

      {topology ? (
        <>
          <section className="card topo-card">
            <div className="card-head">
              <h2>Topologie</h2>
              <span className="muted small">Apasă pe un nod pentru detalii</span>
            </div>
            <TopologyView topology={topology} devices={devices} selected={selected} onSelect={setSelected} animator={animator} />
          </section>

          <div className="grid3">
            <NodeDetails
              topology={topology}
              device={devices[selected]}
              nodeId={selected}
              busy={!!busy}
              refreshKey={refreshKey}
              onAction={(id, action) => act(`${action === "start" ? "Pornire" : "Oprire"} ${id.toUpperCase()}…`, () => api.device(id, action))}
            />
            <Diagnostics topology={topology} devices={devices} animator={animator} disabled={!!busy} onFinished={refresh} />
          </div>

          <Monitoring topology={topology} />
        </>
      ) : (
        health === "checking" && <div className="muted">Se încarcă topologia…</div>
      )}
    </div>
  );
}
