from __future__ import annotations

import json
import logging
from typing import Any

from app.config import get_settings
from app.services.brandpilot import BrandPilotService
from app.services.storage import get_storage

logger = logging.getLogger(__name__)


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    settings = get_settings()
    user_id = str((event or {}).get("user_id", "")).strip()
    user_email = str((event or {}).get("user_email", "")).strip()
    service = BrandPilotService(
        settings=settings,
        storage=get_storage(settings, namespace=user_id),
        user_email=user_email,
    )

    run = service.run()
    logger.info("BrandPilot scheduled run finished", extra={"run_id": run.run_id})

    body = {
        "run_id": run.run_id,
        "started_at": run.started_at.isoformat(),
        "finished_at": run.finished_at.isoformat(),
        "execution": run.execution,
    }

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }
