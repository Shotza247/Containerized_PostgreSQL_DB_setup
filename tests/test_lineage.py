"""
Tests for FutureMart OpenLineage & Marquez lineage emitter module.
"""
import unittest
from unittest.mock import patch, MagicMock
from utils.lineage import (
    LineageEmitter,
    build_dataset_object,
    utc_now_iso,
    PRODUCER_URI,
    SCHEMA_URL,
)


class TestLineageModule(unittest.TestCase):
    def test_utc_now_iso(self):
        ts = utc_now_iso()
        self.assertIsInstance(ts, str)
        self.assertIn("T", ts)

    def test_build_dataset_object_minimal(self):
        ds = build_dataset_object("inventory.inventory", namespace="futuremart_oltp")
        self.assertEqual(ds["name"], "inventory.inventory")
        self.assertEqual(ds["namespace"], "futuremart_oltp")
        self.assertEqual(ds["facets"], {})

    def test_build_dataset_object_with_schema_and_doc(self):
        fields = [
            {"name": "inventory_id", "type": "bigint"},
            {"name": "quantity_on_hand", "type": "integer"},
        ]
        ds = build_dataset_object(
            name="inventory.inventory",
            namespace="futuremart_oltp",
            fields=fields,
            description="Stock on hand table",
        )
        self.assertIn("schema", ds["facets"])
        self.assertEqual(ds["facets"]["schema"]["fields"], fields)
        self.assertEqual(ds["facets"]["schema"]["_producer"], PRODUCER_URI)
        self.assertIn("documentation", ds["facets"])
        self.assertEqual(ds["facets"]["documentation"]["description"], "Stock on hand table")

    def test_run_event_construction(self):
        emitter = LineageEmitter(url="http://localhost:5000", namespace="futuremart_oltp", enabled=False)

        input_ds = [build_dataset_object("catalog.product")]
        output_ds = [build_dataset_object("sales.customer_order")]

        payload = emitter.emit_run_event(
            event_type="START",
            job_name="test_checkout_job",
            run_id="00000000-0000-0000-0000-000000000001",
            inputs=input_ds,
            outputs=output_ds,
            job_description="Test Checkout",
        )

        self.assertEqual(payload["eventType"], "START")
        self.assertEqual(payload["producer"], PRODUCER_URI)
        self.assertEqual(payload["schemaURL"], SCHEMA_URL)
        self.assertEqual(payload["job"]["name"], "test_checkout_job")
        self.assertEqual(payload["job"]["namespace"], "futuremart_oltp")
        self.assertEqual(payload["run"]["runId"], "00000000-0000-0000-0000-000000000001")
        self.assertEqual(len(payload["inputs"]), 1)
        self.assertEqual(len(payload["outputs"]), 1)

    @patch("urllib.request.urlopen")
    def test_emit_event_success(self, mock_urlopen):
        mock_response = MagicMock()
        mock_response.status = 201
        mock_response.__enter__.return_value = mock_response
        mock_urlopen.return_value = mock_response

        emitter = LineageEmitter(url="http://localhost:5000", namespace="futuremart_oltp", enabled=True)
        event = {"eventType": "COMPLETE", "job": {"name": "test"}}
        success = emitter.emit_event(event)

        self.assertTrue(success)
        mock_urlopen.assert_called_once()

    @patch("urllib.request.urlopen")
    def test_emit_event_safe_failure_when_unreachable(self, mock_urlopen):
        import urllib.error
        mock_urlopen.side_effect = urllib.error.URLError("Connection refused")

        emitter = LineageEmitter(url="http://localhost:5000", namespace="futuremart_oltp", enabled=True)
        event = {"eventType": "COMPLETE", "job": {"name": "test"}}
        success = emitter.emit_event(event)

        self.assertFalse(success)  # Fails safely without raising an exception


if __name__ == "__main__":
    unittest.main()
