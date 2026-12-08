import asyncio
import logging
from collections import defaultdict, deque
from dataclasses import dataclass
from time import monotonic

from docker.errors import APIError, NotFound
from fastapi.concurrency import run_in_threadpool

from .topology import NODE_LAYOUT
from .virtualization import ApiError, Lab, docker_session, now

INTERVAL_SECONDS = 5
SAMPLE_LIMIT = 60
EVENT_LIMIT = 100
SOURCE = "pc1"
PROBE_NETWORKS = {"r1": "lan_a", "pc2": "lan_a", "srv1": "lan_b"}
DEVICES = tuple(node_id for node_id, (role, _) in NODE_LAYOUT.items() if role != "switch")
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TrafficReading:
    container_id: str
    started_at: str
    measured_at: float
    observed_at: str
    counters: dict[str, tuple[int | None, int | None]]


@dataclass(frozen=True)
class LabReading:
    observed_at: str
    states: dict[str, str]
    traffic: dict[str, TrafficReading]
    probes: dict[str, tuple[bool, str]]


def byte_count(value: object) -> int | None:
    return value if type(value) is int and value >= 0 else None


def rate(current: int | None, previous: int | None, elapsed: float) -> float | None:
    if current is None or previous is None or current < previous or elapsed <= 0:
        return None
    return (current - previous) / elapsed


def traffic_sample(current: TrafficReading, previous: TrafficReading | None) -> dict:
    same_instance = previous is not None and (
        current.container_id, current.started_at
    ) == (previous.container_id, previous.started_at)
    elapsed = current.measured_at - previous.measured_at if same_instance else 0
    interfaces = []
    for name, (rx, tx) in sorted(current.counters.items()):
        prev_rx, prev_tx = previous.counters.get(name, (None, None)) if same_instance else (None, None)
        interfaces.append({
            "name": name,
            "rx_bytes": rx,
            "tx_bytes": tx,
            "rx_bytes_per_second": rate(rx, prev_rx, elapsed),
            "tx_bytes_per_second": rate(tx, prev_tx, elapsed),
        })
    return {"observed_at": current.observed_at, "interfaces": interfaces}


def read_lab(lab: Lab) -> LabReading:
    topology = lab.topology()
    addresses = {
        node.id: str(next(interface.address.ip for interface in node.interfaces
                          if interface.network == PROBE_NETWORKS[node.id]))
        for node in topology.devices
        if node.id in PROBE_NETWORKS
    }
    states = {}
    traffic = {}
    probes = {}
    with docker_session(4.5) as session:
        containers = defaultdict(list)
        for container in session.containers():
            service = container.attrs["Labels"].get("com.docker.compose.service")
            if service in DEVICES:
                containers[service].append(container)

        for device_id in DEVICES:
            matches = containers[device_id]
            if len(matches) != 1:
                states[device_id] = "unknown" if matches else "missing"
                continue
            container, = matches
            states[device_id] = container.status
            if container.status != "running":
                continue
            try:
                session.call(container.reload)
                states[device_id] = container.status
                if container.status != "running":
                    continue
                stats = session.call(session.client.api.stats, container.id, stream=False, one_shot=True)
            except NotFound:
                states[device_id] = "missing"
                continue
            counters = {
                name: (byte_count(value.get("rx_bytes")), byte_count(value.get("tx_bytes")))
                for name, value in (stats.get("networks") or {}).items()
            }
            if any(rx is not None or tx is not None for rx, tx in counters.values()):
                traffic[device_id] = TrafficReading(
                    container.id, container.attrs["State"]["StartedAt"], monotonic(), now(), counters,
                )

        if states[SOURCE] == "running":
            source, = containers[SOURCE]
            for device_id, address in addresses.items():
                if session.remaining() < 1.15:
                    break
                try:
                    with lab.probe(SOURCE, background=True):
                        code, _ = session.exec(source.id, ["ping", "-4", "-n", "-c", "1", "-W", "1", "-w", "1", address])
                except ApiError as exc:
                    if exc.code == "LAB_BUSY":
                        break
                    raise
                except APIError as exc:
                    if exc.status_code in {404, 409}:
                        states[SOURCE] = "unknown"
                        probes.clear()
                        break
                    raise
                if code in {0, 1}:
                    probes[device_id] = (code == 0, now())

    return LabReading(now(), states, traffic, probes)


class Monitoring:
    def __init__(self, lab: Lab):
        self.lab = lab
        self.reset_revision = lab.reset_revision
        self._clear()

    def _clear(self) -> None:
        self.available = False
        self.observed_at: str | None = None
        self.sampled_revision = self.lab.revision
        self.states: dict[str, str] = {}
        self.previous: dict[str, TrafficReading] = {}
        self.histories = {device_id: deque(maxlen=SAMPLE_LIMIT) for device_id in DEVICES}
        self.reachability: dict[str, tuple[str, str]] = {}
        self.failed_probes: dict[str, int] = {}
        self.active_alerts: dict[tuple[str, str], dict] = {}
        self.events = deque(maxlen=EVENT_LIMIT)
        self.event_number = 0

    def _sync_reset(self) -> None:
        if self.reset_revision != self.lab.reset_revision:
            self._clear()
            self.reset_revision = self.lab.reset_revision

    async def run(self, stopped: asyncio.Event) -> None:
        while not stopped.is_set():
            started = monotonic()
            await run_in_threadpool(self.collect_once)
            delay = max(0, INTERVAL_SECONDS - (monotonic() - started))
            try:
                await asyncio.wait_for(stopped.wait(), timeout=delay)
            except TimeoutError:
                continue

    def collect_once(self) -> None:
        with self.lab.lock:
            self._sync_reset()
            if self.lab.changing:
                return
            revision = self.lab.revision

        try:
            reading = read_lab(self.lab)
        except ApiError as exc:
            with self.lab.lock:
                if revision != self.lab.revision or self.lab.changing:
                    return
                if self.available:
                    logger.warning("Monitorizare NetLab indisponibilă: %s", exc)
                self.available = False
                self.observed_at = now()
                self.reachability.clear()
                self.failed_probes.clear()
                self.previous.clear()
            return

        with self.lab.lock:
            if revision != self.lab.revision or self.lab.changing:
                return
            self._apply(reading)

    def _apply(self, reading: LabReading) -> None:
        if self.sampled_revision != self.lab.revision:
            self.reachability.clear()
            self.sampled_revision = self.lab.revision
        self.available = True
        self.observed_at = reading.observed_at
        for device_id, state in reading.states.items():
            previous_state = self.states.get(device_id)
            if state == "running":
                self._alert(device_id, "CONTAINER_STOPPED", False, reading.observed_at)
            elif state in {"exited", "dead"} or (state == "missing" and previous_state == "running"):
                self._alert(device_id, "CONTAINER_STOPPED", True, reading.observed_at)
            self.states[device_id] = state

        old_source = self.previous.get(SOURCE)
        source = reading.traffic.get(SOURCE)
        if old_source and source and (source.container_id, source.started_at) != (
            old_source.container_id, old_source.started_at
        ):
            self.reachability.clear()
            self.failed_probes.clear()
        for device_id, sample in reading.traffic.items():
            self.histories[device_id].append(traffic_sample(sample, self.previous.get(device_id)))
        self.previous = reading.traffic

        if reading.states[SOURCE] != "running":
            self.reachability.clear()
            self.failed_probes.clear()
            return
        for device_id, (reachable, timestamp) in reading.probes.items():
            self.reachability[device_id] = ("reachable" if reachable else "unreachable", timestamp)
            if reachable:
                self.failed_probes.pop(device_id, None)
                self._alert(device_id, "UNREACHABLE", False, timestamp)
            else:
                failures = min(2, self.failed_probes.get(device_id, 0) + 1)
                self.failed_probes[device_id] = failures
                if failures == 2:
                    self._alert(device_id, "UNREACHABLE", True, timestamp)

    def _alert(self, device_id: str, code: str, active: bool, timestamp: str) -> None:
        key = (device_id, code)
        current = self.active_alerts.get(key)
        if active == (current is not None):
            return
        messages = {
            "CONTAINER_STOPPED": ("Containerul s-a oprit.", "Containerul rulează din nou."),
            "UNREACHABLE": ("Două probe ICMP consecutive au eșuat.", "Proba ICMP a răspuns din nou."),
        }
        self.event_number += 1
        event = {
            "id": self.event_number,
            "device_id": device_id,
            "code": code,
            "status": "open" if active else "resolved",
            "message": messages[code][0 if active else 1],
            "opened_at": current["opened_at"] if current else timestamp,
            "observed_at": timestamp,
        }
        if active:
            self.active_alerts[key] = event
        else:
            del self.active_alerts[key]
        self.events.append(event)

    def metrics(self) -> dict:
        with self.lab.lock:
            self._sync_reset()
            return {
                "available": self.available,
                "observed_at": self.observed_at,
                "interval_seconds": INTERVAL_SECONDS,
                "devices": [
                    {
                        "id": device_id,
                        "container_state": self.states.get(device_id, "unknown") if self.available else "unknown",
                        "stats_available": self.available and device_id in self.previous,
                        "samples": list(self.histories[device_id]),
                    }
                    for device_id in DEVICES
                ],
            }

    def alerts(self) -> dict:
        with self.lab.lock:
            self._sync_reset()
            return {
                "available": self.available,
                "observed_at": self.observed_at,
                "active": list(self.active_alerts.values()),
                "events": list(self.events),
            }

    def update_devices(self, devices: list[dict]) -> list[dict]:
        source_running = any(device["id"] == SOURCE and device["container_state"] == "running" for device in devices)
        with self.lab.lock:
            self._sync_reset()
            # Before the first sample, preserve Stage 3's manual results.
            if self.observed_at is None and source_running:
                return devices
            fresh = self.sampled_revision == self.lab.revision and not self.lab.changing
            results = dict(self.reachability) if fresh and self.available and source_running else {}
        for device in devices:
            if device["id"] in PROBE_NETWORKS:
                state, timestamp = results.get(device["id"], ("unknown", None))
                device.update(reachability=state, reachability_observed_at=timestamp)
        return devices
