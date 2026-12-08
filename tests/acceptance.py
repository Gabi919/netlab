"""Teste de acceptanță NetLab T01–T09 pe mediul real (API + Docker Desktop).

Rulare din rădăcina repository-ului, cu laboratorul și API-ul pornite:

    .venv/bin/python tests/acceptance.py [--only T03,T04] [--json rezultate.json]

Testul oprește și pornește containere NetLab și resetează laboratorul (T09), deci se rulează
doar când o întrerupere a laboratorului este acceptabilă. Partea din T09 cu Docker oprit și T10
(acces din Windows/LAN, restartul backendului) necesită acțiuni în afara procesului și sunt
descrise în evidența testelor.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
API = "http://127.0.0.1:8000/api/v1"
HEADERS = {"Origin": "http://127.0.0.1:5173"}
COMPOSE = ["docker", "compose", "-p", "netlab", "-f", str(ROOT / "infrastructure" / "compose.yaml")]
CONTAINERS = ("pc1", "pc2", "r1", "srv1")

client = httpx.Client(base_url=API, headers=HEADERS, timeout=80)
results: dict[str, list[tuple[bool, str]]] = {}
current = ""


def check(ok: bool, message: str) -> bool:
    results.setdefault(current, []).append((bool(ok), message))
    print(f"  {'OK  ' if ok else 'EȘEC'}  {message}", flush=True)
    return bool(ok)


def get(path: str):
    return client.get(path)


def post(path: str, body=None):
    return client.post(path, json=body) if body is not None else client.post(path)


def docker(*args: str) -> str:
    return subprocess.run(["docker", *args], capture_output=True, text=True, timeout=60).stdout.strip()


def state(device: str) -> str | None:
    return {d["id"]: d for d in get("/devices").json()}[device].get("container_state")


def device_action(device: str, action: str) -> None:
    response = post(f"/devices/{device}/{action}")
    assert response.status_code == 200, response.text


def probe(kind: str, source: str, target: str, ip: str, **extra):
    """Probă cu reîncercare la 409 LAB_BUSY (colectorul folosește și el PC1)."""
    body = {"source_id": source, "target_id": target, "target_ip": ip, **extra}
    for _ in range(5):
        started = time.monotonic()
        response = post(f"/diagnostics/{kind}", body)
        elapsed = time.monotonic() - started
        if response.status_code == 409 and response.json()["error"]["code"] == "LAB_BUSY" and response.json()["error"]["device_id"]:
            time.sleep(1.2)
            continue
        return response, elapsed
    return response, elapsed


def ping_ok(source: str, target: str, ip: str, attempts: int = 3):
    """Ping 4 probe după stabilizare: reîncearcă de câteva ori înainte de a declara eșec."""
    result = None
    for _ in range(attempts):
        response, _ = probe("ping", source, target, ip, count=4)
        result = response.json()
        if response.status_code == 200 and result["received"] == 4:
            return result
        time.sleep(2)
    return result


def wait_until(predicate, timeout: float, interval: float = 0.5):
    started = time.monotonic()
    while time.monotonic() - started < timeout:
        value = predicate()
        if value:
            return time.monotonic() - started, value
        time.sleep(interval)
    return None, None


def ensure_running():
    response = post("/lab/start")
    assert response.status_code == 200, response.text
    wait_until(lambda: all(state(d) == "running" for d in CONTAINERS), 30)


# ---------------------------------------------------------------- T01


def t01():
    topology = get("/topology").json()
    check(len(topology["nodes"]) == 6, f"API /topology: {len(topology['nodes'])} noduri (așteptat 6)")
    check(len(topology["links"]) == 5, f"API /topology: {len(topology['links'])} legături (așteptat 5)")
    running = docker("ps", "--filter", "label=com.docker.compose.project=netlab", "--format", "{{.Label \"com.docker.compose.service\"}}").split()
    check(sorted(running) == sorted(CONTAINERS), f"Docker: containere pornite {sorted(running)}")
    networks = docker("network", "ls", "--filter", "label=com.docker.compose.project=netlab", "--format", "{{.Name}}").split()
    check(sorted(networks) == ["netlab_lan_a", "netlab_lan_b"], f"Docker: bridge-uri {sorted(networks)}")
    manifest = {s["docker_network"] for s in topology["subnets"]}
    check(manifest == set(networks), "bridge-urile corespund subrețelelor din manifest")
    containers = {n["id"] for n in topology["nodes"] if n["type"] != "switch"}
    check(containers == set(CONTAINERS), "containerele corespund nodurilor non-switch din manifest")


# ---------------------------------------------------------------- T02


def t02():
    for device in CONTAINERS:
        config = get(f"/devices/{device}/config").json()
        observed = config["observed"] or {}
        addresses = sorted(i["address"] for i in observed.get("interfaces", []))
        routes = [f"{r['destination']}→{r['gateway'] or r.get('device')}" for r in observed.get("routes", [])]
        check(not config["differences"], f"{device}: {addresses}, rute {routes}, fără diferențe față de manifest")
    for device in ("sw1", "sw2"):
        config = get(f"/devices/{device}/config").json()
        check(not config["differences"], f"{device}: IPAM {config['observed']['ipam']} corespunde manifestului")

    manifest = json.loads((ROOT / "infrastructure" / "topology.json").read_text())
    before = docker("ps", "-aq", "--filter", "label=com.docker.compose.project=netlab").split()

    def invalid(mutate, label):
        data = json.loads(json.dumps(manifest))
        mutate(data)
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
            json.dump(data, handle)
        run = subprocess.run(
            [sys.executable, "-m", "backend.configure", "--manifest", handle.name, "start"],
            cwd=ROOT, capture_output=True, text=True, timeout=60,
        )
        message = (run.stderr or run.stdout).strip().splitlines()[-1:] or [""]
        check(run.returncode != 0, f"manifest cu {label} respins: {message[0][:110]}")

    def duplicate(data):
        pc2 = next(n for n in data["nodes"] if n["id"] == "pc2")
        pc2["interfaces"][0]["address"] = "192.168.10.10/24"

    def outside(data):
        pc2 = next(n for n in data["nodes"] if n["id"] == "pc2")
        pc2["interfaces"][0]["address"] = "192.168.99.20/24"

    invalid(duplicate, "IP duplicat (PC2 = 192.168.10.10)")
    invalid(outside, "IP în afara subrețelei (PC2 = 192.168.99.20)")
    after = docker("ps", "-aq", "--filter", "label=com.docker.compose.project=netlab").split()
    check(sorted(before) == sorted(after), "niciun container creat sau recreat după manifestele invalide")


# ---------------------------------------------------------------- T03


def t03():
    for target, ip in (("pc2", "192.168.10.20"), ("srv1", "192.168.20.10")):
        result = ping_ok("pc1", target, ip)
        check(result["received"] == 4 and result["loss_pct"] == 0,
              f"Ping PC1 → {target.upper()}: {result['received']}/{result['sent']}, pierderi {result['loss_pct']}%, RTT mediu {result['rtt_avg_ms']} ms")
    response, _ = probe("traceroute", "pc1", "srv1", "192.168.20.10")
    hops = response.json()["hops"]
    check(hops and hops[0]["ip"] == "192.168.10.254",
          f"Traceroute PC1 → SRV1: {' → '.join(h['ip'] or '*' for h in hops)}")


# ---------------------------------------------------------------- T04


def t04():
    device_action("r1", "stop")
    check(state("r1") == "exited", "R1 oprit prin API")
    response, _ = probe("ping", "pc1", "srv1", "192.168.20.10", count=4)
    result = response.json()
    check(result["received"] == 0, f"R1 oprit: PC1 → SRV1 {result['received']}/{result['sent']} (așteptat eșec)")
    result = ping_ok("pc1", "pc2", "192.168.10.20")
    check(result["received"] == 4, f"R1 oprit: PC1 → PC2 {result['received']}/4")
    device_action("r1", "start")
    result = ping_ok("pc1", "srv1", "192.168.20.10")
    check(result["received"] == 4, f"R1 pornit: PC1 → SRV1 {result['received']}/4, fără configurare manuală")
    routes = docker("exec", "netlab-pc1-1", "ip", "-4", "route")
    check("default via 192.168.10.254" in routes, "ruta implicită a PC1 rămâne prin R1")


# ---------------------------------------------------------------- T05


def t05():
    run = subprocess.run(
        [*COMPOSE, "exec", "-T", "pc1", "curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "5",
         "http://192.168.20.10:80"],
        capture_output=True, text=True, timeout=30,
    )
    check(run.stdout.strip() == "200", f"curl PC1 → http://192.168.20.10:80: HTTP {run.stdout.strip()}")


# ---------------------------------------------------------------- T06


def t06():
    def latest():
        devices = {d["id"]: d for d in get("/monitoring").json()["devices"]}
        samples = devices["r1"]["samples"]
        return samples[-1] if samples else None

    # Referința trebuie să fie un eșantion luat după eventuala repornire a R1 din testele anterioare.
    begin = datetime.now().astimezone()
    _, first = wait_until(lambda: (s := latest()) and datetime.fromisoformat(s["observed_at"]) > begin and s, 12)
    totals = lambda s: (sum(i["rx_bytes"] for i in s["interfaces"]), sum(i["tx_bytes"] for i in s["interfaces"]))
    rx0, tx0 = totals(first)
    for _ in range(3):
        probe("ping", "pc1", "srv1", "192.168.20.10", count=4)
    _, sample = wait_until(lambda: (s := latest()) and s["observed_at"] != first["observed_at"] and s, 12)
    time.sleep(6)
    sample = latest()
    rx1, tx1 = totals(sample)
    check(rx1 > rx0 and tx1 > tx0, f"R1 după trafic: RX {rx0} → {rx1} B, TX {tx0} → {tx1} B")

    data = get("/monitoring").json()
    negatives, checked, mismatches, nulls_after_reset = 0, 0, [], 0
    for device in data["devices"]:
        samples = device["samples"]
        for a, b in zip(samples, samples[1:]):
            ta = datetime.fromisoformat(a["observed_at"]).timestamp()
            tb = datetime.fromisoformat(b["observed_at"]).timestamp()
            prev = {i["name"]: i for i in a["interfaces"]}
            for iface in b["interfaces"]:
                for key in ("rx", "tx"):
                    rate = iface[f"{key}_bytes_per_second"]
                    if rate is not None and rate < 0:
                        negatives += 1
                    old = prev.get(iface["name"])
                    if old is None:
                        continue
                    diff = iface[f"{key}_bytes"] - old[f"{key}_bytes"]
                    if diff < 0:
                        nulls_after_reset += rate is None
                        if rate is not None:
                            mismatches.append(f"{device['id']}/{iface['name']} contor resetat cu rată {rate}")
                        continue
                    if rate is None:
                        continue
                    expected = diff / (tb - ta)
                    checked += 1
                    if abs(rate - expected) > max(2.0, 0.15 * expected):
                        mismatches.append(f"{device['id']}/{iface['name']} {key}: {rate:.1f} vs {expected:.1f}")
        if samples:
            first_sample = samples[0]
            check(all(i["rx_bytes_per_second"] is None for i in first_sample["interfaces"]) or len(samples) == 60,
                  f"{device['id']}: prima probă din istoric fără rată (sau istoric plin, 60 eșantioane)")
    check(negatives == 0, f"nicio rată negativă în {sum(len(d['samples']) for d in data['devices'])} eșantioane")
    check(checked > 0 and not mismatches,
          f"rate = diferență / interval în {checked} perechi verificate; contoare resetate tratate ca rată lipsă: "
          f"{nulls_after_reset} cazuri" + (f"; abateri: {mismatches[:3]}" if mismatches else ""))


# ---------------------------------------------------------------- T07


def t07():
    def alert(device, code, status="open"):
        events = get("/alerts").json()
        pool = events["active"] if status == "open" else events["events"]
        return next((e for e in pool if e["device_id"] == device and e["code"] == code and e["status"] == status), None)

    stopped_at = time.monotonic()
    device_action("srv1", "stop")
    seconds, _ = wait_until(lambda: state("srv1") != "running", 10)
    check(seconds is not None and seconds <= 10, f"oprire SRV1: starea /devices actualizată în {seconds:.1f} s (≤ 10 s)" if seconds is not None else "starea SRV1 nu s-a actualizat în 10 s")
    seconds, event = wait_until(lambda: alert("srv1", "UNREACHABLE"), 20)
    since = time.monotonic() - stopped_at
    check(event is not None and since <= 15, f"alertă UNREACHABLE pentru SRV1 după {since:.1f} s (≤ 15 s)" if event else "alerta UNREACHABLE nu a apărut în 20 s")
    check(alert("srv1", "CONTAINER_STOPPED") is not None, "alertă CONTAINER_STOPPED pentru SRV1 deschisă")
    devices = {d["id"]: d for d in get("/devices").json()}
    check(devices["srv1"]["reachability"] in ("unreachable", "unknown"), f"SRV1 reachability={devices['srv1']['reachability']}, container_state={devices['srv1']['container_state']}")

    started_at = time.monotonic()
    device_action("srv1", "start")
    seconds, event = wait_until(lambda: alert("srv1", "UNREACHABLE", "resolved") if not alert("srv1", "UNREACHABLE") else None, 20)
    check(event is not None, f"alerta UNREACHABLE închisă după prima probă reușită ({time.monotonic() - started_at:.1f} s)")
    check(alert("srv1", "CONTAINER_STOPPED") is None, "alerta CONTAINER_STOPPED închisă după pornire")
    active = get("/alerts").json()["active"]
    check(not active, f"nicio alertă activă după recuperare ({len(active)})")

    device_action("pc1", "stop")
    time.sleep(7)
    devices = {d["id"]: d for d in get("/devices").json()}
    dependent = {k: devices[k]["reachability"] for k in ("pc2", "r1", "srv1")}
    check(all(v == "unknown" for v in dependent.values()), f"PC1 oprit: accesibilitatea probelor dependente {dependent}")
    alerts = get("/alerts").json()["active"]
    check(not any(a["code"] == "UNREACHABLE" for a in alerts), "PC1 oprit nu deschide alerte false de inaccesibilitate")
    device_action("pc1", "start")
    wait_until(lambda: state("pc1") == "running", 10)


# ---------------------------------------------------------------- T08


def t08():
    def expect(response, status, label, elapsed=None):
        body = response.json()
        code = body.get("error", {}).get("code")
        suffix = f", {elapsed:.1f} s" if elapsed is not None else ""
        check(response.status_code == status, f"{label}: HTTP {response.status_code} {code} (așteptat {status}{suffix})")

    expect(get("/devices/necunoscut/config"), 404, "ID necunoscut /devices/necunoscut/config")
    expect(post("/devices/necunoscut/start"), 404, "ID necunoscut POST /devices/necunoscut/start")
    started = time.monotonic()
    response = post("/diagnostics/ping", {"source_id": "pc1", "target_id": "srv1", "target_ip": "8.8.8.8", "count": 4})
    expect(response, 422, "IP extern 8.8.8.8", time.monotonic() - started)
    response = post("/diagnostics/ping", {"source_id": "pc1", "target_id": "srv1", "target_ip": "192.168.20.10", "count": 100})
    expect(response, 422, "count=100")
    response = post("/diagnostics/traceroute", {"source_id": "pc1", "target_id": "srv1", "target_ip": "192.168.20.10", "max_hops": 30})
    expect(response, 422, "max_hops=30")
    response = post("/diagnostics/ping", {"source_id": "pc1", "target_id": "sw1", "target_ip": "192.168.10.1"})
    expect(response, 422, "acțiune pe bridge (țintă SW1)")
    response = post("/diagnostics/ping", {"source_id": "pc1", "target_id": "srv1", "target_ip": "192.168.20.10", "command": "rm -rf /"})
    expect(response, 422, "câmp suplimentar (comandă arbitrară)")

    device_action("pc2", "stop")
    started = time.monotonic()
    response = post("/diagnostics/ping", {"source_id": "pc2", "target_id": "srv1", "target_ip": "192.168.20.10"})
    expect(response, 409, "sursă oprită (PC2)", time.monotonic() - started)
    device_action("pc2", "start")

    response, elapsed = probe("ping", "pc1", "srv1", "192.168.20.10", count=4)
    check(response.status_code == 200 and elapsed <= 10, f"Ping 4 probe limitat în timp: {elapsed:.1f} s (limită 8 s + overhead)")
    device_action("r1", "stop")
    response, elapsed = probe("traceroute", "pc1", "srv1", "192.168.20.10", max_hops=8)
    check(response.status_code == 200 and elapsed <= 14, f"Traceroute cu R1 oprit limitat în timp: {elapsed:.1f} s (limită 12 s), reached={response.json().get('reached')}")
    device_action("r1", "start")


# ---------------------------------------------------------------- T09 (resetare și start/stop)


def t09():
    other = "netlab-t09-alt-proiect"
    docker("rm", "-f", other)
    docker("run", "-d", "--name", other, "--label", "com.docker.compose.project=alt-proiect", "alpine:3.22", "sleep", "600")
    other_id = docker("inspect", "-f", "{{.Id}}", other)
    before = {s: docker("inspect", "-f", "{{.Id}}", f"netlab-{s}-1") for s in CONTAINERS}

    response = post("/lab/reset")
    check(response.status_code == 200, f"POST /lab/reset: HTTP {response.status_code} {response.json()}")
    after = {s: docker("inspect", "-f", "{{.Id}}", f"netlab-{s}-1") for s in CONTAINERS}
    check(all(before[s] != after[s] for s in CONTAINERS), "containerele NetLab au fost recreate")
    check(all(state(s) == "running" for s in CONTAINERS), "toate containerele NetLab rulează după resetare")
    check(docker("inspect", "-f", "{{.Id}} {{.State.Running}}", other) == f"{other_id} true",
          "containerul din alt proiect (alt-proiect) a rămas neatins și pornit")
    samples = max(len(d["samples"]) for d in get("/monitoring").json()["devices"])
    check(samples <= 2, f"istoricul temporar golit la resetare ({samples} eșantioane după resetare)")
    result = ping_ok("pc1", "srv1", "192.168.20.10")
    check(result["received"] == 4, "conectivitatea PC1 → SRV1 revine după resetare")
    docker("rm", "-f", other)

    coherent = True
    for cycle in range(3):
        stop = post("/lab/stop")
        stopped = all(state(s) == "exited" for s in CONTAINERS)
        start = post("/lab/start")
        running = all(state(s) == "running" for s in CONTAINERS)
        coherent &= stop.status_code == 200 and start.status_code == 200 and stopped and running
    check(coherent, "3 cicluri stop/start: stările API și Docker coerente la fiecare pas")
    for cycle in range(2):
        device_action("r1", "stop")
        device_action("r1", "stop")
        down = state("r1") == "exited"
        device_action("r1", "start")
        device_action("r1", "start")
        coherent &= down and state("r1") == "running"
    check(coherent, "stop/start repetat pe R1 (inclusiv comenzi duplicate) rămâne coerent")
    result = ping_ok("pc1", "srv1", "192.168.20.10")
    check(result["received"] == 4, "conectivitatea finală PC1 → SRV1 4/4")


TESTS = {"T01": t01, "T02": t02, "T03": t03, "T04": t04, "T05": t05, "T06": t06, "T07": t07, "T08": t08, "T09": t09}


def main() -> int:
    global current
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", help="ex. T03,T04")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    selected = args.only.split(",") if args.only else list(TESTS)

    health = get("/health")
    if health.status_code != 200:
        print("API-ul sau Docker nu sunt disponibile:", health.text)
        return 2
    ensure_running()
    for test_id in selected:
        current = test_id
        print(f"== {test_id}", flush=True)
        try:
            TESTS[test_id]()
        except Exception as exc:  # un test întrerupt nu oprește restul
            check(False, f"excepție: {exc!r}")
            ensure_running()

    print("\nRezumat")
    for test_id in selected:
        checks = results.get(test_id, [])
        passed = all(ok for ok, _ in checks) and checks
        print(f"  {test_id}: {'TRECUT' if passed else 'EȘUAT'} ({sum(ok for ok, _ in checks)}/{len(checks)})")
    if args.json:
        args.json.write_text(json.dumps({k: [{"ok": ok, "message": m} for ok, m in v] for k, v in results.items()}, ensure_ascii=False, indent=2))
    return 0 if all(ok for checks in results.values() for ok, _ in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
