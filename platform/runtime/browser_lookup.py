"""Client for the fixture-only institutional service used by CN-00."""

from datetime import datetime
from http.client import HTTPConnection, HTTPException
import json


_REQUEST = json.dumps({"mode": "fixture", "fields": {"commune": "El Bosque", "block": 9001, "lot": 42}})
_RESULT_BASE = {"source": "Portal ficticio SII", "mode": "fixture"}


def _connect():
    return HTTPConnection("lookup", port=8080, timeout=15)


def fixture_lookup(token: str, *, connect=_connect):
    def read():
        connection = connect()
        try:
            connection.request("POST", "/v1/lookups/sii/assessment", _REQUEST, {
                "Authorization": "Bearer " + token,
                "Content-Type": "application/json",
            })
            response = connection.getresponse()
            if response.status != 200:
                return _RESULT_BASE | {"status": "source_unavailable"}
            payload = response.read(4097)
            result = json.loads(payload) if len(payload) <= 4096 else None
            if not isinstance(result, dict) or (
                result.get("mode"), result.get("institution"), result.get("operation")
            ) != ("fixture", "sii", "assessment"):
                return _RESULT_BASE | {"status": "source_unavailable"}
            status = result.get("status")
            if status in ("not_found", "manual_required", "layout_changed"):
                return _RESULT_BASE | {"status": status}
            amount, observed = result.get("amount_clp"), result.get("observed_at")
            if status == "ok" and type(amount) is int and amount > 0 and type(observed) is str:
                instant = datetime.fromisoformat(observed)
                if instant.tzinfo is not None:
                    return _RESULT_BASE | {"status": "ok", "amountClp": amount, "observedAt": instant.isoformat()}
        except (HTTPException, OSError, ValueError):
            pass
        finally:
            connection.close()
        return _RESULT_BASE | {"status": "source_unavailable"}

    return read
