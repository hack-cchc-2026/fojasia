"""Verify an automatic synthetic review using the integrated HTTP and lifecycle."""

import time

from .smoke import request
from .server import TRACKING_INTERVAL

ROUTE = "/v1/cn-00/mis-propiedades"


def property_for(role):
    properties = request(ROUTE, role)["properties"]
    assert len(properties) == 1
    return properties[0]


def main():
    role = "aprobador"
    other = "gestor"
    request(ROUTE, status=401)
    item = property_for(role)
    assert (item["commune"], item["block"], item["lot"]) == ("Buin", 123, 45)
    setting = f"{ROUTE}/{item['id']}/seguimiento"
    request(setting, other, {"active": True}, method="PUT", status=404)
    assert not item["latest"] and not item["alerts"] and not item["active"]
    assert request(setting, role, {"active": True}, method="PUT") == {"active": True}
    for _ in range(40):
        first = property_for(role)
        if first["latest"]:
            break
        time.sleep(0.1)
    assert first["latest"]["amount_clp"] == 70_000_000 and first["alerts"] == []

    time.sleep(TRACKING_INTERVAL.total_seconds() + 1)
    reopened = property_for(role)
    assert reopened["latest"]["amount_clp"] == 75_000_000
    assert len(reopened["alerts"]) == 1
    assert reopened["alerts"][0]["previous"]["period"] == "2026-07-01"
    assert reopened["alerts"][0]["current"]["period"] == "2026-12-01"
    time.sleep(TRACKING_INTERVAL.total_seconds() + 1)
    assert property_for(role)["alerts"] == reopened["alerts"]
    assert request(setting, role, {"active": False}, method="PUT") == {"active": False}
    print("FIA-052: referencia inicial, revisión con cliente cerrado, aviso único y permisos verificados.")


if __name__ == "__main__":
    main()
