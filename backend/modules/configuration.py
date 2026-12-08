import json
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

from .topology import (
    MANIFEST_PATH,
    PROJECT_NAME,
    PROJECT_ROOT,
    ConfigurationError,
    Node,
    Topology,
    load_topology,
)

COMPOSE = (
    "docker", "compose", "--project-name", PROJECT_NAME,
    "--file", str(PROJECT_ROOT / "infrastructure" / "compose.yaml"),
)


class DockerCommandTimeout(ConfigurationError):
    pass


def run_docker(*args: str, timeout: float = 15) -> str:
    try:
        result = subprocess.run(
            args, cwd=PROJECT_ROOT, capture_output=True, encoding="utf-8",
            errors="replace", timeout=timeout, check=True,
        )
    except FileNotFoundError as exc:
        raise ConfigurationError("Comanda docker nu este disponibilă în acest terminal.") from exc
    except subprocess.TimeoutExpired as exc:
        raise DockerCommandTimeout(f"Comanda Docker a depășit limita de {timeout:g} de secunde.") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or f"cod {exc.returncode}").strip()
        raise ConfigurationError(f"Comanda Docker a eșuat: {detail}") from exc
    return result.stdout


def docker_json(*args: str) -> Any:
    try:
        return json.loads(run_docker(*args))
    except json.JSONDecodeError as exc:
        raise ConfigurationError("Comanda Docker nu a returnat date JSON valide.") from exc


def validate_compose(topology: Topology, config: dict[str, Any]) -> None:
    services = config.get("services", {})
    networks = config.get("networks", {})
    if config.get("name") != PROJECT_NAME:
        raise ConfigurationError(f"Proiectul Compose trebuie să se numească {PROJECT_NAME}.")
    if set(services) != {node.id for node in topology.devices}:
        raise ConfigurationError("Serviciile Compose trebuie să fie exact pc1, pc2, r1 și srv1.")
    if set(networks) != {subnet.id for subnet in topology.subnets}:
        raise ConfigurationError("Rețelele Compose trebuie să fie exact lan_a și lan_b.")

    for subnet in topology.subnets:
        network = networks[subnet.id]
        if network.get("name") != subnet.docker_network or network.get("driver") != "bridge" or network.get("external"):
            raise ConfigurationError(f"{subnet.id}: Compose trebuie să creeze bridge-ul {subnet.docker_network}.")
        expected_ipam = [{"subnet": str(subnet.cidr), "gateway": str(subnet.ipam_gateway)}]
        actual_ipam = network.get("ipam", {}).get("config", [])
        if actual_ipam != expected_ipam:
            raise ConfigurationError(
                f"{subnet.id}: IPAM din Compose trebuie să declare {subnet.cidr} cu rezervarea {subnet.ipam_gateway}."
            )

    for node in topology.devices:
        service = services[node.id]
        attachments = service.get("networks", {})
        if set(attachments) != {interface.network for interface in node.interfaces}:
            raise ConfigurationError(f"{node.id}: rețelele Compose nu corespund manifestului.")
        for interface in node.interfaces:
            expected_ip = str(interface.address.ip)
            if (attachments[interface.network] or {}).get("ipv4_address") != expected_ip:
                raise ConfigurationError(f"{node.id}: IP-ul Compose din {interface.network} trebuie să fie {expected_ip}.")

        if node.type == "router":
            if str(service.get("sysctls", {}).get("net.ipv4.ip_forward")) != "1":
                raise ConfigurationError("r1: Compose trebuie să activeze net.ipv4.ip_forward.")
            continue

        interface, = node.interfaces
        environment = service.get("environment", {})
        if environment.get("NETLAB_ADDRESS") != str(interface.address.ip):
            raise ConfigurationError(f"{node.id}: NETLAB_ADDRESS din Compose nu corespunde manifestului.")
        if environment.get("NETLAB_GATEWAY") != str(interface.gateway):
            raise ConfigurationError(f"{node.id}: NETLAB_GATEWAY din Compose nu corespunde manifestului.")


def read_compose_configuration(topology: Topology) -> dict[str, Any]:
    config = docker_json(*COMPOSE, "config", "--format", "json")
    validate_compose(topology, config)
    return config


def validate_configuration(path: Path = MANIFEST_PATH) -> Topology:
    topology = load_topology(path)
    read_compose_configuration(topology)
    return topology


def start_lab(path: Path = MANIFEST_PATH, *, build: bool = False) -> None:
    validate_configuration(path)
    build_option = "--build" if build else "--no-build"
    run_docker(*COMPOSE, "up", "-d", build_option, "--wait", "--wait-timeout", "30", timeout=300)


def inspect_device(topology: Topology, node: Node) -> dict[str, Any]:
    container_ids = run_docker(*COMPOSE, "ps", "-q", "--status", "running", node.id).splitlines()
    if len(container_ids) != 1:
        raise ConfigurationError(f"{node.id}: este necesar exact un container pornit.")
    container_id, = container_ids
    networks = docker_json("docker", "inspect", "--format", "{{json .NetworkSettings.Networks}}", container_id)
    links = docker_json("docker", "exec", container_id, "ip", "-j", "address", "show")
    routes = docker_json("docker", "exec", container_id, "ip", "-j", "-4", "route", "show", "table", "main")


    forwarding = None
    if node.type == "router":
        forwarding = run_docker(
            "docker", "exec", container_id, "cat", "/proc/sys/net/ipv4/ip_forward"
        ).strip() == "1"
    return compare_device_configuration(topology, node, networks, links, routes, forwarding)


def expected_device_configuration(topology: Topology, node: Node) -> dict[str, Any]:
    docker_names = {subnet.id: subnet.docker_network for subnet in topology.subnets}
    expected_interfaces = [
        {"network": docker_names[interface.network], "address": str(interface.address)}
        for interface in node.interfaces
    ]
    expected_routes = [
        {"network": docker_names[interface.network], "destination": str(interface.address.network), "gateway": None}
        for interface in node.interfaces
    ]
    for interface in node.interfaces:
        if interface.gateway is not None:
            expected_routes.append({
                "network": docker_names[interface.network],
                "destination": "default",
                "gateway": str(interface.gateway),
            })

    expected = {"interfaces": expected_interfaces, "routes": expected_routes}
    if node.type == "router":
        expected["ipv4_forwarding"] = True
    return expected


def compare_device_configuration(
    topology: Topology,
    node: Node,
    networks: dict,
    links: list,
    routes: list,
    forwarding: bool | None,
) -> dict[str, Any]:
    name_by_mac = {data["MacAddress"]: name for name, data in networks.items() if data.get("MacAddress")}
    network_by_device = {link["ifname"]: name_by_mac.get(link.get("address")) for link in links}
    observed_interfaces = [
        {
            "network": network_by_device[link["ifname"]],
            "address": f"{address['local']}/{address['prefixlen']}",
            "device": link["ifname"],
        }
        for link in links
        for address in link.get("addr_info", [])
        if address["family"] == "inet" and address["scope"] != "host"
    ]
    observed_routes = [
        {
            "network": network_by_device.get(route.get("dev")),
            "destination": route["dst"],
            "gateway": route.get("gateway"),
            "device": route.get("dev"),
        }
        for route in routes
    ]
    expected = expected_device_configuration(topology, node)
    expected_interfaces = expected["interfaces"]
    expected_routes = expected["routes"]
    observed = {"interfaces": observed_interfaces, "routes": observed_routes}
    differences = []
    if set(networks) != {interface["network"] for interface in expected_interfaces}:
        differences.append("Atașamentele la rețelele Docker diferă.")
    if Counter((i["network"], i["address"]) for i in expected_interfaces) != Counter(
        (i["network"], i["address"]) for i in observed_interfaces
    ):
        differences.append("Adresele sau prefixele IPv4 diferă.")
    if Counter((r["network"], r["destination"], r["gateway"]) for r in expected_routes) != Counter(
        (r["network"], r["destination"], r["gateway"]) for r in observed_routes
    ):
        differences.append("Rutele IPv4 din tabela principală diferă.")
    if node.type == "router":
        observed["ipv4_forwarding"] = forwarding
        if not observed["ipv4_forwarding"]:
            differences.append("Forwarding-ul IPv4 este oprit.")

    return {"id": node.id, "expected": expected, "observed": observed, "differences": differences}
