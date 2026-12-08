from ipaddress import IPv4Address, IPv4Interface, IPv4Network
from pathlib import Path
from typing import Annotated, Literal, Self, TypeVar

from pydantic import BaseModel, ConfigDict, StringConstraints, ValidationError, model_validator

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = PROJECT_ROOT / "infrastructure" / "topology.json"
PROJECT_NAME = "netlab"

NODE_LAYOUT = {
    "pc1": ("client", {"lan_a"}),
    "pc2": ("client", {"lan_a"}),
    "sw1": ("switch", {"lan_a"}),
    "r1": ("router", {"lan_a", "lan_b"}),
    "sw2": ("switch", {"lan_b"}),
    "srv1": ("server", {"lan_b"}),
}
LINK_LAYOUT = {
    frozenset(pair)
    for pair in [("pc1", "sw1"), ("pc2", "sw1"), ("sw1", "r1"), ("r1", "sw2"), ("sw2", "srv1")]
}
Identifier = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]*$")]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ConfigurationError(Exception):
    """NetLab cannot use the supplied configuration."""


class ManifestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Interface(ManifestModel):
    network: Identifier
    address: IPv4Interface
    gateway: IPv4Address | None = None


class Node(ManifestModel):
    id: Identifier
    type: Literal["client", "router", "server", "switch"]
    label: Label
    network: Identifier | None = None
    interfaces: list[Interface]


class Link(ManifestModel):
    id: Identifier
    source: Identifier
    target: Identifier


class Subnet(ManifestModel):
    id: Identifier
    cidr: IPv4Network
    docker_network: Identifier
    ipam_gateway: IPv4Address

    @model_validator(mode="after")
    def check_ipam_gateway(self) -> Self:
        if self.ipam_gateway not in self.cidr or self.ipam_gateway in {
            self.cidr.network_address,
            self.cidr.broadcast_address,
        }:
            raise ValueError(f"{self.id}: rezervarea IPAM {self.ipam_gateway} nu este o adresă utilizabilă în {self.cidr}.")
        return self


T = TypeVar("T", Node, Subnet, Link)


def index_by_id(items: list[T], kind: str) -> dict[str, T]:
    indexed: dict[str, T] = {}
    for item in items:
        if item.id in indexed:
            raise ValueError(f"ID de {kind} duplicat: {item.id}.")
        indexed[item.id] = item
    return indexed


class Topology(ManifestModel):
    nodes: list[Node]
    links: list[Link]
    subnets: list[Subnet]

    @property
    def devices(self) -> list[Node]:
        return [node for node in self.nodes if node.type != "switch"]

    @model_validator(mode="after")
    def validate_layout(self) -> Self:
        nodes = index_by_id(self.nodes, "nod")
        subnets = index_by_id(self.subnets, "subrețea")
        links = index_by_id(self.links, "legătură")

        if nodes.keys() != NODE_LAYOUT.keys():
            raise ValueError("Topologia trebuie să conțină exact nodurile pc1, pc2, sw1, r1, sw2 și srv1.")
        if subnets.keys() != {"lan_a", "lan_b"}:
            raise ValueError("Topologia trebuie să conțină exact subrețelele lan_a și lan_b.")
        if subnets["lan_a"].cidr.overlaps(subnets["lan_b"].cidr):
            raise ValueError("Subrețelele lan_a și lan_b se suprapun.")

        for subnet in subnets.values():
            if subnet.docker_network != f"{PROJECT_NAME}_{subnet.id}":
                raise ValueError(f"{subnet.id}: numele rețelei Docker trebuie să fie {PROJECT_NAME}_{subnet.id}.")

        for link in links.values():
            if link.source not in nodes or link.target not in nodes:
                raise ValueError(f"Legătura {link.id} indică un nod necunoscut.")
        if len(links) != len(LINK_LAYOUT) or {
            frozenset((link.source, link.target)) for link in links.values()
        } != LINK_LAYOUT:
            raise ValueError("Legăturile nu corespund topologiei fixe PC1/PC2–SW1–R1–SW2–SRV1.")

        addresses: dict[IPv4Address, str] = {}
        for node in self.nodes:
            check_node(node, subnets, addresses)

        router_ips = {interface.network: interface.address.ip for interface in nodes["r1"].interfaces}
        for node in self.devices:
            if node.id == "r1":
                continue
            interface, = node.interfaces
            if interface.gateway != router_ips[interface.network]:
                raise ValueError(f"{node.id}: gateway-ul trebuie să fie adresa R1 din {interface.network}.")
        return self


def check_node(node: Node, subnets: dict[str, Subnet], addresses: dict[IPv4Address, str]) -> None:
    expected_type, networks = NODE_LAYOUT[node.id]
    if node.type != expected_type:
        raise ValueError(f"{node.id}: tipul așteptat este {expected_type}.")
    if node.type == "switch":
        if node.interfaces or {node.network} != networks:
            raise ValueError(f"{node.id}: switch-ul trebuie asociat cu {', '.join(sorted(networks))}, fără interfețe IP.")
        return
    if node.network is not None or len(node.interfaces) != len(networks) or {
        interface.network for interface in node.interfaces
    } != networks:
        raise ValueError(f"{node.id}: interfețele trebuie să corespundă rețelelor {', '.join(sorted(networks))}.")

    for interface in node.interfaces:
        subnet = subnets[interface.network]
        address = interface.address
        if address.ip not in subnet.cidr or address.network != subnet.cidr:
            raise ValueError(f"{node.id}: adresa sau prefixul {address} nu corespunde subrețelei {subnet.cidr}.")
        if address.ip in {subnet.cidr.network_address, subnet.cidr.broadcast_address, subnet.ipam_gateway}:
            raise ValueError(f"{node.id}: adresa {address.ip} este rezervată în {subnet.id}.")
        if address.ip in addresses:
            raise ValueError(f"IP duplicat {address.ip} la {addresses[address.ip]} și {node.id}.")
        addresses[address.ip] = node.id

        if node.type == "router" and interface.gateway is not None:
            raise ValueError("R1 folosește rute direct conectate și nu poate avea un gateway implicit.")
        if node.type != "router" and (interface.gateway is None or interface.gateway not in subnet.cidr):
            raise ValueError(f"{node.id}: gateway-ul trebuie să fie o adresă din {subnet.cidr}.")


def load_topology(path: Path = MANIFEST_PATH) -> Topology:
    try:
        return Topology.model_validate_json(path.read_bytes())
    except OSError as exc:
        raise ConfigurationError(f"Manifestul {path} nu poate fi citit: {exc.strerror}.") from exc
    except ValidationError as exc:
        problems = []
        for error in exc.errors(include_url=False, include_context=False, include_input=False):
            location = ".".join(str(part) for part in error["loc"]) or "topologie"
            message = error["msg"].removeprefix("Value error, ")
            problems.append(f"  {location}: {message}")
        raise ConfigurationError(f"Manifest invalid ({path}):\n" + "\n".join(problems)) from exc
