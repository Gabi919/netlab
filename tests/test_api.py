import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from httpx import ASGITransport, AsyncClient

from backend.main import create_app
from backend.modules.diagnostics import parse_ping, parse_traceroute
from backend.modules.virtualization import ApiError, Lab

SYS = "/api/v1"
PROBE = {"source_id": "pc1", "target_id": "srv1", "target_ip": "192.168.20.10"}


class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.lab = Lab()
        self.client = await self.enterAsyncContext(
            AsyncClient(transport=ASGITransport(app=create_app(self.lab)), base_url="http://127.0.0.1:8000")
        )

    async def test_only_allows_manifest_targets_and_bounded_requests(self):
        cases = [
            ({"source_id": "unknown"}, 404, "DEVICE_NOT_FOUND"),
            ({"source_id": "sw1"}, 422, "BRIDGE_ACTION"),
            ({"target_ip": "192.0.2.1"}, 422, "INVALID_TARGET_IP"),
            ({"target_ip": "srv1"}, 422, "INVALID_REQUEST"),
            ({"count": 100}, 422, "INVALID_REQUEST"),
            ({"command": "custom"}, 422, "INVALID_REQUEST"),
        ]
        for change, code, error in cases:
            with self.subTest(change=change), patch("backend.modules.diagnostics.docker_session") as docker:
                response = await self.client.post(f"{SYS}/diagnostics/ping", json={**PROBE, **change})
                self.assertEqual(response.status_code, code)
                self.assertEqual(response.json()["error"]["code"], error)
                docker.assert_not_called()

    async def test_rejects_non_local_host_and_cross_site_mutation(self):
        blocked = await self.client.get(f"{SYS}/topology", headers={"Host": "outside.example"})
        self.assertEqual(blocked.status_code, 400)
        blocked = await self.client.post(f"{SYS}/lab/stop", headers={"Origin": "https://outside.example"})
        self.assertEqual(blocked.status_code, 403)

    async def test_reports_daemon_unavailable_without_hiding_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = "unix://" + str(Path(directory) / "missing.sock")
            with patch("backend.modules.virtualization.SOCKET", missing):
                response = await self.client.get(f"{SYS}/health")
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json()["error"]["code"], "DOCKER_UNAVAILABLE")
                response = await self.client.get(f"{SYS}/topology")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(len(response.json()["nodes"]), 6)

    async def test_rejects_conflicting_mutation_and_second_probe_per_source(self):
        with self.lab.probe("pc1"):
            response = await self.client.post(f"{SYS}/diagnostics/traceroute", json=PROBE)
            self.assertEqual(response.status_code, 409)
            blocked = await self.client.post(f"{SYS}/lab/stop")
            self.assertEqual(blocked.status_code, 409)
            with self.lab.probe("pc2"):
                self.assertEqual(self.lab.active_sources, {"pc1", "pc2"})

    async def test_reports_stopped_source_without_exec(self):
        @contextmanager
        def docker_session(_):
            yield SimpleNamespace(container=lambda node: SimpleNamespace(status="exited"))

        with patch("backend.modules.diagnostics.docker_session", docker_session):
            response = await self.client.post(f"{SYS}/diagnostics/ping", json=PROBE)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "SOURCE_NOT_RUNNING")
        self.assertEqual(response.json()["error"]["device_id"], "pc1")


class DiagnosticParsingTests(unittest.TestCase):
    def test_unreachable_ping_preserves_packet_loss_without_rtt(self):
        output = "4 packets transmitted, 0 received, +3 errors, 100% packet loss, time 3060ms"
        result = parse_ping(output, timed_out=False)
        self.assertFalse(result["reachable"])
        self.assertEqual(result["loss_pct"], 100)
        self.assertIsNone(result["rtt_avg_ms"])

    def test_traceroute_preserves_partial_hops_on_timeout(self):
        partial = " 1  192.168.10.254  0.429 ms\n 2  *\n"
        result = parse_traceroute(partial, "192.168.20.10", code=137, timed_out=True)
        self.assertFalse(result["reached"])
        self.assertEqual(result["hops"][1], {"ttl": 2, "ip": None, "rtt_ms": None})
        with self.assertRaises(ApiError) as raised:
            parse_traceroute("", "192.168.20.10", code=137, timed_out=True)
        self.assertEqual(raised.exception.status, 504)
