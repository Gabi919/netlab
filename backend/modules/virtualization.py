import json
from contextlib import contextmanager
from datetime import datetime, timezone
from threading import Condition
from time import monotonic

import docker
from docker.errors import APIError, DockerException, ImageNotFound
from requests.exceptions import RequestException, Timeout

from .configuration import (
    COMPOSE,
    DockerCommandTimeout,
    compare_device_configuration,
    expected_device_configuration,
    read_compose_configuration,
    run_docker,
)
from .topology import PROJECT_NAME, ConfigurationError, Node, Topology, load_topology

SOCKET = "unix:///var/run/docker.sock"
LOCAL_COMPOSE = ("docker", "--host", SOCKET, *COMPOSE[1:])
PROJECT_LABEL = f"com.docker.compose.project={PROJECT_NAME}"
CONFIG_HASH_LABEL = "com.docker.compose.config-hash"


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, device_id: str | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.device_id = device_id


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def docker_unavailable() -> ApiError:
    return ApiError(503, "DOCKER_UNAVAILABLE", "Motorul Docker nu este disponibil.")


def operation_timeout() -> ApiError:
    return ApiError(504, "TIMEOUT", "Operațiunea a depășit limita de timp.")


class DockerSession:
    def __init__(self, seconds: float):
        self.deadline = monotonic() + seconds
        # The local Engine supports this API, and construction does not contact the daemon.
        self.client = docker.DockerClient(base_url=SOCKET, version="1.44", timeout=seconds)

    def remaining(self) -> float:
        seconds = self.deadline - monotonic()
        if seconds <= 0:
            raise operation_timeout()
        return seconds

    def call(self, operation, *args, **kwargs):
        self.client.api.timeout = self.remaining()
        return operation(*args, **kwargs)

    def containers(self, service_id: str | None = None):
        # Built images also carry project and service labels. Compose adds the config hash to its containers.
        labels = [PROJECT_LABEL, CONFIG_HASH_LABEL]
        if service_id is not None:
            labels.append(f"com.docker.compose.service={service_id}")
        containers = self.call(self.client.containers.list, all=True, sparse=True, filters={"label": labels})
        return [
            container for container in containers
            if container.attrs.get("Labels", {}).get("com.docker.compose.oneoff", "").lower() != "true"
        ]

    def container(self, node: Node):
        containers = self.containers(node.id)
        if len(containers) > 1:
            raise ApiError(409, "AMBIGUOUS_DEVICE", "Există mai multe containere pentru dispozitiv.", node.id)
        return next(iter(containers), None)

    def networks(self):
        return {
            network.name: network
            for network in self.call(self.client.networks.list, filters={"label": [PROJECT_LABEL, "com.docker.compose.network"]})
        }

    def stop(self, container) -> None:
        # Docker SDK adds the daemon's grace period to the HTTP timeout.
        remaining = self.remaining()
        grace = min(5, int(remaining / 2))
        self.client.api.timeout = remaining - grace
        container.stop(timeout=grace)

    def compose(self, *args: str) -> None:
        try:
            run_docker(*LOCAL_COMPOSE, *args, timeout=self.remaining())
        except DockerCommandTimeout as exc:
            raise operation_timeout() from exc
        except ConfigurationError as exc:
            # Distinguish a failed Compose action from a daemon that went away mid-request.
            self.call(self.client.ping)
            raise ApiError(502, "COMPOSE_FAILED", str(exc)) from exc

    def exec(self, container_id: str, command: list[str]) -> tuple[int, bytes]:
        api = self.client.api
        job = self.call(api.exec_create, container_id, command, environment={"LC_ALL": "C"})["Id"]
        output = self.call(api.exec_start, job)
        code = self.call(api.exec_inspect, job)["ExitCode"]
        if code is None:
            raise operation_timeout()
        return code, output


@contextmanager
def docker_session(seconds: float):
    session = DockerSession(seconds)
    try:
        yield session
    except Timeout as exc:
        raise operation_timeout() from exc
    except APIError as exc:
        if exc.status_code in {404, 409}:
            raise ApiError(409, "STATE_CHANGED", "Resursa Docker și-a schimbat starea. Încearcă din nou.") from exc
        if exc.status_code == 503:
            raise docker_unavailable() from exc
        raise ApiError(502, "DOCKER_ERROR", "Motorul Docker a refuzat operațiunea.") from exc
    except (DockerException, RequestException) as exc:
        raise docker_unavailable() from exc
    finally:
        session.client.close()


class Lab:
    def __init__(self):
        self.lock = Condition()
        self.changing = False
        self.revision = 0
        self.reset_revision = 0
        self.active_sources: set[str] = set()
        self.background_sources: set[str] = set()
        self.last_ping: dict[str, tuple[str, str]] = {}

    def topology(self) -> Topology:
        try:
            return load_topology()
        except ConfigurationError as exc:
            raise ApiError(422, "INVALID_CONFIGURATION", str(exc)) from exc

    @staticmethod
    def node(topology: Topology, device_id: str, *, container_only: bool = False) -> Node:
        for node in topology.nodes:
            if node.id == device_id:
                if container_only and node.type == "switch":
                    raise ApiError(422, "BRIDGE_ACTION", "Acțiunea este disponibilă doar pentru containere.", device_id)
                return node
        raise ApiError(404, "DEVICE_NOT_FOUND", "Dispozitivul nu există în manifest.", device_id)

    @contextmanager
    def mutation(self):
        with self.lock:
            if self.changing or self.active_sources - self.background_sources:
                raise ApiError(409, "LAB_BUSY", "O operațiune NetLab este deja în curs.")
            self.changing = True
            self.revision += 1
        try:
            with self.lock:
                # A pending mutation prevents new probes and lets the current 1 s background probe finish.
                if not self.lock.wait_for(lambda: not self.background_sources, timeout=1.5):
                    raise ApiError(409, "LAB_BUSY", "Sonda de monitorizare este încă în curs.")
            yield
        finally:
            with self.lock:
                self.last_ping.clear()
                self.changing = False

    @contextmanager
    def probe(self, source_id: str, *, background: bool = False):
        with self.lock:
            if self.changing or source_id in self.active_sources:
                raise ApiError(409, "LAB_BUSY", "Sursa este ocupată sau laboratorul este în curs de modificare.", source_id)
            self.active_sources.add(source_id)
            if background:
                self.background_sources.add(source_id)
        try:
            yield
        finally:
            with self.lock:
                self.active_sources.remove(source_id)
                if background:
                    self.background_sources.remove(source_id)
                    self.lock.notify_all()

    def record_ping(self, target_id: str, reachable: bool, observed_at: str) -> None:
        with self.lock:
            self.last_ping[target_id] = ("reachable" if reachable else "unreachable", observed_at)

    def health(self) -> dict:
        try:
            with docker_session(3) as session:
                if not session.call(session.client.ping):
                    raise docker_unavailable()
        except ApiError as exc:
            raise docker_unavailable() from exc
        return {"status": "ok", "docker": "available"}

    def change_lab(self, action: str) -> dict:
        with self.mutation(), docker_session(60) as session:
            if action in {"start", "reset"}:
                try:
                    config = read_compose_configuration(self.topology())
                except DockerCommandTimeout as exc:
                    raise operation_timeout() from exc
                except ConfigurationError as exc:
                    raise ApiError(422, "INVALID_CONFIGURATION", str(exc)) from exc
                images = {service.get("image") for service in config["services"].values()}
                if None in images:
                    raise ApiError(422, "INVALID_CONFIGURATION", "Fiecare serviciu Compose trebuie să aibă o imagine.")
                for image in sorted(images):
                    try:
                        session.call(session.client.images.get, image)
                    except ImageNotFound as exc:
                        raise ApiError(409, "LAB_IMAGES_MISSING", "Construiește imaginile NetLab înainte de pornire.") from exc
            session.call(session.client.ping)
            if action == "reset":
                session.compose("down", "--timeout", "8")
            if action == "stop":
                session.compose("stop", "--timeout", "8")
            else:
                session.compose("up", "-d", "--no-build", "--wait", "--wait-timeout", "30")
            if action == "reset":
                with self.lock:
                    self.reset_revision += 1
        return {"action": action, "status": "stopped" if action == "stop" else "running"}

    def change_device(self, device_id: str, action: str) -> dict:
        node = self.node(self.topology(), device_id, container_only=True)
        with self.mutation(), docker_session(10) as session:
            container = session.container(node)
            if container is None:
                raise ApiError(409, "DEVICE_NOT_CREATED", "Pornește laboratorul pentru a crea dispozitivul.", node.id)
            if action == "start" and container.status != "running":
                session.call(container.start)
            if action == "stop" and container.status not in {"created", "exited"}:
                session.stop(container)
            session.call(container.reload)
            state = container.status
        return {"id": device_id, "action": action, "container_state": state, "observed_at": now()}

    def devices(self) -> list[dict]:
        topology = self.topology()
        subnet_by_id = {subnet.id: subnet for subnet in topology.subnets}
        with self.lock:
            reachability = dict(self.last_ping)
        with docker_session(10) as session:
            networks = session.networks()
            devices = []
            for node in topology.nodes:
                device = {"id": node.id, "type": node.type, "label": node.label, "observed_at": now()}
                if node.type == "switch":
                    exists = subnet_by_id[node.network].docker_network in networks
                    device.update(network_state="present" if exists else "missing")
                else:
                    container = session.container(node)
                    state = container.status if container else "missing"
                    status, measured_at = reachability.get(node.id, ("unknown", None))
                    if state != "running":
                        status, measured_at = "unknown", None
                    device.update(container_state=state, reachability=status, reachability_observed_at=measured_at)
                devices.append(device)
            return devices

    def device_configuration(self, device_id: str) -> dict:
        topology = self.topology()
        node = self.node(topology, device_id)
        with docker_session(10) as session:
            if node.type == "switch":
                subnet = next(subnet for subnet in topology.subnets if subnet.id == node.network)
                expected = subnet.model_dump(mode="json", exclude={"id"})
                network = session.networks().get(subnet.docker_network)
                observed_ipam = network.attrs["IPAM"]["Config"] if network else []
                observed = None
                if network:
                    observed = {"docker_network": network.name, "ipam": observed_ipam}
                differences = []
                if network and observed_ipam != [{"Subnet": str(subnet.cidr), "Gateway": str(subnet.ipam_gateway)}]:
                    differences.append("IPAM-ul rețelei Docker diferă.")
                return {"id": node.id, "expected": expected, "observed": observed, "differences": differences}

            container = session.container(node)
            if container is None or container.status != "running":
                return {"id": node.id, "expected": expected_device_configuration(topology, node),
                        "observed": None, "differences": []}
            session.call(container.reload)

            def read_json(*command: str):
                code, output = session.exec(container.id, list(command))
                if code != 0:
                    raise ApiError(502, "CONFIG_READ_FAILED", "Nu pot citi configurația IPv4.", node.id)
                try:
                    return json.loads(output)
                except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                    raise ApiError(502, "CONFIG_READ_FAILED", "Datele IPv4 din container sunt invalide.", node.id) from exc

            links = read_json("ip", "-j", "address", "show")
            routes = read_json("ip", "-j", "-4", "route", "show", "table", "main")
            forwarding = None
            if node.type == "router":
                code, value = session.exec(container.id, ["cat", "/proc/sys/net/ipv4/ip_forward"])
                if code != 0:
                    raise ApiError(502, "CONFIG_READ_FAILED", "Nu pot citi forwarding-ul IPv4.", node.id)
                forwarding = value.strip() == b"1"
            return compare_device_configuration(
                topology, node, container.attrs["NetworkSettings"]["Networks"], links, routes, forwarding,
            )
