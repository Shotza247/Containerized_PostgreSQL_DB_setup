"""
FutureMart OpenLineage & Marquez Integration Module
Provides data governance, lineage emission, and job/dataset observability.
"""
import json
import os
import uuid
import urllib.request
import urllib.error
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

from utils.config import MARQUEZ_CONFIG
from utils.logging_config import logger


PRODUCER_URI = "https://github.com/futuremart/containerized-postgresql-oltp"
SCHEMA_URL = "https://openlineage.io/spec/1-0-5/OpenLineage.json"


def utc_now_iso() -> str:
    """Returns current UTC timestamp in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat()


def build_dataset_object(
    name: str,
    namespace: Optional[str] = None,
    fields: Optional[List[Dict[str, str]]] = None,
    description: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Constructs an OpenLineage-compliant Dataset definition.
    :param name: Table or dataset identifier (e.g. 'inventory.inventory')
    :param namespace: Database or system namespace
    :param fields: List of dicts, e.g. [{"name": "product_id", "type": "bigint"}]
    :param description: Optional documentation facet
    """
    ns = namespace or MARQUEZ_CONFIG["namespace"]
    dataset: Dict[str, Any] = {
        "namespace": ns,
        "name": name,
        "facets": {},
    }

    if fields:
        dataset["facets"]["schema"] = {
            "_producer": PRODUCER_URI,
            "_schemaURL": SCHEMA_URL,
            "fields": fields,
        }

    if description:
        dataset["facets"]["documentation"] = {
            "_producer": PRODUCER_URI,
            "_schemaURL": SCHEMA_URL,
            "description": description,
        }

    return dataset


class LineageEmitter:
    """
    OpenLineage event emitter that sends lineage events to Marquez or OpenLineage HTTP endpoints.
    Fails safely without interrupting OLTP transaction workflows if Marquez is offline.
    """

    def __init__(
        self,
        url: Optional[str] = None,
        namespace: Optional[str] = None,
        enabled: Optional[bool] = None,
    ):
        self.url = (url or MARQUEZ_CONFIG["url"]).rstrip("/")
        self.namespace = namespace or MARQUEZ_CONFIG["namespace"]
        self.enabled = MARQUEZ_CONFIG["enabled"] if enabled is None else enabled
        self.timeout = MARQUEZ_CONFIG.get("timeout", 0.5)
        self.endpoint = f"{self.url}/api/v1/lineage"

    def emit_event(self, event_payload: Dict[str, Any]) -> bool:
        """Emits an OpenLineage JSON payload to Marquez."""
        if not self.enabled:
            logger.debug("Lineage emission is disabled in configuration.")
            return False

        try:
            data = json.dumps(event_payload).encode("utf-8")
            req = urllib.request.Request(
                self.endpoint,
                data=data,
                headers={"Content-Type": "application/json; charset=utf-8"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                if response.status in (200, 201):
                    logger.debug("OpenLineage event emitted successfully to Marquez: %s", event_payload.get("eventType"))
                    return True
                else:
                    logger.warning("Marquez responded with HTTP status %s", response.status)
                    return False
        except urllib.error.URLError as e:
            logger.debug("Marquez lineage collector unavailable (%s): %s", self.endpoint, str(e.reason))
            return False
        except Exception as e:
            logger.debug("Non-fatal error emitting lineage to Marquez: %s", str(e))
            return False

    def emit_run_event(
        self,
        event_type: str,  # 'START', 'RUNNING', 'COMPLETE', 'FAIL', 'ABORT'
        job_name: str,
        run_id: Optional[str] = None,
        inputs: Optional[List[Dict[str, Any]]] = None,
        outputs: Optional[List[Dict[str, Any]]] = None,
        job_description: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Constructs and emits a full OpenLineage RunEvent."""
        active_run_id = run_id or str(uuid.uuid4())
        event_time = utc_now_iso()

        job_facets: Dict[str, Any] = {}
        if job_description:
            job_facets["documentation"] = {
                "_producer": PRODUCER_URI,
                "_schemaURL": SCHEMA_URL,
                "description": job_description,
            }

        run_facets: Dict[str, Any] = {}
        if error_message:
            run_facets["errorMessage"] = {
                "_producer": PRODUCER_URI,
                "_schemaURL": SCHEMA_URL,
                "message": error_message,
                "programmingLanguage": "PYTHON",
            }

        payload: Dict[str, Any] = {
            "eventType": event_type.upper(),
            "eventTime": event_time,
            "producer": PRODUCER_URI,
            "schemaURL": SCHEMA_URL,
            "job": {
                "namespace": self.namespace,
                "name": job_name,
                "facets": job_facets,
            },
            "run": {
                "runId": active_run_id,
                "facets": run_facets,
            },
            "inputs": inputs or [],
            "outputs": outputs or [],
        }

        self.emit_event(payload)
        return payload

    def start_job(
        self,
        job_name: str,
        inputs: Optional[List[Dict[str, Any]]] = None,
        outputs: Optional[List[Dict[str, Any]]] = None,
        job_description: Optional[str] = None,
        run_id: Optional[str] = None,
    ) -> str:
        """Emits a START RunEvent and returns the run_id."""
        active_run_id = run_id or str(uuid.uuid4())
        self.emit_run_event(
            event_type="START",
            job_name=job_name,
            run_id=active_run_id,
            inputs=inputs,
            outputs=outputs,
            job_description=job_description,
        )
        return active_run_id

    def complete_job(
        self,
        job_name: str,
        run_id: str,
        inputs: Optional[List[Dict[str, Any]]] = None,
        outputs: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        """Emits a COMPLETE RunEvent."""
        self.emit_run_event(
            event_type="COMPLETE",
            job_name=job_name,
            run_id=run_id,
            inputs=inputs,
            outputs=outputs,
        )

    def fail_job(
        self,
        job_name: str,
        run_id: str,
        error_message: str,
        inputs: Optional[List[Dict[str, Any]]] = None,
        outputs: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        """Emits a FAIL RunEvent."""
        self.emit_run_event(
            event_type="FAIL",
            job_name=job_name,
            run_id=run_id,
            inputs=inputs,
            outputs=outputs,
            error_message=error_message,
        )


# Global default lineage emitter instance
default_emitter = LineageEmitter()
