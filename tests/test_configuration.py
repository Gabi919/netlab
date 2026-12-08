import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from pydantic import ValidationError

from backend.configure import main
from backend.modules.topology import MANIFEST_PATH, Topology, load_topology


def read_manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def first_interface(manifest: dict, node_id: str) -> dict:
    return next(node for node in manifest["nodes"] if node["id"] == node_id)["interfaces"][0]


class ConfigurationTests(unittest.TestCase):
    def test_loads_repository_manifest(self):
        topology = load_topology()
        self.assertEqual({node.id for node in topology.devices}, {"pc1", "pc2", "r1", "srv1"})
        self.assertEqual(len(topology.links), 5)

    def test_rejects_invalid_addresses_and_gateways(self):
        cases = [
            ("address", "192.168.10.10/24", "IP duplicat"),
            ("address", "192.168.20.21/24", "nu corespunde subrețelei"),
            ("address", "192.168.10.20/25", "nu corespunde subrețelei"),
            ("address", "192.168.10.1/24", "este rezervată"),
            ("gateway", "192.168.10.253", "gateway-ul trebuie să fie adresa R1"),
            ("gateway", None, "gateway-ul trebuie să fie o adresă"),
        ]
        for field, value, reason in cases:
            with self.subTest(field=field, value=value):
                manifest = read_manifest()
                first_interface(manifest, "pc2")[field] = value
                with self.assertRaisesRegex(ValidationError, reason):
                    Topology.model_validate(manifest)

    def test_rejects_overlapping_subnets(self):
        manifest = read_manifest()
        manifest["subnets"][1]["cidr"] = "192.168.0.0/16"
        with self.assertRaisesRegex(ValidationError, "se suprapun"):
            Topology.model_validate(manifest)

    def test_rejects_link_to_unknown_node(self):
        manifest = read_manifest()
        manifest["links"][0]["target"] = "sw3"
        with self.assertRaisesRegex(ValidationError, "nod necunoscut"):
            Topology.model_validate(manifest)

    def test_start_rejects_invalid_manifest_before_calling_docker(self):
        manifest = read_manifest()
        first_interface(manifest, "pc2")["address"] = "192.168.10.10/24"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "duplicate-ip.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            errors = io.StringIO()
            with patch("backend.modules.configuration.run_docker") as docker, redirect_stderr(errors):
                status = main(["--manifest", str(path), "start"])
        self.assertEqual(status, 1)
        self.assertIn("IP duplicat", errors.getvalue())
        docker.assert_not_called()


if __name__ == "__main__":
    unittest.main()
