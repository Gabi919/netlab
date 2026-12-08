import re
from ipaddress import IPv4Address
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from .topology import Identifier
from .virtualization import ApiError, Lab, docker_session, now, operation_timeout

OUTPUT_LIMIT = 16 * 1024
PING_SUMMARY = re.compile(
    r"^(\d+) packets? transmitted, (\d+) (?:packets? )?received, (?:.*?, )?([\d.]+)% packet loss",
    re.MULTILINE,
)
PING_RTT = re.compile(r"min/avg/max/(?:mdev|stddev)\s*=\s*([\d.]+)/([\d.]+)/([\d.]+)/[\d.]+\s*ms")
TRACE_HOP = re.compile(r"^\s*(\d+)\s+(?:(\d+(?:\.\d+){3})\s+([\d.]+)\s+ms|\*)", re.MULTILINE)


class ProbeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_id: Identifier
    target_id: Identifier
    target_ip: IPv4Address


class PingRequest(ProbeRequest):
    count: Annotated[int, Field(ge=1, le=4, strict=True)] = 4


class TracerouteRequest(ProbeRequest):
    max_hops: Annotated[int, Field(ge=1, le=8, strict=True)] = 8


def parse_ping(output: str, timed_out: bool) -> dict:
    summary = PING_SUMMARY.search(output)
    if summary is None:
        if timed_out:
            raise operation_timeout()
        raise ApiError(502, "DIAGNOSTIC_FAILED", "Ping nu a returnat statistici.")
    sent, received, loss_pct = summary.groups()
    times = PING_RTT.search(output) if int(received) else None
    minimum, average, maximum = map(float, times.groups()) if times else (None, None, None)
    return {
        "sent": int(sent), "received": int(received), "loss_pct": float(loss_pct),
        "rtt_min_ms": minimum, "rtt_avg_ms": average, "rtt_max_ms": maximum,
        "reachable": int(received) > 0,
    }


def parse_traceroute(output: str, target_ip: str, code: int, timed_out: bool) -> dict:
    hops = [
        {"ttl": int(ttl), "ip": ip or None, "rtt_ms": float(rtt) if rtt else None}
        for ttl, ip, rtt in TRACE_HOP.findall(output)
    ]
    if not hops and timed_out:
        raise operation_timeout()
    if not hops or (code != 0 and not timed_out):
        raise ApiError(502, "DIAGNOSTIC_FAILED", "Traceroute nu a returnat un traseu valid.")
    return {"hops": hops, "reached": any(hop["ip"] == target_ip for hop in hops)}


def run_probe(lab: Lab, request: PingRequest | TracerouteRequest) -> dict:
    topology = lab.topology()
    source = lab.node(topology, request.source_id, container_only=True)
    target = lab.node(topology, request.target_id, container_only=True)
    if request.target_ip not in {interface.address.ip for interface in target.interfaces}:
        raise ApiError(422, "INVALID_TARGET_IP", "IP-ul trebuie să aparțină destinației din manifest.", target.id)

    target_ip = str(request.target_ip)
    if isinstance(request, PingRequest):
        seconds = 8
        command = ["ping", "-4", "-n", "-c", str(request.count), "-W", "1", target_ip]
    else:
        seconds = 12
        command = ["traceroute", "-4", "-n", "-q", "1", "-w", "1", "-m", str(request.max_hops), target_ip]

    with lab.probe(source.id), docker_session(seconds) as session:
        container = session.container(source)
        if container is None or container.status != "running":
            raise ApiError(409, "SOURCE_NOT_RUNNING", "Containerul sursă trebuie pornit.", source.id)
        # Keep the command bounded inside the container even if the Engine connection closes.
        command_seconds = int(session.remaining()) - 1
        if command_seconds < 1:
            raise operation_timeout()
        code, raw = session.exec(container.id, ["timeout", "-s", "KILL", str(command_seconds), *command])
        output = raw[:OUTPUT_LIMIT].decode("utf-8", errors="ignore")
        timed_out = code in {137, -9}
        observed_at = now()
        if isinstance(request, PingRequest):
            result = parse_ping(output, timed_out)
            lab.record_ping(target.id, result["reachable"], observed_at)
        else:
            result = parse_traceroute(output, target_ip, code, timed_out)
        return {
            "source_id": source.id, "target_id": target.id, "target_ip": target_ip,
            "timed_out": timed_out, "exit_code": code, "raw_output": output,
            "observed_at": observed_at, **result,
        }
