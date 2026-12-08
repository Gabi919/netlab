import unittest
from unittest.mock import patch

from backend.modules.monitoring import DEVICES, LabReading, Monitoring, TrafficReading, traffic_sample
from backend.modules.virtualization import ApiError, Lab

AT = "2026-12-08T17:00:00+00:00"


def traffic(second, rx, tx, *, container_id="pc1", started_at=AT):
    return TrafficReading(container_id, started_at, second, AT, {"eth0": (rx, tx)})


class TrafficTests(unittest.TestCase):
    def test_rates_use_elapsed_time_and_never_report_negative_deltas(self):
        previous = traffic(10, 100, 200)
        result = traffic_sample(traffic(14, 140, 50), previous)["interfaces"][0]
        self.assertEqual(result["rx_bytes_per_second"], 10)
        self.assertEqual(result["tx_bytes"], 50)
        self.assertIsNone(result["tx_bytes_per_second"])

    def test_restart_replacement_and_missing_values_drop_rate_baseline(self):
        previous = traffic(10, 100, 200)
        cases = [
            traffic(14, 900, 800, started_at="after-restart"),
            traffic(14, 900, 800, container_id="recreated"),
            traffic(14, None, None),
        ]
        for current in cases:
            with self.subTest(current=current):
                result = traffic_sample(current, previous)["interfaces"][0]
                self.assertIsNone(result["rx_bytes_per_second"])
                self.assertIsNone(result["tx_bytes_per_second"])
        self.assertIsNone(traffic_sample(previous, None)["interfaces"][0]["rx_bytes_per_second"])


class MonitoringTests(unittest.TestCase):
    def setUp(self):
        self.lab = Lab()
        self.monitor = Monitoring(self.lab)

    def publish(self, *, probes=None, states=None, sample=None):
        reading = LabReading(
            AT, {**dict.fromkeys(DEVICES, "running"), **(states or {})},
            {"pc1": sample} if sample else {},
            {key: (value, AT) for key, value in (probes or {}).items()},
        )
        with patch("backend.modules.monitoring.read_lab", return_value=reading):
            self.monitor.collect_once()

    def test_state_and_reachability_alerts_open_once_and_resolve_independently(self):
        self.publish(probes={"srv1": True})
        self.publish(probes={"srv1": False}, states={"srv1": "exited"})
        self.assertEqual([item["code"] for item in self.monitor.alerts()["active"]], ["CONTAINER_STOPPED"])
        for _ in range(3):
            self.publish(probes={"srv1": False}, states={"srv1": "exited"})
        active = self.monitor.alerts()["active"]
        self.assertEqual({item["code"] for item in active}, {"CONTAINER_STOPPED", "UNREACHABLE"})
        self.assertEqual(len(self.monitor.alerts()["events"]), 2)

        self.publish(probes={"srv1": False})
        self.assertEqual([item["code"] for item in self.monitor.alerts()["active"]], ["UNREACHABLE"])
        self.publish(probes={"srv1": True})
        self.assertEqual(self.monitor.alerts()["active"], [])
        self.assertEqual([item["status"] for item in self.monitor.alerts()["events"]],
                         ["open", "open", "resolved", "resolved"])

    def test_source_offline_breaks_failure_streak_and_marks_reachability_unknown(self):
        self.publish(probes={"srv1": False})
        self.publish(states={"pc1": "exited"})
        devices = [{"id": "pc1", "container_state": "exited"}, {"id": "srv1", "container_state": "running"}]
        observed = self.monitor.update_devices(devices)
        self.assertEqual(observed[1]["reachability"], "unknown")
        self.publish(probes={"srv1": False})
        self.assertEqual(self.monitor.alerts()["active"], [])

    def test_daemon_loss_preserves_history_without_emitting_stop_alerts(self):
        self.publish(sample=traffic(10, 50, 20), probes={"srv1": True})
        with patch("backend.modules.monitoring.read_lab", side_effect=ApiError(503, "DOCKER_UNAVAILABLE", "offline")):
            with self.assertLogs("backend.modules.monitoring", level="WARNING"):
                self.monitor.collect_once()
        metrics, alerts = self.monitor.metrics(), self.monitor.alerts()
        self.assertFalse(metrics["available"])
        pc1 = next(device for device in metrics["devices"] if device["id"] == "pc1")
        self.assertEqual(pc1["container_state"], "unknown")
        self.assertFalse(pc1["stats_available"])
        self.assertEqual(len(pc1["samples"]), 1)
        self.assertEqual(alerts["events"], [])
        self.publish(sample=traffic(16, 100, 40))
        pc1 = next(device for device in self.monitor.metrics()["devices"] if device["id"] == "pc1")
        self.assertIsNone(pc1["samples"][-1]["interfaces"][0]["rx_bytes_per_second"])

    def test_bounded_histories_and_reset(self):
        for second in range(120):
            self.publish(sample=traffic(second, second, second), states={"pc2": "exited" if second % 2 else "running"})
        metrics = self.monitor.metrics()
        self.assertEqual(len(metrics["devices"][0]["samples"]), 60)
        self.assertEqual(len(self.monitor.alerts()["events"]), 100)
        self.lab.reset_revision += 1
        self.assertEqual(self.monitor.metrics()["devices"][0]["samples"], [])
        self.assertEqual(self.monitor.alerts()["events"], [])
        self.assertEqual(self.monitor.alerts()["active"], [])

    def test_collection_spanning_mutation_is_discarded(self):
        with patch("backend.modules.monitoring.read_lab", side_effect=self.read_while_mutating):
            self.monitor.collect_once()
        self.assertFalse(self.monitor.metrics()["available"])

    def read_while_mutating(self, lab):
        with lab.mutation():
            return LabReading(AT, dict.fromkeys(DEVICES, "running"), {"pc1": traffic(10, 10, 20)}, {})
